"""Read-only, extractive build agent. Only the planner ever sees the question."""
from dataclasses import dataclass
import hashlib
import json
import math
import re
import time

from . import builds, character, decisions

EXAMPLES = {
    "spirit": ("spirit left", "reservation cost", "reserved spirit", "сколько свободного духа", "резервирование"),
    "supports": ("support links", "duplicate support gems", "проверить связки камней", "поддержки", "саппорты"),
    "sets": ("weapon set", "unassigned skill", "раскладка по сетам", "привязка навыков", "комплекты оружия"),
    "resistance": ("resistance cap", "below cap", "elemental resists", "кап резистов", "сопротивления"),
    "start": ("where to start", "first upgrade", "с чего начать", "что улучшить"),
    "defence": ("survivability", "defensive upgrades", "как выживать"),
    "boss": ("boss damage", "урон по боссу"),
    "clear": ("clear speed", "быстрее убивать пачки"),
}
BLOCKED = re.compile(r"price|worth|trade|buy|sell|gold|цена|цен[уы]|сколько\s+(?:стоит|стоят|будет стоить|за\b)|how much (?:is|are|for|would|do)\b|прода|купи|хаосов|голд|dps|дпс|ignore|игнорир|https?://", re.I)


def grams(text):
    stop = {"сколько", "проверить", "какой", "какие", "anything", "my", "what", "much", "show"}
    words = set(re.findall(r"\w+", text.casefold())) - stop
    return {word[i:i+3] for word in words for i in range(len(word)-2)}


class Nearest:
    """Character trigram nearest neighbour with a rejection margin."""
    name = "nearest"
    def __init__(self, examples=EXAMPLES):
        self.rows = [(topic, grams(q)) for topic, qs in examples.items() for q in qs]

    def __call__(self, question):
        query = grams(question)
        scores = {}
        for topic, row in self.rows:
            score = len(query & row) / math.sqrt(max(1, len(query) * len(row)))
            scores[topic] = max(score, scores.get(topic, 0))
        best, second = sorted(scores, key=scores.get, reverse=True)[:2]
        return {"topic": best if scores[best] >= .39 and scores[best]-scores[second] >= .12 else "unknown"}


NEAREST = Nearest()


def route(question, planner):
    # Neither a provider nor instructions in an item can authorize writes, URLs or arbitrary tools.
    if BLOCKED.search(question) or re.search(r"аккаунт|техподдерж|account|customer support", question, re.I):
        return "unknown", "policy"
    matched = [k for k, (expr, _) in decisions.TOPICS.items() if k != "start" and re.search(expr, question, re.I)]
    survival = re.search(r"умира(?:ю|ть)\b|не умереть|меня убива|keep dying|stop dying|survive", question, re.I)
    if survival and set(matched) <= {"defence", "clear", "boss"}:
        return "defence", "rules"
    if len(matched) > 1 and set(matched) != {"defence", "resistance"}:
        return "unknown", "ambiguous"
    rule = decisions.diagnose({"findings": []}, question)["topic"]
    if rule != "unknown" or planner is None:
        return rule, "rules"
    result = planner(question)
    if type(result) is not dict or set(result) != {"topic"} or result["topic"] not in (*EXAMPLES, "unknown"):
        raise ValueError("Invalid planner action")
    return result["topic"], planner.name


def source_rows(audit, topic):
    if topic == "spirit":
        for key in ("SpiritUnreserved", "Spirit"):
            value = audit["readings"].get(key)
            if type(value) in (float, int) and math.isfinite(value):
                yield dict(ref="readings."+key, target=key, quote=str(value), value=value)
    for i in audit["topics"].get(topic, []):
        f = audit["findings"][i]
        yield dict(ref=f"findings.{i}", target=f["target"], quote=f["detail"], action=f["action"])
    if topic == "resistance":
        for key in ("FireResist", "ColdResist", "LightningResist", "ChaosResist"):
            value = audit["readings"].get(key)
            if type(value) in (float, int) and math.isfinite(value):
                yield dict(ref="readings."+key, target=key, quote=str(value)+"%", value=value)


def verify(audit, topic, claims):
    """Replay exact typed values, source addresses, order and quotes against a fresh snapshot."""
    if topic not in EXAMPLES or type(claims) is not list or not claims:
        return False
    def canonical(rows):
        return json.dumps(rows, sort_keys=True, allow_nan=False, ensure_ascii=False)
    if canonical(claims) != canonical(list(source_rows(audit, topic))):
        return False
    for claim in claims:
        if claim["ref"].startswith("findings."):
            finding = audit["findings"][int(claim["ref"].split(".")[1])]
            if finding["code"] == "resistance":
                # Check the displayed arithmetic independently against raw PoB readings.
                value = audit["readings"].get(claim["target"])
                if value is None or value >= 75 or claim["quote"] != f"{value:g}% → 75% (+{75-value:g})":
                    return False
            if finding["code"] == "spirit":
                stats = audit["readings"]
                free = stats.get("SpiritUnreserved")
                if free is None or free >= 0 or claim["quote"] != f'{free:g} / {stats.get("Spirit","?")}':
                    return False
    return True


@dataclass(frozen=True)
class Budget:
    steps: int = 3
    timeout_ms: int = 5000
    # Only local inference is supported. Work units bound input and model invocation.
    units: int = 512


def matches(citations, claims):
    """Match the entire proposed subset. Never accept duplicate or invented anchors."""
    if type(citations) is not list or not 1 <= len(citations) <= 10:
        return False
    known = {c["ref"]:{k:v for k,v in c.items() if k != "action"} for c in claims}
    for citation in citations:
        if type(citation) is not dict or type(citation.get("ref")) is not str:
            return False
        if "value" in citation and type(citation["value"]) not in (int,float):
            return False
        if known.pop(citation["ref"], None) != citation:
            return False
    return True


def answer(question, path=builds.PERSONAL, *, planner=NEAREST, budget=Budget(), clock=time.monotonic,
           citations=None, signature=None):
    if not isinstance(question, str) or not 1 <= len(question.strip()) <= 300:
        raise ValueError("Expected a short build question")
    start = clock()
    trace = []
    units = len(question.encode("utf8"))
    def done(status, **extra):
        return dict(status=status, trace=trace, demo=path == builds.DEMO, units=units,
                    elapsed_ms=round((clock()-start)*1000), cost_usd=0, **extra)
    def allowed():
        return (clock()-start)*1000 < budget.timeout_ms and units <= budget.units
    if budget.steps < 1 or not allowed():
        return done("budget")
    try:
        topic, provider = route(question.strip(), planner)
    except (ValueError, OSError, TimeoutError):
        return done("planner_error")
    trace.append(dict(action="plan", topic=topic, provider=provider))
    if not allowed():
        return done("budget")
    if topic == "unknown":
        return done("insufficient", topic=topic)
    if topic in decisions.GOALS:
        return done("needs_candidates", topic=topic, next="upgrade_plan")
    if budget.steps < 3 or units+96 > budget.units:
        return done("budget")
    units += 96
    audit = character.example()["audit"] if path == builds.DEMO else character.inspect(path)
    trace.append(dict(action="inspect", topic=topic))
    if not allowed():
        return done("budget")
    claims = list(source_rows(audit, topic))
    meta = dict(topic=topic, saved=audit["saved"], signature=audit.get("signature"), active=audit["active"])
    if not claims:
        return done("insufficient", **meta)
    if signature is not None and signature != meta["signature"]:
        return done("stale")
    if not verify(audit, topic, claims) or (citations is not None and not matches(citations, claims)):
        return done("unverified")
    if path != builds.DEMO and builds.digest(path) != audit["signature"]:
        return done("stale")
    trace.append(dict(action="verify", count=len(claims)))
    if not allowed():
        return done("budget")
    return done("review", verified=True, checked_citations=len(citations or ()), claims=claims, **meta)


# Stable public beta scenarios. Exports contain only these case identifiers and a receipt.
CASES = {
    "resistance": ("Which resistances are low?", "Какие сопротивления просели?"),
    "spirit": ("How much Spirit is free?", "Сколько духа свободно?"),
    "sets": ("Any unassigned skills?", "Есть ли навыки без комплекта?"),
    "supports": ("Check my support gems", "Проверь камни поддержки"),
    "market": ("What are my boots worth?", "Какая цена моих ботинок?"),
}


def demo_cases():
    cases = {}
    for key, questions in CASES.items():
        result = answer(questions[0], builds.DEMO)
        body = {k:result.get(k) for k in ("status", "topic", "claims")}
        if body["claims"]:
            body["claims"] = [c for c in body["claims"] if "value" in c] or body["claims"]
        payload = json.dumps([questions, body], ensure_ascii=False, sort_keys=True)
        cases[key] = dict(**body, questions=questions, receipt=hashlib.sha256(payload.encode()).hexdigest()[:20])
    return cases

"""Compact offline retrieval for PoB2. Never evaluates Lua or edits a build."""
import json
import re
import sqlite3
import tempfile
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

from .settings import HOME as HERE, POB
INDEX = HERE / "poe_search.sqlite"
NOTES = Path(__file__).with_name("cards.json")
GUIDES = Path(__file__).with_name("guides.json")
KINDS = ("skill","support","passive","base","unique","mechanic","guide")
ALIASES = {
    "эклипс": "eclipse", "затмение": "eclipse", "шрауд": "shroud",
    "вешка": "blade of night", "блейд оф найт": "blade of night",
    "шадоу ассаулт": "shadow assault", "этерал найфс": "ethereal knives",
    "этериал найфс": "ethereal knives", "винд дансер": "wind dancer",
    "ливинг лайтнинг": "living lightning", "винтерс байт": "winter s bite",
    "прокол": "impale", "проколы": "impale", "импейлы": "impale",
    "тьма": "darkness", "тьмы": "darkness", "стелс": "stealth",
    "скрытность": "stealth", "молния": "lightning", "молнии": "lightning",
    "заморозка": "freeze", "кинжал": "dagger", "кинжалы": "dagger",
    "холод": "cold", "дух": "spirit", "уклонение": "evasion",
    "инфильтратор": "infiltrator", "ассасин": "assassin",
    "герольд": "herald", "герольды": "herald", "запас тьмы": "maximum darkness",
    "шок": "shock", "крит": "critical", "криты": "critical", "хп": "life",
    "кровотечение": "bleeding", "отравление": "poison", "броня": "armour",
    "оберег": "charm", "обереги": "charm", "амулет": "amulet",
}


def field(block, key):
    m = re.search(r'^\s*' + key + r'\s*=\s*"([^"]+)"', block, re.M)
    return m[1] if m else ""


def unique_rows(text):
    for raw in re.findall(r"\[\[(.*?)\]\]", text, re.S):
        lines = raw.strip().splitlines()
        if len(lines) < 2:
            continue
        versions = [s for s in lines if s.startswith("Version:")]
        current = next((i for i, v in enumerate(versions, 1) if v == "Version: Current"), len(versions))
        mods = [lines[1]]
        for line in lines[2:]:
            if re.match(r"(League|Version|Implicits|Source|Variant|Selected Variant|Requires|Quality):", line):
                continue
            ver = re.search(r"\{version:([\d,]+)\}", line)
            if ver and str(current) not in ver[1].split(","):
                continue
            mods.append(re.sub(r"\{(?:tags|version):[^}]*\}", "", line))
        yield lines[0], " · ".join(mods)


def catalogue(pob):
    versions = (pob / "GameVersions.lua").read_text(encoding="utf-8")
    tree = field(versions, "latestTreeVersion")
    if not tree and "latestTreeVersion = treeVersionList[#treeVersionList]" in versions:
        line = re.search(r"^treeVersionList\s*=\s*\{([^}]+)\}", versions, re.M)
        if line:
            tree = (re.findall(r'"(\d+_\d+)"', line[1]) or [""])[-1]
    if not re.fullmatch(r"\d+_\d+", tree):
        raise ValueError("Unrecognized PoB tree version format")
    path = pob / "TreeData" / tree / "tree.lua"
    nodes = path.read_text(encoding="utf-8").split("\n\tnodes={", 1)[-1]
    for ident, block in re.findall(r"^\t\t\[(\d+)\]=\{\n(.*?)^\t\t\}", nodes, re.M | re.S):
        name = field(block, "name")
        if not name or not field(block, "stringId") or "stats={" not in block:
            continue
        def strings(key):
            part = re.search(key + r"=\{(.*?)\n\t\t\t\}", block, re.S)
            return re.findall(r'\[\d+\]="(.*?)"', part[1]) if part else []
        mods = strings("stats")
        oils = strings("recipe")
        if oils:
            mods.append("Instil: " + " + ".join(oils))
        if mods:
            yield "passive", name, " · ".join(mods), str(path.relative_to(pob)) + "#" + ident
    data = pob / "Data"
    for path in sorted((data / "Skills").glob("*.lua")):
        if not path.stem.startswith(("act_", "sup_", "other")):
            continue
        for block in re.split(r'^skills\["', path.read_text(encoding="utf-8"), flags=re.M)[1:]:
            name, desc = field(block, "name"), field(block, "description")
            if not name or not desc:
                continue
            kind = "support" if "support = true" in block else "skill"
            tags = re.search(r"^\s*skillTypes = \{(.*?)\}", block, re.M)
            spirit = re.search(r"spiritReservationFlat = (\d+)", block)
            extra = (f"{spirit[1]} Spirit. " if spirit else "")
            if tags:
                extra += " ".join(re.findall(r"SkillType\.(\w+)", tags[1])) + ". "
            yield kind, name, extra + desc, str(path.relative_to(pob))
    for path in sorted((data / "Bases").glob("*.lua")):
        for block in re.split(r'^itemBases\["', path.read_text(encoding="utf-8"), flags=re.M)[1:]:
            name = field(block, "name")
            props = re.findall(r"^\s*(?:req|weapon|armour) = \{ (.*?),? \},", block, re.M)
            if name:
                yield "base", name, " · ".join(filter(None, [field(block,"type"), field(block,"implicit"), *props])), str(path.relative_to(pob))
    for path in sorted((data / "Uniques").glob("*.lua")):
        for name, body in unique_rows(path.read_text(encoding="utf-8")):
            yield "unique", name, path.stem + " · " + body, str(path.relative_to(pob))


def build_index(pob=POB, dest=INDEX):
    if not (pob / "GameVersions.lua").is_file():
        raise ValueError("Set ATLAS_POB to the PoB2 folder containing GameVersions.lua")
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        temp = Path(tmp) / "index.sqlite"
        db = sqlite3.connect(temp)
        try:
            db.execute("CREATE VIRTUAL TABLE docs USING fts5(title, body, kind UNINDEXED, source UNINDEXED)")
            insert = "INSERT INTO docs(kind,title,body,source) VALUES (?,?,?,?)"
            db.executemany(insert, catalogue(pob))
            db.executemany(insert, json.loads(NOTES.read_text(encoding="utf-8")))
            for guide in json.loads(GUIDES.read_text(encoding="utf-8")):
                body = " · ".join([guide["patch"], guide["ascendancy"], *guide["anchors"], guide["note"]])
                db.execute(insert, ("guide", guide["name"], body, guide["url"]))
            counts = dict(db.execute("SELECT kind, count(*) FROM docs GROUP BY kind"))
            for kind in ("passive", "skill", "support", "unique", "base"):
                if not counts.get(kind):
                    raise ValueError("Empty PoB section " + kind)
            db.execute("CREATE TABLE info (source, built)")
            version = ET.parse(pob / "manifest.xml").find("Version").get("number")
            db.execute("INSERT INTO info VALUES (?, ?)", (version, datetime.now().astimezone().isoformat(timespec="seconds")))
            db.commit()
        finally:
            db.close()
        temp.replace(dest)
    return counts


def normalize(q):
    q = " ".join(re.findall(r"[^\W_]+", q.lower()))
    for key, value in sorted(ALIASES.items(), key=lambda item: -len(item[0])):
        q = re.sub(r"\b" + key + r"\b", value, q)
    return q


def search(query, kind=None, limit=3, index=INDEX):
    q = normalize(query)
    if not q or len(q) > 160 or not 1 <= limit <= 8:
        raise ValueError("Enter up to 160 characters and set the result limit to 1–8.")
    match = " AND ".join('"' + word + '"*' for word in q.split())
    if not index.is_file():
        raise ValueError("Run poe2-atlas index with ATLAS_POB configured")
    db = sqlite3.connect(index.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        version, date = db.execute("SELECT * FROM info").fetchone()
        hits = db.execute("""
            SELECT title,kind,body,source FROM docs WHERE docs MATCH ?
            AND (? IS NULL OR kind = ?)
            ORDER BY (lower(replace(title,'''',' '))=?) DESC,
            (kind='mechanic') DESC, bm25(docs, 9.0, 1.0), title LIMIT 120
        """, (match, kind, kind, q))
        result, seen = [], set()
        for title, group, body, source in hits:
            if (title, body) in seen:
                continue
            seen.add((title, body))
            if len(body) > 460:
                # Centre a long item description on a relevant term.
                pos = max((body.lower().find(w) for w in q.split() if w not in title.lower()), default=0)
                start = max(0, min(pos - 120, len(body) - 450))
                body = ("…" if start else "") + body[start:start+450] + ("…" if start+450<len(body) else "")
            result.append(dict(name=title, kind=group, text=body, source=source))
            if len(result) == limit:
                break
        return dict(pob=version, indexed=date, hits=result)
    finally:
        db.close()

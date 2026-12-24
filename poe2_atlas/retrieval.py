"""Candidate retrieval and ranking. Evaluation labels never enter this module."""
from contextlib import closing
from datetime import datetime
from functools import lru_cache
import re

from . import catalog, embeddings, knowledge, routing

TERMS={
    "Darkness":r"darkness|тьм\w*|темнот\w*",
    "Glory":r"glory|слав\w*|глор\w*",
    "Shade":r"shades?|двойник\w*|ш[еэ]йд\w*",
    "Stealth":r"stealth|ст[еэ]лс\w*|скрыт\w*|невидим\w*",
    "Ambushing":r"ambush\w*|засад\w*|амбуш\w*",
    "Opening Blow":r"opening blows?|перв\w* удар\w*",
    "Impale":r"impal\w*|прокол\w*|имп[еэ]йл\w*",
    "Extract":r"extract\w*|remove an additional impale|извле\w*|вытаскива\w*|вытяну\w*",
    "Freeze":r"freez\w*|frozen|замор\w*|мороз\w*|фриз\w*",
    "Chill":r"chill\w*|охлажд\w*",
    "Shatter":r"shatter\w*|раскал\w*|раскол\w*",
    "Blind":r"blind\w*|ослеп\w*",
    "Shock":r"shock\w*|шок\w*",
    "Herald":r"heralds?|герольд\w*|вестник\w*",
    "Lightning":r"lightning|молни\w*",
    "Cold":r"cold|холод\w*",
    "Dagger":r"daggers?|кинжал\w*|даггер\w*",
    "Critical":r"crit(?:ical)?|крит\w*",
    "Spirit":r"spirit|дух\w*",
    "Mana":r"mana|ман[аеуыой]*",
    "Evasion":r"evasion|evad\w*|уклон\w*",
    "Weapon Sets":r"weapon sets?|(?:комплект\w*|сет\w*) оружи\w*|(?:вепон|впн) сет\w*",
    "Charms":r"charms?|чарм\w*|оберег\w*",
    "Minions":r"minions?|приспешник\w*",
    "Curses":r"curses?|прокляти\w*",
    "Ignite":r"ignit\w*|поджог\w*",
    "Penetrate":r"penetrat\w*|пробити\w* сопротивлени\w*",
    "Withered":r"wither\w*|истощени\w*",
    "Projectile Speed":r"projectile speed|скорост\w* (?:пол[её]та )?снаряд\w*",
    "Shock Chance":r"shock chance|chance to shock|шанс\w* (?:наложить )?шок\w*",
    "Damage Conversion":r"conversion|conver(?:ts?|ted|ting) (?:\w+ )?damage|конвер\w* урон\w*",
    "Remnant":r"remnants?|остатк\w*|ремнант\w*",
    "Pin":r"pinned|pin|pinning|пригвожд\w*",
    "Rage":r"rage|ярост\w*|свирепост\w*|р[еэ]йдж\w*",
    "Runic Ward":r"runic ward|руническ\w* (?:барьер|защит)\w*",
    "Armour Break":r"armour break|break\w* armour|(?:разруше\w*|пробит\w*|слом\w*|лом\w*) брон\w*|брон\w* (?:\w+ ){0,3}лом\w*",
    "Delirium":r"delirium|делириум\w*",
    "Bleeding":r"bleed\w*|кровотеч\w*",
    "Poison":r"poison\w*|отрав\w*",
    "Chaos":r"chaos|хаос\w*",
    "Fire":r"fire|огн\w*|огонь",
    "Elemental":r"elemental|стихи\w*|элементал\w*",
    "Physical":r"physical|физ\w*",
    "Attack Speed":r"attack speed|скорост\w* атак\w*",
    "Life":r"life|здоров\w*|жизн\w*",
    "Resistance":r"resistances?|сопротивлени\w*|резист\w*",
    "Armour":r"armour|брон\w*",
    "Energy Shield":r"energy shield|энергетическ\w* щит\w*",
}
REGEX={k:re.compile(r"\b(?:"+expr+r")\b",re.I) for k,expr in TERMS.items()}
INTENTS={
    "kill":r"уби[йвть]\w*|килл\w*|kills?|killing",
    "additional":r"доп\w*|ещ[ёе] один|additional|extra",
    "gain":r"восстан\w*|реген\w*|получ\w*|набира\w*|накапл\w*|да[еёю]т|gain\w*|generat\w*",
    "duration":r"дольше|длительн\w*|продли\w*|duration",
    "damage":r"урон\w*|д[ап]м[аг]\w*|дпс|damage|dps",
    "break":r"сбив\w*|прерыва\w*|слом\w*|breaks?|срыв\w*",
    "convert":r"конвер\w*|превращ\w*|перевод\w*|converted",
    "maximum":r"запас\w*|макс\w*|maximum",
    "hit":r"удар\w*|попадани\w*|hits?",
    "boss":r"босс\w*|бос\w*|boss\w*",
}
def intents(text):
    return {k for k,v in INTENTS.items() if re.search(r"\b(?:"+v+r")\b",text,re.I)}
STOP=set("как где когда для чем или почему какие какой что чтоб чтобы под есть мой мне еще мой моего на не по можно при у и в из это ли во к в с как сделать надеть билд the it a of is on and how do for to with".split())


@lru_cache(maxsize=24000)
def concepts(text):
    return frozenset(k for k,regex in REGEX.items() if regex.search(text))


def canonical(text):
    return " ".join(re.findall(r"[^\W_]+",text.casefold().replace("ё","е")))


def url(slug):
    return "https://poe2db.tw/us/"+slug


def evidence(row):
    slug=row["slug"]
    return dict(name=row["name"],ru=row["ru"],kind=row["kind"],evidence=row["body"][:490],source=url(slug))


@lru_cache(maxsize=1)
def matrix(path,stamp):
    import numpy as np
    with closing(knowledge.open_db(path)) as db:
        if knowledge.metadata(db)["model"]!=embeddings.REV:
            raise ValueError("Rebuild the index after changing the model.")
        rows=db.execute("SELECT id,vector FROM docs ORDER BY id").fetchall()
    return np.array([r[0] for r in rows]),np.frombuffer(b"".join(r[1] for r in rows),dtype="<f4").reshape(len(rows),384)


def scores(query,index):
    import numpy as np
    ids,vecs=matrix(index,index.stat().st_mtime_ns)
    v=embeddings.encode([query],query=True)[0]
    return dict(zip(ids.tolist(),np.einsum("ij,j->i",vecs,v).tolist()))


def lexical_ranks(db, words, kind):
    if not words:
        return {}
    match = " OR ".join('"'+w+'"*' for w in words[:24])
    sql = """SELECT words.rowid FROM words JOIN docs d ON d.id=words.rowid
             WHERE words MATCH ? AND (? IS NULL OR d.kind=?)
             ORDER BY bm25(words,9,9,1),words.rowid LIMIT 120"""
    return {r[0]:i for i,r in enumerate(db.execute(sql,(match,kind,kind)))}


def vector_ranks(db, question, kind, index):
    dense = scores(question, index)
    candidates = sorted(dense, key=dense.get, reverse=True)
    if kind:
        allowed = {r[0] for r in db.execute("SELECT id FROM docs WHERE kind=?", (kind,))}
        candidates = [i for i in candidates if i in allowed]
    return {k:i for i,k in enumerate(candidates[:120])}


MODES = ("bm25", "dense", "hybrid", "guided", "lexical_guided")


@lru_cache(maxsize=1)
def entity_index(path, stamp):
    """Only public dictionary entries, never benchmark questions or personal items."""
    names = {}
    with closing(knowledge.open_db(path)) as db:
        rows = db.execute("""SELECT id,name,ru,kind FROM docs WHERE kind IN
          ('skill','support','unique','passive','mechanic','base','currency','keystone','augment','ascendancy','atlas')
          ORDER BY id""")
        for doc, en, ru, kind in rows:
            for name in (en, ru):
                if name:
                    key = canonical(name)
                    if len(key) >= 3 and key not in STOP and not key.isnumeric():
                        names.setdefault(key, {}).setdefault(kind, doc)
                        if kind == "support":
                            base, _, suffix = key.rpartition(" ")
                            tiers = ("i", "ii", "iii", "iv", "v")
                            if suffix in tiers and len(base) >= 3 and base not in STOP:
                                names.setdefault(f"{base} {tiers.index(suffix)+1}", {})[kind] = doc
                                names.setdefault(base, {})[f"tier:{suffix}"] = doc
    return names


def reference_terms(q):
    """Expand common query shorthand before dictionary lookup only."""
    for pattern, text in (
        (r"es", "energy shield"), (r"aoe", "area of effect"), (r"dot", "damage over time"),
        (r"crit(?:s|ical strikes?)?", "critical hits"), (r"hp", "life"),
        (r"mom", "mind over matter"), (r"ci", "chaos inoculation"),
        (r"armors?", "armour"), (r"scepters?", "sceptres"),
        (r"res(?:ists?)?", "resistances"), (r"phys", "physical"),
        (r"bleeds?", "bleeding"), (r"pierc(?:es|ed|ing)", "pierce"),
    ):
        q = re.sub(r"\b(?:"+pattern+r")\b", text, q)
    return q


def scoped_terms(q, names):
    """Prioritize the affected actor and the object being modified."""
    titles = set()
    if re.search(r"\bstun thresholds?\b|порог\w* оглушен", q):
        enemy = re.search(r"\b(?:enem\w+|monster\w*|boss\w*|моб\w*|босс\w*|враг\w*|противник\w*)\b",q)
        player = re.search(r"\b(?:my|player\w*|myself|your|мой|моего|персонаж\w*)\b",q)
        if enemy or not player:
            titles.add("enemy stun threshold")
        if player or not enemy:
            titles.add("player stun threshold")
    if re.search(r"\b(?:runes?|augments?|soul cores?|рун\w*|ядр\w* душ\w*)\b",q) and re.search(
            r"\b(?:bound|mov\w*|extract\w*|remov\w*|replac\w*|перен\w*|замен\w*|вытащ\w*|гнезд\w*)\b",q):
        titles.update(("socket bound augments","augment"))
    if re.search(r"\b(?:projectiles?|bolts?|shots?|arrows?|снаряд\w*|стрел\w*)\b",q):
        if re.search(r"\b(?:pass\w* through|go\w* through|travel\w* through|насквозь)\b", q):
            titles.add("pierce")
        if re.search(r"\b(?:fire\w*|shoot\w*|attack\w*)\b", q) and re.search(r"\b(?:fast\w*|quick\w*|speed)\b",q):
            titles.add("skill speed")
    if "recharge" in q and "energy shield" in q:
        titles.add("energy shield recharge")
    if re.search(r"\b(?:poison|burning|bleeding|ignite|shock|freeze)\b", q):
        # Distinguish a general ailment from a support bearing the same name.
        if not re.search(r"\b(?:support|gem|tier)\b", q):
            titles.update({"poison","burning","bleeding","ignite","shock","freeze"} & set(q.split()))
    if re.search(r"\b(?:separate|extra|another|second|additional|отдельн\w*|ещ[её] один) (?:\w+ )?(?:hit|удар\w*|попадани\w*)\b",q):
        titles.add("hit damage")
    if re.search(r"\b(?:weapon|оружи\w*)\b",q) and re.search(
            r"\b(?:inactive|human|other set|shift\w*|on swap|втор\w*|смен\w*|неактив\w*|челов\w*)\b",q):
        titles.add("weapon sets")
    return {names[t]["mechanic"] for t in titles if "mechanic" in names.get(t,{})}


def mentions(index, normalized, kind):
    """Longest non-overlapping entity spans. Keep ties between document kinds."""
    names = entity_index(index, index.stat().st_mtime_ns)
    words = normalized.split()
    start = 0
    result = set()
    while start < len(words) and len(result) < 24:
        for end in range(min(start + 8, len(words)), start, -1):
            found = names.get(" ".join(words[start:end]))
            matches = [doc for category, doc in (found or {}).items()
                       if not kind or kind == category or (kind == "support" and category.startswith("tier:"))]
            if matches:
                result.update(matches[:24-len(result)])
                start = end
                break
        else:
            start += 1
    return result


def mechanic_matches(names, query, translated):
    """Resolve inflections only against actual keyword titles, never passive stats."""
    titles = set()
    for word in query.split():
        if len(word) >= 4 and word not in STOP:
            titles.add(word + "s")
            if word.endswith("s"):
                titles.add(word[:-1])
            if word.endswith("ing") and len(word) > 5:
                root = word[:-3]
                titles.update((root, root+"ed", root+"e"))
    if re.search(r"\b(?:leech\w*|лич\w*)\b",query):
        for resource in ("Life", "Mana"):
            if resource in translated:
                titles.add(resource.lower()+" leech")
    for source, target in (("Resistance","Resistances"), ("Critical","Critical Hits"),
                           ("Withered","Withered"), ("Penetrate","Resistance Penetration")):
        if source in translated:
            titles.add(target.lower())
    for pattern, title in (
        (r"resistances? cap|max(?:imum)? (?:elemental )?resistances?|кап\w* резист\w*", "maximum resistances"),
        (r"conversions?|convert\w*|конвертац\w*", "damage conversion"),
        (r"(?:attack|cast|warcry) speed|скорост\w* (?:атак|сотворен)\w*", "skill speed"),
        (r"(?:es|energy shield) recharge|перезарядк\w* энергетическ\w*", "energy shield recharge"),
        (r"armou?r|брон\w*", "armour"),
        (r"skeletons?|skeletal|скелет\w*", "minions"),
        (r"grenades?|гранат\w*", "grenade skills"),
        (r"miss(?:es|ing)?|промах\w*", "accuracy"),
        (r"sanctif\w*|освящ\w*", "sanctified items"),
        (r"corrupt\w*|оскверн\w*", "corrupted items"),
    ):
        if re.search(r"\b(?:"+pattern+r")\b",query):
            titles.add(title)
    return {names[t]["mechanic"] for t in titles if "mechanic" in names.get(t,{})}


def timestamp(value):
    try:
        parsed = datetime.fromisoformat(value)
    except (ValueError, TypeError):
        return None
    return parsed if parsed.tzinfo else None


def adjacent_text(db, row):
    """Continue only across the overlap produced by knowledge.passages."""
    suffix = ""
    previous = row["body"]
    for part in db.execute("""SELECT body FROM docs WHERE id BETWEEN ? AND ? AND page=?
            AND slug=? AND kind=? AND name=? ORDER BY id""",
            (row["id"]+1, row["id"]+2, row["page"], row["slug"], row["kind"], row["name"])):
        text = part[0]
        overlap = next((n for n in range(min(70,len(text)), 30, -1) if previous.endswith(text[:n])), 0)
        if not overlap or len(suffix) + len(text) - overlap > 640:
            break
        suffix += text[overlap:]
        previous = text
    return suffix.strip()


def detail_excerpt(db, row, question):
    """Choose one same-skill tooltip section. Ignore unrelated popups on the same page."""
    words = set(question.split()) - STOP - set(canonical(row["name"]).split())
    signals = words | {word.rstrip("s") for word in words if len(word)>4}
    parts = db.execute("""SELECT body FROM docs WHERE kind='detail' AND slug=? AND page=?
                       AND name=? ORDER BY id LIMIT 16""", (row["slug"],row["slug"],row["name"]))
    def weight(text):
        tokens = set(canonical(text).split())
        overlap = tokens & signals
        score = len(overlap)
        if re.search(r"\d[% ]", text) and overlap:
            score += 1
        if "chance" in signals and re.search(r"% (?:more |increased )?chance to", text, re.I):
            score += 3
        if "shade" in signals and "Shade Dash" in text:
            score += 3
        return score
    return max((p[0] for p in parts), key=weight, default="")


def recovery_sources(db, question, concepts):
    """Find explicit resource caps, grants and ways to enter a state."""
    result = set()
    for resource in sorted(concepts & {"Life","Mana","Rage","Darkness","Spirit","Energy Shield"}):
        match = re.search(rf"\b(?:{resource.lower()} (?:to |is |at )?(\d+|one)|(\d+|one) {resource.lower()})\b",question)
        if match:
            number = match[1] or match[2]
            number = "1" if number=="one" else number
            result.update(r[0] for r in db.execute("""SELECT d.id FROM words JOIN docs d ON d.id=words.rowid
                WHERE words MATCH ? AND d.kind IN ('keystone','passive','unique') ORDER BY d.id LIMIT 4""",
                (f'"maximum {resource} is {number}"',)))
    if "Stealth" in concepts and re.search(r"вход|войти|получить|gain|enter|from stealth", question):
        result.update(r[0] for r in db.execute("""SELECT d.id FROM words JOIN docs d ON d.id=words.rowid
            WHERE words MATCH 'stealth' AND d.kind='skill' AND
            (d.body LIKE '%counts as%from Stealth%' OR d.body LIKE '%enter Stealth%')
            ORDER BY d.id LIMIT 6"""))
    if not re.search(r"\b(?:gain\w*|generat\w*|regenerat\w*|refill\w*|sustain\w*|recover\w*|"
                     r"набр\w*|накоп\w*|набира\w*|восстан\w*|реген\w*|пополн\w*)\b", question):
        return result
    for resource in sorted(concepts & {"Darkness","Rage","Glory","Spirit","Mana","Life"}):
        rows = db.execute("""SELECT d.id,d.body,d.kind FROM words JOIN docs d ON d.id=words.rowid
                          WHERE words MATCH ? AND d.kind IN ('skill','support','passive','ascendancy')
                          ORDER BY bm25(words),d.id LIMIT 60""",
                          (resource + " AND (gain* OR regenerat* OR grant* OR recover*)",))
        found = set()
        for doc, body, kind in rows:
            if kind in found:
                continue
            if re.search(r"\b(?:gain|regenerate|grant|recover)s? (?:you )?(?:\d+(?:\.\d+)? )?"
                         +resource+r"\b",body,re.I):
                result.add(doc)
                found.add(kind)
                if kind == "skill" or len(found)>=2:
                    break
    return result


def search(query,kind=None,limit=4,index=knowledge.INDEX,*,mode="guided",since=None):
    if mode not in MODES:
        raise ValueError("Invalid retrieval mode.")
    cutoff = timestamp(since)
    if since is not None and not cutoff:
        raise ValueError("Use an ISO timestamp with UTC offset, e.g. 2026-12-23T21:00:00Z.")
    with closing(knowledge.open_db(index)) as db:
        meta=knowledge.metadata(db)
        q=catalog.normalize(query)
        if not q:
            raise ValueError("Enter search terms.")
        translated=concepts(query)|concepts(q)
        intent=intents(query)
        words=list(dict.fromkeys(w for w in (q+" "+" ".join(sorted(translated|intent)).lower()).split() if w not in STOP and len(w)>1))
        guided = mode in ("guided", "lexical_guided")
        hints = routing.hints(query) if guided else (None, None, set())
        expanded = routing.expand(q) if guided else q
        entities = mentions(index, expanded, kind) if guided else set()
        normalized = reference_terms(expanded) if guided else q
        if guided:
            translated |= concepts(normalized)
        if normalized != expanded:
            entities.update(mentions(index, normalized, kind))
            words.extend(w for w in normalized.split() if w not in words and w not in STOP)
        normalized_words = set(normalized.split())
        socket_count = routing.socket_count(q) if guided else None
        if socket_count:
            words = ["support", "gem", "sockets", *words]
        # A translated mechanic may not appear in either top-120 pool.
        mechanics, related, variants, scoped = set(), set(), set(), set()
        linked_terms = set()
        if guided and kind in (None, "mechanic"):
            names = entity_index(index, index.stat().st_mtime_ns)
            variants = mechanic_matches(names, normalized, translated)
            scoped = scoped_terms(normalized, names)
            for term in translated:
                title = {"Dagger": "Daggers", "Extract": "Extraction"}.get(term,term)
                doc = names.get(canonical(title), {}).get("mechanic")
                if doc is not None:
                    mechanics.add(doc)
            # One hop into definition text, including resources used by named mechanics.
            # Do not recursively expand, or bypass a requested document type.
            # Include the parent definition when interpreting summoned units.
            seeds = entities | (variants & {names.get("minions",{}).get("mechanic")})
            if seeds and kind is None:
                placeholders = ",".join("?" * len(seeds))
                for body, in db.execute(
                        f"SELECT body FROM docs WHERE kind IN ('skill','support','unique','currency','keystone','mechanic','passive','ascendancy','augment') AND id IN ({placeholders})",
                        tuple(seeds)):
                    # Compound definitions are often only implied by the named entity.
                    # Require overlap with the question to avoid expanding generic tags.
                    for match in re.finditer(r"\b[A-Z][a-z]+(?: [A-Z][a-z]+){1,3}\b",body):
                        phrase = canonical(match[0])
                        hit = names.get(phrase,{}).get("mechanic")
                        if hit and set(phrase.split()) & normalized_words:
                            linked_terms.add(hit)
                    for term, title in (("Accuracy","accuracy"), ("Trigger","triggered skills"),
                                        ("Corrupt","corrupted items"), ("Wither","withered")):
                        if term in body[:260] and "mechanic" in names.get(title,{}):
                            related.add(names[title]["mechanic"])
                    for term in concepts(body[:260]) - translated:
                        doc = names.get(canonical(term), {}).get("mechanic")
                        if doc is not None:
                            related.add(doc)
        expansion = " ".join(sorted(translated | intent | hints[2]))
        words.extend(sorted(hints[2] - set(words)))
        lexical = {} if mode == "dense" else lexical_ranks(db, words, kind)
        question = query+" / "+q+" "+expansion if expansion or q!=canonical(query) else query
        semantic = {} if mode in ("bm25", "lexical_guided") else vector_ranks(db, question, kind, index)
        providers = recovery_sources(db, normalized, translated) if guided and not kind else set()
        ids=providers|set(semantic)|set(lexical)|entities|mechanics|related|variants|scoped|linked_terms
        if socket_count and kind in (None, "currency"):
            ids.update(list(lexical_ranks(db, words, "currency"))[:30])
        # A soft kind preference cannot rescue a relevant document outside the
        # global pool. Include a small typed pool without excluding other kinds.
        if hints[0] and not kind:
            ids.update(list(lexical_ranks(db, words, hints[0]))[:30])
        hits=[]
        for r in db.execute("SELECT id,name,ru,body,kind,slug,page FROM docs WHERE id IN ("+",".join("?"*len(ids))+")",tuple(ids)):
            i=r["id"]
            if mode in ("bm25", "dense"):
                hits.append((-(lexical or semantic)[i], r))
                continue
            en=canonical(r["name"])
            ru=canonical(r["ru"])
            exact_name=(q==en or bool(ru and canonical(query)==ru))
            phrase=(len(en)>4 and " "+en+" " in " "+q+" ") or (len(ru)>4 and " "+ru+" " in " "+canonical(query)+" ")
            score=1/(15+semantic.get(i,300))+1/(15+lexical.get(i,300))
            linked=concepts(r["body"]+" "+r["name"])
            score+=.046*len(translated & linked)+.05*bool(phrase)+.24*exact_name
            if linked & translated:
                score+=.045*len(intents(r["body"]) & intent)
                if r["kind"]=="mechanic" and r["name"] in translated:
                    score+=.052
                if "gain" in intent and re.search(r"gain\w*|generat\w*|grant\w*|regenerat\w*",r["body"],re.I):
                    score+=.032
            if not kind and r["kind"]=="detail":
                score-=.018
            if not kind and r["kind"] in ("table","modifier","timeless"):
                score-=.06
            if exact_name and r["kind"]!="detail":
                score+=.16
            if guided and not exact_name:
                score += routing.preference(r, hints)
                if i in entities and (not hints[0] or hints[0] == r["kind"] or r["kind"] in ("augment","unique")):
                    # A named item/skill takes precedence over its generic mechanic.
                    score += 0.34 if r["kind"] in ("augment","skill","unique","currency","support") else 0.21
                    if phrase and (en.count(" ") >= 1 or (ru and " "+ru+" " in " "+q+" " and " " in ru)):
                        score += .095
                        if r["kind"] == "keystone":
                            score += .09
                if i in scoped:
                    score += .22 if i not in entities else .06
                if i in linked_terms and i not in entities:
                    score += .20
                if i in variants and i not in entities and not hints[0]:
                    score += .175 if en not in {word+"s" for word in words} else .095
                # Do not reward the same mechanical term twice (exact and translated).
                if i in mechanics and i not in entities and not hints[0]:
                    score += 0.11
                if i in related and i not in entities:
                    score += .16 if r["name"] in ("Spirit","Accuracy") else .10
                if socket_count and r["kind"]=="currency" and re.search(
                        rf"\b{socket_count} support gem sockets?\b", r["body"], re.I):
                    score += 0.5
                if r["name"].startswith("[DNT"):
                    score -= 0.5
            if i in providers:
                score += .29
            hits.append((score,r))
        result=[]
        seen=set()
        excluded = 0
        tiers = set()
        pages = dict(db.execute("SELECT page,fetched FROM source WHERE lang='us'"))
        definitions = {}
        if guided and not kind and not re.search(r"\b(?:support\w*|gem\w*|сап\w*|кам\w*)\b",normalized):
            for _,doc in hits:
                if doc["kind"]=="mechanic" and (doc["id"] in entities or doc["id"] in mechanics):
                    definitions[doc["slug"]] = doc
        for _,r in sorted(hits,key=lambda x:(-x[0],x[1]["id"])):
            # Disambiguate a support without promoting its page over the named skill.
            if r["kind"]=="support" and r["slug"] in definitions:
                candidate = definitions[r["slug"]]
                date = timestamp(pages.get(candidate["page"]))
                if not cutoff or (date and date>=cutoff):
                    r = candidate
            key=(r["name"],r["slug"]) if r["kind"]!="modifier" else (r["name"],r["body"])
            if key in seen:
                continue
            fetched = pages.get(r["page"])
            if cutoff:
                date = timestamp(fetched)
                if date is None or date < cutoff:
                    excluded += 1
                    continue
            if guided and not kind and r["kind"]=="support":
                title = canonical(r["name"])
                family = re.sub(r" (?:i|ii|iii|iv|v)$", "", title)
                if family != title and " "+title+" " not in " "+expanded+" ":
                    if family in tiers:
                        continue
                    tiers.add(family)
            seen.add(key)
            entry=evidence(r)
            entry["catalogue"] = {"page": r["page"], "cached": fetched}
            if guided and r["kind"] in ("mechanic","detail","skill"):
                extra = adjacent_text(db,r)
                if r["kind"]=="skill" and not kind and not extra:
                    stamp = pages.get(r["slug"])
                    if stamp and (not cutoff or (timestamp(stamp) and timestamp(stamp)>=cutoff)):
                        extra = detail_excerpt(db,r,normalized)
                        if extra:
                            entry["continuation_catalogue"] = {"page":r["slug"], "cached":stamp}
                if extra:
                    entry["continuation"]=extra
            elif r["kind"]=="detail":
                # Numeric effects are often placed after the flavour text in the second chunk.
                other=db.execute("SELECT body FROM docs WHERE kind='detail' AND slug=? AND id=? AND page=?",
                                 (r["slug"],r["id"]+1,r["page"])).fetchone()
                if other:
                    entry["continuation"]=other[0][:320]
            result.append(entry)
            if len(result)==limit:
                break
        answer = dict(version=meta["site_version"], indexed=meta["indexed"], mode=mode,
                      hits=result, checks=[] if cutoff else advisories(translated,query))
        if cutoff:
            answer["freshness"] = {
                "since": since, "excluded_candidates": excluded,
                "status": "dated_candidates" if result else "insufficient_evidence",
                "scope": "Cache timestamps only. The site version and file date cannot prove patch applicability.",
            }
        return answer


def advisories(features,query):
    notes=[]
    q=catalog.normalize(query)
    if "eclipse" in q or "затмение" in q or "Glory" in features:
        notes.append({"rule":"While Eclipse is active, you cannot build Glory for its next use. Check Darkness sustain and Glory recovery separately.","source":url("Glory")})
    if "living lightning" in q or "живая молния" in q or "ливинг лайтнинг" in q:
        notes.append({"rule":"Check for delayed hits after Shroud. This is a possible cause.","source":url("Stealth")})
    if "Freeze" in features and ("Impale" in features or "winter s bite" in q or "укус зимы" in q):
        notes.append({"rule":"Shattering a chilled enemy does not guarantee the Frozen status required for Winter’s Bite impales.","source":url("Winters_Bite")})
    return notes

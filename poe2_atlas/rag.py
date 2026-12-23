"""Hybrid retrieval and build-aware candidates. Only local sources at query time."""
from contextlib import closing
from copy import deepcopy
from functools import lru_cache
import re

from . import builds,catalog,embeddings,knowledge,engine

IDEA_KINDS=("support","unique","passive","keystone","ascendancy","augment","modifier")

KINDS=("skill","support","unique","passive","keystone","ascendancy","mechanic","detail","modifier",
       "augment","currency","base","atlas","table","timeless")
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
    "Evasion":r"evasion|уклон\w*",
    "Remnant":r"remnants?|остатк\w*|ремнант\w*",
    "Pin":r"pinned|pin|pinning|пригвожд\w*",
    "Rage":r"rage|ярост\w*",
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


def exact(db,name,kind=None):
    row=db.execute("""SELECT * FROM docs WHERE (name=? COLLATE NOCASE OR ru=?) AND kind NOT IN ('detail','modifier','table')
                      AND (? IS NULL OR kind=?) ORDER BY kind IN ('skill','unique','support') DESC,id LIMIT 1""",(name,name,kind,kind)).fetchone()
    if row is not None:
        return row
    norm=catalog.normalize(name)
    if not norm:
        return None
    for r in db.execute("SELECT id,name,ru FROM docs WHERE kind NOT IN ('modifier','table','detail') AND (? IS NULL OR kind=?)",(kind,kind)):
        if norm==canonical(r["name"]) or canonical(name) in (canonical(r["name"]),canonical(r["ru"])):
            return db.execute("SELECT * FROM docs WHERE id=?",(r["id"],)).fetchone()
    return None


def status():
    with closing(knowledge.open_db()) as db:
        return knowledge.metadata(db)


def mod_tiers(base,query,ilvl=None,pool="normal",limit=6,index=knowledge.INDEX):
    with closing(knowledge.open_db(index)) as db:
        pages={canonical(r[0]):r[0] for r in db.execute("SELECT DISTINCT page FROM mods")}
        key=canonical(base)
        if key not in pages:
            choices=[p for k,p in pages.items() if k.startswith(key)] or list(pages.values())
            raise ValueError("Choose a base group from "+", ".join(sorted(choices)))
        page=pages[key]
        rows=db.execute("""SELECT pool,family,side,affix,level,weight,effect FROM mods
                           WHERE page=? AND (?='all' OR pool=? COLLATE NOCASE)
                           ORDER BY CAST(level AS INTEGER) DESC, family, effect""",(page,pool,pool))
        q=canonical(query)
        if not q:
            raise ValueError("Enter part of a modifier.")
        terms=concepts(query)
        hits=[]
        for r in rows:
            if ilvl is not None and (not r["level"].isdigit() or int(r["level"])>ilvl):
                continue
            text=r["effect"]+" "+r["family"]+" "+r["affix"]
            if q in canonical(text) or (re.search("[а-я]",q) and terms and terms<=concepts(r["effect"])):
                hits.append(dict(r))
        return dict(version=knowledge.metadata(db)["site_version"],source=url(page)+"#ModifiersCalc",
                    base=page,matches=len(hits),tiers=hits[:limit],
                    scope="Levels and weights come from the table. Russian queries match by mechanic. Use craft to check open groups. Weights alone do not give roll probabilities.")


def support_check(skill,support,index=knowledge.INDEX):
    with closing(knowledge.open_db(index)) as db:
        a=exact(db,skill,"skill")
        b=exact(db,support,"support")
        if not a or not b:
            raise ValueError("Specify the exact name of the "+("skill" if not a else "support gem"))
        args=(a["slug"],b["slug"])
        listed=db.execute("SELECT 1 FROM supports WHERE skill=? AND gem=?",args).fetchone()
        complete=[url(x[0]) for x in db.execute("""SELECT slug FROM coverage WHERE
                       (kind='skill' AND slug=?) OR (kind='support' AND slug=?)""",args)]
        recommended=db.execute("SELECT 1 FROM recommended WHERE skill=? AND gem=?",args).fetchone()
        return dict(skill=a["name"],support=b["name"],compatible=True if listed else False if complete else None,
                    recommended=bool(recommended),lists=complete,version=knowledge.metadata(db)["site_version"],
                    checks=advisories(concepts(a["body"]),a["name"]+" "+b["name"]),
                    scope="Based on PoE2DB compatibility lists. Check trigger conditions and the categories of other supports separately.")


def categories(db):
    result={}
    for r in db.execute("SELECT name,body FROM docs WHERE kind='detail' AND body LIKE '%Category:%'"):
        m=re.search(r"Category: (.+?) (?:Cost Multiplier:|Additional Reservation:|Support Requirements:|Supports )",r["body"])
        if m:
            result[r["name"]]=m[1]
    return result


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


def search(query,kind=None,limit=4,index=knowledge.INDEX):
    with closing(knowledge.open_db(index)) as db:
        meta=knowledge.metadata(db)
        q=catalog.normalize(query)
        if not q:
            raise ValueError("Enter search terms.")
        translated=concepts(query)|concepts(q)
        intent=intents(query)
        words=list(dict.fromkeys(w for w in (q+" "+" ".join(sorted(translated|intent)).lower()).split() if w not in STOP and len(w)>1))
        lexical={}
        if words:
            match=" OR ".join('"'+w+'"*' for w in words[:24])
            sql="""SELECT words.rowid FROM words JOIN docs d ON d.id=words.rowid
                   WHERE words MATCH ? AND (? IS NULL OR d.kind=?)
                   ORDER BY bm25(words,9,9,1),words.rowid LIMIT 120"""
            lexical={r[0]:i for i,r in enumerate(db.execute(sql,(match,kind,kind)))}
        expansion=" ".join(sorted(translated|intent))
        dense=scores(query+" / "+q+" "+expansion if expansion or q!=canonical(query) else query,index)
        candidates=sorted(dense,key=dense.get,reverse=True)
        if kind:
            allowed={r[0] for r in db.execute("SELECT id FROM docs WHERE kind=?",(kind,))}
            candidates=[i for i in candidates if i in allowed]
        semantic={k:i for i,k in enumerate(candidates[:120])}
        ids=set(semantic)|set(lexical)
        hits=[]
        for r in db.execute("SELECT id,name,ru,body,kind,slug FROM docs WHERE id IN ("+",".join("?"*len(ids))+")",tuple(ids)):
            i=r["id"]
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
            hits.append((score,r))
        result=[]
        seen=set()
        for _,r in sorted(hits,key=lambda x:(-x[0],x[1]["id"])):
            key=(r["name"],r["slug"]) if r["kind"]!="modifier" else (r["name"],r["body"])
            if key in seen:
                continue
            seen.add(key)
            entry=evidence(r)
            if r["kind"]=="detail":
                # Numeric effects are often placed after the flavour text in the second chunk.
                other=db.execute("SELECT body FROM docs WHERE kind='detail' AND slug=? AND id=?",
                                 (r["slug"],r["id"]+1)).fetchone()
                if other:
                    entry["continuation"]=other[0][:320]
            result.append(entry)
            if len(result)==limit:
                break
        notices=advisories(translated,query)
        return dict(version=meta["site_version"],indexed=meta["indexed"],hits=result,checks=notices)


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


def allocated(s):
    version=s["tree"]
    if not version or not re.fullmatch(r"\d+_\d+",version):
        return {}
    tree=catalog.POB/"TreeData"/version/"tree.lua"
    if not tree.is_file():
        return {}
    wanted={i:group for group,ids in s["nodes"].items() for i in ids}
    names={}
    for id_,block in re.findall(r"^\t\t\[(\d+)\]=\{\n(.*?)^\t\t\}",tree.read_text(encoding="utf-8"),re.M|re.S):
        if int(id_) in wanted:
            name=catalog.field(block,"name")
            if name:
                names.setdefault(name,set()).add(wanted[int(id_)])
    return names


def equipped(s,number):
    for slot,name in s["gear"].items():
        if slot.startswith("Weapon") and number and (slot.endswith(" Swap")!=(number==2)):
            continue
        yield name
    for skill,groups in s["links"].items():
        for sets,_,_,*supports in groups:
            if not number or str(number) in sets:
                yield skill
                yield from (x.split("@")[0] for x in supports)


def context(db,s,number):
    have=set(equipped(s,number))
    have.update(name for name,groups in allocated(s).items() if not number or "common" in groups or str(number) in groups)
    anchors={}
    for row in db.execute("""SELECT slug,name,body,kind FROM docs WHERE kind IN ('skill','unique','support','passive','ascendancy','keystone')
                            AND name IN ("""+",".join("?"*len(have))+") ORDER BY id",tuple(have)):
        if row["name"] not in anchors:
            anchors[row["name"]]=row
    return have,anchors


def candidates(path,topic="",goal="",weapon_set=0,limit=5,kind=None,index=knowledge.INDEX,replace_support=None,points=None,ambush=False):
    if points:
        if not topic or not weapon_set or replace_support or kind not in (None,"passive"):
            raise ValueError("For passive paths, set topic to a skill and weapon_set to 1 or 2. Omit replace_support.")
        kind="passive"
    if ambush and not (points or replace_support):
        raise ValueError("Ambushing requires points or replace_support.")
    if replace_support:
        if not topic or not weapon_set or kind not in (None,"support"):
            raise ValueError("To compare supports, set topic to a skill, weapon_set to 1 or 2 and kind to support.")
        kind="support"
    s=builds.read_build(path)
    with closing(knowledge.open_db(index)) as db:
        have,anchors=context(db,s,weapon_set)
        target=exact(db,topic) if topic else None
        if topic and target is None:
            raise ValueError("Topic missing from PoE2DB. Put the exact name in topic and the question in goal.")
        if target is not None and target["kind"]=="skill" and target["name"] in s["links"] and target["name"] not in have:
            raise ValueError("The XML disables this skill on the selected set.")
        skill=target["slug"] if target and target["kind"]=="skill" else None
        if (replace_support or points) and (not skill or target["name"] not in s["links"]):
            raise ValueError("Choose an active skill from your save.")
        base_concepts={k:concepts(v["body"]) for k,v in anchors.items()}
        available=set().union(*base_concepts.values())
        focus=concepts(target["body"]+" "+target["name"]) if target else frozenset()
        linked_gems=set()
        if skill:
            groups=s["links"].get(target["name"],[])
            for sets,_,_,*links in groups:
                if not weapon_set or str(weapon_set) in sets:
                    for link in links:
                        gem=link.split("@")[0]
                        linked_gems.add(gem)
                        if gem!=replace_support:
                            focus=focus|base_concepts.get(gem,frozenset())
        if replace_support and replace_support not in linked_gems:
            raise ValueError("The selected skill does not have this support on this weapon set.")
        category=categories(db)
        occupied={category[g] for g in linked_gems-{replace_support} if g in category}
        recommended={r[0] for r in db.execute("SELECT gem FROM recommended WHERE skill=?",(skill,))}
        wanted=concepts(goal)|concepts(catalog.normalize(goal))
        intent=intents(goal)
        core={"Stealth","Ambushing","Glory","Darkness","Impale","Shade","Extract","Opening Blow","Shatter","Freeze"}
        frozen_weapon="Winter's Bite" in have
        if frozen_weapon and skill and "Dagger" in focus:
            focus=focus|{"Cold","Freeze","Impale"}
        if wanted & {"Cold","Lightning","Fire"}:
            wanted=wanted|{"Elemental"}
        if not focus:
            focus=(available & core) or available
        active_skills={a["slug"]:k for k,a in anchors.items() if a["kind"]=="skill"}
        valid={}
        for link in db.execute("SELECT skill,gem FROM supports"):
            if (skill and link["skill"]==skill) or (not skill and link["skill"] in active_skills):
                valid.setdefault(link["gem"],set()).add(active_skills.get(link["skill"],topic))
        q=(goal+" "+(target["name"]+" "+target["body"][:220] if target else " ".join(sorted(available)))).strip()
        if not q:
            raise ValueError("No matching data. Try a more specific topic.")
        dense=scores(q,index)
        chosen={}
        for r in db.execute("""SELECT id,name,ru,body,kind,slug,page FROM docs
                              WHERE (kind IN ('support','unique','passive','keystone','ascendancy','augment')
                              OR (kind='modifier' AND (page IN ('Daggers','Amulets','Rings','Belts','Emerald','Sapphire','Ruby','Diamond')
                              OR page GLOB 'Gloves_*' OR page GLOB 'Body_Armours_*' OR page GLOB 'Helmets_*' OR page GLOB 'Boots_*')))
                              AND (? IS NULL OR kind=?)""",(kind,kind)):
            name,body,group=r["name"],r["body"],r["kind"]
            if name in (linked_gems if group=="support" and skill else have) or target and r["slug"]==target["slug"]:
                continue
            if name.startswith(("Legacy of ","[DNT]")) or " Shadow:" in body or " Warrior:" in body:
                continue
            if group=="passive" and ("Requires " in body or "Character:" in body):
                continue
            if group=="modifier" and (not wanted or not body.startswith(("normal ","desecrated "))):
                continue
            if "Banner Skills" in body and "banner" not in q.lower() and not any("Banner" in k for k in have):
                continue
            if "Boosted Skill" in body and "boosted" not in q.lower() and not any("Boosted" in k["body"] for k in anchors.values()):
                continue
            if group=="support" and (r["slug"] not in valid or category.get(name) in occupied):
                continue
            if group=="ascendancy" or "Ascendancy:" in body:
                if not s["ascendancy"] or "Ascendancy: "+s["ascendancy"]+" " not in body+" ":
                    continue
                if group!="ascendancy":
                    continue
            if group in ("unique","augment") and ("Relics" in body[:85] or re.search(r"\b(Bows|Staves|Crossbows|Spears|Wands|Axes|Swords|Maces|Talismans?|Quivers|Quarterstaves|Traps)\b",body[:110]) and "Dagger" in available):
                continue
            if group=="modifier":
                # The suffix "of Glory" grants life on kill. Match effect text only.
                pool,side=body.split()[:2]
                family=name.partition(" · ")[2]
                effects=db.execute("SELECT effect FROM mods WHERE page=? AND pool=? AND side=? AND family=?",
                                   (r["page"],pool,side,family))
                feats=concepts(" ".join(x[0] for x in effects))
            else:
                feats=concepts(body.split("Requires:",1)[-1])
            bridge=feats & (focus | (wanted & available))
            overlap=feats & available
            if group=="support" and skill:
                bridge=feats & (focus | wanted)
            if not bridge or not (overlap or group=="support" and skill) or wanted and not feats & wanted:
                continue
            if group=="support" and any(re.search(r"(?:less|no) [^.]{0,20}\b"+k+r"\b",body,re.I)
                                        for k in wanted & {"Cold","Lightning"}):
                continue
            if group=="support" and "Lineage" in body and not re.search("lineage|наслед",goal,re.I):
                continue
            if "Extract" in focus and re.search("unable to extract|cannot extract",body,re.I):
                continue
            if frozen_weapon and group=="support" and re.search(r"consum\w* (?:their )?freeze|(?:cannot|unable to) (?:inflict|cause) (?:elemental )?ailments",body,re.I):
                continue
            score=dense[r["id"]]*7 + .45*len(bridge) + .85*len(bridge&core) + .12*len(overlap-bridge) + 1.7*len(wanted & feats)
            if "Wither" in body and "Chaos" not in wanted|focus:
                score-=2.2
            if "Darkness" in wanted and re.search("spend Darkness|per Darkness spent",body,re.I):
                score-=2
            score+=.6*len(intents(body)&intent)
            if group=="passive":
                score+=1.2
            if group=="unique":
                score-=.8
            if group=="modifier":
                score+=.5
            if "boss" in intent:
                if re.search("Rare or Unique|Unique Monster|Pinnacle Boss",body,re.I):
                    score+=2.5
                if re.search("on Kill|when you Kill",body,re.I):
                    score-=3
            if group=="keystone":
                score-=.8
            if group=="support":
                score+=.45
                if "damage" in intent and re.search(r"more (?:\w+ )?damage|gain (?:\w+ )?damage|infuses your damage",body,re.I):
                    score+=3.8
                    if "more Elemental damage" in body and "Attacks" in body:
                        score+=1.3
                if frozen_weapon and "Freeze" in feats and ("Freeze" in wanted or "Cold" in wanted):
                    score+=.5
                    if "Freezing a target" in body or "inflicts Freeze" in body:
                        score+=1.2
                if r["slug"] in recommended:
                    score+=.4
                if wanted and wanted & concepts(body.partition("Supports ")[0]):
                    score+=.5
            if re.search(r"minions|totems|while shapeshifted|warcries|banners|allies in your presence",body,re.I):
                score-=2.2
            linked=sorted(((len(v&bridge),k) for k,v in base_concepts.items() if v&bridge),
                          key=lambda x:(-x[0],x[1] not in s["links"],x[1]))
            if name in chosen and score<=chosen[name][0]:
                continue
            entry=dict(**evidence(r),via=sorted(bridge),with_build=[k for _,k in linked[:3]])
            if group=="modifier":
                entry["check"]="Check the base, item level and available affix slots."
            if group=="unique":
                entry["check"]="Check which modifiers you would lose and whether you still meet attribute requirements."
            if group=="support":
                entry["supported_by_page"]=sorted(valid[r["slug"]])
                entry["category"]=category.get(name)
                if r["slug"] in recommended:
                    entry["recommended"]=True
            chosen[name]=(score,entry)
        projection=None
        if points:
            projection=reach(path,s["signature"],target["name"],weapon_set,points,ambush,chosen)
        results=[]
        families=set()
        for _,entry in sorted(chosen.values(),key=lambda x:-x[0]):
            if not kind and limit>=4 and sum(t["kind"]==entry["kind"] for t in results)>=max(2,limit-2):
                continue
            if entry["kind"]=="support":
                family=entry["category"] or re.sub(r" (I|II|III|IV|V)$","",entry["name"])
                if family in families:
                    continue
                families.add(family)
            results.append(entry)
            if len(results)>=limit:
                break
        checks=advisories(focus|wanted,topic+" "+goal+" "+" ".join(x["name"] for x in results))
        if frozen_weapon and ("Lightning Attunement" in linked_gems or not skill and "Lightning Attunement" in have):
            affected=[name for name,groups in s["links"].items() if any("Lightning Attunement" in [x.split("@")[0] for x in group[3:]] and (not weapon_set or str(weapon_set) in group[0]) for group in groups)]
            checks.append(dict(rule="Lightning Attunement halves cold damage. When testing Winter’s Bite, compare a setup without it.",skills=affected,source=url("Lightning_Attunement")))
        if skill and not db.execute("SELECT 1 FROM coverage WHERE kind='skill' AND slug=?",(skill,)).fetchone():
            checks.append(dict(rule="The support list for this skill is incomplete.",source=url(skill)))
        report=dict(saved=s["saved"],demo=s["demo"],ascendancy=s["ascendancy"],weapon_set=weapon_set,checks=checks,warnings=s["warnings"],
                    version=knowledge.metadata(db)["site_version"],goal=goal,
                    target=target["name"] if target else "build",target_source=url(target["slug"]) if target else None,
                    target_in_build=target["name"] in have if target else None,ideas=results,
                    scope="Suggestions use shared mechanics and text. Check for conflicting conditions. Supports appear in the Supported By list. Verify availability and effects in game.")
    if replace_support:
        report["pob"]=verify(path,s["signature"],target["name"],weapon_set,replace_support,results,ambush)
    if points:
        report["pob"]=projection
    return report


def reach(path,signature,skill,number,points,ambush,chosen):
    """Keep conditionals even if native PoB reports zero incremental damage."""
    s,root=engine.load(path)
    if s["signature"]!=signature:
        raise ValueError("The XML changed during the search.")
    scenario=engine.scenario(root,skill,number,ambush=ambush)
    row=engine.calculate([scenario],points)[0]
    engine.validate(row,scenario,skill,number,ambush)
    tree=row["tree"]
    if abs(tree["baseline"]-row["TotalDPS"])>.01:
        raise ValueError("PoB baseline calculations differ.")
    paths={}
    for candidate in tree["candidates"]:
        n=candidate["name"]
        if n not in paths or len(candidate["path"])<len(paths[n]["path"]):
            paths[n]=candidate
    for n in list(chosen):
        if n not in paths:
            del chosen[n]
        else:
            c=paths[n]
            chosen[n][1]["path"]=dict(start=c["from"],nodes=c["path"],points=len(c["path"]),
                                      delta_dps=round(c["dps"]-tree["baseline"],2),stats=c["stats"])
    return dict(points=points,checked=len(tree["candidates"]),part=row.get("part"),base_dps=row["TotalDPS"],
                unparsed=row.get("unparsed"),note="Paths start at shared passives. Conditional effects may show no change.")


def verify(path,signature,skill,number,old,ideas,ambush):
    s,root=engine.load(path)
    if s["signature"]!=signature:
        raise ValueError("The XML changed during the search.")
    base=engine.scenario(root,skill,number,ambush=ambush)
    jobs=[base]
    checked=[]
    for idea in ideas:
        variant=deepcopy(base)
        try:
            engine.swap_support(variant,skill,old,idea["name"])
        except ValueError as e:
            idea["pob_error"]=str(e)
            continue
        jobs.append(variant)
        checked.append(idea)
    rows=engine.calculate(jobs)
    first=rows[0]
    engine.validate(first,base,skill,number,ambush)
    if old not in first.get("supports",[]):
        raise ValueError("PoB did not confirm the original support.")
    for item,row,job in zip(checked,rows[1:],jobs[1:]):
        try:
            engine.validate(row,job,skill,number,ambush)
            if item["name"] not in row.get("supports",[]):
                raise ValueError("PoB did not confirm the new support.")
            item["delta"]=engine.delta(first,row)
        except ValueError as e:
            item["pob_error"]=str(e)
    return dict(replace=old,part=first.get("part"),base_dps=first["TotalDPS"],unparsed=first.get("unparsed"),
                note="Uses the saved XML settings. Changes apply to the selected part of the skill. PoB may omit conditional effects and secondary hits.")

"""Refresh public build catalogues on explicit CLI request only."""
from datetime import datetime
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import time
import urllib.robotparser
from urllib.parse import unquote
from collections import defaultdict

from .catalog import HERE

WORK=HERE
CACHE=WORK/"atlas-cache"
ORIGIN="https://poe2db.tw"
AGENT="Atlas-PoE2/0.4 (local build research)"
CORE="""Skill_Gems Support_Gems Spirit_Gems Lineage_Supports Unique_item Keywords Notable Keystone
Passive_skill Ascendancy_class Atlas_passive_skill Items Modifiers Desecrated_Modifiers Liquid_Emotions
 Augment Essence Soul_Core Omen Jewels Daggers Infiltrator Assassin Shadow""".split()
GEAR="""Claws Wands One_Hand_Swords One_Hand_Axes One_Hand_Maces Sceptres Spears Flails Bows Staves
Two_Hand_Swords Two_Hand_Axes Two_Hand_Maces Quarterstaves Crossbows Traps Talismans Quivers
Tower_Shields Targes Bucklers Crest_Shields Foci Gloves Boots Body_Armours Helmets Amulets Rings Belts
Life_Flasks Mana_Flasks Charms Stackable_Currency Catalysts Relics Tablet Waystones Map_Fragments""".split()
DETAIL="""Blade_of_Night Eclipse Winters_Bite The_Coming_Calamity Shadow_Assault Ethereal_Knives Shroud
Living_Lightning_II Herald_of_Ice Herald_of_Thunder Herald_of_Ash Wind_Dancer Jagged_Edge
Grasp_of_Darkness Darkness Impale Stealth Freeze Duplicity Spectral_Impale
Dagger_Stab Leylines Remnants_of_Kalguur Beguiling_Shades Brutality_II Clarity_II Close_Combat_II
Conceal Concentrated_Area Cooldown_Recovery_II Crescendo_II Deliberation Elemental_Penetration Excision
Glorious_Carnage Lightning_Attunement Magnified_Area_II Maim Mobility Momentum Prolonged_Duration_II
Rapid_Attacks_II Rapid_Casting_II Resilient_Shades_II Retreat_II Vitality_II Atsaks_Sight
Dark_Torture Reprieve Elemental_Armament_II Execute_III Impaling_Blade_II Polcirkeln
Whisper_of_the_Brotherhood Glory Ambushing Opening_Blows Cold_Attunement Fire_Attunement
Ice_Bite_I Ice_Bite_II Frost_Nexus Frozen_Spite Biting_Frost_II Deep_Freeze Cold_Exposure
Frostfire Brittle_Armour Cold_Penetration Lightning_Exposure Coursing_Current Static_Shocks
Shock_Conduction_II Electromagnetism Living_Lightning_I Innervate Lightning_Penetration
Amplification Lasting_Shock Glorious_Anticipation Silent_Steps Torturers_Thrill
Shuriken_ Lasting_Anguish Polcirkeln Herald Chill Shock Shatter""".split()
# Fetch on sync, but keep older offline caches usable for reindex.
OPTIONAL_DETAILS = """Ball_Lightning Grim_Bargain Blasphemy Contagion Convalescence
Elemental_Weakness Gas_Arrow Lightning_Arrow Herald_of_Plague Poisonburst_Arrow""".split()
DETAIL=list(dict.fromkeys(DETAIL))
CLASSES="""Titan Warbringer Smith_of_Kitava Deadeye Pathfinder Amazon Spirit_Walker Ritualist Infernalist
Blood_Mage Lich Abyssal_Lich Stormweaver Chronomancer Disciple_of_Varashta Master_at_Arms Knight
Tactician Witchhunter Gemling_Legionnaire Oracle Shaman Martial_Artist Invoker Acolyte_of_Chayula""".split()


def filename(lang, key):
    if lang not in ("us","ru") or not re.fullmatch(r"[a-zA-Z0-9_%-]+",key):
        raise ValueError("Invalid catalogue slug")
    return CACHE/(("" if lang=="us" else "ru_")+key+".html.gz")


def fetch(keys, lang="us", refresh=False):
    import requests
    # Avoid logging TLS session material via inherited developer settings.
    os.environ.pop("SSLKEYLOGFILE",None)
    CACHE.mkdir(exist_ok=True,parents=True)
    rules=urllib.robotparser.RobotFileParser()
    session=requests.Session()
    session.headers.update({"User-Agent":AGENT})
    robots=session.get(ORIGIN+"/robots.txt",timeout=20)
    robots.raise_for_status()
    rules.parse(robots.text.splitlines())
    delay=max(1.25,rules.crawl_delay(AGENT) or 0)
    failures={}
    for key in dict.fromkeys(keys):
        target=filename(lang,key)
        if target.is_file() and not refresh:
            continue
        url=f"{ORIGIN}/{lang}/"+("" if key=="home" else key)
        if not rules.can_fetch(AGENT,url):
            failures[key]="robots"
            continue
        time.sleep(delay)
        try:
            r=session.get(url,timeout=(8,38),allow_redirects=False)
            if r.status_code in (403,429):
                failures[key]=r.status_code
                break
            if r.status_code!=200 or b"</html>" not in r.content.lower() or b"PoE2DB" not in r.content:
                failures[key]=r.status_code
                continue
            tmp=target.with_suffix(".tmp")
            tmp.write_bytes(gzip.compress(r.content,compresslevel=3))
            tmp.replace(target)
            print(lang,key,len(r.content),flush=True)
        except requests.RequestException as error:
            failures[key]=type(error).__name__
    print("failures",failures,flush=True)
    return failures


def extra_pools():
    f=filename("us","Modifiers")
    if not f.exists():
        return []
    hrefs=parse_file(f).xpath('//a[contains(@href,"#ModifiersCalc")]/@href')
    return sorted({h.split("#")[0].removeprefix("/us/") for h in hrefs if re.fullmatch(r"(?:/us/)?[A-Za-z0-9_-]+#ModifiersCalc",h)})


EN=list(dict.fromkeys(["home"]+CORE+GEAR+CLASSES+DETAIL))
RU=list(dict.fromkeys(["Skill_Gems","Support_Gems","Unique_item","Keywords","Notable","Keystone",
                      "Ascendancy_class","Atlas_passive_skill","Augment","Essence","Liquid_Emotions","Infiltrator",*GEAR]))


def gem_pages():
    """Resolve extra detail pages exclusively from the site's own catalogues."""
    for key in ("Skill_Gems","Support_Gems","Lineage_Supports","Unique_item"):
        if not filename("us",key).exists():
            continue
        doc=parse_file(filename("us",key))
        for node in doc.xpath('//div[contains(@class,"flex-grow-1")]'):
            data=card(node)
            if not data:
                continue
            slug,name,_,css=data
            kind=classify(key,css,"")
            if kind in ("skill","support","unique") and re.fullmatch(r"[a-zA-Z0-9_%-]+",slug) and slug not in EN:
                yield kind,slug,name


def refresh(force=False,expand=None,limit=30):
    results={}
    for locale,keys in (("us",EN),("ru",RU)):
        errors=fetch(keys,locale,force)
        results[locale]=errors
        if 403 in errors.values() or 429 in errors.values():
            break
        if locale=="us" and not errors:
            more=fetch([k for k in extra_pools() if k not in EN],"us",force)
            results["pools"]=more
            if more:
                break
    if not any(results.values()):
        available = {slug for _,slug,_ in gem_pages()}
        pending = [s for s in OPTIONAL_DETAILS if s in available and (force or not filename("us",s).exists())]
        if pending:
            results["details"] = fetch(pending,"us",force)
    if not any(results.values()) and expand:
        pages=list(dict.fromkeys(slug for kind,slug,name in gem_pages() if kind==expand))
        pending=[slug for slug in pages if force or not filename("us",slug).exists()]
        print("Extra detail pages pending",len(pending),flush=True)
        if pending:
            results["extra"]=fetch(pending[:limit],"us",force)
    return results


def clean(text):
    text=" ".join(text.split())
    return re.sub(r"\s+([%,.:;)])",r"\1",text).replace("( ","(")


def html_text(element):
    return clean(" ".join(element.itertext()))


def parser():
    from lxml import html
    return html


def parse_file(path):
    return parser().fromstring(gzip.decompress(path.read_bytes()).decode("utf-8"))


def card(node):
    anchor=node.xpath('(.//a[@href and normalize-space(.)!=""])[1]')
    if not anchor:
        return None
    a=anchor[0]
    key=re.sub("^/(us|ru)/","",a.get("href"))
    if not re.fullmatch(r"[\w.%'-]+",key):
        return None
    special=a.xpath('.//span[@class="uniqueName"]')
    name=html_text(special[0] if special else a)
    if "PassiveSkills" in a.get("class",""):
        # Labels omit the tier, but the ingredient href retains Diluted/Concentrated.
        for ingredient in node.xpath('.//a[@class="BlightCraftingItems" and @href]'):
            slug=ingredient.get("href").rsplit("/",1)[-1]
            if re.fullmatch(r"(?:(?:Diluted|Concentrated)_)?Liquid_[A-Za-z]+",slug) and not len(ingredient):
                ingredient.text=slug.replace("_"," ")
    text=html_text(node)
    return key,name,text.removeprefix(name).strip(),a.get("class","")


def classify(page,css,section):
    if page=="Keywords":
        return "mechanic"
    if "UniqueItem" in css:
        return "unique"
    if "PassiveSkills" in css:
        if page=="Atlas_passive_skill":
            return "atlas"
        if page in CLASSES+["Infiltrator","Assassin","Ascendancy_class"]:
            return "ascendancy"
        if "Alternate" in css:
            return "timeless"
        if page=="Keystone":
            return "keystone"
        return "passive"
    if css.startswith("gem"):
        if page=="Skill_Gems":
            return "skill"
        if page in ("Lineage_Supports","Support_Gems"):
            return "support"
    if "SoulCore" in css:
        return "augment"
    if "item_currency" in css:
        return "currency"
    if "whiteitem" in css:
        return "base"


def modifiers(doc,page):
    """Only parse JSON embedded on the public page. Never evaluate script code."""
    for js in doc.xpath('//script[contains(.,"new ModsView(")]'):
        raw=js.text.partition("new ModsView(")[2].lstrip()
        if not raw.startswith("{"):
            continue
        data=json.JSONDecoder().raw_decode(raw)[0]
        for pool,rows in data.items():
            if not isinstance(rows,list):
                continue
            for entry in rows:
                if not isinstance(entry,dict) or not entry.get("str"):
                    continue
                def strip_markup(v):
                    from html import unescape
                    return clean(unescape(re.sub("<[^>]+>"," ",v or "")))
                text=strip_markup(entry["str"])
                label=strip_markup(entry.get("Name"))
                families=entry.get("ModFamilyList") or []
                group=" ".join(str(x) for x in families)
                gen=str(entry.get("ModGenerationTypeID",""))
                affix={"1":"prefix","2":"suffix"}.get(gen,gen)
                yield (page,pool,group,affix,label,str(entry.get("Level","")),str(entry.get("DropChance","")),text)


def latest_version(links):
    """Use the highest version link, not the league countdown displayed first."""
    versions = {}
    for link in links:
        slug = link.rsplit("/", 1)[-1]
        match = re.fullmatch(r"Version_(\d+)\.(\d+)\.(\d+)([a-zA-Z]?)", slug)
        if match:
            versions[slug] = (*map(int, match.groups()[:3]), match[4].lower())
    return max(versions, key=versions.get, default="unknown")


def _parse_page(doc, lang, page, detail, docs, names, mods, compatible):
    if lang=="us" and page=="home":
        yield "version", latest_version(doc.xpath('//a[contains(@href,"Version_")]/@href'))
    if lang=="us" and (detail):
        # Only a complete list permits a negative compatibility answer.
        for label in ("Supported By","Supported Gem"):
            for heading in doc.xpath('//h5[starts-with(normalize-space(.),"%s")]'%label):
                cards=heading.getparent().xpath('.//div[contains(@class,"flex-grow-1")]')
                links=[c for c in map(card,cards) if c]
                count=re.search(r"/\s*(\d+)",html_text(heading))
                if count and len(links)==int(count[1]):
                    yield "coverage",("skill" if label=="Supported By" else "support",page,len(links))
                for slug,name,*_ in links:
                    if label=="Supported By":
                        compatible.add((page,slug,name))
                    else:
                        compatible.add((slug,page,None))
        for a in doc.xpath('//h5[contains(.,"Recommended Support Gems")]/..//a[starts-with(@href,"/us/")]'):
            yield "recommended",(page,a.get("href")[4:])
        for popup in doc.xpath('//div[contains(@class,"newItemPopup")]'):
            title=popup.xpath('.//div[contains(@class,"itemName")]')
            if not title:
                continue
            label=html_text(title[0])
            info=html_text(popup).removeprefix(label).strip()
            if len(info)>30 and label:
                docs[("detail",page,label,info)]=page
        return
    if lang=="us":
        mods.update(modifiers(doc,page))
        if page not in EN:
            return
    for heading in doc.xpath("//h5"):
        section=html_text(heading)
        for node in heading.getparent().xpath('.//div[contains(@class,"flex-grow-1")]'):
            result=card(node)
            if not result:
                continue
            key,name,body,css=result
            kind=classify(page,css,section)
            if not kind or not name:
                continue
            if lang=="ru":
                names.setdefault((kind,key),name)
            elif body:
                if kind=="passive" and page not in ("Notable","Liquid_Emotions"):
                    continue
                docs.setdefault((kind,key,name,body),page)
        if lang=="us" and (page in ("Desecrated_Modifiers","Modifiers","Passive_skill") or
                           "Corrupted Enchantment" in section):
            for row in heading.getparent().xpath(".//tbody/tr"):
                text=html_text(row)
                if len(text)>12:
                    name=section.split(" /")[0]
                    docs.setdefault(("table",page,page.replace("_"," ")+" · "+name,text),page)


def page_rows(lang, page, detail):
    docs, names, mods, compatible = {}, {}, set(), set()
    rows = list(_parse_page(parse_file(filename(lang, page)), lang, page, detail,
                            docs, names, mods, compatible))
    return dict(rows=rows, docs=list(docs), names=[(*k,v) for k,v in names.items()],
                mods=sorted(mods), links=sorted(compatible))


def extract(cache=None):
    """Reuse per-page facts, then resolve aliases and compatibility across pages."""
    docs, names, named_supports = {}, {}, {}
    compatible, mods, sources = set(), set(), []
    extra={slug for _,slug,_ in gem_pages() if filename("us",slug).exists()}
    for lang,keys in (("us",dict.fromkeys(EN+extra_pools()+sorted(extra))),("ru",RU)):
        for page in keys:
            f=filename(lang,page)
            if not f.exists():
                continue
            digest=hashlib.sha256(f.read_bytes()).hexdigest()
            sources.append((lang,page,datetime.fromtimestamp(f.stat().st_mtime).astimezone().isoformat(timespec="seconds"),digest))
            detail=page in DETAIL or page in extra
            data = (cache(lang,page,digest,detail) if cache else page_rows(lang,page,detail))
            yield from data["rows"]
            for row in data["docs"]:
                docs.setdefault(tuple(row),page)
                if row[0]=="support":
                    named_supports[row[1]]=row[2]
            for kind,key,value in data["names"]:
                names.setdefault((kind,key),value)
            mods.update(map(tuple,data["mods"]))
            for skill,gem,name in data["links"]:
                compatible.add((skill,gem,name or named_supports.get(gem,gem.replace("_"," "))))
    for (kind,key,name,body),page in docs.items():
        alias=names.get((kind,key),"")
        yield "doc",(kind,key,name,alias,body,page)
    grouped=defaultdict(list)
    for row in sorted(mods):
        page,pool,group,affix,label,level,weight,text=row
        yield "mod",row
        grouped[page,pool,group or label or text,affix].append(f"{level} {label} {text}")
    for (page,pool,group,affix),tiers in grouped.items():
        yield "doc",("modifier",page,f"{page.replace('_',' ')} · {group}","",
                     f"{pool} {affix} · ilvl "+" | ".join(tiers),page)
    for row in sorted(compatible):
        yield "link",row
    for row in sources:
        yield "source",row

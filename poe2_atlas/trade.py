"""Build a public search link locally. No trade API, account access or orders."""
import base64
from datetime import datetime, timezone
import gzip
import json
import re
from urllib.parse import quote

from . import builds, dual, engine, parser

CATEGORIES = {"Helmet":"armour.helmet", "Gloves":"armour.gloves", "Boots":"armour.boots",
              "Body Armour":"armour.chest", "Amulet":"accessory.amulet", "Ring":"accessory.ring",
              "Belt":"accessory.belt", "Weapon":"weapon.dagger"}
STATS = {"intelligence":"pseudo.pseudo_total_intelligence", "movement":"explicit.stat_2250533757", "life":"pseudo.pseudo_total_life",
         "chaos_res":"pseudo.pseudo_total_chaos_resistance", "lightning":"pseudo.pseudo_total_lightning_resistance",
         "cold":"pseudo.pseudo_total_cold_resistance","fire":"pseudo.pseudo_total_fire_resistance"}
CURRENCY = ("chaos","exalted","divine")


def check_league(league):
    if not re.fullmatch(r"[\w][\w '\-().]{0,69}",league) or league.strip()!=league:
        raise ValueError("Provide the league name only.")


def search(path, slot, league, budget, currency="chaos", base="", cap_attributes=False, **minimum):
    check_league(league)
    s = builds.read_build(path)
    if s["demo"] or not s["level"]:
        raise ValueError("Use a personal build with a known level.")
    if budget<=0 or currency not in CURRENCY or slot not in engine.SLOTS:
        raise ValueError("Choose a slot, currency and positive budget.")
    family = parser.slot_family(slot)
    if minimum.get("movement") and family!="Boots":
        raise ValueError("Only use the movement preset on boots.")
    req = {"lvl":{"max":s["level"]}}
    if cap_attributes:
        for attr in ("str","dex","int"):
            if not s["attributes"].get(attr):
                raise ValueError("Missing attributes.")
            req[attr] = {"max":s["attributes"][attr]}
    conditions = [dict(id=tag, value=dict(min=minimum[k]), disabled=False)
                  for k,tag in STATS.items() if minimum.get(k)]
    query = dict(status=dict(option="securable"),stats=[dict(type="and",filters=conditions)],
                 filters=dict(type_filters=dict(filters=dict(category=dict(option=CATEGORIES[family]))),
                              req_filters=dict(filters=req),
                              trade_filters=dict(filters=dict(price=dict(option=currency,max=budget)))))
    if base:
        query["type"] = base.strip()
    return dict(saved=s["saved"], slot=slot, query=query, url=search_url(league,query),
        scope="Search only. Verify filters and gold in trade. Weapon presets target daggers. Attribute caps use current gear.")


def search_url(league, query):
    check_league(league)
    data = gzip.compress(json.dumps(query,separators=(",",":")).encode(),mtime=0)
    value = base64.urlsafe_b64encode(data).decode().rstrip("=")
    return "https://pathofexile2.com/trade/search/poe2/"+quote(league,safe="")+"/"+value


def compare(path, skill, slot, offers, budget, gold, league, observed, currency="chaos",
            weapon_slot_set=1, **options):
    check_league(league)
    when = datetime.fromisoformat(observed)
    if when.utcoffset() is None or when>datetime.now(timezone.utc):
        raise ValueError("Prices require a past or current ISO timestamp with time zone.")
    if currency not in CURRENCY or not 1<=len(offers)<=6:
        raise ValueError("Provide one currency and one to six offers.")
    s, roots, report = dual.prepare(path, skill, **options)
    report.update(slot=slot, league=league, observed=when.isoformat(),currency=currency,
                  budget=budget, gold=gold, results=[], skipped=[],
                  price_source="User input. Recheck availability, fees and requirements in game.")
    jobs = list(roots)
    accepted = []
    both = not slot.startswith("Weapon") or options.get("share_weapons",False)
    for i, offer in enumerate(offers,1):
        if not isinstance(offer,dict) or set(offer)!={"item","price","gold"}:
            raise ValueError("Each offer needs item, price and gold.")
        price, fee, raw = offer["price"],offer["gold"],offer["item"]
        if (type(price) not in (int,float) or not 0<=price<=1e9 or type(fee)!=int
                or not 0<=fee<=10**12 or not isinstance(raw,str) or not 1<=len(raw)<=5000):
            raise ValueError("Invalid price, fee or item.")
        info = dict(index=i, price=price, gold=fee)
        reason = None
        if price>budget or fee>gold:
            reason = "currency" if price>budget else "gold"
        else:
            try:
                item = parser.parse_item(raw)
                if item["slot_type"] != parser.slot_family(slot):
                    reason = "class"
                elif item["requirements"].get("level",0)>s["level"]:
                    reason = "level"
                else:
                    pair = dual.copies(roots)
                    for n,root in enumerate(pair,1):
                        if both or n==weapon_slot_set:
                            info["item"] = engine.swap_item(root,n,slot,raw)
            except ValueError:
                reason = "item"
        if reason:
            report["skipped"].append(dict(info,reason=reason))
        else:
            jobs.extend(pair)
            accepted.append((info,item))
    if not accepted:
        return report
    rows = dual.run(jobs,skill)
    base = rows[:2]
    report["base"] = list(map(dual.summary,base))
    for j,(info,item) in enumerate(accepted,1):
        pair = rows[2*j:2*j+2]
        changes = dual.compare(base,pair)
        review = bool(item["unparsed_requirements"])
        for n,(row,change) in enumerate(zip(pair,changes),1):
            change["replaced"] = both or n==weapon_slot_set
            if not change["replaced"]:
                continue
            if row["equipment"].get(slot)!=info["item"]:
                change["worsened"].append("slot")
            for attr,need in item["requirements"].items():
                if attr!="level" and row.get(attr.title(),-1)<need:
                    change["worsened"].append(attr.title())
            change["check_mods"] = engine.unparsed(row,slot)
            review |= bool(change["check_mods"])
        status = dual.status(changes)
        if review and status=="checked":
            status = "review"
        report["results"].append(dict(info,sets=changes,status=status,
            unknown_requirements=item["unparsed_requirements"]))
    report["results"].sort(key=lambda r:(r["status"]=="blocked",r["status"]=="review",
        -sum(x["delta"].get("TotalDPS",0) for x in r["sets"]),r["price"],r["gold"]))
    return report

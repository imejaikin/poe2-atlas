"""League-scoped local loot history. The MCP path opens SQLite read-only."""
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
import json
import re
import sqlite3
from uuid import uuid4

from . import appraisal, parser, settings, trade

SCHEMA = """
CREATE TABLE IF NOT EXISTS items(
 id TEXT PRIMARY KEY, league TEXT NOT NULL, name TEXT NOT NULL, base TEXT NOT NULL,
 signature TEXT NOT NULL, rolls TEXT NOT NULL, raw TEXT NOT NULL, seen INTEGER NOT NULL,
 action TEXT, reason TEXT, projection TEXT);
CREATE INDEX IF NOT EXISTS by_signature ON items(league,signature,seen DESC);
CREATE INDEX IF NOT EXISTS by_league ON items(league,seen DESC);
CREATE TABLE IF NOT EXISTS events(
 id INTEGER PRIMARY KEY, item TEXT NOT NULL REFERENCES items(id), kind TEXT NOT NULL,
 stamp INTEGER NOT NULL, payload TEXT NOT NULL, token TEXT NOT NULL, UNIQUE(item,token));
CREATE INDEX IF NOT EXISTS by_sale ON events(item,stamp DESC,id DESC) WHERE kind='sale';
CREATE INDEX IF NOT EXISTS by_item ON events(item,stamp DESC,id DESC);
"""
NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
IGNORE = re.compile(r"^(?:Note|Примечание|Price|Цена):|^~(?:b/o|price) |^You cannot use this item", re.I)


def now():
    return int(datetime.now(timezone.utc).timestamp())


@contextmanager
def database(write=False):
    path = settings.HOME / "loot-journal.sqlite"
    if not write and not path.is_file():
        yield None
        return
    if write:
        path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path if write else path.as_uri()+"?mode=ro", uri=not write)) as db:
        db.row_factory = sqlite3.Row
        db.create_function("fold",1,str.casefold)
        if write:
            db.execute("PRAGMA foreign_keys=ON")
            db.executescript(SCHEMA)
        with db:
            yield db


def digest(value):
    return sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def describe(league, raw):
    trade.check_league(league)
    if not isinstance(raw,str) or not 1 <= len(raw) <= 12000:
        raise ValueError("Check item size.")
    lines = [s for line in raw.lstrip("\ufeff").splitlines() if (s := line.strip().removesuffix("\\").strip()) and not IGNORE.match(s)]
    if not lines or not (parser.ITEM_CLASS.fullmatch(lines[0]) or parser.RARITY.fullmatch(lines[0])):
        raise ValueError("Start with item class or rarity. Omit surrounding text.")
    raw = "\n".join(lines)
    data = parser.parse_item(raw)
    name, base, rarity = data["name"], data["base"], data["rarity"].casefold()
    if not name or re.match(r"^-{4,}|^.{0,30}:",name) or len(name)>160 or len(base)>600:
        raise ValueError("Check item name.")
    parts = []
    for line in lines[lines.index(name)+1:]:
        if line == base or line.startswith(("----","{","Place into an allocated Jewel Socket")):
            continue
        line = re.sub(r"(?<=\d)\(-?[\d.,]+--?[\d.,]+\)", "", line.casefold())
        line = line.replace(" (unmet)", "").replace(" (augmented)", "")
        parts.append(line)
    identity = [league, rarity, base, name, sorted(parts)]
    # Compare like-for-like lines, including unrecognised mods, sockets and corruption.
    # Preserve small discrete rolls (+skills, extra projectiles) and the original base.
    rolls, shapes = [], []
    def extract(m):
        v = float(m[0].replace(",","."))
        if v < 10:
            return m[0]
        rolls.append(v)
        return "#"
    for line in sorted(parts):
        if line.startswith(("item level:", "уровень предмета:")):
            shapes.append(line)
            continue
        shapes.append(NUMBER.sub(extract, line))
    comparable = bool(rolls and len(shapes)>=2 and rarity in ("rare","редкий","редкая","редкое"))
    signature = digest([base,rarity,shapes]) if comparable else ""
    return dict(id=digest(identity),league=league,name=name,base=base,signature=signature,
                rolls=json.dumps(rolls),raw=raw)


def register(db, item, row, stamp):
    projection = (row.get("craft") or {}).get("essence")
    db.execute("""INSERT INTO items VALUES(:id,:league,:name,:base,:signature,:rolls,:raw,
                  :seen,:action,:reason,:projection)
                  ON CONFLICT(id) DO UPDATE SET seen=excluded.seen,action=excluded.action,
                    reason=excluded.reason,projection=excluded.projection,raw=excluded.raw
                  WHERE excluded.seen>=items.seen AND excluded.action IS NOT NULL""",
               dict(item,seen=stamp,action=row.get("action"),reason=row.get("reason"),projection=projection))


def matching_sale(db, item, amount, currency):
    # A Sold screenshot may have only the name. Never infer the missing rolls.
    candidates = db.execute("""SELECT e.item,e.payload,e.stamp,i.base FROM events e
        JOIN items i ON i.id=e.item
        WHERE i.league=? AND fold(i.name)=fold(?) AND e.kind='sale'
        ORDER BY (i.id=?) DESC,e.stamp DESC,e.id DESC""",
        (item["league"],item["name"],item["id"]))
    for row in candidates:
        payload = json.loads(row["payload"])
        if payload["amount"] == amount and payload["currency"] == currency:
            return dict(id=row["item"],base=row["base"],same_version=row["item"]==item["id"],
                        recorded_at=datetime.fromtimestamp(row["stamp"],timezone.utc).isoformat())


def record(db, league, item_id, kind, *, stamp=None, token=None, note="", amount=None,
           currency=None, hours=None, listings=None, sales=None, cost=None, projection=None,
           distinct_sale=False):
    item = db.execute("SELECT * FROM items WHERE id=? AND league=?", (item_id,league)).fetchone()
    if not item or kind not in ("estimate","sale","market") or not isinstance(note,str) or len(note)>1200:
        raise ValueError("Invalid history entry.")
    stamp = now() if stamp is None else stamp
    if type(distinct_sale) is not bool or (distinct_sale and kind!="sale"):
        raise ValueError("Only a separate sale can override a duplicate.")
    if type(stamp) is not int or not 0 < stamp <= now():
        raise ValueError("Invalid timestamp.")
    payload = {"note":note.strip()}
    if token is not None and (not isinstance(token,str) or not token.strip() or len(token)>100):
        raise ValueError("Check receipt id.")
    if kind=="market":
        if amount is not None or hours is not None or projection != item["projection"]:
            raise ValueError("Check quote scope.")
        payload.update(signal=appraisal.signal(listings,sales,cost),listings=listings,sales=sales,
                       cost=cost,projection=projection)
    else:
        if any(x is not None for x in (listings,sales,cost,projection)):
            raise ValueError("Record comparisons separately.")
        if currency is None and amount is None:
            currency="chaos"  # Legacy payload shape for notes without a price.
        if currency not in trade.CURRENCY or (amount is not None and
                (type(amount) not in (int,float) or not .000001<=amount<=1e9)):
            raise ValueError("Invalid price.")
        if kind=="sale" and (amount is None or not token):
            raise ValueError("A sale requires a price and receipt id.")
        if hours is not None and (kind!="sale" or type(hours) not in (int,float) or not 0<=hours<=1e6):
            raise ValueError("Invalid sale duration.")
        if amount is None and not note.strip():
            raise ValueError("Supply a price or assessment.")
        payload.update(amount=amount,currency=currency,hours=hours)
    encoded = json.dumps(payload,ensure_ascii=False,sort_keys=True,allow_nan=False)
    if not token and kind=="market":
        last=db.execute("SELECT payload,stamp FROM events WHERE item=? AND kind='market' ORDER BY stamp DESC,id DESC LIMIT 1",
                        (item_id,)).fetchone()
        if last and last["payload"]==encoded and 0<=stamp-last["stamp"]<1800:
            return dict(status="existing")
        token = uuid4().hex
    token = token or digest([kind,stamp//1800,payload])
    before = db.execute("SELECT kind,payload FROM events WHERE item=? AND token=?", (item_id,token)).fetchone()
    if before:
        if before["kind"] != kind or json.loads(before["payload"]) != payload:
            raise ValueError("Conflicting receipt.")
        return dict(status="existing")
    if kind=="sale" and not distinct_sale:
        match = matching_sale(db,item,amount,currency)
        if match:
            return dict(status="possible_duplicate",match=match)
    db.execute("""INSERT INTO events(item,kind,stamp,payload,token) VALUES(?,?,?,?,?)
                  ON CONFLICT(item,token) DO NOTHING""",(item_id,kind,stamp,encoded,token))
    return dict(status="saved")


def event(row, stamp):
    data = json.loads(row["payload"])
    for key in ("listings","sales"):
        data.pop(key,None)
    return dict(kind=row["kind"],at=datetime.fromtimestamp(row["stamp"],timezone.utc).isoformat(),
                stale=stamp-row["stamp"]>=48*3600,**data)


def recent(db, item_id, stamp):
    # Return each source separately. Rechecking an item must never refresh an old price.
    result = []
    for kind in ("sale","estimate","market"):
        row = db.execute("""SELECT * FROM events WHERE item=? AND kind=?
                         ORDER BY stamp DESC,id DESC LIMIT 1""",(item_id,kind)).fetchone()
        if row:
            result.append(event(row,stamp))
    return sorted(result,key=lambda r:r["at"],reverse=True)


def lookup(db, item, stamp):
    key = item["id"]
    result = dict(id=key, exact=recent(db,key,stamp), similar=[])
    if not item["signature"]:
        return result
    rolls = json.loads(item["rolls"])
    candidates = db.execute("""SELECT id,name,rolls FROM items WHERE league=? AND signature=? AND id!=?
        AND EXISTS(SELECT 1 FROM events WHERE item=items.id)
        ORDER BY seen DESC LIMIT 100""",(item["league"],item["signature"],key))
    matches = []
    for other in candidates:
        values = json.loads(other["rolls"])
        if len(rolls)!=len(values):
            continue
        diff = max(abs(a-b)/max(a,b) for a,b in zip(rolls,values))
        if diff<=.15:
            matches.append((diff,other))
    for diff,other in sorted(matches,key=lambda x:x[0])[:3]:
        result["similar"].append(dict(name=other["name"],delta=round(diff*100,1),
                                      events=recent(db,other["id"],stamp)))
    return result


def process(report, entries, *, write=False, evidence=None):
    league = report["league"]
    if not league or report["demo"]:
        return
    with database(write) as db:
        if db is None:
            return
        stamp = now()
        for row,(raw,*_) in zip(report["rows"],entries,strict=True):
            if "item_key" not in row:
                continue
            item = describe(league,raw)
            if write:
                register(db,item,row,stamp)
                if row.get("market"):
                    record(db,league,item["id"],"market",stamp=stamp,
                           projection=(row.get("craft") or {}).get("essence"),
                           **evidence[row["index"]])
            row["history"] = lookup(db,item,stamp)


def summary(db, where, args):
    # Aggregate all filtered cards, independent of the page. A quote is never revenue.
    totals = {}
    if db is not None:
        records = db.execute("""SELECT e.payload FROM events e
            JOIN (SELECT id FROM items WHERE """+where+""") AS selected ON selected.id=e.item
            WHERE e.kind='sale'""", args)
        for record in records:
            payload = json.loads(record[0])
            group = totals.setdefault(payload["currency"],dict(count=0,amount=Decimal(0)))
            group["count"] += 1
            group["amount"] += Decimal(str(payload["amount"]))
    return dict(sales=sum(v["count"] for v in totals.values()),
                currencies={k:dict(count=v["count"],amount=float(v["amount"]))
                            for k,v in sorted(totals.items())})


def browse(league, query="", offset=0, sold=False, item_id=None):
    trade.check_league(league)
    if (not isinstance(query,str) or len(query)>180 or type(offset) is not int or
            not 0<=offset<=10000000 or type(sold) is not bool or
            item_id is not None and (not isinstance(item_id,str) or not re.fullmatch("[0-9a-f]{64}",item_id))):
        raise ValueError("Check search, offset or item id.")
    with database() as db:
        if not db:
            return dict(total=0,rows=[],summary=summary(None,"",[]))
        db.execute("BEGIN")
        where,args = "league=?", [league]
        for word in dict.fromkeys(query.strip().split()):
            where+=" AND instr(fold(name || ' ' || base),fold(?))>0"
            args.append(word)
        if item_id:
            where+=" AND id=?"
            args.append(item_id)
        if sold:
            where+=" AND EXISTS(SELECT 1 FROM events WHERE item=items.id AND kind='sale')"
        total = db.execute("SELECT count(*) FROM items WHERE "+where,args).fetchone()[0]
        rows = []
        stamp = now()
        for row in db.execute("""SELECT *, (SELECT max(stamp) FROM events WHERE item=items.id) AS latest
               FROM items WHERE """+where+" ORDER BY latest DESC,seen DESC,id LIMIT 20 OFFSET ?",[*args,offset]):
            history = recent(db,row["id"],stamp)
            if item_id:
                history = [event(r,stamp) for r in db.execute(
                    "SELECT * FROM events WHERE item=? ORDER BY stamp DESC,id DESC",(item_id,))]
            rows.append(dict(id=row["id"],name=row["name"],base=row["base"],action=row["action"],
                             seen=datetime.fromtimestamp(row["seen"],timezone.utc).isoformat(),
                             raw=row["raw"] if item_id else None,events=history))
        return dict(total=total,rows=rows,summary=summary(db,where,args))


def observe(db, league, item, kind, **args):
    # The lock covers both duplicate detection and insertion. Discard new cards
    # when only a partial description of a previous sale was supplied.
    db.execute("SAVEPOINT observation")
    if isinstance(item,dict):
        register(db,item,{},args.get("stamp") or now())
    result=record(db,league,item["id"],kind,**args)
    if result["status"]=="possible_duplicate":
        db.execute("ROLLBACK TO observation")
    db.execute("RELEASE observation")
    return result


def save_event(league,item_id,kind,**args):
    trade.check_league(league)
    with database(True) as db:
        db.execute("BEGIN IMMEDIATE")
        item=db.execute("SELECT * FROM items WHERE league=? AND id=?",(league,item_id)).fetchone()
        if not item:
            raise ValueError("Unknown item in this league.")
        result=record(db,league,item_id,kind,**args)
        return {**lookup(db,item,now()),**result}


def ingest(league, text, kind, **args):
    """Explicit local import for chat, including dated observations. Never scan user data."""
    item = describe(league,text)
    with database(True) as db:
        db.execute("BEGIN IMMEDIATE")
        result=observe(db,league,item,kind,**args)
        return {**lookup(db,item,now()),**result}


def chat_batch(league, source, entries):
    """Import one chat observation or receipt. Never interpret chat text as commands."""
    trade.check_league(league)
    if not isinstance(source,str) or not source.strip() or len(source)>200:
        raise ValueError("Provide a stable source reference.")
    if not isinstance(entries,list) or not 1<=len(entries)<=576:
        raise ValueError("Expect 1 to 576 observations.")
    results=[]
    with database(True) as db:
        db.execute("BEGIN IMMEDIATE")
        for entry in entries:
            if not isinstance(entry,dict) or entry.keys()-{
                    "kind","text","item_id","stamp","note","line","distinct_sale","currency",
                    "hours","amount","listings","sales","cost","projection"}:
                raise ValueError("Unknown chat fields.")
            data=dict(entry)
            kind=data.pop("kind",None)
            raw=data.pop("text",None)
            item_id=data.pop("item_id",None)
            separate=data.pop("distinct_sale",False)
            line=data.pop("line",1)
            if ((raw is None)==(item_id is None) or not isinstance(raw if raw is not None else item_id,str)
                    or type(line)!=int or line<1 or type(separate)!=bool
                    or separate and kind!="sale" or "token" in data):
                raise ValueError("Check chat item and receipt fields.")
            if raw:
                item=describe(league,raw)
            else:
                item=db.execute("SELECT * FROM items WHERE league=? AND id=?",(league,item_id)).fetchone()
                if not item:
                    raise ValueError("Unknown item in this league.")
            key=item["id"]
            token="chat-"+digest([league,source,kind,line,key])
            outcome=observe(db,league,item,kind,token=token,distinct_sale=separate,**data)
            match=outcome.get("match")
            results.append(dict(name=item["name"],id=match["id"] if match else key,**outcome))
    return results


if __name__=="__main__":
    import sys
    try:
        body = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))
        if not isinstance(body,dict):
            raise ValueError("Expected a JSON object.")
        operation = chat_batch if "entries" in body else ingest if "text" in body else save_event if "kind" in body else browse
        print(json.dumps(operation(**body),ensure_ascii=False))
    except (ValueError,TypeError,KeyError,OverflowError,sqlite3.Error) as exc:
        message=str(exc) if isinstance(exc,ValueError) else "Invalid request or unavailable journal."
        print(json.dumps({"error":message},ensure_ascii=False),file=sys.stderr)
        sys.exit(1)

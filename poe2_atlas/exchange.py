"""Opt-in public PoE 2 exchange quotes. No trade accounts or private data."""
from datetime import datetime, timezone
from functools import lru_cache
import http.client
import json
import math
import re
import ssl
import threading
import time
from urllib.parse import urlencode

from .trade import check_league

SOURCE = "https://poe.ninja/docs/api"
HOST = "poe.ninja"
PATH = "/poe2/api/economy/exchange/current/overview"
USER_AGENT = "PoE2-Atlas/2.8.1 (https://github.com/imejaikin/poe2-atlas)"
_cache = {}
_lock = threading.Lock()
_retry = 0


@lru_cache(maxsize=1)
def _tls():
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.load_default_certs()
    return ctx


def _fetch(league, tag, category="Essences"):
    conn = http.client.HTTPSConnection(HOST, context=_tls(), timeout=6)
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if tag:
        headers["If-None-Match"] = tag
    try:
        conn.request("GET", PATH+"?"+urlencode({"league":league,"type":category}),headers=headers)
        response = conn.getresponse()
        body = response.read(2_000_001)
        if len(body)>2_000_000:
            raise ValueError("Exchange response too large.")
        return response.status, response.headers, body
    finally:
        conn.close()


def positive(n):
    return type(n) in (float,int) and math.isfinite(n) and 0 < n <= 1e10


def decode(data, category="Essences"):
    core = data["core"]
    primary = core["primary"]
    rates = {**core["rates"], primary:1}
    chaos = rates["chaos"]
    if primary not in ("chaos","divine","exalted") or not positive(chaos):
        raise ValueError("Missing Chaos cross rate.")
    # rates are units per primary. primaryValue is primary units per item.
    fx = {k:chaos/v for k,v in rates.items() if k in ("chaos","divine","exalted") and positive(v)}
    names = {x["id"]:x["name"] for x in data["items"] if x.get("category")==category}
    prices = {}
    for row in data["lines"]:
        name = names.get(row["id"])
        value = row.get("primaryValue")
        if name and positive(value) and positive(row.get("volumePrimaryValue")):
            prices[name] = round(value*chaos,8)
    if not prices:
        raise ValueError("Empty league or market.")
    return dict(chaos_per_unit=fx, **{"essences" if category=="Essences" else "materials":prices})


def snapshot(league, category="Essences"):
    """Single request shared by the batch. Never quote a failed or stale response."""
    global _retry
    check_league(league)
    missing = dict(status="unavailable",league=league,source=SOURCE)
    with _lock:
        now = time.time()
        key = (league, category)
        previous = _cache.get(key)
        if previous and now < previous["until"]:
            return previous["quote"]
        if now < _retry:
            return missing
        try:
            args = () if category=="Essences" else (category,)
            status,headers,body = _fetch(league,previous and previous["etag"], *args)
            if status==304 and previous and previous["quote"]["status"]=="ok":
                values = previous["quote"]
            elif status==200:
                values = decode(json.loads(body),category)
            else:
                raise ValueError("Exchange unavailable.")
            age = max(0,int(headers.get("Age","0")))
            if age >= 3600 or "110 " in headers.get("Warning",""):
                raise ValueError("Stale response.")
            maxage = re.search(r"\bmax-age=(\d+)",headers.get("Cache-Control",""))
            ttl = min(3600,max(1800, int(maxage[1]) if maxage else 0))
            quote = dict(values,status="ok",league=league,source=SOURCE,
                         checked=datetime.fromtimestamp(now-age,timezone.utc).isoformat(timespec="seconds"))
            entry = dict(quote=quote,etag=headers.get("ETag") or (previous and previous["etag"]),
                         until=now+max(60,ttl-age))
        except (ValueError,TypeError,AttributeError,KeyError,OverflowError,RecursionError,
                http.client.HTTPException,OSError):
            _retry=now+60
            entry = dict(quote=missing,etag=None,until=now+300)
        if len(_cache)>=12 and league not in _cache:
            del _cache[next(iter(_cache))]
        _cache[key]=entry
        return entry["quote"]

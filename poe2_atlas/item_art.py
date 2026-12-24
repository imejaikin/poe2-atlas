"""Opt-in personal item art cache. Only sync-icons uses the network."""
from base64 import b64encode
import gzip
from hashlib import sha256
from io import BytesIO
import os
import re
import time
from urllib.robotparser import RobotFileParser

from . import parser, poedb, settings

CACHE = settings.HOME / "item-icons"
ROOT = "https://cdn.poe2db.tw"
LINK = re.compile(r'<a [^>]*href="([A-Za-z0-9_]+)"[^>]*>\s*<img [^>]*src="([^"]+)"', re.I)
ART = re.compile(r"https://cdn\.poe2db\.tw/image/Art/2DItems/(?:[\w-]+/)*[\w-]+\.webp", re.ASCII)


def key(item):
    name = item["name"] if item.get("rarity") == "UNIQUE" else item["base"]
    if item.get("rarity") == "MAGIC" and name:
        base = re.search(r"([A-Za-z]+ (?:Charm|(?:Life|Mana) Flask))(?: of |$)",name)
        if base:
            name = base[1]
    return re.sub("[^a-z0-9]", "", (name or "").lower())


def path_for(name):
    return CACHE / (sha256(name.encode()).hexdigest()+".webp")


def cached(item):
    try:
        path = path_for(key(item))
        if path.stat().st_size <= 512_000:
            return "data:image/webp;base64,"+b64encode(path.read_bytes()).decode("ascii")
    except OSError:
        pass
    return None


def source_links(wanted):
    links = {}
    for page in ("Unique_item","Daggers","Jewels", *poedb.GEAR):
        path = poedb.filename("us", page)
        if not path.is_file():
            continue
        try:
            with gzip.open(path, "rt", encoding="utf8") as f:
                html = f.read(24_000_000)
        except (OSError, EOFError, UnicodeError):
            continue
        for title, url in LINK.findall(html):
            slug = title.replace("_","").lower()
            if slug in wanted and ART.fullmatch(url):
                links.setdefault(slug, url)
    return links


def sync(path):
    import requests
    from PIL import Image
    if not path.is_file():
        raise ValueError("Provide a saved PoB2 XML.")
    c = parser.parse_build(path)
    items = {**c["equipment"],**c["other_weapons"]}
    keys = {key(v) for v in items.values()} - {""}
    pending = {name for name in keys if not path_for(name).exists()}
    links = source_links(pending) if pending else {}
    result = dict(cached=len(keys)-len(pending), downloaded=0, unmatched=len(pending)-len(links), failed=0)
    if not links:
        return result
    os.environ.pop("SSLKEYLOGFILE", None)
    CACHE.mkdir(exist_ok=True, parents=True)
    with requests.Session() as session:
        session.headers.update({"User-Agent": poedb.AGENT})
        robots = session.get(ROOT+"/robots.txt",timeout=15,allow_redirects=False)
        if robots.status_code != 200:
            raise ValueError("Could not verify CDN robots policy.")
        rules = RobotFileParser()
        rules.parse(robots.text.splitlines())
        for name, url in links.items():
            if not rules.can_fetch(poedb.AGENT, url):
                continue
            time.sleep(max(1.25, rules.crawl_delay(poedb.AGENT) or 0))
            try:
                with session.get(url,timeout=(6,15),stream=True,allow_redirects=False) as response:
                    if response.status_code in (403,429):
                        break
                    if response.status_code != 200 or response.headers.get("Content-Type","").split(";")[0]!="image/webp":
                        continue
                    payload = response.raw.read(512_001, decode_content=True)
                if len(payload)>512_000:
                    continue
                with Image.open(BytesIO(payload), formats=["WEBP"]) as img:
                    if max(img.size)>1024:
                        continue
                    img.load()
                dest = path_for(name)
                tmp = dest.with_suffix(".tmp")
                tmp.write_bytes(payload)
                tmp.replace(dest)
                result["downloaded"] += 1
            except (OSError, ValueError, requests.RequestException):
                continue
    result["failed"] = len(links)-result["downloaded"]
    return result

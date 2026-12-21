"""Offline reputation check. The scanner never passes a site to an external service."""
from datetime import datetime, timezone
from functools import lru_cache
import re
from time import time

from src.paths import DATA

FEED = DATA / "tif-mini.txt"
MAX_SIZE = 24 * 1024 * 1024
TTL = 8 * 3600
DOMAIN = re.compile(r"(?:[a-z0-9_][a-z0-9_-]{0,62}\.)+[a-z0-9-]{1,63}")


def parse(text):
    lines = text.splitlines()
    if not lines or not lines[0].startswith("# Title: HaGeZi's Threat Intelligence Feeds - mini"):
        raise ValueError("Unknown threat feed")
    meta = dict(s[2:].split(": ",1) for s in lines[:20] if s.startswith("# ") and ": " in s)
    issued = datetime.strptime(meta["Last modified"], "%d %b %Y %H:%M UTC").replace(tzinfo=timezone.utc)
    records = [s.strip().lower() for s in lines if s.strip() and not s.startswith("#")]
    if len(records) != int(meta["Number of entries"]) or len(records) < 1000:
        raise ValueError("Incomplete feed")
    entries = frozenset(s for s in records if len(s) <= 253 and DOMAIN.fullmatch(s))
    if len(entries) < .99 * len(records) or issued.timestamp() > time()+3600:
        raise ValueError("Unexpected feed content")
    return issued.timestamp(), entries


@lru_cache(maxsize=2)
def read(path, stamp):
    if path.stat().st_size > MAX_SIZE:
        raise ValueError("Feed too big")
    return parse(path.read_text(encoding="utf-8-sig"))


def lookup(host, path=None):
    path = path or FEED
    try:
        issued, entries = read(path, path.stat().st_mtime_ns)
    except (OSError, ValueError, KeyError):
        return {"state":"unavailable","matched":False,"entries":0}
    labels = host.split(".")
    # Match listed domains and DNS children only. Never search arbitrary substrings.
    if labels[-1].isdigit():
        hit = host in entries
    else:
        hit = any(".".join(labels[i:]) in entries for i in range(len(labels)-1))
    age = max(0, time()-issued)
    return {"state":"stale" if age > TTL else "current", "matched":hit,
            "entries":len(entries), "age_hours":round(age/3600,1)}

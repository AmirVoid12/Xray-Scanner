"""Per-node pass/fail history, used to rank nodes by stability."""
import hashlib
import json
import os
import time

from protocols.registry import parse_link

TTL = 7 * 86400


def node_key(link):
    """Same server + credentials => same key, whatever the link's display name."""
    parsed, _ = parse_link(link)
    if not parsed:
        return None
    blob = json.dumps(parsed["outbound"], sort_keys=True)
    return hashlib.sha1(blob.encode()).hexdigest()


def load(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def save(path, data):
    now = time.time()
    data = {k: v for k, v in data.items() if now - v.get("at", 0) < TTL}
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh)
    os.replace(tmp, path)


def record(data, key, passed):
    e = data.setdefault(key, {"seen": 0, "ok": 0})
    e["seen"] += 1
    e["ok"] += int(passed)
    # decay, so recent behaviour matters more than last week's
    if e["seen"] > 20:
        e["seen"] /= 2
        e["ok"] /= 2
    e["at"] = time.time()


def stability(data, key):
    e = data.get(key)
    return (e["ok"] + 1) / (e["seen"] + 2) if e else 0.5


def select(links, data, limit):
    """Pick what to scan: half proven nodes, half new ones (topped up either way)."""
    known, fresh, seen = [], [], set()
    for link in links:
        key = node_key(link)
        if key is None or key in seen:
            continue
        seen.add(key)
        (known if key in data else fresh).append((key, link))
    known.sort(key=lambda kl: stability(data, kl[0]), reverse=True)
    take_known = min(len(known), max(limit // 2, limit - len(fresh)))
    chosen = known[:take_known] + fresh[:limit - take_known]
    return [link for _, link in chosen]

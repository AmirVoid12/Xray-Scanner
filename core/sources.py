"""Fetch and merge every subscription listed in sources.txt."""
from concurrent.futures import ThreadPoolExecutor

import requests

from . import logger
from .links import parse_links

MAX_BYTES = 20_000_000


def read_list(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return [s for s in (l.strip() for l in fh) if s and not s.startswith("#")]
    except OSError:
        return []


def add(path, url):
    if not url.startswith(("http://", "https://")):
        raise ValueError("source must be an http(s) URL")
    if url in read_list(path):
        return False
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(f"\n{url}\n")
    return True


def remove(path, url):
    with open(path, encoding="utf-8") as fh:
        lines = fh.readlines()
    kept = [l for l in lines if l.strip() != url]
    with open(path, "w", encoding="utf-8") as fh:
        fh.writelines(kept)
    return len(kept) != len(lines)


def _fetch(url, timeout):
    try:
        with requests.get(url, timeout=timeout, stream=True) as r:
            r.raise_for_status()
            body = bytearray()
            for chunk in r.iter_content(65536):
                body += chunk
                if len(body) > MAX_BYTES:
                    break
        return parse_links(body.decode("utf-8", errors="ignore"))
    except Exception as exc:
        logger.warn(f"source failed: {url} ({type(exc).__name__})")
        return []


def fetch_all(urls, timeout=30):
    """Unique links, in source order."""
    with ThreadPoolExecutor(max_workers=8) as ex:
        batches = list(ex.map(lambda u: _fetch(u, timeout), urls))
    return list(dict.fromkeys(link for batch in batches for link in batch))

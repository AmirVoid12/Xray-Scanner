"""Loading proxy links from a text file or a subscription blob (stdlib only)."""

import base64
import binascii


def _try_base64(text):
    compact = "".join(text.split())
    if not compact:
        return None
    compact = compact.replace("-", "+").replace("_", "/")
    compact += "=" * (-len(compact) % 4)
    try:
        return base64.b64decode(compact, validate=True).decode("utf-8", errors="ignore")
    except (binascii.Error, ValueError):
        return None


def parse_links(text):
    """Return the unique proxy links found in ``text``.

    Accepts one link per line (blank lines and ``#`` comments are ignored) or a
    base64-encoded subscription whose decoded body is one link per line.
    """
    if "://" not in text:
        decoded = _try_base64(text)
        if decoded and "://" in decoded:
            text = decoded

    seen, links = set(), []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line in seen:
            continue
        seen.add(line)
        links.append(line)
    return links


def load_links(path):
    with open(path, "r", encoding="utf-8", errors="ignore") as fh:
        return parse_links(fh.read())

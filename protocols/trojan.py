from urllib.parse import urlparse, parse_qs, unquote

from . import build_stream_settings, valid_port

SCHEME = "trojan"


def _parse_query(u):
    q = parse_qs(u.query, keep_blank_values=True)
    return {k: unquote(v[0]) for k, v in q.items() if v}


def parse(link):
    u = urlparse(link)
    if not u.hostname or not valid_port(u.port) or not u.username:
        return None

    q = _parse_query(u)
    password = unquote(u.username)
    if not password:
        return None

    outbound = {
        "protocol": "trojan",
        "settings": {"servers": [{"address": u.hostname, "port": u.port, "password": password}]},
        "streamSettings": build_stream_settings(q),
    }

    return {"host": u.hostname, "port": u.port, "outbound": outbound}


def outbound_key(ob):
    v = ob.get("settings", {}).get("servers", [{}])[0]
    return ("trojan", v.get("address"), v.get("port"))

"""Hysteria2 links (hysteria2:// and hy2://) -> Xray ``hysteria`` outbound.

Xray-core (26.x) speaks Hysteria2 as protocol ``hysteria`` with
``streamSettings.network = "hysteria"``; the old ``hysteria2`` name is rejected.
Salamander obfuscation is a UDP finalmask.
"""

from urllib.parse import urlparse, parse_qs, unquote

from . import valid_port

SCHEME = "hysteria2"
SCHEME_ALT = "hy2"


def _parse_query(u):
    q = parse_qs(u.query, keep_blank_values=True)
    return {k: unquote(v[0]) for k, v in q.items() if v}


def parse(link):
    u = urlparse(link)
    if not u.hostname or not valid_port(u.port):
        return None

    q = _parse_query(u)
    password = unquote(u.username) if u.username else q.get("auth", "")
    if u.username and u.password:
        password = f"{unquote(u.username)}:{unquote(u.password)}"
    if not password:
        return None

    tls = {
        "serverName": q.get("sni") or u.hostname,
        "alpn": ["h3"],
        "allowInsecure": q.get("insecure", "0") in ("1", "true", "True"),
    }
    stream = {
        "network": "hysteria",
        "security": "tls",
        "tlsSettings": tls,
        "hysteriaSettings": {"version": 2, "auth": password},
    }
    if q.get("obfs") == "salamander" and q.get("obfs-password"):
        stream["finalmask"] = {
            "udp": [{"type": "salamander", "settings": {"password": q["obfs-password"]}}]
        }

    outbound = {
        "protocol": "hysteria",
        "settings": {"version": 2, "address": u.hostname, "port": u.port},
        "streamSettings": stream,
    }
    return {"host": u.hostname, "port": u.port, "outbound": outbound}


def outbound_key(ob):
    s = ob.get("settings", {})
    return ("hysteria", s.get("address"), s.get("port"))

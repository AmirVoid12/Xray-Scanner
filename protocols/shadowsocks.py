import base64
from urllib.parse import unquote

from . import valid_port

SCHEME = "ss"


def _b64decode_safe(s):
    s = s.replace("-", "+").replace("_", "/")
    try:
        return base64.b64decode(s + "=" * (-len(s) % 4)).decode("utf-8", errors="ignore")
    except Exception:
        return None


def _parse_userinfo(userinfo):
    """``method:password`` either in plain text or base64 (base64 never contains ':')."""
    userinfo = unquote(userinfo)
    candidate = userinfo if ":" in userinfo else (_b64decode_safe(userinfo) or "")
    if ":" not in candidate:
        return None, None
    method, password = candidate.split(":", 1)
    return method, password


def _split_hostport(hostport):
    hostport = hostport.strip("/")
    if hostport.startswith("["):  # [ipv6]:port
        host, _, rest = hostport[1:].partition("]")
        return host, rest.lstrip(":")
    if ":" not in hostport:
        return None, None
    return hostport.rsplit(":", 1)


def parse(link):
    body = link[len("ss://"):].split("#", 1)[0]
    query = ""
    if "?" in body:
        body, query = body.split("?", 1)
    body = body.rstrip("/")

    # SIP003 plugins (obfs-local, v2ray-plugin, ...) are not supported by Xray.
    if "plugin=" in query:
        return None

    if "@" in body:
        userinfo, hostport = body.rsplit("@", 1)
    else:  # legacy form: the whole "method:password@host:port" is base64
        decoded = _b64decode_safe(body)
        if not decoded or "@" not in decoded:
            return None
        userinfo, hostport = decoded.rsplit("@", 1)

    host, port_s = _split_hostport(hostport)
    if not host or not valid_port(port_s):
        return None
    port = int(port_s)

    method, password = _parse_userinfo(userinfo)
    if not method or password is None:
        return None

    outbound = {
        "protocol": "shadowsocks",
        "settings": {"servers": [{"address": host, "port": port, "method": method, "password": password}]},
    }

    return {"host": host, "port": port, "outbound": outbound}


def outbound_key(ob):
    v = ob.get("settings", {}).get("servers", [{}])[0]
    return ("shadowsocks", v.get("address"), v.get("port"))

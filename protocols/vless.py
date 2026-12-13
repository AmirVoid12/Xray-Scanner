from urllib.parse import urlparse, parse_qs, unquote

from . import build_stream_settings, valid_port

SCHEME = "vless"


def _parse_query(u):
    q = parse_qs(u.query, keep_blank_values=True)
    return {k: unquote(v[0]) for k, v in q.items() if v}


def parse(link):
    u = urlparse(link)
    if not u.hostname or not valid_port(u.port) or not u.username:
        return None

    q = _parse_query(u)
    outbound = {
        "protocol": "vless",
        "settings": {
            "vnext": [
                {
                    "address": u.hostname,
                    "port": u.port,
                    "users": [
                        {
                            "id": u.username,
                            "encryption": q.get("encryption", "none"),
                            "flow": q.get("flow", ""),
                        }
                    ],
                }
            ]
        },
        "streamSettings": build_stream_settings(q),
    }

    net = outbound["streamSettings"]["network"]
    sec = outbound["streamSettings"]["security"]
    if net != "tcp" or sec not in ("tls", "reality"):
        outbound["settings"]["vnext"][0]["users"][0]["flow"] = ""

    return {"host": u.hostname, "port": u.port, "outbound": outbound}


def outbound_key(ob):
    v = ob.get("settings", {}).get("vnext", [{}])[0]
    return ("vless", v.get("address"), v.get("port"))

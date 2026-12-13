import base64
import json

from . import build_stream_settings, valid_port

SCHEME = "vmess"


def _b64pad(s):
    return s + "=" * (-len(s) % 4)


def _b64decode_safe(s):
    try:
        return base64.b64decode(_b64pad(s)).decode("utf-8", errors="ignore")
    except Exception:
        return None


def parse(link):
    raw = link[len("vmess://"):].split("#")[0]
    decoded = _b64decode_safe(raw)
    if not decoded:
        return None

    try:
        data = json.loads(decoded)
    except Exception:
        return None

    host = data.get("add")
    port = data.get("port")
    if not host or not valid_port(port) or not data.get("id"):
        return None
    port = int(port)

    net = data.get("net", "tcp") or "tcp"
    tls = data.get("tls", "")
    q = {
        "type": net,
        "host": data.get("host", ""),
        "path": data.get("path", "/"),
        "security": "tls" if tls == "tls" else "none",
        "sni": data.get("sni", data.get("host", "")),
        "alpn": data.get("alpn", ""),
        "headerType": data.get("type", "none") if net == "tcp" else "none",
        "serviceName": data.get("path", ""),
    }

    outbound = {
        "protocol": "vmess",
        "settings": {
            "vnext": [
                {
                    "address": host,
                    "port": port,
                    "users": [
                        {
                            "id": data.get("id"),
                            "alterId": int(data.get("aid", 0) or 0),
                            "security": data.get("scy", "auto") or "auto",
                        }
                    ],
                }
            ]
        },
        "streamSettings": build_stream_settings(q),
    }

    return {"host": host, "port": port, "outbound": outbound}


def outbound_key(ob):
    v = ob.get("settings", {}).get("vnext", [{}])[0]
    return ("vmess", v.get("address"), v.get("port"))

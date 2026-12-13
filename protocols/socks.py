from urllib.parse import urlparse

from . import valid_port

SCHEME = "socks"


def parse(link):
    u = urlparse(link)
    if not u.hostname or not valid_port(u.port):
        return None

    servers = [{"address": u.hostname, "port": u.port}]
    if u.username:
        servers[0]["users"] = [{"user": u.username, "pass": u.password or ""}]

    outbound = {
        "protocol": "socks",
        "settings": {"servers": servers},
    }

    return {"host": u.hostname, "port": u.port, "outbound": outbound}


def outbound_key(ob):
    v = ob.get("settings", {}).get("servers", [{}])[0]
    return ("socks", v.get("address"), v.get("port"))

from . import vmess, vless, trojan, shadowsocks, socks, hysteria

SCHEME_MAP = {
    "vmess": vmess,
    "vless": vless,
    "trojan": trojan,
    "ss": shadowsocks,
    "socks": socks,
    "hysteria2": hysteria,
    "hy2": hysteria,
}


def parse_link(link):
    scheme = link.split("://", 1)[0] if "://" in link else ""
    module = SCHEME_MAP.get(scheme)
    if module is None:
        return None, scheme
    try:
        result = module.parse(link)
    except Exception:
        result = None
    return result, scheme


_PROTO_TO_MODULE = {
    "vless": vless,
    "vmess": vmess,
    "trojan": trojan,
    "shadowsocks": shadowsocks,
    "socks": socks,
    "hysteria": hysteria,
    "hysteria2": hysteria,
}


def outbound_key(ob):
    proto = ob.get("protocol")
    module = _PROTO_TO_MODULE.get(proto)
    if module is None:
        return (proto, None, None)
    try:
        return module.outbound_key(ob)
    except Exception:
        return (proto, None, None)

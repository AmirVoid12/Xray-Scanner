from urllib.parse import unquote


def build_stream_settings(q):
    net = q.get("type", "tcp") or "tcp"
    if net in ("raw", "none", ""):
        net = "tcp"
    security = q.get("security", "none") or "none"
    ss = {"network": net}

    if net == "ws":
        headers = {}
        host = q.get("host")
        if host:
            headers["Host"] = host
        ws = {"path": unquote(q.get("path", "/") or "/")}
        if headers:
            ws["headers"] = headers
        ss["wsSettings"] = ws
    elif net == "grpc":
        svc = q.get("serviceName") or q.get("path") or ""
        ss["grpcSettings"] = {"serviceName": unquote(svc), "multiMode": q.get("mode") == "multi"}
    elif net == "tcp":
        header_type = q.get("headerType", "none") or "none"
        if header_type != "none":
            ss["tcpSettings"] = {"header": {"type": header_type}}
    elif net in ("h2", "http"):
        ss["network"] = "http"
        ss["httpSettings"] = {
            "path": q.get("path", "/") or "/",
            "host": [q.get("host")] if q.get("host") else [],
        }
    elif net == "quic":
        ss["quicSettings"] = {
            "security": q.get("quicSecurity", "none"),
            "key": q.get("key", ""),
            "header": {"type": q.get("headerType", "none")},
        }
    elif net in ("xhttp", "splithttp"):
        ss["network"] = "xhttp"
        xh = {"path": unquote(q.get("path", "/") or "/"), "mode": q.get("mode", "auto") or "auto"}
        if q.get("host"):
            xh["host"] = q["host"]
        ss["xhttpSettings"] = xh
    elif net == "httpupgrade":
        hu = {"path": unquote(q.get("path", "/") or "/")}
        if q.get("host"):
            hu["host"] = q["host"]
        ss["httpupgradeSettings"] = hu
    elif net == "kcp":
        ss["kcpSettings"] = {"header": {"type": q.get("headerType", "none")}}

    if security == "tls":
        ss["security"] = "tls"
        tls = {"serverName": q.get("sni") or q.get("host", "")}
        if q.get("alpn"):
            tls["alpn"] = q.get("alpn").split(",")
        if q.get("fp"):
            tls["fingerprint"] = q.get("fp")
        allow_insecure = q.get("allowInsecure", q.get("insecure", "0"))
        tls["allowInsecure"] = allow_insecure in ("1", "true", "True")
        ss["tlsSettings"] = tls
    elif security == "reality":
        ss["security"] = "reality"
        ss["realitySettings"] = {
            "serverName": q.get("sni", ""),
            "fingerprint": q.get("fp", "chrome"),
            "publicKey": q.get("pbk", ""),
            "shortId": q.get("sid", ""),
            "spiderX": q.get("spx", ""),
        }
    else:
        ss["security"] = "none"

    return ss


def valid_port(p):
    try:
        p = int(p)
        return 1 <= p <= 65535
    except Exception:
        return False

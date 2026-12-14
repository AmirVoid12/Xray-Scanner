"""Group healthy nodes by exit country; build one Xray inbound per country."""
import base64
import json
import os
import subprocess

from protocols.registry import parse_link
from . import logger
from . import history
from .settings import save
from .xray_client import XrayClient

UNIT = "xray-country@{}.service"


def flag(cc):
    return "".join(chr(0x1F1E6 + ord(c) - 65) for c in cc) if valid_code(cc) else "  "


def valid_code(cc):
    return len(cc) == 2 and cc.isascii() and cc.isalpha() and cc.isupper()


def root_dir(settings):
    return os.path.join(settings["scannerDir"], "countries")


def group(configs, hist, min_stability):
    """{CC: [entry, ...]} best first: stability, then latency."""
    out = {}
    for c in configs:
        cc = (c.get("country_code") or "").upper()
        key = history.node_key(c.get("link", ""))
        if c.get("status") != "ok" or not valid_code(cc) or key is None:
            continue
        st = history.stability(hist, key)
        if st >= min_stability:
            out.setdefault(cc, []).append(dict(c, key=key, stability=round(st, 2)))
    for nodes in out.values():
        nodes.sort(key=lambda n: (-n["stability"], n["latency_ms"] or 1e9))
    return out


def register(settings, cc):
    """Give a country a persistent SOCKS/HTTP port pair."""
    countries = dict(settings["countries"])
    if cc not in countries:
        used = {c["socks"] for c in countries.values()}
        port = settings["countryBasePort"]
        while port in used:
            port += 2
        countries[cc] = {"socks": port, "http": port + 1}
        settings["countries"] = countries
        save(settings)
    return countries[cc]


def build_config(settings, ports, nodes):
    outbounds = []
    # sorted by key, so a mere change of ranking does not restart the service
    for i, node in enumerate(sorted(nodes, key=lambda n: n["key"]), 1):
        ob = parse_link(node["link"])[0]["outbound"]
        ob["tag"] = f"node-{i}"
        outbounds.append(ob)
    user, password = settings["countryUser"], settings["countryPass"]
    listen = settings["countryListen"]
    if listen != "127.0.0.1" and not (user and password):
        logger.warn("no username/password set: refusing to listen publicly, using 127.0.0.1")
        listen = "127.0.0.1"
    accounts = [{"user": user, "pass": password}] if user and password else []
    socks = {"auth": "password" if accounts else "noauth", "udp": True}
    if accounts:
        socks["accounts"] = accounts
    return {
        "log": {"loglevel": "warning"},
        "inbounds": [
            {"tag": "socks-in", "listen": listen, "port": ports["socks"], "protocol": "socks", "settings": socks},
            {"tag": "http-in", "listen": listen, "port": ports["http"], "protocol": "http",
             "settings": {"accounts": accounts} if accounts else {}},
        ],
        # first outbound is the default: blackhole, so traffic never leaks out directly
        "outbounds": [{"protocol": "blackhole", "tag": "block"}] + outbounds,
        "observatory": {"subjectSelector": ["node-"], "probeInterval": "5m",
                        "probeUrl": "https://www.gstatic.com/generate_204"},
        "routing": {
            "balancers": [{"tag": "country", "selector": ["node-"], "fallbackTag": "block",
                           "strategy": {"type": "leastPing"}}],
            "rules": [{"type": "field", "network": "tcp,udp", "balancerTag": "country"}],
        },
    }


def _write(path, text):
    fd = os.open(path + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.replace(path + ".tmp", path)


def systemctl(*args):
    try:
        return subprocess.run(["systemctl", *args], capture_output=True, text=True).returncode == 0
    except OSError:
        return False


def export(settings, cc, nodes):
    """Write the country's files. Returns True if its config changed."""
    ports = register(settings, cc)
    folder = os.path.join(root_dir(settings), cc)
    os.makedirs(folder, exist_ok=True)
    nodes = nodes[:settings["nodesPerCountry"]]
    config = build_config(settings, ports, nodes)

    client = XrayClient(settings["xrayBinary"])
    candidate = os.path.join(folder, "candidate.json")
    _write(candidate, json.dumps(config, indent=2))
    ok, log = client.validate(candidate)
    if not ok:
        os.remove(candidate)
        logger.error(f"{cc}: xray rejected the config, keeping the old one\n{log[-500:]}")
        return False

    links = "".join(n["link"] + "\n" for n in nodes)
    _write(os.path.join(folder, "links.txt"), links)
    _write(os.path.join(folder, "sub_base64.txt"), base64.b64encode(links.encode()).decode())

    target = os.path.join(folder, "config.json")
    try:
        with open(target, encoding="utf-8") as fh:
            changed = json.load(fh) != config
    except (OSError, ValueError):
        changed = True
    os.replace(candidate, target)
    logger.ok(f"{flag(cc)} {cc}: {len(nodes)} node(s) · socks {ports['socks']} · http {ports['http']}")
    return changed


def apply(settings, grouped):
    """Refresh every enabled country and (re)start the services that need it."""
    if settings["autoCountries"]:
        for cc, nodes in sorted(grouped.items()):
            if len(nodes) >= settings["autoCountryMinNodes"]:
                register(settings, cc)
    for cc in settings["countries"]:
        if not grouped.get(cc):
            logger.warn(f"{cc}: no healthy node this time, keeping the previous config")
            continue
        changed = export(settings, cc, grouped[cc])
        unit = UNIT.format(cc)
        if not os.path.isfile(os.path.join(root_dir(settings), cc, "config.json")):
            continue
        if changed or not systemctl("is-active", "--quiet", unit):
            systemctl("enable", unit)
            if not systemctl("restart", unit):
                logger.warn(f"{cc}: could not start {unit}")


def remove(settings, cc):
    countries = dict(settings["countries"])
    if countries.pop(cc, None) is None:
        return False
    settings["countries"] = countries
    save(settings)
    systemctl("disable", "--now", UNIT.format(cc))
    return True

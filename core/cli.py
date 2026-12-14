"""The `scanner` command."""
import os
import subprocess
import sys

from . import logger, sources, countries, daemon, banner
from .colors import C
from .settings import load, save

SERVICE = "xray-scanner.service"

LOGO = banner.logo()

# name -> (settings key, type, minimum)
OPTIONS = {
    "cpu": ("cpu", int, 1), "threads": ("threads", int, 1),
    "interval": ("cycleIntervalSeconds", int, 60), "max-scan": ("maxNodesPerScan", int, 1),
    "per-country": ("nodesPerCountry", int, 1), "min-stability": ("minStability", float, 0),
    "min-auto-nodes": ("autoCountryMinNodes", int, 1), "main": ("manageMainConfig", bool, None),
    "listen": ("countryListen", str, None), "user": ("countryUser", str, None),
    "pass": ("countryPass", str, None),
}

HELP = """usage: scanner [command]

  (none)                 interactive menu
  status                 services, ports and settings
  update                 fetch, scan and refresh everything now
  countries              countries found in the last scan
  add CC [CC ...]        serve a country (e.g. scanner add DE NL)
  rm CC [CC ...]         stop serving a country
  show CC                nodes of a country and where its files are
  sources [add|rm URL]   list or edit subscription sources
  set [NAME VALUE]       show or change a setting
  auto on|off            background auto-update service
  auto countries on|off  also add new countries automatically
  core                   update Xray-core to the latest release
  logs [CC]              follow logs
"""


def _codes(args):
    codes = [a.upper() for a in args]
    bad = [c for c in codes if not countries.valid_code(c)]
    if bad or not codes:
        raise SystemExit(f"need two-letter country codes such as DE, got: {' '.join(args) or 'nothing'}")
    return codes


def _switch(value):
    if value not in ("on", "off"):
        raise SystemExit("expected on or off")
    return value == "on"


def cmd_status(s, args):
    def state(unit):
        up = countries.systemctl("is-active", "--quiet", unit)
        return f"{C.GREEN}● active{C.RESET}" if up else f"{C.GRAY}○ stopped{C.RESET}"
    print(banner.rule("services"))
    print(f"  auto update     {state(SERVICE)}")
    print(f"  auto countries  {C.GREEN + 'on' if s['autoCountries'] else C.GRAY + 'off'}{C.RESET}")
    print(f"  xray-core       {xray_version(s['xrayBinary'])}")
    print(f"  cpu × threads   {s['cpu']} × {s['threads']}   every {s['cycleIntervalSeconds']}s")
    print(banner.rule("countries"))
    if not s["countries"]:
        print("  no country is served yet:  scanner countries  →  scanner add DE")
    for cc, p in s["countries"].items():
        print(f"  {countries.flag(cc)} {cc}   socks {p['socks']:<6} http {p['http']:<6} {state(countries.UNIT.format(cc))}")


def cmd_countries(s, args):
    groups = daemon.latest_groups(s)
    if not groups:
        print("  no results yet: run  scanner update")
        return
    print(f"  {C.DIM}{'':<4}{'COUNTRY':<9}{'NODES':<7}{'STABILITY':<17}{'BEST':<9}SERVED{C.RESET}")
    for cc, nodes in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        avg = sum(n["stability"] for n in nodes) / len(nodes)
        best = min(n["latency_ms"] for n in nodes)
        mark = f"{C.GREEN}✔{C.RESET}" if cc in s["countries"] else ""
        print(f"  {countries.flag(cc)}  {cc:<7} {len(nodes):<6} {banner.meter(avg)} {avg:>4.0%}  {best:>5.0f}ms  {mark}")


def cmd_add(s, args):
    codes = _codes(args)
    for cc in codes:
        p = countries.register(s, cc)
        logger.ok(f"{cc} added: socks {p['socks']} · http {p['http']}")
    groups = daemon.latest_groups(s)
    if any(cc in groups for cc in codes):
        countries.apply({**s, "autoCountries": False, "countries": {c: s["countries"][c] for c in codes}}, groups)
    else:
        logger.info("no node for it yet, it will start after the next update.")


def cmd_rm(s, args):
    for cc in _codes(args):
        if countries.remove(s, cc):
            logger.ok(f"{cc} removed")
        else:
            logger.warn(f"{cc} was not served")
    if s["autoCountries"]:
        logger.warn("auto countries is on, so it may be added again (scanner auto countries off).")


def cmd_show(s, args):
    cc = _codes(args[:1])[0]
    nodes = daemon.latest_groups(s).get(cc, [])
    for n in nodes[:s["nodesPerCountry"]]:
        print(f"  {n['stability']:>5.0%}  {n['latency_ms']:>6.0f}ms  {n['protocol']:<12}{n['host']}:{n['port']}")
    if not nodes:
        print(f"  no healthy node for {cc} in the last scan")
    print(f"\n  files: {os.path.join(countries.root_dir(s), cc)}/  (config.json, links.txt, sub_base64.txt)")


def cmd_sources(s, args):
    path = s["sourcesFile"]
    if not args:
        for url in sources.read_list(path):
            print(f"  • {url}")
    elif len(args) == 2 and args[0] == "add":
        try:
            logger.ok("added" if sources.add(path, args[1]) else "already there")
        except ValueError as exc:
            raise SystemExit(str(exc))
    elif len(args) == 2 and args[0] == "rm":
        logger.ok("removed" if sources.remove(path, args[1]) else "not found")
    else:
        raise SystemExit("usage: scanner sources [add|rm URL]")


def cmd_set(s, args):
    if len(args) != 2:
        for name, (key, _, _) in OPTIONS.items():
            shown = "****" if name == "pass" and s[key] else s[key]
            print(f"  {name:<16}{shown}")
        return
    name, raw = args
    if name not in OPTIONS:
        raise SystemExit(f"unknown setting: {name}")
    key, kind, minimum = OPTIONS[name]
    try:
        value = _switch(raw) if kind is bool else kind(raw)
    except ValueError:
        raise SystemExit(f"invalid value: {raw}")
    if minimum is not None and value < minimum:
        raise SystemExit(f"{name} must be at least {minimum}")
    s[key] = value
    save(s)
    logger.ok(f"{name} updated (country inbounds pick it up on the next update or `scanner add`)")


def cmd_auto(s, args):
    if args[:1] == ["countries"]:
        s["autoCountries"] = _switch("".join(args[1:]))
        save(s)
        logger.ok(f"auto countries {args[1]}")
        return
    on = _switch("".join(args))
    if countries.systemctl("enable" if on else "disable", "--now", SERVICE):
        logger.ok(f"auto update {args[0]}")
    else:
        raise SystemExit("systemctl failed: is Xray-Scanner installed (sudo ./install.sh)?")


def cmd_logs(s, args):
    unit = countries.UNIT.format(_codes(args[:1])[0]) if args else SERVICE
    try:
        subprocess.run(["journalctl", "-u", unit, "-n", "50", "-f"])
    except KeyboardInterrupt:
        pass


CORE_INSTALLER = "https://github.com/XTLS/Xray-install/raw/main/install-release.sh"


def xray_version(binary):
    try:
        out = subprocess.run([binary, "version"], capture_output=True, text=True).stdout
        return out.split()[1] if out.startswith("Xray") else "unknown"
    except OSError:
        return "not installed"


def cmd_core(s, args):
    before = xray_version(s["xrayBinary"])
    logger.step(f"updating Xray-core (current: {before}) ...")
    cmd = f'curl -fsSL "{CORE_INSTALLER}" -o /tmp/xray-install.sh && bash /tmp/xray-install.sh install'
    if subprocess.run(["bash", "-c", cmd]).returncode != 0:
        raise SystemExit("Xray-core update failed (network or permissions?)")
    after = xray_version(s["xrayBinary"])
    logger.ok(f"Xray-core {before} -> {after}" if before != after else f"Xray-core {after} is already the latest")
    for cc in s["countries"]:
        countries.systemctl("try-restart", countries.UNIT.format(cc))


def cmd_update(s, args):
    daemon.cycle(s)


COMMANDS = {
    "status": cmd_status, "update": cmd_update, "countries": cmd_countries, "add": cmd_add,
    "rm": cmd_rm, "show": cmd_show, "sources": cmd_sources, "set": cmd_set,
    "auto": cmd_auto, "logs": cmd_logs, "core": cmd_core,
}

MENU = [
    ("وضعیت / status", "status", None),
    ("اسکن همین حالا / update", "update", None),
    ("لیست کشورها / countries", "countries", None),
    ("افزودن کشور / add", "add", "country codes: "),
    ("حذف کشور / remove", "rm", "country codes: "),
    ("نودهای یک کشور / show", "show", "country code: "),
    ("تنظیمات / settings", "set", "name value (empty = show): "),
    ("آپدیت خودکار / auto", "auto", "on | off | countries on: "),
    ("آپدیت Xray-core / core", "core", None),
]


def menu():
    while True:
        print(LOGO)
        for i, (label, _, _) in enumerate(MENU, 1):
            print(f"   {C.ACCENT}{i}{C.RESET}) {label}")
        print(f"   {C.ACCENT}0{C.RESET}) خروج / exit\n")
        try:
            choice = input("  ").strip()
            if choice == "0":
                return
            if not (choice.isdigit() and 1 <= int(choice) <= len(MENU)):
                continue
            _, name, prompt = MENU[int(choice) - 1]
            args = input(f"  {prompt}").split() if prompt else []
            try:
                COMMANDS[name](load(), args)
            except SystemExit as exc:
                logger.error(str(exc))
            input(f"\n  {C.DIM}Enter ...{C.RESET}")
        except (EOFError, KeyboardInterrupt):
            print()
            return


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        return menu()
    name, args = argv[0], argv[1:]
    if name == "daemon":
        return daemon.run_forever()
    if name not in COMMANDS:
        print(LOGO + HELP)
        sys.exit(0 if name in ("help", "-h", "--help") else 1)
    COMMANDS[name](load(), args)

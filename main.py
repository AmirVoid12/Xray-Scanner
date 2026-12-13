import argparse
import multiprocessing
import sys

from core import logger
from core.colors import C
from core.settings import load as load_settings, ensure_xray_config

__version__ = "1.0.0"

BANNER = f"""{C.BOLD}{C.MAGENTA}
██╗  ██╗██████╗  █████╗ ██╗   ██╗
╚██╗██╔╝██╔══██╗██╔══██╗╚██╗ ██╔╝
 ╚███╔╝ ██████╔╝███████║ ╚████╔╝
 ██╔██╗ ██╔══██╗██╔══██║  ╚██╔╝
██╔╝ ██╗██║  ██║██║  ██║   ██║
╚═╝  ╚═╝╚═╝  ╚═╝╚═╝  ╚═╝   ╚═╝
{C.RESET}{C.DIM}          proxy scanner / manager{C.RESET}
"""


def build_parser():
    parser = argparse.ArgumentParser(
        prog="main.py",
        description="Xray proxy scanner, tester and config manager.",
    )
    parser.add_argument("-scan", metavar="INPUT", help="scan a raw links file (configs.txt)")
    parser.add_argument("-output", metavar="OUTPUT", default="result.json", help="output json path for -scan/-report")
    parser.add_argument("-append", metavar="XRAY_CONFIG", help="merge last scan result into an xray config")
    parser.add_argument("-result", metavar="RESULT_JSON", default="result.json", help="result json used by -append")
    parser.add_argument("-auto", action="store_true", help="health-check existing proxy-* outbounds in xray config")
    parser.add_argument("-report", metavar="XRAY_CONFIG", help="probe existing outbounds without modifying config")
    parser.add_argument("-filter-country", metavar="CODE", help="restrict balancer to a single country code")
    parser.add_argument("-country-result", metavar="JSON", default="country_result.json", help="input for -filter-country")
    parser.add_argument("-config", metavar="XRAY_CONFIG", help="xray config path override (else settings.json)")
    parser.add_argument("-loop", action="store_true", help="run the full continuous scanner loop")
    parser.add_argument("--cpu", type=int, default=max(1, multiprocessing.cpu_count() // 2), help="number of worker processes")
    parser.add_argument("--thread", type=int, default=4, help="threads per worker process")
    parser.add_argument("--no-restart", action="store_true", help="skip systemctl restart after apply/auto/filter")
    parser.add_argument("--version", action="version", version=f"Xray-Scanner {__version__}")
    return parser


def main():
    print(BANNER)

    parser = build_parser()
    args = parser.parse_args()

    if not any([args.scan, args.append, args.auto, args.report, args.filter_country, args.loop]):
        parser.print_help()
        sys.exit(1)

    settings = load_settings()
    restart = not args.no_restart

    if args.scan:
        from core import scan
        scan.run(args.scan, args.output, settings, args.cpu, args.thread)

    if args.append:
        from core import append as append_mod
        cfg_path = ensure_xray_config({**settings, "xrayConfigPath": args.append})
        append_mod.run(args.result, cfg_path, settings, restart=restart)

    if args.auto:
        from core import auto
        cfg_path = args.config or settings["xrayConfigPath"]
        cfg_path = ensure_xray_config({**settings, "xrayConfigPath": cfg_path})
        auto.run(cfg_path, settings, args.cpu, args.thread, restart=restart)

    if args.report:
        from core import report
        cfg_path = ensure_xray_config({**settings, "xrayConfigPath": args.report})
        report.run(cfg_path, args.output, settings, args.cpu, args.thread)

    if args.filter_country:
        from core import country
        cfg_path = args.config or settings["xrayConfigPath"]
        cfg_path = ensure_xray_config({**settings, "xrayConfigPath": cfg_path})
        country.run(args.country_result, cfg_path, args.filter_country, settings, restart=restart)

    if args.loop:
        from core import loop
        if args.config:
            settings = {**settings, "xrayConfigPath": args.config}
        loop.run(settings, args.cpu, args.thread)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        logger.warn("interrupted by user.")
        sys.exit(130)

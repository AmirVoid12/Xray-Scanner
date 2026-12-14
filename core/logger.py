import time
from .colors import C


def _ts():
    return time.strftime("%H:%M:%S")


def info(msg, tag="INFO"):
    print(f"{C.GRAY}[{_ts()}]{C.RESET} {C.ACCENT}{C.BOLD}[{tag}]{C.RESET} {msg}")


def ok(msg, tag="OK"):
    print(f"{C.GRAY}[{_ts()}]{C.RESET} {C.GREEN}{C.BOLD}[{tag}]{C.RESET} {msg}")


def warn(msg, tag="WARN"):
    print(f"{C.GRAY}[{_ts()}]{C.RESET} {C.YELLOW}{C.BOLD}[{tag}]{C.RESET} {msg}")


def error(msg, tag="ERROR"):
    print(f"{C.GRAY}[{_ts()}]{C.RESET} {C.RED}{C.BOLD}[{tag}]{C.RESET} {msg}")


def step(msg, tag="STEP"):
    print(f"{C.GRAY}[{_ts()}]{C.RESET} {C.ACCENT_DIM}{C.BOLD}[{tag}]{C.RESET} {msg}")


def header(msg):
    line = "=" * (len(msg) + 4)
    print(f"\n{C.BOLD}{C.BLUE}{line}\n  {msg}\n{line}{C.RESET}\n")


def kv(key, value, key_color=None, value_color=None):
    kc = key_color or C.CYAN
    vc = value_color or C.WHITE
    print(f"  {kc}{key:<20}{C.RESET} {vc}{value}{C.RESET}")

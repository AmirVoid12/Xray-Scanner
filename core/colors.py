import sys

_ENABLED = sys.stdout.isatty()


class C:
    RESET = "\033[0m" if _ENABLED else ""
    BOLD = "\033[1m" if _ENABLED else ""
    DIM = "\033[2m" if _ENABLED else ""
    RED = "\033[31m" if _ENABLED else ""
    GREEN = "\033[32m" if _ENABLED else ""
    YELLOW = "\033[33m" if _ENABLED else ""
    BLUE = "\033[34m" if _ENABLED else ""
    MAGENTA = "\033[35m" if _ENABLED else ""
    CYAN = "\033[36m" if _ENABLED else ""
    WHITE = "\033[37m" if _ENABLED else ""
    GRAY = "\033[90m" if _ENABLED else ""
    ACCENT = "\033[38;5;229m" if _ENABLED else ""      # pale glass yellow
    ACCENT_DIM = "\033[38;5;186m" if _ENABLED else ""


def ok(text):
    return f"{C.GREEN}{text}{C.RESET}"


def err(text):
    return f"{C.RED}{text}{C.RESET}"


def warn(text):
    return f"{C.YELLOW}{text}{C.RESET}"


def info(text):
    return f"{C.CYAN}{text}{C.RESET}"


def dim(text):
    return f"{C.GRAY}{text}{C.RESET}"


def bold(text):
    return f"{C.BOLD}{text}{C.RESET}"


def title(text):
    return f"{C.BOLD}{C.MAGENTA}{text}{C.RESET}"

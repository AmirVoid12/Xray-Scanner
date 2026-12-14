"""Terminal branding: the XS (Xray-Scanner) logo."""
from .colors import C

_X = ["██╗  ██╗", "╚██╗██╔╝", " ╚███╔╝ ", " ██╔██╗ ", "██╔╝ ██╗", "╚═╝  ╚═╝"]
_S = ["███████╗", "██╔════╝", "███████╗", "╚════██║", "███████║", "╚══════╝"]

# top -> bottom: light glass yellow fading softer, like the SVG logo
_ROWS = [230, 229, 229, 223, 187, 180]

TAGLINE = "scan  ›  sort by country  ›  serve"


def _fg(n):
    return f"\033[38;5;{n}m" if C.RESET else ""


def logo(width=None):
    """The XS letters (X cyan, S magenta) plus the name and tagline."""
    rows = [f"  {_fg(n)}{C.BOLD}{x}{s}{C.RESET}" for n, x, s in zip(_ROWS, _X, _S)]
    rows.append(f"  {C.BOLD}Xray-Scanner{C.RESET}  {C.DIM}{TAGLINE}{C.RESET}")
    return "\n" + "\n".join(rows) + "\n"


def rule(title="", width=44):
    """A thin section divider: ── title ─────"""
    head = f"── {title} " if title else ""
    return f"  {C.GRAY}{head}{'─' * max(2, width - len(head))}{C.RESET}"


def meter(ratio, width=10):
    """A tiny bar for stability: ████████░░ ."""
    ratio = max(0.0, min(1.0, ratio))
    full = round(ratio * width)
    color = C.GREEN if ratio >= 0.8 else C.YELLOW if ratio >= 0.5 else C.RED
    return f"{color}{'█' * full}{C.GRAY}{'░' * (width - full)}{C.RESET}"

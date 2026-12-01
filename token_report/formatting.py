"""Small number/text formatters shared by the text and HTML reports."""
from __future__ import annotations

import os
from typing import Optional

from .i18n import L, get_lang


def fmt_tok(n: float) -> str:
    # round to the precision of the unit first, then pick the unit (999 600 -> "1.0M", not "1000k")
    n = float(n)
    a = abs(n)
    if a >= 1e9 or round(a / 1e6, 1) >= 1000:
        return f"{n / 1e9:.2f}B"
    if a >= 1e6 or round(a / 1e3) >= 1000:
        return f"{n / 1e6:.1f}M"
    if round(a) >= 1000:
        return f"{n / 1e3:.0f}k"
    return f"{n:.0f}"


def fmt_tok_local(n: float) -> str:
    """fmt_tok with a decimal comma in Polish (texts for people; fmt_tok stays for CLI reports)"""
    out = fmt_tok(n)
    return out.replace(".", ",") if get_lang() == "pl" else out


def fmt_num(x: float, digits: int = 1) -> str:
    """fixed-point number, with a decimal comma in Polish"""
    out = f"{x:.{digits}f}"
    return out.replace(".", ",") if get_lang() == "pl" else out


def fmt_int(n: float) -> str:
    return f"{int(n):,}".replace(",", " ")


def pct(a: float, b: float) -> float:
    return 100.0 * a / b if b else 0.0


def short(name: str, width: int) -> str:
    """shortens a path-like name from the left, keeping the last component readable"""
    if len(name) <= width:
        return name
    return "…" + name[-(width - 1):]


def short_right(name: str, width: int) -> str:
    """shortens a label from the right with an ellipsis when it exceeds width"""
    if len(name) <= width:
        return name
    return name[:width - 1].rstrip() + "…"


def home_relative(path: str) -> str:
    home = os.path.expanduser("~")
    return "~" + path[len(home):] if path == home or path.startswith(home + os.sep) else path


def bar(frac: float, width: int = 24) -> str:
    clamped = max(0.0, min(1.0, frac))
    full = int(round(clamped * width))
    if full == 0 and clamped >= 0.005 and width >= 1:
        return "▮" + "▯" * (width - 1)
    return "▮" * full + "▯" * (width - full)


def fmt_change(cur: float, prev: float) -> str:
    if prev:
        return f"{pct(cur - prev, prev):+.0f}%"
    return L("nowe", "new") if cur else "0%"


def fmt_delta(d: float) -> str:
    return ("+" if d >= 0 else "-") + fmt_tok(abs(d))


def arrow(cur: float, prev: Optional[float]) -> str:
    """▲ / ▼ / = (within ±1%) compared with the previous value"""
    if prev is None:
        return " "
    if abs(cur - prev) <= 0.01 * max(abs(prev), 1e-9) or (not cur and not prev):
        return "="
    return "▲" if cur > prev else "▼"


def side_name(key: str) -> str:
    return L("sesja główna", "main session") if key == "main" else L("subagenci", "subagents")

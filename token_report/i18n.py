"""Output language: English by default, Polish with -l pl.

Every user-visible string is written as ``L("polski", "english")`` and resolved at call time,
so the language must be set (``set_lang``) before any report text is built.

``set_lang`` sets the default for the whole process; ``use_lang`` overrides it for the current
thread only (the dashboard server answers each request in the language the browser chose).
"""
from __future__ import annotations

import contextlib
import datetime
import threading
from typing import Iterator, Optional, Sequence

SUPPORTED = ("en", "pl")

_lang = "en"
_local = threading.local()  # .lang: the language of this thread, None = the default above


def set_lang(lang: str) -> None:
    global _lang
    _lang = lang if lang in SUPPORTED else "en"


def get_lang() -> str:
    return getattr(_local, "lang", None) or _lang


@contextlib.contextmanager
def use_lang(lang: Optional[str]) -> Iterator[str]:
    """the language `lang` (an unknown value or None -> the default) for the current thread
    inside the block; the previous one comes back after it"""
    before = getattr(_local, "lang", None)
    _local.lang = lang if lang in SUPPORTED else None
    try:
        yield get_lang()
    finally:
        _local.lang = before


def L(pl: str, en: str) -> str:  # noqa: N802 — short on purpose, it wraps every string
    return pl if get_lang() == "pl" else en


def plural(n: float, pl: Sequence[str], en: Sequence[str]) -> str:
    """the word form for a count: pl (1 / 2-4 except 12-14 / the rest), en (1 / the rest)"""
    if get_lang() != "pl":
        return en[0] if n == 1 else en[-1]
    if n == 1:
        return pl[0]
    i, j = int(n) % 10, int(n) % 100
    return pl[1] if n == int(n) and 2 <= i <= 4 and not 12 <= j <= 14 else pl[-1]


def detect_lang(argv: Sequence[str]) -> str:
    """Finds -l/--lang before argparse runs, because the --help texts are already translated."""
    for i, arg in enumerate(argv):
        if arg in ("-l", "--lang") and i + 1 < len(argv):
            return argv[i + 1]
        if arg.startswith("--lang="):
            return arg.split("=", 1)[1]
        if arg.startswith("-l") and not arg.startswith("--") and len(arg) > 2:
            return arg[2:].lstrip("=")
    return "en"


_WEEKDAYS_PL = ("pon", "wt", "śr", "czw", "pt", "sob", "nd")
_WEEKDAYS_EN = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def weekday(d: datetime.date) -> str:
    return (_WEEKDAYS_PL if get_lang() == "pl" else _WEEKDAYS_EN)[d.weekday()]

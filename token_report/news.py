"""A one-time "what's new" notice at the top of the reports.

The version that announced it is stored in a tiny JSON file next to the saved settings
(``~/.claude/claude-token-report-news.json``; the settings override CLAUDE_TOKEN_REPORT_CONFIG
moves it too, CLAUDE_TOKEN_REPORT_NEWS sets it directly). A later announcement only has to change
NEWS_ID: it shows once, again. Reading and writing never fail the report.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from .i18n import L
from .settings import settings_path

NEWS_ID = "dashboard-1.4.0"  # change it to announce something new
COMMAND = "claude-token-report dashboard"


def state_path() -> Path:
    override = os.environ.get("CLAUDE_TOKEN_REPORT_NEWS")
    if override:
        return Path(override)
    return settings_path().parent / "claude-token-report-news.json"


def is_due() -> bool:
    try:
        data = json.loads(state_path().read_text(encoding="utf-8"))
        return data.get("announced") != NEWS_ID
    except (OSError, ValueError, AttributeError):
        return True


def mark_seen() -> None:
    from . import __version__
    try:
        path = state_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"announced": NEWS_ID, "version": __version__}) + "\n",
                        encoding="utf-8")
    except (OSError, ValueError):
        pass  # a read-only home must not break the report


def text_line() -> str:
    return L(f"Nowe: interaktywny dashboard w przeglądarce → {COMMAND}",
             f"New: interactive dashboard in your browser → {COMMAND}")


def html_banner() -> str:
    return (f"<p class=news>{L('Nowe: interaktywny dashboard w przeglądarce →', 'New: interactive dashboard in your browser →')} "
            f"<code>{COMMAND}</code></p>")

"""A "what's new" notice at the top of the reports, shown for a while after its first appearance.

The terminal report keeps it for a week (TEXT_DAYS), the HTML report for a day (HTML_DAYS), each
counted from the first time that kind of report showed it. When it was first shown is stored in a tiny JSON file next to the saved settings
(``~/.claude/claude-token-report-news.json``; the settings override CLAUDE_TOKEN_REPORT_CONFIG
moves it too, CLAUDE_TOKEN_REPORT_NEWS sets it directly). A later announcement only has to change
NEWS_ID: its clock starts again. Reading and writing never fail the report.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

from .i18n import L
from .settings import settings_path

NEWS_ID = "skills-1.4.0"  # change it to announce something new
COMMAND = "claude-token-report dashboard"
SHORT_COMMAND = "claude-token-dashboard"  # the same, as its own command
PLUGIN_CMDS = ("/plugin marketplace add dgrebowiec/claude-token-report",
               "/plugin install token@claude-token-report")  # typed inside Claude Code
SKILLS_CMD = "claude-token-report install-skills"
TEXT_DAYS = 7
HTML_DAYS = 1
_WINDOW = {"text": TEXT_DAYS, "html": HTML_DAYS}


def state_path() -> Path:
    override = os.environ.get("CLAUDE_TOKEN_REPORT_NEWS")
    if override:
        return Path(override)
    return settings_path().parent / "claude-token-report-news.json"


def _load() -> dict:
    try:
        data = json.loads(state_path().read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("announced") == NEWS_ID:
            return data
    except (OSError, ValueError):
        pass
    return {}


def is_due(kind: str = "text", now: float = None) -> bool:
    """True until the notice has been on screen in this kind of report ("text"/"html") for its window."""
    first = _load().get(kind)
    if not isinstance(first, (int, float)):
        return True
    now = time.time() if now is None else now
    return now - first < _WINDOW[kind] * 86400


def mark_seen(kind: str = "text", now: float = None) -> None:
    """Remember the first time this kind of report showed the notice; later calls keep that time."""
    from . import __version__
    data = _load()
    if isinstance(data.get(kind), (int, float)):
        return
    data.update({"announced": NEWS_ID, "version": __version__,
                 kind: time.time() if now is None else now})
    try:
        path = state_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data) + "\n", encoding="utf-8")
    except (OSError, ValueError):
        pass  # a read-only home must not break the report


def text_line() -> str:
    return L(f"Nowe: interaktywny dashboard w przeglądarce → {COMMAND}",
             f"New: interactive dashboard in your browser → {COMMAND}")


def extra_lines() -> list:
    """Lines under the headline: the shorter command and the optional Claude Code skills."""
    return [L(f"  krócej: {SHORT_COMMAND}", f"  shorter: {SHORT_COMMAND}"),
            L("Opcjonalne skille: /token:dashboard /token:session /token:optimize",
              "Optional skills: /token:dashboard /token:session /token:optimize"),
            L("  nic nie instaluje się samo; jako plugin, w Claude Code:",
              "  nothing installs itself; as a plugin, in Claude Code:"),
            *(f"    {c}" for c in PLUGIN_CMDS),
            L(f"  albo w terminalu: {SKILLS_CMD}", f"  or in a terminal: {SKILLS_CMD}")]


def text_box(color: bool = False) -> str:
    """The terminal notice in a frame, so it stands out above the report; yellow when colours are on."""
    hint = L("(widoczne przez tydzień; --no-news wyłącza)", "(shown for a week; --no-news turns it off)")
    lines = [text_line(), *extra_lines(), hint]
    width = max(len(l) for l in lines) + 2
    rows = [f"╭{'─' * width}╮", *(f"│ {l.ljust(width - 2)} │" for l in lines), f"╰{'─' * width}╯"]
    if color:
        rows = [f"\033[1;33m{r}\033[0m" for r in rows]
    return "\n".join(rows)


def html_banner() -> str:
    return (f"<p class=news>{L('Nowe: interaktywny dashboard w przeglądarce →', 'New: interactive dashboard in your browser →')} "
            f"<code>{COMMAND}</code> {L('(krócej:', '(shorter:')} <code>{SHORT_COMMAND}</code>)<br>"
            f"{L('Opcjonalnie skille /token:dashboard, /token:session, /token:optimize (nic nie instaluje się samo) — jako plugin w Claude Code:', 'Optional skills /token:dashboard, /token:session, /token:optimize (nothing installs itself) — as a plugin in Claude Code:')} "
            f"<code>{PLUGIN_CMDS[0]}</code>, <code>{PLUGIN_CMDS[1]}</code> "
            f"{L('albo w terminalu:', 'or in a terminal:')} <code>{SKILLS_CMD}</code></p>")

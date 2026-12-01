"""`claude-token-report skill-data session|optimize`: a few plain-text lines for the Claude Code skills.

Reads the local transcripts only (like every report), needs no running dashboard, prints a handful of
lines instead of the large dashboard JSON so a skill stays cheap in tokens.
"""
from __future__ import annotations

import os
import sys
from typing import List, Optional, Sequence

from . import i18n
from .dashboard.api import DataStore, Filters, habits_json
from .formatting import fmt_tok
from .i18n import L
from .transcripts import current_session, default_root

TOP = 3  # habits listed for the project


def _habit_line(h: dict) -> str:
    action = h.get("action") or (h.get("actions") or [""])[0]
    return f"- {h['title']} [{h['status']}] {h['cost_pct']}% of usage: {action}"


def session_summary(store: DataStore, session_id: str) -> List[str]:
    data = store.session(session_id, {})
    d, card = data["detail"], data["habits"]
    p = i18n.plural
    span = d["duration"]
    span_pl = f"{span / 60:.0f} h" if span >= 60 else f"{span:.0f} min"
    n, r, c = d["calls"], d["requests"], d["compactions"]
    lines = [
        L(f"sesja {d['id'][:8]} ({d['project']}): {fmt_tok(d['weighted'])} ważonych tokenów, "
          f"{n} {p(n, ('wywołanie', 'wywołania', 'wywołań'), ('call', 'calls'))}, "
          f"{r} {p(r, ('prośba', 'prośby', 'próśb'), ('request', 'requests'))}, "
          f"{d['active']:.0f} min aktywnie (rozpiętość {span_pl}), "
          f"{c} {p(c, ('kompaktowanie', 'kompaktowania', 'kompaktowań'), ('compaction', 'compactions'))}, "
          f"cache odbudowany {d['rebuilds']['count']}x ({d['rebuilds']['waste_pct']}% zużycia)",
          f"session {d['id'][:8]} ({d['project']}): {fmt_tok(d['weighted'])} weighted tokens, "
          f"{n} {p(n, ('wywołanie', 'wywołania', 'wywołań'), ('call', 'calls'))}, "
          f"{r} {p(r, ('prośba', 'prośby', 'próśb'), ('request', 'requests'))}, "
          f"{d['active']:.0f} min active (span {span_pl}), "
          f"{c} {p(c, ('kompaktowanie', 'kompaktowania', 'kompaktowań'), ('compaction', 'compactions'))}, "
          f"cache rebuilt {d['rebuilds']['count']}x ({d['rebuilds']['waste_pct']}% of usage)")]
    if card["few"]:
        lines.append(L("za mało wywołań, by oceniać nawyki", "too few calls to rate habits"))
    else:
        lines.append(L("najdroższe nawyki:", "costliest habits:"))
        lines += [_habit_line(h) for h in card["do_first"][:TOP]] or [L("- brak problemów", "- no problems")]
    return lines


def project_summary(store: DataStore, project: str) -> List[str]:
    card = habits_json(store.stats(Filters(project=project)), store, Filters(project=project))
    # a range: the areas below their minimum sample (habits.MIN_SAMPLE) are "na" and not in the score
    if card["score"] is None:
        return [L(f"projekt {project}: {fmt_tok(card['total_weighted'])} ważonych tokenów, {card['calls']} wywołań",
                  f"project {project}: {fmt_tok(card['total_weighted'])} weighted tokens, {card['calls']} calls"),
                L("za mało danych, by oceniać nawyki (żaden obszar nie ma minimalnej próbki)",
                  "too little data to rate habits (no area has its minimum sample)")]
    lines = [L(f"projekt {project}: {fmt_tok(card['total_weighted'])} ważonych tokenów, {card['calls']} wywołań, "
               f"wynik nawyków {card['score']}/100 (ocenione {card['rated']} z {card['areas']} obszarów)",
               f"project {project}: {fmt_tok(card['total_weighted'])} weighted tokens, {card['calls']} calls, "
               f"habit score {card['score']}/100 ({card['rated']} of {card['areas']} areas rated)")]
    lines.append(L("zrób najpierw:", "do first:"))
    lines += [_habit_line(h) for h in card["do_first"]] or [L("- brak problemów", "- no problems")]
    rest = [h for h in card["habits"] if h["status"] in ("bad", "warn") and h["key"] not in
            {x["key"] for x in card["do_first"]}]
    if rest:
        lines.append(L("także:", "also:"))
        lines += [_habit_line(h) for h in rest]
    return lines


def main(argv: Optional[Sequence[str]] = None) -> None:
    argv = sys.argv[1:] if argv is None else list(argv)
    i18n.set_lang(i18n.detect_lang(argv))
    what, skip = [], False
    for a in argv:
        if skip:  # the value after `-l` / `--lang`
            skip = False
        elif a in ("-l", "--lang"):
            skip = True
        elif not a.startswith("-"):
            what.append(a)
    if what not in (["session"], ["optimize"]):
        sys.exit("usage: claude-token-report skill-data session|optimize [-l en|pl]")
    root = default_root()
    if not os.path.isdir(root):
        sys.exit(L(f"brak katalogu {root}", f"no directory {root}"))
    sid = current_session(root, os.getcwd())
    if sid is None:
        sys.exit(L("nie znaleziono sesji dla bieżącego katalogu", "no session found for the current directory"))
    store = DataStore(root)
    if what == ["session"]:
        lines = session_summary(store, sid)
    else:
        key = store.find_session(sid)
        lines = project_summary(store, store.project_of[key])
    print("\n".join(lines))

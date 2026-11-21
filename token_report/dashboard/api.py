"""Data behind the dashboard's JSON API: transcripts loaded once, filtered, aggregated by the
same code as the reports and turned into plain JSON types.

`DataStore` keeps the calls in memory; every filter set is aggregated once and the result is
cached until `reload()`. The handlers in server.py only parse the request and call `endpoint()`.
"""
from __future__ import annotations

import collections
import datetime
import threading
from typing import Any, Callable, Dict, List, Mapping, NamedTuple, Optional, Sequence, Tuple

from .. import __version__
from ..classify import activity_name
from ..formatting import pct, side_name
from ..habits import Habit, habits, habits_json as _card_json
from ..i18n import L, get_lang
from ..naming import Namer
from ..periods import midnight
from ..pricing import TOKEN_TYPES, model_weight, type_name, unknown_models
from ..report_text import cause_name
from ..stats import (CAUSES, CTX_BUCKETS, FEW_CALLS, GAP_BUCKETS, LONG_CONTEXT, Bucket, Stats,
                     aggregate, cache_hit, ctx_growth, timeline_kind)
from ..tooltips import HELP
from ..tools_usage import ToolRow, TopResult, tool_totals, tool_usage, top_results
from ..transcripts import Call, SessionKey, SessionMeta, load
from ..waste import advice, bash_note, skills_note

FILTER_KEYS = ("from", "to", "project", "model")
TOP_FILES = 10  # re-read files listed by /api/cache
TOP_RESULTS = 20  # largest single tool results listed by /api/tools
TOP_LONG_SESSIONS = 15  # sessions with a long context listed by /api/context


class FilterError(ValueError):
    """an invalid query parameter: answered with 400 and this message"""


class Filters(NamedTuple):
    from_: Optional[datetime.date] = None
    to: Optional[datetime.date] = None
    project: Optional[str] = None
    model: Optional[str] = None


def _parse_date(name: str, value: str) -> datetime.date:
    try:
        return datetime.datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        raise FilterError(L(f"zła data w '{name}': '{value}' (użyj RRRR-MM-DD)",
                            f"invalid date in '{name}': '{value}' (use YYYY-MM-DD)")) from None


def _r(x: float, digits: int = 1) -> float:
    return round(float(x), digits)


def _bucket_json(key: str, name: str, b: Bucket, total: float) -> Dict[str, Any]:
    return {"key": key, "name": name, "weighted": _r(b.weighted), "raw": int(round(b.raw)),
            "calls": b.calls, "share": _r(pct(b.weighted, total), 2)}


def _ranked(buckets: Mapping[str, Bucket], total: float,
            name: Callable[[str], str] = str) -> List[Dict[str, Any]]:
    rows = sorted(buckets.items(), key=lambda kv: -kv[1].weighted)
    return [_bucket_json(k, name(k), b, total) for k, b in rows]


class DataStore:
    """Calls of the dashboard, loaded once (whole history or the last `days` days).
    All methods are safe to call from the server's threads."""

    def __init__(self, root: str, days: Optional[int] = None, private: bool = False) -> None:
        self.root, self.days, self.private = root, days, private
        self._lock = threading.RLock()  # re-entrant: an endpoint builder may call tools()
        self.reload()

    # ------------------------------------------------------------------ loading

    def reload(self) -> None:
        start = None
        if self.days:
            start = midnight(datetime.date.today() - datetime.timedelta(days=self.days - 1))
        calls, sessions = load(self.root, start, None)
        namer = Namer(self.private)
        # names are given in time order, so `project-1` is the same project on every filter
        project_of: Dict[SessionKey, str] = {}
        for call in calls:
            if call.session_key not in project_of:
                project_of[call.session_key] = namer.project(sessions.get(call.session_key),
                                                             call.session_key[0])
        with self._lock:
            self.calls: List[Call] = calls
            self.sessions: Dict[SessionKey, SessionMeta] = sessions
            self.namer = namer
            self.project_of = project_of
            self.loaded_at = datetime.datetime.now().astimezone()
            self._stats: Dict[Filters, Stats] = {}
            self._tools: Dict[Filters, Tuple[List[ToolRow], List[TopResult]]] = {}
            self._habits: Dict[Filters, List[Habit]] = {}
            self.models = collections.Counter(c.model for c in calls)
            self.projects = collections.Counter(project_of[c.session_key] for c in calls)

    # ------------------------------------------------------------------ filters

    def parse_filters(self, query: Mapping[str, Sequence[str]],
                      extra: Sequence[str] = ()) -> Filters:
        """query string (parse_qs) -> Filters; unknown keys or values raise FilterError"""
        for key in query:
            if key not in FILTER_KEYS and key not in extra:
                raise FilterError(L(f"nieznany parametr '{key}'", f"unknown parameter '{key}'"))
        values = {}
        for key in FILTER_KEYS:
            got = query.get(key) or []
            if len(got) > 1:
                raise FilterError(L(f"parametr '{key}' podany kilka razy",
                                    f"parameter '{key}' given more than once"))
            values[key] = got[0] if got and got[0] != "" else None
        d1 = _parse_date("from", values["from"]) if values["from"] else None
        d2 = _parse_date("to", values["to"]) if values["to"] else None
        if d1 and d2 and d1 > d2:
            raise FilterError(L(f"początek {d1} jest po końcu {d2}", f"start {d1} is after end {d2}"))
        with self._lock:
            projects, models = self.projects, self.models
        if values["project"] is not None and values["project"] not in projects:
            raise FilterError(L(f"nieznany projekt '{values['project']}'",
                                f"unknown project '{values['project']}'"))
        if values["model"] is not None and values["model"] not in models:
            raise FilterError(L(f"nieznany model '{values['model']}'",
                                f"unknown model '{values['model']}'"))
        return Filters(d1, d2, values["project"], values["model"])

    def select(self, f: Filters) -> List[Call]:
        """the calls matching the filters (dates are local calendar days, both ends included)"""
        with self._lock:
            calls, project_of = self.calls, self.project_of
        out = []
        for c in calls:
            if f.from_ or f.to:
                day = c.time.astimezone().date()
                if (f.from_ and day < f.from_) or (f.to and day > f.to):
                    continue
            if f.model is not None and c.model != f.model:
                continue
            if f.project is not None and project_of[c.session_key] != f.project:
                continue
            out.append(c)
        return out

    def stats(self, f: Filters) -> Stats:
        """aggregate() of the filtered calls, computed once per filter set and load"""
        with self._lock:
            cached = self._stats.get(f)
            if cached is not None:
                return cached
        calls = self.select(f)
        with self._lock:  # the Namer is shared and not thread-safe
            stats = self._stats.get(f)
            if stats is None:
                stats = aggregate(calls, self.sessions, self.namer)
                self._stats[f] = stats
            return stats

    def tools(self, f: Filters) -> Tuple[List[ToolRow], List[TopResult]]:
        """tool_usage() and top_results() of the filtered calls, cached like stats()"""
        with self._lock:
            cached = self._tools.get(f)
            if cached is not None:
                return cached
        calls = self.select(f)
        with self._lock:  # the Namer is shared and not thread-safe
            out = self._tools.get(f)
            if out is None:
                out = (tool_usage(calls, self.namer), top_results(calls, TOP_RESULTS, self.namer))
                self._tools[f] = out
            return out

    def habits(self, f: Filters) -> List[Habit]:
        """the habit card of the filtered calls, cached like stats()"""
        stats = self.stats(f)
        with self._lock:
            cached = self._habits.get(f)
            if cached is not None:
                return cached
        calls = self.select(f)
        with self._lock:  # the Namer is shared and not thread-safe
            out = self._habits.get(f)
            if out is None:
                out = habits(stats, calls, self.sessions, self.namer)
                self._habits[f] = out
            return out

    # ------------------------------------------------------------------ endpoints

    def meta(self) -> Dict[str, Any]:
        with self._lock:
            calls = self.calls
            first = calls[0].time.astimezone().date().isoformat() if calls else None
            last = calls[-1].time.astimezone().date().isoformat() if calls else None
            return {
                "version": __version__,
                "lang": get_lang(),
                "private": self.private,
                "days": self.days,
                "loaded_at": self.loaded_at.isoformat(timespec="seconds"),
                "n_calls": len(calls),
                "range": {"from": first, "to": last},
                "projects": [{"key": k, "name": k, "calls": n}
                             for k, n in self.projects.most_common()],
                "models": [{"key": k, "name": k, "calls": n}
                           for k, n in self.models.most_common()],
                "help": {k: L(pl, en) for k, (pl, en) in HELP.items()},  # texts of the "?" marks
            }

    def endpoint(self, name: str, query: Mapping[str, Sequence[str]]) -> Dict[str, Any]:
        """the JSON of /api/<name>; raises KeyError for an unknown name, FilterError for 400"""
        build = _ENDPOINTS[name]
        f = self.parse_filters(query)
        stats = self.stats(f)
        with self._lock:
            out = build(stats, self, f)
        out["filters"] = {"from": f.from_.isoformat() if f.from_ else None,
                          "to": f.to.isoformat() if f.to else None,
                          "project": f.project, "model": f.model}
        out["empty"] = stats.n_calls == 0
        return out


# --------------------------------------------------------------------------- serialization

def summary_json(stats: Stats) -> Dict[str, Any]:
    hit = cache_hit(stats.tokens)
    dates = [p.date for p in stats.by_day.values() if p.date]
    return {"calls": stats.n_calls, "weighted": _r(stats.weighted), "raw": stats.raw,
            "sessions": stats.n_sessions, "subagents": stats.n_subagents, "turns": stats.turns,
            "cache_hit": None if hit is None else _r(hit),
            "first_day": min(dates).isoformat() if dates else None,
            "last_day": max(dates).isoformat() if dates else None,
            "active_days": len(dates)}


def tokens_json(stats: Stats) -> List[Dict[str, Any]]:
    return [{"key": t, "name": type_name(t), "tokens": stats.tokens[t],
             "weighted": _r(stats.weighted_by_type[t]),
             "share": _r(pct(stats.weighted_by_type[t], stats.weighted), 2)}
            for t in TOKEN_TYPES]


def timeline_json(stats: Stats) -> Dict[str, Any]:
    kind = timeline_kind(stats)
    periods = []
    for label, p in stats.periods(kind):
        periods.append({"key": p.date.isoformat() if p.date else label, "label": label,
                        "weighted": _r(p.weighted), "raw": p.raw, "calls": p.calls,
                        "weighted_by_type": {t: _r(p.weighted_by_type[t]) for t in TOKEN_TYPES}})
    return {"kind": kind, "periods": periods}


def overview_json(stats: Stats, store: Optional[DataStore] = None,
                  f: Optional[Filters] = None) -> Dict[str, Any]:
    total = stats.weighted
    return {
        "summary": summary_json(stats),
        "tokens": tokens_json(stats),
        "timeline": timeline_json(stats),
        "activities": _ranked(stats.by_activity, total, activity_name),
        "models": [dict(row, weight=model_weight(row["key"])) for row in _ranked(stats.by_model, total)],
        "unknown_models": sorted(m for m in unknown_models() if m in stats.by_model),
        "projects": _ranked(stats.by_project, total),
        "sides": [dict(_bucket_json(k, side_name(k), b, total), avg_context=int(b.avg_context))
                  for k, b in sorted(stats.by_side.items())],
        "agent_types": [dict(row, avg_context=int(stats.by_agent_type[row["key"]].avg_context))
                        for row in _ranked(stats.by_agent_type, total)],
    }


def cache_json(stats: Stats, store: Optional[DataStore] = None,
               f: Optional[Filters] = None) -> Dict[str, Any]:
    rb, total = stats.rebuilds, stats.weighted
    project_of = store.project_of if store else {}
    top = []
    for e in rb.top:
        session_key = e.file_key[:2]
        top.append({"waste": _r(e.waste), "time": e.time.astimezone().isoformat(timespec="seconds"),
                    "session": session_key[1], "project": project_of.get(session_key, ""),
                    "subagent": e.file_key[2] is not None, "context": e.context,
                    "gap_minutes": _r(e.gap_minutes), "cause": e.cause,
                    "cause_name": cause_name(e.cause)})
    rr = stats.rereads
    hit = cache_hit(stats.tokens)
    return {
        "cache_hit": None if hit is None else _r(hit),
        "tokens": {t: stats.tokens[t] for t in TOKEN_TYPES},
        "rebuilds": {
            "count": rb.count, "waste": _r(rb.waste), "waste_pct": _r(pct(rb.waste, total), 2),
            "by_cause": [{"key": c, "name": cause_name(c), "count": rb.by_cause[c],
                          "waste": _r(rb.waste_by_cause[c])} for c in CAUSES],
            "by_gap": [{"key": label, "count": rb.by_gap[label]} for _, label in GAP_BUCKETS],
            "top": top,
            "sessions": len(rb.by_session),
        },
        "ttl_sessions": {k: stats.ttl_sessions[k] for k in ("5m", "1h", "mixed")},
        "rereads": {"reads": rr.reads, "repeats": rr.repeats,
                    "pct": _r(pct(rr.repeats, rr.reads)) if rr.reads else 0.0,
                    "files": [{"name": n, "count": k} for n, k in rr.files.most_common(TOP_FILES)]},
        "overhead": {"tokens": int(stats.overhead_tokens), "weighted": _r(stats.overhead_weighted),
                     "pct": _r(pct(stats.overhead_weighted, total), 2)},
    }


def context_json(stats: Stats, store: Optional[DataStore] = None,
                 f: Optional[Filters] = None) -> Dict[str, Any]:
    total = stats.weighted
    buckets = []
    for _, _, name in CTX_BUCKETS:
        b = stats.by_context[name]
        buckets.append({"key": name, "calls": b.calls, "weighted": _r(b.weighted),
                        "raw": int(round(b.raw)), "reading": _r(b.reading),
                        "avg_weighted": _r(b.weighted / b.calls) if b.calls else 0.0,
                        "share": _r(pct(b.weighted, total), 2)})
    lc = stats.long_context
    growth = ctx_growth(stats)
    long_w = stats.long_context_weighted()
    return {
        "few_calls": FEW_CALLS,
        "by_context": buckets,
        "long_buckets_weighted": _r(long_w),
        "long_buckets_pct": _r(pct(long_w, total), 2),
        "long_context": {"threshold": LONG_CONTEXT, "calls": lc.calls, "weighted": _r(lc.weighted),
                         "pct": _r(pct(lc.weighted, total), 2), "sessions": lc.sessions,
                         "uncompacted_sessions": lc.uncompacted_sessions},
        "ctx_growth": None if growth is None else {
            "bucket": growth[2], "avg_weighted": _r(growth[0]), "base_avg_weighted": _r(growth[1]),
            "ratio": _r(growth[0] / growth[1], 2) if growth[1] else None},
        "long_sessions": _long_sessions_json(stats, store),
    }


def _long_sessions_json(stats: Stats, store: Optional[DataStore]) -> List[Dict[str, Any]]:
    """sessions whose main conversation reached LONG_CONTEXT, the costliest of those calls first"""
    rows = sorted(((k, s) for k, s in stats.by_session.items() if s.long_calls),
                  key=lambda kv: -kv[1].long_weighted)[:TOP_LONG_SESSIONS]
    out = []
    for key, s in rows:
        meta = store.sessions.get(key) if store else None
        out.append({"session": key[1], "project": store.project_of.get(key, "") if store else "",
                    "topic": store.namer.topic(meta.topic if meta else None)[:120] if store else "",
                    "long_calls": s.long_calls, "long_weighted": _r(s.long_weighted),
                    "weighted": _r(s.weighted), "max_context": s.max_context,
                    "compactions": s.compactions})
    return out


def _tool_row_json(row: ToolRow, total: float) -> Dict[str, Any]:
    return {"key": row.key, "name": row.name, "activity": row.activity,
            "activity_name": activity_name(row.activity), "server": row.server,
            "uses": row.uses, "sessions": row.sessions, "results": row.results,
            "tokens": row.tokens, "median": _r(row.median), "max": row.max,
            "weighted": _r(row.weighted), "share": _r(pct(row.weighted, total), 2),
            "result_cost": _r(row.result_cost),
            "details": [{"name": k, "uses": n}
                        for k, n in sorted(row.details.items(), key=lambda kv: (-kv[1], kv[0]))]}


def tools_json(stats: Stats, store: DataStore, f: Optional[Filters] = None) -> Dict[str, Any]:
    rows, top = store.tools(f or Filters())
    total = stats.weighted
    totals = tool_totals(rows)
    return {
        "total_weighted": _r(total),
        "tools": [_tool_row_json(r, total) for r in rows],
        "totals": {"uses": totals["uses"], "results": totals["results"],
                   "tokens": totals["tokens"], "result_cost": _r(totals["result_cost"]),
                   "weighted": _r(totals["weighted"]),
                   "share": _r(pct(totals["weighted"], total), 2)},
        "top": [{"tool": t.tool, "name": t.name, "session": t.call.session_key[1],
                 "project": store.project_of.get(t.call.session_key, ""),
                 "subagent": t.call.is_subagent,
                 "time": t.call.time.astimezone().isoformat(timespec="seconds"),
                 "tokens": t.tokens, "result_cost": _r(t.result_cost),
                 "input": t.input, "hidden": t.hidden} for t in top],
        "bash": bash_json(stats),
        "skills": skills_json(stats, store),
    }


def bash_json(stats: Stats) -> Dict[str, Any]:
    """Bash noise: long results of commands that did nothing to cut their output (as in the report)"""
    w = stats.waste
    return {"results": w.bash_results, "tokens": w.bash_tokens, "noisy_tokens": w.noisy_tokens,
            "noisy_weighted": _r(w.noisy_weighted),
            "noisy_pct": _r(pct(w.noisy_weighted, stats.weighted), 2),
            "families": [{"name": f.name, "runs": f.runs, "noisy": f.noisy, "unlimited": f.unlimited,
                          "tokens": f.tokens, "weighted": _r(f.weighted), "biggest": f.biggest,
                          "advice": advice(f.name),
                          # the command itself can name files of the project
                          "example": "" if stats.hotspots_hidden else f.example.replace("\n", " ")[:160]}
                         for f in w.families],
            "note": bash_note()}


def skills_json(stats: Stats, store: DataStore) -> Dict[str, Any]:
    sk = stats.waste.skills
    name = store.namer.skill
    unused = sk.unused()
    return {"conversations": sk.conversations, "available": len(sk.available),
            "listing_tokens": sk.listing_tokens(), "unused_count": len(unused),
            "unused_tokens": sk.unused_tokens(),
            "used": [{"name": name(r.name), "uses": r.uses, "tokens": r.tokens}
                     for r in sk.used_rows()],
            "unused": [{"name": name(r.name), "named_in": r.named_in, "tokens": r.tokens}
                       for r in unused],
            "note": skills_note()}


def habits_json(stats: Stats, store: DataStore, f: Optional[Filters] = None) -> Dict[str, Any]:
    return _card_json(store.habits(f or Filters()), stats.weighted)


_ENDPOINTS: Dict[str, Callable[[Stats, DataStore, Filters], Dict[str, Any]]] = {
    "overview": overview_json,
    "cache": cache_json,
    "context": context_json,
    "tools": tools_json,
    "habits": habits_json,
}
ENDPOINTS: Tuple[str, ...] = tuple(_ENDPOINTS)

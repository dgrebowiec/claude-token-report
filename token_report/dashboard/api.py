"""Data behind the dashboard's JSON API: transcripts loaded once, filtered, aggregated by the
same code as the reports and turned into plain JSON types.

`DataStore` keeps the calls in memory; every filter set is aggregated once and the result is
cached until `reload()`. The handlers in server.py only parse the request and call `endpoint()`.
"""
from __future__ import annotations

import collections
import dataclasses
import datetime
import os
import re
import statistics
import threading
from typing import Any, Callable, Container, Dict, List, Mapping, NamedTuple, Optional, Sequence, Tuple

from .. import __version__
from . import trends as _trends
from ..definitions import KINDS, definition
from ..agents_usage import AgentRun, SkillCost, SkillEvent, SkillUse, agent_runs, skill_usage
from ..classify import activity_name
from ..formatting import pct, side_name
from ..habits import Habit, habits, habits_json as _card_json
from ..i18n import L, get_lang
from ..naming import Namer
from ..periods import local_day, midnight
from ..pricing import TOKEN_TYPES, approx_models, long_prompt_weight, model_weight, type_name, unknown_models
from ..report_text import cause_name
from ..session_detail import SessionDetail, effort_name, session_detail, ultracode_text
from ..stats import (CAUSES, CTX_BUCKETS, FEW_CALLS, LONG_CONTEXT, Bucket, Period, Stats, TTL_PAST, TTL_WITHIN,
                     _in_span, aggregate, cache_hit, cache_write_share, ctx_growth, day_range, filled_periods, iter_rebuilds, rate_compactions,
                     rewritten_tokens,
                     rebuild_cause, ttl_kind_main, ttl_kind_sub, MAX_TIMELINE_DAYS)
from ..tips import avoidable_waste
from ..tooltips import HELP
from ..tools_usage import (ToolRow, TopResult, describe_input, iter_tool_shares, tool_key,
                           tool_totals, tool_usage, top_results)
from ..transcripts import REQUEST_KINDS, Call, SessionKey, SessionMeta, load
from ..waste import CHARS_PER_TOKEN, advice, bash_note, iter_tool_results, skills_note
from .. import work as _work

FILTER_KEYS = ("from", "to", "project", "model")
TOP_FILES = 10  # re-read files listed by /api/cache
TOP_RESULTS = 20  # largest single tool results listed by /api/tools
TOP_AGENT_RUNS = 1000  # single subagent runs listed by /api/agents, the costliest first
TOP_SKILL_SESSIONS = 100  # sessions listed for one skill by /api/agents, the costliest first
TOP_LONG_SESSIONS = 15  # sessions with a long context listed by /api/context
SESSION_TOP_RESULTS = 10  # largest tool results of one session
SESSION_SORTS = ("start", "duration", "active", "calls", "weighted", "sub_pct", "max_context", "compactions",
                 "rebuilds", "rebuild_waste", "prompts", "project", "topic", "raw", "ratio")
SESSION_PARAMS = ("sort", "dir", "offset", "limit", "q")
SESSION_DETAIL_PARAMS = ("calls",)  # calls=a-b: only those calls (0-based indexes of the timeline)
SESSION_LIMIT, SESSION_MAX_LIMIT = 50, 500
PROMPT_CHARS = 300  # a user request shown on the session timeline is cut to this length
ACTIVE_GAP = datetime.timedelta(minutes=5)  # shorter gaps between calls count as active time


def active_minutes(times: Sequence[datetime.datetime]) -> float:
    """minutes of active work: the sum of the gaps shorter than ACTIVE_GAP between
    consecutive calls (longer gaps are breaks)"""
    ts = sorted(times)
    total = sum(((b - a) for a, b in zip(ts, ts[1:]) if b - a < ACTIVE_GAP), datetime.timedelta())
    return _r(total.total_seconds() / 60)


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


def _sides_json(stats: Stats) -> List[Dict[str, Any]]:
    """main conversation / subagents"""
    total = stats.weighted
    return [dict(_bucket_json(k, side_name(k), b, total), avg_context=int(b.avg_context))
            for k, b in sorted(stats.by_side.items())]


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
        self.load_start = start.date() if start else None
        namer = Namer(self.private)
        # names are given in time order, so `project-1` is the same project on every filter
        project_of: Dict[SessionKey, str] = {}
        by_session: Dict[SessionKey, List[Call]] = collections.defaultdict(list)
        for call in calls:
            if call.session_key not in project_of:
                project_of[call.session_key] = namer.project(sessions.get(call.session_key),
                                                             call.session_key[0])
            by_session[call.session_key].append(call)
        with self._lock:
            self.calls: List[Call] = calls
            self.sessions: Dict[SessionKey, SessionMeta] = sessions
            self.namer = namer
            self.project_of = project_of
            self.by_session: Dict[SessionKey, List[Call]] = dict(by_session)  # in time order
            self.loaded_at = datetime.datetime.now().astimezone()
            # the cached answers hold texts, so each language has its own set (see _cache())
            self._caches: Dict[str, Dict[str, Dict[Any, Any]]] = {}
            # cards of finished weeks survive a reload: their calls do not change any more
            self._weeks_by_lang: Dict[str, Dict[tuple, _trends.WeekCard]] = getattr(
                self, "_weeks_by_lang", {})
            self.models = collections.Counter(c.model for c in calls)
            self.projects = collections.Counter(project_of[c.session_key] for c in calls)

    def _cache(self, name: str) -> Dict[Any, Any]:
        """the cache `name` of the current language (i18n.get_lang() of this thread)"""
        with self._lock:
            return self._caches.setdefault(get_lang(), {}).setdefault(name, {})

    # stats, tools, ...: answers per filter set; session_json per (session, calls range);
    # trends per (filters, split); series per (name, filters); work per (filters, split, today)
    _stats = property(lambda self: self._cache("stats"))
    _tools = property(lambda self: self._cache("tools"))
    _agents = property(lambda self: self._cache("agents"))
    _habits = property(lambda self: self._cache("habits"))
    _session_rows = property(lambda self: self._cache("session_rows"))
    _session_json = property(lambda self: self._cache("session_json"))
    _trends = property(lambda self: self._cache("trends"))
    _series = property(lambda self: self._cache("series"))
    _work = property(lambda self: self._cache("work"))

    @property
    def _weeks(self) -> Dict[tuple, "_trends.WeekCard"]:
        with self._lock:
            return self._weeks_by_lang.setdefault(get_lang(), {})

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
                day = local_day(c.time)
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
                stats = aggregate(calls, self.sessions, self.namer, span=(f.from_, f.to))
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
                out = (tool_usage(calls, self.namer, self.sessions),
                       top_results(calls, TOP_RESULTS, self.namer, self.sessions))
                self._tools[f] = out
            return out

    def agents(self, f: Filters) -> Tuple[List[AgentRun], List[SkillUse], List[SkillEvent]]:
        """agent_runs() and skill_usage() of the filtered calls, cached like stats()"""
        with self._lock:
            cached = self._agents.get(f)
            if cached is not None:
                return cached
        calls = self.select(f)
        with self._lock:  # the Namer is shared and not thread-safe
            out = self._agents.get(f)
            if out is None:
                runs = agent_runs(calls, self.namer)
                out = (runs, *skill_usage(calls, self.sessions, self.namer, (f.from_, f.to), runs))
                self._agents[f] = out
            return out

    def definition(self, query: Mapping[str, Sequence[str]]) -> Dict[str, Any]:
        """the JSON of /api/definition?kind=skill|agent&name=…: the full text of one skill or agent.
        KeyError for a name that is not in the transcripts and always with --private; `text` is
        null when the text is nowhere on this computer (a built-in skill or agent)"""
        unknown = set(query) - {"kind", "name"}
        kind, name = _one(query, "kind"), _one(query, "name")
        if unknown or kind not in KINDS or not name:
            raise FilterError(L("podaj kind=skill albo kind=agent oraz name", "give kind=skill or kind=agent, and name"))
        with self._lock:
            sessions = dict(self.sessions)
        if self.private or not any((kind, name) in m.descriptions or
                                   (kind == "skill" and any(x.folder == name for x in m.skill_loads))
                                   for m in sessions.values()):
            raise KeyError(name)
        found = definition(kind, name, sessions, os.path.dirname(os.path.abspath(self.root)))
        if found is None:
            return {"kind": kind, "name": name, "text": None}
        home = os.path.expanduser("~")
        path = "~" + found.path[len(home):] if found.path.startswith(home + os.sep) else found.path
        return {"kind": kind, "name": name, "text": found.text, "source": found.source, "path": path,
                "time": _iso(found.time) if found.time else None, "cut": found.cut,
                "tokens": int(len(found.text) / CHARS_PER_TOKEN)}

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
                out = habits(stats, calls, self.sessions, self.namer, by_model=f.model is not None)
                self._habits[f] = out
            return out

    def series(self, name: str, f: Filters,
               build: Callable[[Stats, List[Call], Optional[Tuple[datetime.date, datetime.date]]],
                               Dict[str, Any]]) -> Dict[str, Any]:
        """the time series `name` of a view, build(stats, calls, period span) computed once per
        filter set (the span marks the partial weeks, as on the overview timeline)"""
        stats = self.stats(f)
        with self._lock:
            cached = self._series.get((name, f))
            if cached is not None:
                return cached
        calls = self.select(f)
        span = self.period_span(f)
        with self._lock:
            out = self._series.get((name, f))
            if out is None:
                out = self._series[(name, f)] = build(stats, calls, span)
            return out

    # ------------------------------------------------------------------ sessions

    def session_rows(self, f: Filters) -> List[Dict[str, Any]]:
        """one row per session with calls in the filters (numbers of those calls), cached"""
        stats = self.stats(f)
        with self._lock:
            cached = self._session_rows.get(f)
            if cached is not None:
                return cached
        times: Dict[SessionKey, List[datetime.datetime]] = collections.defaultdict(list)
        for c in self.select(f):
            times[c.session_key].append(c.time)
        with self._lock:
            rows = []
            for key, s in stats.by_session.items():
                meta = self.sessions.get(key)
                ts = times[key]
                first, end = min(ts), max(ts)
                # the real start of the session, also when it began before the date filter
                start = min(meta.first_calls.values()) if meta and meta.first_calls else None
                stored = self.by_session.get(key)
                if stored and (start is None or stored[0].time < start):
                    start = stored[0].time
                start = min(start, first) if start else first
                rb = stats.rebuilds.by_session.get(key)
                rows.append({
                    "session": key[1], "project": self.project_of.get(key, ""),
                    "topic": self.namer.topic(meta.topic if meta else None)[:160],
                    "start": start.astimezone().isoformat(timespec="seconds"),
                    "end": end.astimezone().isoformat(timespec="seconds"),
                    # the span of the calls in the filters (first -> last) and its active part
                    "duration": _r((end - first).total_seconds() / 60),
                    "active": active_minutes(ts),
                    "continued": bool(f.from_ and local_day(start) < f.from_),
                    "calls": s.calls, "weighted": _r(s.weighted), "raw": int(round(s.raw)),
                    "ratio": _r(s.weighted / s.raw, 4) if s.raw > 0 else 0.0,
                    "sub_pct": _r(pct(s.subagent_weighted, s.weighted)),
                    "max_context": s.max_context, "compactions": s.compactions,
                    "prompts": sum(1 for p in meta.prompts if p.kind in REQUEST_KINDS
                                   and _in_span(p.time, (f.from_, f.to))) if meta else 0,
                    "rebuilds": rb.count if rb else 0,
                    "rebuild_waste": _r(rb.waste) if rb else 0.0,
                    "ttl": ttl_kind_main(s), "ttl_sub": ttl_kind_sub(s)})
            self._session_rows[f] = rows
            return rows

    def sessions_list(self, query: Mapping[str, Sequence[str]]) -> Dict[str, Any]:
        """the JSON of /api/sessions: filtered, searched, sorted and paged on the server"""
        f = self.parse_filters(query, SESSION_PARAMS)
        sort = _one(query, "sort") or "weighted"
        if sort not in SESSION_SORTS:
            raise FilterError(L(f"nie można sortować po '{sort}'", f"cannot sort by '{sort}'"))
        direction = _one(query, "dir") or ("asc" if sort in ("project", "topic") else "desc")
        if direction not in ("asc", "desc"):
            raise FilterError(L(f"zły kierunek '{direction}' (asc albo desc)",
                                f"invalid direction '{direction}' (asc or desc)"))
        offset = _int_param(query, "offset", 0, 0, 10 ** 9)
        limit = _int_param(query, "limit", SESSION_LIMIT, 1, SESSION_MAX_LIMIT)
        search = (_one(query, "q") or "").strip().lower()
        rows = self.session_rows(f)
        if search:
            # in --private the topics are hidden: only the session id can be searched
            rows = [r for r in rows if r["session"].lower().startswith(search)
                    or (not self.private and search in r["topic"].lower())]
        key = (lambda r: r[sort].lower()) if sort in ("project", "topic") else (lambda r: r[sort])
        rows = sorted(rows, key=lambda r: r["start"], reverse=True)  # ties: the newest first
        rows.sort(key=key, reverse=direction == "desc")
        stats = self.stats(f)
        all_rows = self.session_rows(f)  # the series ignores the search: it shows the period
        series = self.series("sessions", f, lambda st, _, span: sessions_series(st, all_rows, span))
        return {"total": len(rows), "offset": offset, "limit": limit, "sort": sort, "dir": direction,
                "q": search, "searchable": not self.private, "total_weighted": _r(stats.weighted),
                "rows": rows[offset:offset + limit], "series": series,
                "points": [[r["session"], r["start"], r["weighted"], r["ratio"], r["prompts"], r["topic"]]
                           for r in all_rows if r["weighted"] > 0],
                "filters": _filters_json(f), "empty": stats.n_calls == 0}

    def find_session(self, ident: str) -> Optional[SessionKey]:
        """the session whose id equals ident or starts with it (prefix of >= 6 chars), like find_session() of
        transcripts.py; among equally good matches the one with the latest call"""
        ident = ident.lower().strip()
        if not ident:
            return None
        best, best_score = None, (0, None)
        with self._lock:
            items = list(self.by_session.items())
        for key, calls in items:
            sid = key[1].lower()
            if ident in ("latest", "last"):
                score = 1
            elif sid == ident:
                score = 3
            elif len(ident) >= 6 and sid.startswith(ident):
                score = 2
            else:
                continue
            rank = (score, calls[-1].time)
            if best is None or rank > best_score:
                best, best_score = key, rank
        return best

    def session(self, ident: str, query: Mapping[str, Sequence[str]]) -> Dict[str, Any]:
        """the JSON of /api/session/<id>: the whole session, whatever the filters (they are only
        checked, so a link from a filtered view works); KeyError when no session matches.
        `calls=a-b` narrows everything but the filters to the calls a..b (0-based, both ends
        included; b past the end is cut): numbers, tables and requests of that part, with `i`
        still the index in the whole session."""
        self.parse_filters(query, SESSION_DETAIL_PARAMS)
        key = self.find_session(ident)
        if key is None:
            raise KeyError(ident)
        with self._lock:
            n = len(self.by_session[key])
        rng = _calls_param(query, n)
        with self._lock:
            cached = self._session_json.get((key, rng))
            if cached is not None:
                return cached
            calls = self.by_session[key]
            meta = self.sessions.get(key)
            if rng is not None:
                calls, meta = _slice_session(calls, meta, rng)
            # the Namer is shared and not thread-safe: everything that names things runs locked
            detail = session_detail(key, calls, meta, self.namer)
            # only this session, with the meta cut to the narrowed calls (requests, compactions)
            part = {key: meta} if meta else {}
            stats = aggregate(calls, part, self.namer)
            # one conversation: the minimum number of conversations does not apply
            card = habits(stats, calls, part, self.namer, min_sample=False)
            out = session_json(detail, calls, meta, self, stats, card,
                               rng[0] if rng else 0, self.sessions.get(key))
            if rng is not None:
                out["range"] = {"from": rng[0], "to": rng[1], "n": n}
            self._session_json[(key, rng)] = out
            return out

    # ------------------------------------------------------------------ trend

    def trends(self, query: Mapping[str, Sequence[str]]) -> Dict[str, Any]:
        """the JSON of /api/trends: the habit card of every week in the filters (see trends.py);
        finished weeks are cached across reloads, the answer per filter set until reload()"""
        f = self.parse_filters(query, extra=("split",))
        raw = _one(query, "split")
        split = _parse_date("split", raw) if raw else None
        with self._lock:
            cached = self._trends.get((f, split))
            if cached is not None:
                return cached
        weeks = _trends.split_weeks(self.select(f))
        this_week = datetime.date.today() - datetime.timedelta(days=datetime.date.today().weekday())
        with self._lock:  # the Namer is shared and not thread-safe
            cards = []
            for monday, calls in weeks.items():
                cards.append((monday, self._week_card(f, monday, calls, monday < this_week)))
            span = self.period_span(f)
            coverage = _trends.partial_weeks(weeks, *span) if span else _trends.partial_weeks(weeks)
            # partial weeks (the first, the current) would skew a comparison: only full weeks
            windows = _trends.compare_windows([m for m in weeks if not coverage[m][1]], split)
            earlier = recent = None
            if windows:
                earlier, recent = (
                    _trends.card_of([c for m in ms for c in weeks[m]], self.sessions, self.namer,
                                    (min(ms), max(ms) + datetime.timedelta(days=6)),
                                    by_model=f.model is not None)
                    for ms in windows)
            out = _trends.trends_json(cards, earlier, recent, windows, coverage, split)
            out["filters"] = _filters_json(f)
            out["empty"] = not any(weeks.values())
            self._trends[(f, split)] = out
            return out

    def period_span(self, f: Filters) -> Optional[Tuple[datetime.date, datetime.date]]:
        """the days the period covers: from the filter's start (not before the first call of the
        store) to its end (not after today); None for an empty store"""
        with self._lock:
            data_start = self.load_start or (local_day(self.calls[0].time) if self.calls else None)
        if data_start is None:
            return None
        today = datetime.date.today()
        return max(f.from_ or data_start, data_start), min(f.to or today, today)

    def _week_card(self, f: Filters, monday: datetime.date, calls: List[Call],
                   finished: bool) -> "_trends.WeekCard":
        if not calls:
            return _trends.WeekCard(0, 0.0, None, {}, [])
        sunday = monday + datetime.timedelta(days=6)
        first = max(d for d in (f.from_, self.load_start, monday) if d is not None)
        last = min(f.to, sunday) if f.to else sunday
        # the same week cut differently by the filters is a different card
        key = (monday, first, last, f.project, f.model)
        card = self._weeks.get(key)
        if card is None:
            card = _trends.card_of(calls, self.sessions, self.namer, (monday, sunday),
                                   by_model=f.model is not None)
            if finished:
                self._weeks[key] = card
        return card

    # ------------------------------------------------------------------ work

    def work(self, query: Mapping[str, Sequence[str]]) -> Dict[str, Any]:
        """the JSON of /api/work: work done for the tokens, over time and before / after `split`
        (a date; without it the period is cut in half), cached per filter set and split"""
        f = self.parse_filters(query, extra=("split",))
        raw = _one(query, "split")
        split = _parse_date("split", raw) if raw else None
        return self.work_of(f, split)

    def work_of(self, f: Filters, split: Optional[datetime.date] = None) -> Dict[str, Any]:
        stats = self.stats(f)
        with self._lock:
            key = (f, split, datetime.date.today())  # today's day is cut off, so the day is a key
            cached = self._work.get(key)
            if cached is not None:
                return cached
            sessions, first = self.sessions, local_day(self.calls[0].time) if self.calls else None
        calls = self.select(f)
        out = work_json(stats, calls, sessions, f, split, first, self.period_span(f))
        out["filters"] = _filters_json(f)
        out["empty"] = stats.n_calls == 0
        with self._lock:
            self._work[key] = out
        return out

    # ------------------------------------------------------------------ endpoints

    def meta(self) -> Dict[str, Any]:
        with self._lock:
            calls = self.calls
            first = local_day(calls[0].time).isoformat() if calls else None
            last = local_day(calls[-1].time).isoformat() if calls else None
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
        out["filters"] = _filters_json(f)
        out["empty"] = stats.n_calls == 0
        return out


def _calls_param(query: Mapping[str, Sequence[str]], n: int) -> Optional[Tuple[int, int]]:
    """`calls=a-b` -> (a, b) cut to the n calls of the session; None for the whole session"""
    value = _one(query, "calls")
    if value is None:
        return None
    m = re.fullmatch(r"(\d{1,9})-(\d{1,9})", value)
    if not m or int(m.group(1)) > int(m.group(2)) or int(m.group(1)) >= n:
        raise FilterError(L(f"'calls' musi mieć postać a-b w granicach 0-{n - 1}",
                            f"'calls' must look like a-b within 0-{n - 1}"))
    a, b = int(m.group(1)), min(int(m.group(2)), n - 1)
    return None if (a, b) == (0, n - 1) else (a, b)


def _slice_session(calls: List[Call], meta: Optional[SessionMeta],
                   rng: Tuple[int, int]) -> Tuple[List[Call], Optional[SessionMeta]]:
    """the calls a..b and the session meta with only the requests, compactions and ultracode
    switches that belong to them (a request belongs to the first call at or after it)"""
    a, b = rng
    part = calls[a:b + 1]
    if meta is None:
        return part, None
    lo = calls[a - 1].time if a > 0 else None
    hi = calls[b].time if b < len(calls) - 1 else None

    def inside(t: datetime.datetime) -> bool:
        return (lo is None or t > lo) and (hi is None or t <= hi)

    return part, dataclasses.replace(
        meta, prompts=[p for p in meta.prompts if inside(p.time)],
        compactions=[c for c in meta.compactions if inside(c[0])],
        ultracode=[t for t in meta.ultracode if inside(t)])


def _filters_json(f: Filters) -> Dict[str, Any]:
    return {"from": f.from_.isoformat() if f.from_ else None,
            "to": f.to.isoformat() if f.to else None, "project": f.project, "model": f.model}


def _one(query: Mapping[str, Sequence[str]], name: str) -> Optional[str]:
    got = query.get(name) or []
    if len(got) > 1:
        raise FilterError(L(f"parametr '{name}' podany kilka razy",
                            f"parameter '{name}' given more than once"))
    return got[0] if got and got[0] != "" else None


def _int_param(query: Mapping[str, Sequence[str]], name: str, default: int, lo: int,
               hi: int) -> int:
    value = _one(query, name)
    if value is None:
        return default
    try:
        n = int(value)
    except ValueError:
        n = lo - 1
    if not lo <= n <= hi:
        raise FilterError(L(f"'{name}' musi być liczbą od {lo} do {hi}",
                            f"'{name}' must be a number from {lo} to {hi}"))
    return n


# --------------------------------------------------------------------------- serialization

def summary_json(stats: Stats) -> Dict[str, Any]:
    hit = cache_hit(stats.tokens)
    dates = [p.date for p in stats.by_day.values() if p.date]
    return {"calls": stats.n_calls, "weighted": _r(stats.weighted), "raw": stats.raw,
            "sessions": stats.n_sessions, "subagents": stats.n_subagents, "turns": stats.turns,
            "cache_hit": None if hit is None else _r(hit),
            "cache_write_share": _r(cache_write_share(stats)),
            "first_day": min(dates).isoformat() if dates else None,
            "last_day": max(dates).isoformat() if dates else None,
            "active_days": len(dates)}


def tokens_json(stats: Stats) -> List[Dict[str, Any]]:
    return [{"key": t, "name": type_name(t), "tokens": stats.tokens[t],
             "weighted": _r(stats.weighted_by_type[t]),
             "share": _r(pct(stats.weighted_by_type[t], stats.weighted), 2)}
            for t in TOKEN_TYPES]


def week_coverage(stats: Stats, periods: Sequence[Period],
                  span: Optional[Tuple[datetime.date, datetime.date]] = None) -> List[Dict[str, Any]]:
    """for each week of the timeline: the days with data in it and whether it is partial (the
    period `span` starts or ends inside it; without a span, the data does), so a short week is
    not read as a drop; a week wholly outside the span (empty, before the data begins) is not"""
    days = [p.date for _, p in stats.periods("day") if p.date]
    if not days:
        return [{"days": 0, "partial": False} for _ in periods]
    first, last = span or (min(days), max(days))
    active: Dict[datetime.date, int] = collections.Counter(d - datetime.timedelta(days=d.weekday()) for d in days)
    week = datetime.timedelta(days=6)
    return [{"days": active[p.date],
             "partial": bool(p.date and p.date <= last and p.date + week >= first
                             and (p.date < first or p.date + week > last))}
            for p in periods]


def dashboard_kind(stats: Stats, clip: Optional[Tuple[datetime.date, datetime.date]] = None) -> str:
    """day or week, by the length of the whole period (not the days that have data), clipped
    to the data of the store and today"""
    rng = day_range(stats, clip)
    return "week" if rng and (rng[1] - rng[0]).days + 1 > MAX_TIMELINE_DAYS else "day"


def timeline_json(stats: Stats, span: Optional[Tuple[datetime.date, datetime.date]] = None
                  ) -> Dict[str, Any]:
    kind = dashboard_kind(stats, span)
    periods = []
    shown = filled_periods(stats, kind, span)
    cover = week_coverage(stats, [p for _, p in shown], span) if kind == "week" else None
    for i, (label, p) in enumerate(shown):
        periods.append({"key": p.date.isoformat() if p.date else label, "label": label,
                        **({"days": cover[i]["days"], "partial": cover[i]["partial"]} if cover else {}),
                        "weighted": _r(p.weighted), "raw": p.raw, "calls": p.calls,
                        "weighted_by_type": {t: _r(p.weighted_by_type[t]) for t in TOKEN_TYPES},
                        "raw_by_type": {t: p.tokens[t] for t in TOKEN_TYPES}})
    return {"kind": kind, "periods": periods}


# --------------------------------------------------------------------------- series over time

TOP_SERIES = 5  # tools / models / projects drawn one by one in a series, the rest is "other"


class Axis:
    """the days or weeks of the overview timeline (dashboard_kind), shared by every view's series"""

    def __init__(self, stats: Stats, span: Optional[Tuple[datetime.date, datetime.date]] = None) -> None:
        self.kind = dashboard_kind(stats, span)
        periods = filled_periods(stats, self.kind, span)
        self.labels = [label for label, _ in periods]
        self.periods = [p for _, p in periods]
        self.dates = [p.date for p in self.periods]
        self._index = {d: i for i, d in enumerate(self.dates)}
        # weeks: how many days have data and which weeks are partial (empty lists by day); the
        # period span (DataStore.period_span) decides, as on the overview timeline
        cover = week_coverage(stats, self.periods, span) if self.kind == "week" else []
        self.days = [c["days"] for c in cover]
        self.partial = [c["partial"] for c in cover]

    def __len__(self) -> int:
        return len(self.dates)

    def index(self, t: datetime.datetime) -> int:
        """the bucket of a moment (local calendar day, or its Monday by week)"""
        d = local_day(t)
        if self.kind == "week":
            d -= datetime.timedelta(days=d.weekday())
        return self._index[d]

    def zeros(self) -> List[float]:
        return [0.0] * len(self.dates)

    def json(self, **values: Any) -> Dict[str, Any]:
        out: Dict[str, Any] = {"kind": self.kind,
                               "keys": [d.isoformat() if d else "" for d in self.dates],
                               "labels": self.labels}
        if self.kind == "week":
            out["days"], out["partial"] = self.days, self.partial
        out.update(values)
        return out


def _rounded(values: Sequence[Optional[float]], digits: int = 1) -> List[Optional[float]]:
    return [None if v is None else _r(v, digits) for v in values]


def _top_series(axis: Axis, sums: Mapping[str, List[float]], order: Sequence[str],
                name: Callable[[str], str] = str,
                raw: Optional[Mapping[str, List[float]]] = None) -> List[Dict[str, Any]]:
    """one series per key of the first TOP_SERIES of `order`, the other keys summed as "other";
    with `raw` (raw tokens of the same keys) every series also carries its raw values"""
    head = [k for k in order if k in sums][:TOP_SERIES]

    def rest_of(by_key: Mapping[str, List[float]]) -> List[float]:
        rest = axis.zeros()
        for k, values in by_key.items():
            if k not in head:
                rest = [a + b for a, b in zip(rest, values)]
        return rest

    def line(key: str, label: str, values: List[float], raws: Optional[List[float]]) -> Dict[str, Any]:
        out = {"key": key, "name": label, "values": _rounded(values)}
        return out if raws is None else dict(out, raw=_rounded(raws, 0))

    out = [line(k, name(k), sums[k], raw[k] if raw else None) for k in head]
    rest = rest_of(sums)
    if any(rest):
        out.append(line("", L("inne", "other"), rest, rest_of(raw) if raw else None))
    return out


def cache_series(stats: Stats, calls: List[Call], span: Optional[Tuple[datetime.date, datetime.date]] = None) -> Dict[str, Any]:
    """cache hit (% of the context) and the extra of cache rewrites per day / week"""
    axis = Axis(stats, span)
    waste, count, rewritten = axis.zeros(), [0] * len(axis), axis.zeros()
    for call, prev, _, extra, _ in iter_rebuilds(calls):
        i = axis.index(call.time)
        waste[i] += extra
        count[i] += 1
        rewritten[i] += rewritten_tokens(call, prev)
    hit = [cache_hit(p.tokens) for p in axis.periods]
    return axis.json(hit=_rounded(hit), rebuilds=count, waste=_rounded(waste), rewritten=_rounded(rewritten, 0),
                     waste_pct=_rounded([pct(w, p.weighted) for w, p in zip(waste, axis.periods)], 2))


def context_series(stats: Stats, calls: List[Call], span: Optional[Tuple[datetime.date, datetime.date]] = None) -> Dict[str, Any]:
    """average and largest context and the average cost of a call, all of the main conversation"""
    axis = Axis(stats, span)
    ctx_sum, ctx_n, ctx_max = axis.zeros(), [0] * len(axis), [0] * len(axis)
    w_sum, r_sum = axis.zeros(), axis.zeros()
    for c in calls:
        if c.is_subagent:
            continue
        i = axis.index(c.time)
        ctx_sum[i] += c.context
        ctx_n[i] += 1
        ctx_max[i] = max(ctx_max[i], c.context)
        w_sum[i] += c.weighted
        r_sum[i] += c.raw
    return axis.json(
        avg_context=[int(round(s / n)) if n else None for s, n in zip(ctx_sum, ctx_n)],
        max_context=[m if n else None for m, n in zip(ctx_max, ctx_n)],
        avg_weighted=_rounded([s / n if n else None for s, n in zip(w_sum, ctx_n)]),
        avg_raw=_rounded([s / n if n else None for s, n in zip(r_sum, ctx_n)], 0))


def tools_series(stats: Stats, calls: List[Call], rows: Sequence[ToolRow],
                 namer: Optional[Namer] = None, span: Optional[Tuple[datetime.date, datetime.date]] = None) -> Dict[str, Any]:
    """weighted tokens of the largest tools (by weighted tokens) and the result tokens"""
    axis = Axis(stats, span)
    sums: Dict[str, List[float]] = {}
    raws: Dict[str, List[float]] = {}
    names = {r.key: r.name for r in rows}
    results = [0] * len(axis)
    for res, share in iter_tool_shares(calls):
        i = axis.index(res.call.time)
        key = tool_key(res.name, namer)[0]
        sums.setdefault(key, axis.zeros())[i] += res.call.weighted * share
        raws.setdefault(key, axis.zeros())[i] += res.call.raw * share
        if res.tokens is not None:
            results[i] += res.tokens
    order = [r.key for r in sorted(rows, key=lambda r: (-r.weighted, r.key))]
    return axis.json(tools=_top_series(axis, sums, order, lambda k: names.get(k, k), raws),
                     result_tokens=results)


def models_series(stats: Stats, calls: List[Call], project_of: Mapping[SessionKey, str],
                  span: Optional[Tuple[datetime.date, datetime.date]] = None) -> Dict[str, Any]:
    """weighted tokens by model and by project (the largest ones, the rest as "other")"""
    axis = Axis(stats, span)
    models: Dict[str, List[float]] = {}
    projects: Dict[str, List[float]] = {}
    models_raw: Dict[str, List[float]] = {}
    projects_raw: Dict[str, List[float]] = {}
    for c in calls:
        i = axis.index(c.time)
        project = project_of.get(c.session_key, "")
        models.setdefault(c.model, axis.zeros())[i] += c.weighted
        models_raw.setdefault(c.model, axis.zeros())[i] += c.raw
        projects.setdefault(project, axis.zeros())[i] += c.weighted
        projects_raw.setdefault(project, axis.zeros())[i] += c.raw
    rank = lambda b: [k for k, _ in sorted(b.items(), key=lambda kv: -kv[1].weighted)]  # noqa: E731
    return axis.json(models=_top_series(axis, models, rank(stats.by_model), raw=models_raw),
                     projects=_top_series(axis, projects, rank(stats.by_project), raw=projects_raw))


def sessions_series(stats: Stats, rows: Sequence[Mapping[str, Any]],
                    span: Optional[Tuple[datetime.date, datetime.date]] = None) -> Dict[str, Any]:
    """sessions started in each day / week (sessions begun before the period are left out)
    and the median weighted tokens, raw tokens and
    weighted/raw ratio of those sessions (sessions without raw tokens have no ratio)"""
    axis = Axis(stats, span)
    n = len(axis)
    weighted: List[List[float]] = [[] for _ in range(n)]
    raw: List[List[float]] = [[] for _ in range(n)]
    ratio: List[List[float]] = [[] for _ in range(n)]
    for r in rows:
        if r.get("continued"):
            continue  # begun before the period: not a session started in it
        try:
            i = axis.index(datetime.datetime.fromisoformat(r["start"]))
        except KeyError:
            continue  # begun before the loaded data or the axis
        weighted[i].append(r["weighted"])
        raw[i].append(r["raw"])
        if r["raw"] > 0:
            ratio[i].append(r["ratio"])
    med = lambda per, d=1: _rounded([statistics.median(x) if x else None for x in per], d)  # noqa: E731
    return axis.json(sessions=[len(x) for x in weighted], median_weighted=med(weighted),
                     median_raw=med(raw, 0), median_ratio=med(ratio, 4))


# --------------------------------------------------------------------------- work for the tokens

def _measures_json() -> List[Dict[str, str]]:
    return [{"key": m, "name": _work.measure_name(m), "unit": _work.measure_unit(m),
             "definition": _work.measure_definition(m)} for m in _work.MEASURES]


def _part_json(first: datetime.date, last: datetime.date, units: Sequence[_work.Unit],
               calls: Sequence[Call]) -> Dict[str, Any]:
    """one side of the before / after comparison: [first, last] in local calendar days"""
    days = max(0, (last - first).days + 1)
    weighted = sum(c.weighted for c in calls)
    raw = sum(c.raw for c in calls)
    work = _work.totals(units)
    return {
        "from": first.isoformat(), "to": last.isoformat(), "days": days,
        "active_days": len({local_day(c.time) for c in calls}),
        "calls": len(calls), "weighted": _r(weighted),
        "weighted_per_day": _r(weighted / days) if days else None,
        "raw": raw, "raw_per_day": _r(raw / days, 0) if days else None,
        "per_unit_raw": {m: _rounded([_work.per_unit(raw, n)], 0)[0] for m, n in work.items()},
        "work": work,
        "work_per_day": {m: (_r(n / days, 2) if days else None) for m, n in work.items()},
        "per_unit": {m: _rounded([_work.per_unit(weighted, n)])[0] for m, n in work.items()},
        "per_mtok": {m: _rounded([_work.per_mtok(weighted, n)], 2)[0] for m, n in work.items()},
        "uncertain": {m: n < _work.FEW_UNITS for m, n in work.items()},
        "commit_warning": _work.commit_warning(work),
    }


def work_json(stats: Stats, calls: List[Call], sessions: Mapping[SessionKey, SessionMeta],
              f: Filters, split: Optional[datetime.date],
              data_start: Optional[datetime.date], span: Optional[Tuple[datetime.date, datetime.date]] = None) -> Dict[str, Any]:
    """totals, series (the overview axis) and the before / after comparison of the work"""
    units = _work.work_units(calls, sessions)
    work = _work.totals(units)
    weighted = stats.weighted
    axis = Axis(stats, span)
    per_bucket = {m: [0] * len(axis) for m in _work.MEASURES}
    for u in units:
        per_bucket[u.measure][axis.index(u.time)] += u.amount
    tokens, raws = [p.weighted for p in axis.periods], [p.raw for p in axis.periods]
    series = axis.json(
        weighted=_rounded(tokens), raw=raws,
        per_unit_raw={m: _rounded([_work.per_unit(w, n) for w, n in zip(raws, v)], 0)
                      for m, v in per_bucket.items()},
        work=per_bucket,
        per_unit={m: _rounded([_work.per_unit(w, n) for w, n in zip(tokens, v)])
                  for m, v in per_bucket.items()})

    compare = None
    if calls:
        today = datetime.date.today()
        last_call = local_day(calls[-1].time)
        first = f.from_ or local_day(calls[0].time)  # of the filtered calls
        if data_start and first < data_start:
            first = data_start  # no days before the data begins
        # the later part ends at the last day with data: idle days after it, and today's partial
        # day, would only lower its per-day values
        last = f.to
        today_left_out = False
        if last is None or last >= today:  # a period that reaches today
            last = last_call
            if last == today and last > first:
                last -= datetime.timedelta(days=1)
                today_left_out = True
                calls = [c for c in calls if local_day(c.time) <= last]
                units = [u for u in units if local_day(u.time) <= last]
        auto = split is None
        cut = split
        if cut is None and last > first:  # halves of the period, the later one a day longer
            cut = first + datetime.timedelta(days=((last - first).days + 1) // 2)
        if cut is not None:
            day = local_day
            before = _part_json(first, min(last, cut - datetime.timedelta(days=1)),
                                [u for u in units if day(u.time) < cut],
                                [c for c in calls if day(c.time) < cut])
            after = _part_json(max(first, cut), last, [u for u in units if day(u.time) >= cut],
                               [c for c in calls if day(c.time) >= cut])
            change = {}
            for m in _work.MEASURES:
                change[m] = {
                    "work_per_day": _rounded([_work.change_pct(before["work_per_day"][m],
                                                               after["work_per_day"][m])])[0],
                    "per_unit": _rounded([_work.change_pct(before["per_unit"][m],
                                                           after["per_unit"][m])])[0],
                }
            compare = {"split": cut.isoformat(), "auto": auto,
                       "outside": not first < cut <= last, "today_left_out": today_left_out,
                       "before": before, "after": after, "change": change,
                       "weighted_per_day": _rounded([_work.change_pct(before["weighted_per_day"],
                                                                      after["weighted_per_day"])])[0]}
    return {
        "measures": _measures_json(),
        "limits": _work.limits(),
        "few_units": _work.FEW_UNITS,
        "totals": work,
        "commit_warning": _work.commit_warning(work),
        "weighted": _r(weighted), "raw": stats.raw,
        "per_unit_raw": {m: _rounded([_work.per_unit(stats.raw, n)], 0)[0] for m, n in work.items()},
        "per_unit": {m: _rounded([_work.per_unit(weighted, n)])[0] for m, n in work.items()},
        "per_mtok": {m: _rounded([_work.per_mtok(weighted, n)], 2)[0] for m, n in work.items()},
        "series": series,
        "compare": compare,
    }


def _long_weight(model: str) -> Dict[str, Any]:
    lw = long_prompt_weight(model)
    return {"weight_long": _r(lw[1], 4) if lw else None, "long_from": lw[0] if lw else None}


def overview_json(stats: Stats, store: Optional[DataStore] = None,
                  f: Optional[Filters] = None) -> Dict[str, Any]:
    total = stats.weighted
    series = None
    if store is not None:
        series = store.series("models", f or Filters(),
                              lambda st, calls, span: models_series(st, calls, store.project_of, span))
    work = None
    if store is not None:
        w = store.work_of(f or Filters())
        work = {"tasks": w["totals"]["tasks"], "per_task": w["per_unit"]["tasks"],
                "per_task_raw": w["per_unit_raw"]["tasks"],
                "definition": _work.measure_definition("tasks") + L(
                    " Liczba obejmuje wszystkie tokeny okresu, także rozmów bez efektu.",
                    " The figure covers all tokens of the period, including conversations with no result.")}
    return {
        "series": series,
        "work": work,
        "summary": summary_json(stats),
        "tokens": tokens_json(stats),
        "timeline": timeline_json(stats, store.period_span(f or Filters()) if store else None),
        "activities": _ranked(stats.by_activity, total, activity_name),
        "models": [dict(row, weight=model_weight(row["key"]), **_long_weight(row["key"]))
                   for row in _ranked(stats.by_model, total)],
        **_model_warnings(stats),
        "projects": _ranked(stats.by_project, total),
        "sides": _sides_json(stats),
        "agent_types": [dict(row, avg_context=int(stats.by_agent_type[row["key"]].avg_context))
                        for row in _ranked(stats.by_agent_type, total)],
    }


def _model_warnings(stats: Stats) -> Dict[str, List[str]]:
    """models from the data that are missing from the price table or priced only by a family pattern"""
    for model in stats.by_model:
        model_weight(model)  # fills the unknown / approximate sets
    return {"unknown_models": sorted(m for m in unknown_models() if m in stats.by_model),
            "approx_models": sorted(m for m in approx_models() if m in stats.by_model)}


def cache_json(stats: Stats, store: Optional[DataStore] = None,
               f: Optional[Filters] = None) -> Dict[str, Any]:
    rb, total = stats.rebuilds, stats.weighted
    project_of = store.project_of if store else {}
    top = []
    for e in rb.top:
        session_key = e.file_key[:2]
        top.append({"waste": _r(e.waste), "rewritten": int(e.rewritten), "time": e.time.astimezone().isoformat(timespec="seconds"),
                    "session": session_key[1], "project": project_of.get(session_key, ""),
                    "subagent": e.file_key[2] is not None, "context": e.context,
                    "gap_minutes": _r(e.gap_minutes), "cause": e.cause,
                    "cause_name": cause_name(e.cause)})
    rr = stats.rereads
    hit = cache_hit(stats.tokens)
    return {
        **_model_warnings(stats),
        "series": store.series("cache", f or Filters(), cache_series) if store else None,
        "cache_hit": None if hit is None else _r(hit),
        "cache_write_share": _r(cache_write_share(stats)),
        "tokens": {t: stats.tokens[t] for t in TOKEN_TYPES},
        "weighted_by_type": {t: _r(stats.weighted_by_type[t]) for t in TOKEN_TYPES},
        "compact": {"warm": stats.compact.warm, "cold": stats.compact.cold,
                    "unknown": stats.compact.unknown, "extra": _r(stats.compact.extra)},
        "rebuilds": {
            "count": rb.count, "rewritten": int(rb.rewritten), "waste": _r(rb.waste), "waste_pct": _r(pct(rb.waste, total), 2),
            "avoidable_pct": _r(pct(avoidable_waste(rb), total), 2),
            "by_cause": [{"key": c, "name": cause_name(c), "count": rb.by_cause[c],
                          "waste": _r(rb.waste_by_cause[c]),
                          "rewritten": int(rb.rewritten_by_cause[c])} for c in CAUSES],
            "by_gap": [{"key": key, "name": name, "count": rb.by_ttl_gap[key]} for key, name in
                       ((TTL_WITHIN, L("w czasie życia cache", "within cache lifetime")),
                        (TTL_PAST, L("po czasie życia cache", "past cache lifetime")))],
            "top": top,
            "sessions": len(rb.by_session),
        },
        "ttl_sessions": {side: {k: counter[k] for k in ("5m", "1h", "mixed")}
                         for side, counter in (("main", stats.ttl_main), ("sub", stats.ttl_sub))},
        "rereads": {"reads": rr.reads, "repeats": rr.repeats,
                    "pct": _r(pct(rr.repeats, rr.reads)) if rr.reads else 0.0,
                    "files": [{"name": n, "count": k} for n, k in rr.files.most_common(TOP_FILES)]},
        "overhead": {"tokens": int(stats.overhead_tokens), "weighted": _r(stats.overhead_weighted),
                     "raw": int(stats.overhead_raw),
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
                        "avg_raw": _r(b.raw / b.calls, 0) if b.calls else 0.0,
                        "reading_raw": int(b.reading_raw),
                        "share": _r(pct(b.weighted, total), 2)})
    lc = stats.long_context
    growth = ctx_growth(stats)
    long_w = stats.long_context_weighted()
    long_sub = stats.long_context_sub_weighted()
    return {
        **_model_warnings(stats),
        "series": store.series("context", f or Filters(), context_series) if store else None,
        "few_calls": FEW_CALLS,
        "by_context": buckets,
        "long_buckets_weighted": _r(long_w), "long_buckets_raw": int(stats.long_context_raw()),
        "long_buckets_pct": _r(pct(long_w, total), 2),
        "long_buckets_sub_pct": _r(pct(long_sub, long_w), 2),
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
                    "long_raw": int(round(s.long_raw)),
                    "weighted": _r(s.weighted), "raw": int(round(s.raw)), "max_context": s.max_context,
                    "compactions": s.compactions})
    return out


def _tool_row_json(row: ToolRow, total: float) -> Dict[str, Any]:
    return {"key": row.key, "name": row.name, "activity": row.activity,
            "activity_name": activity_name(row.activity), "server": row.server,
            "activities": [{"key": k, "name": activity_name(k), "share": _r(v, 1)}
                           for k, v in row.top_activities()],
            "uses": row.uses, "sessions": row.sessions, "results": row.results,
            "tokens": row.tokens, "median": _r(row.median), "max": row.max,
            "weighted": _r(row.weighted), "share": _r(pct(row.weighted, total), 2),
            "raw": int(row.raw), "result_cost": _r(row.result_cost), "result_raw": int(row.result_raw),
            "details": [{"name": k, "uses": n}
                        for k, n in sorted(row.details.items(), key=lambda kv: (-kv[1], kv[0]))]}


def tools_json(stats: Stats, store: DataStore, f: Optional[Filters] = None) -> Dict[str, Any]:
    rows, top = store.tools(f or Filters())
    total = stats.weighted
    totals = tool_totals(rows)
    return {
        "series": store.series("tools", f or Filters(),
                               lambda st, calls, span: tools_series(st, calls, rows, store.namer, span)),
        "total_weighted": _r(total), "total_raw": stats.raw,
        "sub_share": _r(pct(stats.by_side["sub"].weighted if "sub" in stats.by_side else 0, total), 2),
        "tools": [_tool_row_json(r, total) for r in rows],
        "totals": {"uses": totals["uses"], "results": totals["results"],
                   "tokens": totals["tokens"], "result_cost": _r(totals["result_cost"]),
                   "weighted": _r(totals["weighted"]),
                   "raw": int(totals["raw"]), "result_raw": int(totals["result_raw"]),
                   "share": _r(pct(totals["weighted"], total), 2)},
        "top": [{"tool": t.tool, "name": t.name, "session": t.call.session_key[1],
                 "project": store.project_of.get(t.call.session_key, ""),
                 "subagent": t.call.is_subagent,
                 "time": t.call.time.astimezone().isoformat(timespec="seconds"),
                 "tokens": t.tokens, "result_cost": _r(t.result_cost), "result_raw": int(t.result_raw),
                 "input": t.input, "hidden": t.hidden} for t in top],
        "bash": bash_json(stats),
        "skills": skills_json(stats, store),
    }


def bash_json(stats: Stats) -> Dict[str, Any]:
    """Bash noise: long results of commands that did nothing to cut their output (as in the report)"""
    w = stats.waste
    return {"results": w.bash_results, "tokens": w.bash_tokens, "noisy_tokens": w.noisy_tokens,
            "noisy_weighted": _r(w.noisy_weighted), "noisy_raw": int(w.noisy_raw),
            "noisy_pct": _r(pct(w.noisy_weighted, stats.weighted), 2),
            "families": [{"name": f.name, "runs": f.runs, "noisy": f.noisy, "unlimited": f.unlimited,
                          "tokens": f.tokens, "weighted": _r(f.weighted), "raw": int(f.raw),
                          "biggest": f.biggest,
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
            "mean_listing_tokens": sk.mean_listing_tokens(),
            "mean_unused_tokens": sk.mean_unused_tokens(),
            "used": [{"name": name(r.name), "uses": r.uses, "tokens": r.tokens}
                     for r in sk.used_rows()],
            "unused": [{"name": name(r.name), "named_in": r.named_in, "tokens": r.tokens}
                       for r in unused],
            "note": skills_note()}


def _run_models(models: Mapping[str, float]) -> List[Dict[str, Any]]:
    total = sum(models.values())
    return [{"name": m, "share": _r(pct(w, total))} for m, w in sorted(models.items(), key=lambda kv: -kv[1])]


def agents_series(stats: Stats, calls: List[Call], runs: Sequence[AgentRun], events: Sequence[SkillEvent],
                  skills: Sequence[SkillUse],
                  span: Optional[Tuple[datetime.date, datetime.date]] = None) -> Dict[str, Any]:
    """tokens of the subagents by type and skill uses by skill, per day / week"""
    axis = Axis(stats, span)
    type_of = {r.file_key: r.agent_type for r in runs}
    sums: Dict[str, List[float]] = {}
    raws: Dict[str, List[float]] = {}
    for c in calls:
        if c.is_subagent:
            i, key = axis.index(c.time), type_of[c.file_key]
            sums.setdefault(key, axis.zeros())[i] += c.weighted
            raws.setdefault(key, axis.zeros())[i] += c.raw
    uses: Dict[str, List[float]] = {}
    for e in events:
        if e.uses:
            try:
                i = axis.index(e.time)
            except KeyError:
                continue  # a typed /skill on a day outside the axis
            uses.setdefault(e.skill, axis.zeros())[i] += e.uses
    order = [k for k, _ in sorted(stats.by_agent_type.items(), key=lambda kv: -kv[1].weighted)]
    by_uses = [s.name for s in sorted(skills, key=lambda s: (-s.uses, s.name)) if s.uses]
    return axis.json(agents=_top_series(axis, sums, order, raw=raws), skills=_top_series(axis, uses, by_uses))


def agents_json(stats: Stats, store: DataStore, f: Optional[Filters] = None) -> Dict[str, Any]:
    """subagents by type and run by run, and the skills with what their loaded text costs"""
    runs, skills, events = store.agents(f or Filters())
    total = stats.weighted
    sub = stats.by_side["sub"] if "sub" in stats.by_side else Bucket()
    groups: Dict[str, List[AgentRun]] = collections.defaultdict(list)
    for r in runs:
        groups[r.agent_type].append(r)
    types = []
    for name, rs in groups.items():
        n, calls = len(rs), sum(r.calls for r in rs)
        weighted, raw = sum(r.weighted for r in rs), sum(r.raw for r in rs)
        models: Dict[str, float] = collections.defaultdict(float)
        for r in rs:
            for m, w in r.models.items():
                models[m] += w
        types.append({"key": name, "name": name, "runs": n, "sessions": len({r.file_key[:2] for r in rs}),
                      "calls": calls, "calls_per_run": _r(calls / n),
                      "avg_context": int(sum(r.context for r in rs) / calls),
                      "models": _run_models(models), "weighted": _r(weighted), "raw": raw,
                      "share": _r(pct(weighted, total), 2), "per_run": _r(weighted / n),
                      "per_run_raw": _r(raw / n, 0), "max_run": _r(max(r.weighted for r in rs)),
                      "skills": _counts_json({s.name: s.loaded_by[name] for s in skills if s.loaded_by.get(name)})})
    types.sort(key=lambda t: (-t["weighted"], t["name"]))
    usage = calls_weighted(store.select(f or Filters()))
    costs = _skill_costs_json(skills, usage, total, store)
    texts = _descriptions(store, usage)
    for kind, named in (("agent", types), ("skill", costs["rows"])):
        for row in named:
            row["description"] = texts.get((kind, row["name"]), "")
    return {
        "series": store.series("agents", f or Filters(), lambda st, calls, span: agents_series(
            st, calls, runs, events, skills, span)),
        "total_weighted": _r(total), "total_raw": stats.raw,
        "sub": {"weighted": _r(sub.weighted), "raw": int(sub.raw), "calls": sub.calls,
                "share": _r(pct(sub.weighted, total), 2)},
        "sides": _sides_json(stats),
        "types": types,
        "n_runs": len(runs),
        "runs": [{"id": (r.file_key[2] or "")[:8], "type": r.agent_type, "task": r.task[:160],
                  "session": r.file_key[1], "project": store.project_of.get(r.file_key[:2], ""),
                  "start": _iso(r.start), "duration": _r((r.end - r.start).total_seconds() / 60),
                  "calls": r.calls, "max_context": r.max_context, "models": _run_models(r.models),
                  "weighted": _r(r.weighted), "raw": r.raw, "share": _r(pct(r.weighted, total), 2)}
                 for r in runs[:TOP_AGENT_RUNS]],
        "skills": dict(skills_json(stats, store), **costs),
    }


def _descriptions(store: DataStore, keys: Container[SessionKey]) -> Dict[Tuple[str, str], str]:
    """("skill" | "agent", name) -> its latest description, from the sessions `keys` when one of them
    has it (projects can define the same name differently). Nothing with --private"""
    best: Dict[Tuple[str, str], Tuple[bool, datetime.datetime, str]] = {}
    for key, meta in ({} if store.namer.private else store.sessions).items():
        for what, (t, text) in meta.descriptions.items():
            if what not in best or (key in keys, t) > best[what][:2]:
                best[what] = (key in keys, t, text)
    return {what: x[2] for what, x in best.items()}


def calls_weighted(calls: Sequence[Call]) -> Dict[SessionKey, Tuple[float, datetime.datetime]]:
    """session -> (its weighted usage in these calls, its first call)"""
    out: Dict[SessionKey, Tuple[float, datetime.datetime]] = {}
    for c in calls:
        w, first = out.get(c.session_key, (0.0, c.time))
        out[c.session_key] = (w + c.weighted, min(first, c.time))
    return out


def _skill_cost_json(s: SkillCost, total: float) -> Dict[str, Any]:
    """text + header = the cost of a skill (`weighted`, `raw`); the agents' usage is not a part of it"""
    weighted = s.weighted + s.head_weighted
    return {"uses": s.uses, "weighted": _r(weighted), "raw": int(s.raw + s.head_raw),
            "share": _r(pct(weighted, total), 3),
            "text_weighted": _r(s.weighted), "text_raw": int(s.raw),
            "head_weighted": _r(s.head_weighted), "head_raw": int(s.head_raw),
            "agents": _counts_json(s.agents), "agent_runs": sum(s.agents.values()),
            "agents_weighted": _r(s.agents_weighted), "agents_raw": int(s.agents_raw)}


def _counts_json(counts: Mapping[str, int]) -> List[Dict[str, Any]]:
    return [{"name": k, "uses": n} for k, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))]


def _skill_costs_json(skills: Sequence[SkillUse], usage: Mapping[SessionKey, Tuple[float, datetime.datetime]],
                      total: float, store: DataStore) -> Dict[str, Any]:
    """every skill used or listed, with its cost and its sessions, and the sums of all of them"""
    rows = []
    for s in skills:
        used = [(k, p) for k, p in s.sessions.items() if (p.uses or p.weighted) and k in usage]
        used.sort(key=lambda kp: -(kp[1].weighted + kp[1].head_weighted))
        n = len(s.sizes)
        rows.append(dict(
            _skill_cost_json(s, total), name=s.name, main=s.main_uses, sub=s.sub_uses,
            loaded_by=_counts_json(s.loaded_by), sessions=s.used_sessions, loads=n,
            body=int(statistics.median(s.sizes)) if n else None, listing=s.head_tokens or None,
            contexts=len(s.head_contexts),
            per_load=_r(s.weighted / n) if n else None, per_load_raw=_r(s.raw / n, 0) if n else None,
            in_sessions=[dict(_skill_cost_json(p, usage[k][0]), session=k[1], project=store.project_of.get(k, ""),
                              start=_iso(usage[k][1]), session_weighted=_r(usage[k][0]))
                         for k, p in used[:TOP_SKILL_SESSIONS]]))
    idle = [s for s in skills if not s.uses]

    def sums(prefix: str, weighted: float, raw: float) -> Dict[str, Any]:
        return {prefix + "weighted": _r(weighted), prefix + "raw": int(raw),
                prefix + "share": _r(pct(weighted, total), 2)}

    text, text_raw = sum(s.weighted for s in skills), sum(s.raw for s in skills)
    head, head_raw = sum(s.head_weighted for s in skills), sum(s.head_raw for s in skills)
    return dict(rows=rows, uses=sum(s.uses for s in skills), used_count=len(skills) - len(idle),
                contexts=len({k for s in skills for k in s.head_contexts}),
                **sums("", text + head, text_raw + head_raw), **sums("text_", text, text_raw),
                **sums("head_", head, head_raw),
                **sums("idle_", sum(s.head_weighted for s in idle), sum(s.head_raw for s in idle)))


def habits_json(stats: Stats, store: DataStore, f: Optional[Filters] = None) -> Dict[str, Any]:
    return _card_json(store.habits(f or Filters()), stats.weighted, stats.n_calls)


def _iso(t: datetime.datetime) -> str:
    return t.astimezone().isoformat(timespec="seconds")


def _detail_json(d: SessionDetail, topic: str, namer: Namer) -> Dict[str, Any]:
    total = d.weighted
    return {
        "id": d.session_id, "project": d.project, "topic": topic, "branch": d.branch,
        "version": d.version, "start": _iso(d.start), "end": _iso(d.end),
        "duration": _r(d.duration.total_seconds() / 60), "calls": d.calls,
        "weighted": _r(d.weighted), "raw": d.raw, "max_context": d.max_context,
        "requests": d.requests, "notifications": d.notifications, "compactions": d.compactions,
        "rebuilds": {"count": d.rebuilds.count, "waste": _r(d.rebuilds.waste),
                     "rewritten": int(d.rebuilds.rewritten),
                     "waste_pct": _r(pct(d.rebuilds.waste, total), 2),
                     "longest_gap": _r(d.rebuilds.longest_gap)},
        "long_context": {"threshold": LONG_CONTEXT, "calls": d.long_calls,
                         "weighted": _r(d.long_weighted)},
        "models": [{"model": m.model, "calls": m.calls, "sub_calls": m.sub_calls,
                    "weighted": _r(m.weighted), "raw": m.raw,
                    "share": _r(pct(m.weighted, total), 2),
                    "tokens": {t: m.tokens[t] for t in TOKEN_TYPES}} for m in d.models],
        "efforts": [{"key": level, "name": effort_name(level), "calls": u.calls,
                     "weighted": _r(u.weighted), "share": _r(pct(u.weighted, total), 2)}
                    for level, u in d.efforts],
        "fast": {"calls": d.fast.calls, "weighted": _r(d.fast.weighted)},
        "ultracode": ultracode_text(d),
        "agents": [{"id": a.agent_id[:8], "type": a.agent_type, "task": a.task,
                    "models": list(a.models), "calls": a.calls, "weighted": _r(a.weighted),
                    "raw": a.raw,
                    "share": _r(pct(a.weighted, total), 2)} for a in d.agents],
        # session_detail() counts skills by their real names; --private replaces them here
        "skills": [{"name": namer.skill(k), "uses": n} for k, n in d.skills.most_common()],
        "files": [{"name": f.name, "reads": f.reads, "edits": f.edits, "weighted": _r(f.weighted),
                   "raw": int(f.raw),
                   "share": _r(pct(f.weighted, total), 2)} for f in d.files],
        "n_files": d.n_files,
        "searches": [{"pattern": p, "count": n} for p, n in d.searches.most_common()],
    }


def _compactions_json(calls: List[Call], meta: Optional[SessionMeta]) -> List[Dict[str, Any]]:
    """each /compact of the session with its rating against the cache (see rate_compactions);
    `extra` is an estimate in weighted tokens, not part of any total"""
    by_file: Dict[Any, List[Call]] = collections.defaultdict(list)
    for c in calls:
        by_file[c.file_key].append(c)
    for file_calls in by_file.values():  # the call before a narrowed part is the previous one
        if file_calls[0].prev is not None:
            file_calls.insert(0, file_calls[0].prev)
    return [{"time": _iso(r.time), "sub": r.file_key[2] is not None, "status": r.status,
             "trigger": r.trigger, "pre": r.pre, "post": r.post,
             "gap_min": None if r.gap_min is None else _r(r.gap_min), "extra": _r(r.extra)}
            for r in rate_compactions(meta.compactions if meta else [], by_file)]


def _timeline_calls(calls: List[Call], meta: Optional[SessionMeta], namer: Namer,
                    first: int = 0) -> List[Dict[str, Any]]:
    """every call of the session in time order, with its tools and the cache rebuild it made;
    `first` is the index of calls[0] in the whole session (`i` counts from it)"""
    rebuilt: Dict[int, Dict[str, Any]] = {}
    for call, prev, gap, waste, ttl in iter_rebuilds(calls):
        # only compactions of the same file (a subagent's compaction is not the cause in the main one)
        compactions = [c[0] for c in meta.compactions if c[1] == call.file_key] if meta else []
        cause = rebuild_cause(prev, call, compactions, ttl, meta.prompts if meta else ())
        rebuilt[id(call)] = {"cause": cause, "cause_name": cause_name(cause), "gap": _r(gap),
                             "waste": _r(waste), "ttl": int(ttl)}
    tools: Dict[int, List[Dict[str, Any]]] = collections.defaultdict(list)
    for res in iter_tool_results(calls):
        key, name, _ = tool_key(res.name, namer)
        text, hidden = describe_input(str(res.name), res.input, namer)
        tools[id(res.call)].append({"key": key, "name": name, "tokens": res.tokens,
                                    "input": text, "hidden": hidden})
    out = []
    for i, c in enumerate(calls):
        out.append({
            "i": first + i, "time": _iso(c.time), "model": c.model, "context": c.context,
            "weighted": _r(c.weighted), "raw": c.raw,
            "by_type": {t: _r(c.weighted_by_type[t]) for t in TOKEN_TYPES
                        if c.weighted_by_type.get(t)},
            "raw_by_type": {t: c.tokens[t] for t in TOKEN_TYPES if c.tokens.get(t)},
            "sub": c.is_subagent, "agent": c.agent_id[:8] if c.is_subagent and c.agent_id else None,
            "agent_type": (namer.agent_type(c.agent_type) if c.agent_type else None)
            if c.is_subagent else None,
            "effort": c.effort, "tools": tools.get(id(c), []), "rebuild": rebuilt.get(id(c))})
    return out


def session_json(d: SessionDetail, calls: List[Call], meta: Optional[SessionMeta],
                 store: DataStore, stats: Stats, card: List[Habit], first: int = 0,
                 whole: Optional[SessionMeta] = None) -> Dict[str, Any]:
    """one session: its details, the timeline of its calls, requests and compactions, its tools
    and its habit card. Under --private the requests are listed without their text. For a part of
    the session (calls[0] is call `first` of it) `whole` is the meta of the whole session: the
    causes of rebuilds need all its compactions."""
    namer = store.namer
    key = calls[0].session_key
    prompts = meta.prompts if meta else []
    total = d.weighted
    rows = tool_usage(calls, namer)
    index_of = {id(c): first + i for i, c in enumerate(calls)}
    detail = _detail_json(d, namer.topic(meta.topic if meta else None), namer)
    detail["project"] = store.project_of.get(key, d.project)
    detail["active"] = active_minutes([c.time for c in calls])
    return {
        "detail": detail,
        "timeline": _timeline_calls(calls, whole or meta, namer, first),
        # a skill called by /name is a request: the page (views.js) treats kind "prompt" as one
        "prompts": [{"time": _iso(p.time), "kind": "prompt" if p.kind in REQUEST_KINDS else p.kind,
                     "text": "" if namer.private else p.text[:PROMPT_CHARS]} for p in prompts],
        "compactions": _compactions_json(calls, meta),
        "tools": [_tool_row_json(r, total) for r in rows],
        "top_results": [{"tool": t.tool, "name": t.name, "i": index_of[id(t.call)],
                         "time": _iso(t.call.time), "subagent": t.call.is_subagent,
                         "tokens": t.tokens, "result_cost": _r(t.result_cost),
                         "result_raw": int(t.result_raw), "input": t.input,
                         "hidden": t.hidden} for t in top_results(calls, SESSION_TOP_RESULTS, namer)],
        "skills": _skill_costs_json(skill_usage(calls, {key: meta} if meta else {}, namer,
                                                runs=agent_runs(calls, namer))[0],
                                    calls_weighted(calls), total, store),
        "habits": _card_json(card, stats.weighted, stats.n_calls),
        "empty": False,
    }


_ENDPOINTS: Dict[str, Callable[[Stats, DataStore, Filters], Dict[str, Any]]] = {
    "overview": overview_json,
    "cache": cache_json,
    "context": context_json,
    "tools": tools_json,
    "agents": agents_json,
    "habits": habits_json,
}
ENDPOINTS: Tuple[str, ...] = tuple(_ENDPOINTS)

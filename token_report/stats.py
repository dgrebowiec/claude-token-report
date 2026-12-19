"""Aggregating model calls into the numbers shown in the reports."""
from __future__ import annotations

import bisect
import collections
import datetime
import os
from dataclasses import dataclass, field
from typing import (Any, Counter, DefaultDict, Dict, Iterable, Iterator, List, Mapping, NamedTuple,
                    Optional, Sequence, Set, Tuple)

from .classify import call_activities
from .formatting import pct
from .hotspots import ProjectHotspots, find_hotspots
from .i18n import L, weekday
from .naming import Namer
from .periods import local_day
from .pricing import TTL_MINUTES, cache_rewrite_waste, compact_cold_extra, context_size, ttl_after
from .transcripts import REQUEST_KINDS, Call, Compaction, FileKey, Prompt, SessionKey, SessionMeta
from .waste import Waste, find_waste

# (from, to, label) — calls are grouped by how long the conversation was at that moment
CTX_BUCKETS = [(0, 50e3, "< 50k"), (50e3, 100e3, "50-100k"), (100e3, 200e3, "100-200k"),
               (200e3, 300e3, "200-300k"), (300e3, float("inf"), "300k+")]
LONG_CTX_BUCKETS = ("200-300k", "300k+")
MIN_REBUILD_CTX = 20000
FEW_CALLS = 30  # groups with fewer calls are marked as unreliable
TOP_REBUILDS = 5
LONG_CONTEXT = 200_000  # a call with at least this much context counts as "long" (start of LONG_CTX_BUCKETS)
# (upper gap in minutes, label): how long the pause before an expired-cache call was
GAP_BUCKETS = [(5, "< 5"), (60, "5-60"), (float("inf"), "> 60")]
TTL_WITHIN, TTL_PAST = "within", "past"  # pause before a rewrite: up to / over the cache lifetime
MAX_TIMELINE_DAYS = 31  # longer periods are shown by week

_EDIT_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")


@dataclass
class Bucket:
    weighted: float = 0.0
    raw: float = 0.0
    calls: int = 0
    context: float = 0.0  # sum of the calls' context sizes

    def add(self, weighted: float, raw: float, context: float = 0.0) -> None:
        self.weighted += weighted
        self.raw += raw
        self.calls += 1
        self.context += context

    @property
    def avg_context(self) -> float:
        return self.context / self.calls if self.calls else 0.0


@dataclass
class Period:
    """one day or week (also used for the --daily series)"""
    weighted: float = 0.0
    calls: int = 0
    date: Optional[datetime.date] = None
    weighted_by_type: Counter[str] = field(default_factory=collections.Counter)
    tokens: Counter[str] = field(default_factory=collections.Counter)
    activities: Counter[str] = field(default_factory=collections.Counter)

    def add(self, call: Call, activities: List[Tuple[str, float]]) -> None:
        self.weighted += call.weighted
        self.calls += 1
        self.weighted_by_type.update(call.weighted_by_type)
        self.tokens.update(call.tokens)
        for key, share in activities:
            self.activities[key] += call.weighted * share

    @property
    def raw(self) -> int:
        return sum(self.tokens.values())


@dataclass
class ContextBucket:
    weighted: float = 0.0
    raw: float = 0.0
    calls: int = 0
    reading: float = 0.0  # weighted tokens spent just on reading the conversation
    reading_raw: float = 0.0
    sub_weighted: float = 0.0  # the part of `weighted` made by subagent calls


@dataclass
class SessionStats:
    weighted: float = 0.0
    raw: float = 0.0
    calls: int = 0
    subagent_weighted: float = 0.0
    max_context: int = 0  # of the main conversation
    long_calls: int = 0  # main-conversation calls with context >= LONG_CONTEXT
    long_weighted: float = 0.0
    long_raw: float = 0.0
    compactions: int = 0
    writes_5m: int = 0  # cache writes with the 5-minute lifetime
    writes_1h: int = 0  # cache writes with the 1-hour lifetime
    sub_writes_5m: int = 0  # of the above, written by subagents
    sub_writes_1h: int = 0


class RebuildEvent(NamedTuple):
    waste: float
    time: datetime.datetime
    file_key: FileKey
    context: int
    gap_minutes: float
    cause: str
    rewritten: float = 0.0  # raw tokens written again


# why an expired cache was rewritten (keys of Rebuilds.by_cause)
CAUSE_MODEL = "model"  # the model changed since the previous call
CAUSE_COMPACT = "compact"  # the conversation was compacted in between
CAUSE_SUB_EXPIRED = "expired_sub"  # a subagent paused longer than the cache lifetime (long tool)
CAUSE_EXPIRED = "expired"  # the pause was longer than the cache lifetime
CAUSE_BG_WAIT = "bg_wait"  # main conversation idle past the cache lifetime, only a background-task
# notification came in between (no user request)
CAUSE_OTHER = "other"  # none of the above: the transcript does not say
CAUSES = (CAUSE_MODEL, CAUSE_COMPACT, CAUSE_SUB_EXPIRED, CAUSE_EXPIRED, CAUSE_BG_WAIT, CAUSE_OTHER)


def gap_bucket(minutes: float) -> str:
    return next(label for hi, label in GAP_BUCKETS if minutes < hi)


@dataclass
class SessionRebuilds:
    count: int = 0
    waste: float = 0.0
    longest_gap: float = 0.0  # minutes
    rewritten: float = 0.0  # raw tokens written again


@dataclass
class Rebuilds:
    """calls where an expired cache made the whole conversation be written again"""
    count: int = 0
    waste: float = 0.0
    rewritten: float = 0.0  # raw tokens written again
    top: List[RebuildEvent] = field(default_factory=list)
    by_gap: Counter[str] = field(default_factory=collections.Counter)
    by_ttl_gap: Counter[str] = field(default_factory=collections.Counter)  # TTL_WITHIN / TTL_PAST
    by_cause: Counter[str] = field(default_factory=collections.Counter)
    waste_by_cause: DefaultDict[str, float] = field(
        default_factory=lambda: collections.defaultdict(float))
    rewritten_by_cause: DefaultDict[str, float] = field(
        default_factory=lambda: collections.defaultdict(float))
    by_session: DefaultDict[SessionKey, SessionRebuilds] = field(
        default_factory=lambda: collections.defaultdict(SessionRebuilds))


COMPACT_WARM, COMPACT_COLD, COMPACT_UNKNOWN = "warm", "cold", "unknown"


class CompactRating(NamedTuple):
    """a /compact against the cache: made while it was alive (warm), after it expired (cold) or
    with no earlier call to tell (unknown)"""
    time: datetime.datetime
    file_key: FileKey
    status: str
    trigger: Optional[str]
    pre: Optional[int]
    post: Optional[int]
    gap_min: Optional[float]  # pause before the summarising call started
    extra: float  # estimated extra weight of a cold compaction (not part of any total)


@dataclass
class CompactStats:
    warm: int = 0
    cold: int = 0
    unknown: int = 0
    extra: float = 0.0  # of the cold ones


@dataclass
class LongContext:
    """main-conversation calls made with a context of LONG_CONTEXT tokens or more"""
    calls: int = 0
    weighted: float = 0.0
    sessions: int = 0  # sessions with at least one such call
    uncompacted_sessions: int = 0  # ... of which never compacted


@dataclass
class Rereads:
    """Read tool calls for a part of a file that was already in the conversation"""
    reads: int = 0
    repeats: int = 0
    files: Counter[str] = field(default_factory=collections.Counter)
    repeat_ids: Set[Any] = field(default_factory=set)  # tool ids of the repeated Read calls


def _bucket_map() -> DefaultDict[str, Bucket]:
    return collections.defaultdict(Bucket)


@dataclass
class Stats:
    n_calls: int = 0
    weighted: float = 0.0
    tokens: Counter[str] = field(default_factory=collections.Counter)
    weighted_by_type: Counter[str] = field(default_factory=collections.Counter)
    by_activity: DefaultDict[str, Bucket] = field(default_factory=_bucket_map)
    by_activity_sub: DefaultDict[str, Bucket] = field(default_factory=_bucket_map)  # the part of by_activity done in subagents
    by_model: DefaultDict[str, Bucket] = field(default_factory=_bucket_map)
    by_project: DefaultDict[str, Bucket] = field(default_factory=_bucket_map)
    by_side: DefaultDict[str, Bucket] = field(default_factory=_bucket_map)  # "main" / "sub"
    by_agent_type: DefaultDict[str, Bucket] = field(default_factory=_bucket_map)
    by_day: DefaultDict[str, Period] = field(
        default_factory=lambda: collections.defaultdict(Period))
    by_week: DefaultDict[str, Period] = field(
        default_factory=lambda: collections.defaultdict(Period))
    by_context: Dict[str, ContextBucket] = field(
        default_factory=lambda: {name: ContextBucket() for _, _, name in CTX_BUCKETS})
    by_session: DefaultDict[SessionKey, SessionStats] = field(
        default_factory=lambda: collections.defaultdict(SessionStats))
    rebuilds: Rebuilds = field(default_factory=Rebuilds)
    compact: CompactStats = field(default_factory=CompactStats)
    long_context: LongContext = field(default_factory=LongContext)
    rereads: Rereads = field(default_factory=Rereads)
    hotspots: List[ProjectHotspots] = field(default_factory=list)
    waste: Waste = field(default_factory=Waste)
    hotspots_hidden: bool = False  # --private: symbol and file names would reveal the project
    n_sessions: int = 0
    n_subagents: int = 0
    turns: int = 0  # prompts typed by the user in the sessions of the period
    overhead_tokens: float = 0.0  # median context of a conversation's first call: the fixed part
    overhead_weighted: float = 0.0  # weight of re-reading that fixed part in every call
    overhead_raw: float = 0.0  # raw tokens of the same
    ttl_sessions: Counter[str] = field(default_factory=collections.Counter)  # "5m" / "1h" / "mixed"
    ttl_main: Counter[str] = field(default_factory=collections.Counter)  # the same, main-conversation writes only
    ttl_sub: Counter[str] = field(default_factory=collections.Counter)  # the same, subagent writes only
    span: Tuple[Optional[datetime.date], Optional[datetime.date]] = (None, None)  # requested days

    @property
    def raw(self) -> int:
        return sum(self.tokens.values())

    def periods(self, kind: str) -> List[Tuple[str, Period]]:
        """days or weeks in chronological order"""
        groups = self.by_week if kind == "week" else self.by_day
        return sorted(groups.items(), key=lambda kv: kv[1].date)

    def long_context_weighted(self) -> float:
        return sum(self.by_context[k].weighted for k in LONG_CTX_BUCKETS)

    def long_context_raw(self) -> float:
        return sum(self.by_context[k].raw for k in LONG_CTX_BUCKETS)

    def long_context_sub_weighted(self) -> float:
        """the part of long_context_weighted() made by subagent calls"""
        return sum(self.by_context[k].sub_weighted for k in LONG_CTX_BUCKETS)


def day_range(stats: Stats, clip: Optional[Tuple[datetime.date, datetime.date]] = None
              ) -> Optional[Tuple[datetime.date, datetime.date]]:
    """first and last calendar day of the period: the requested span, where open ends (and a
    period without any filter) are the first / last day with data; None when there is no data.
    clip (the first day of the store's data .. today) cuts the requested span, so a span reaching
    before the data or past today adds no empty days; an open start is the clip's start (a project
    that began later keeps its empty days)"""
    days = [p.date for p in stats.by_day.values() if p.date]
    if not days:
        return None
    if clip:
        first = max(stats.span[0] or clip[0], clip[0])
        last = min(stats.span[1] or max(days), clip[1])
        if first <= last:
            return first, last
    first, last = stats.span[0] or min(days), stats.span[1] or max(days)
    return (first, last) if first <= last else (min(days), max(days))


def filled_periods(stats: Stats, kind: str, clip: Optional[Tuple[datetime.date, datetime.date]] = None
                   ) -> List[Tuple[str, Period]]:
    """like Stats.periods, but with every day (or week) of the period: an empty Period for the
    ones without calls, so gaps show in a chart instead of vanishing"""
    rng = day_range(stats, clip)
    if rng is None:
        return []
    first, last = rng
    groups = stats.by_week if kind == "week" else stats.by_day
    have = {p.date: (label, p) for label, p in groups.items()}
    step = 7 if kind == "week" else 1
    d = first - datetime.timedelta(days=first.weekday()) if kind == "week" else first
    out: List[Tuple[str, Period]] = []
    while d <= last:
        if d in have:
            out.append(have[d])
        else:
            loc = datetime.datetime.combine(d, datetime.time())
            label = week_key(loc) if kind == "week" else f"{d:%Y-%m-%d} {weekday(d)}"
            out.append((label, Period(date=d)))
        d += datetime.timedelta(days=step)
    return out


def timeline_kind(stats: Stats) -> str:
    """the timeline goes by day, or by week when there are too many days to read"""
    return "week" if len(stats.by_day) > MAX_TIMELINE_DAYS else "day"


def week_key(loc: datetime.datetime) -> str:
    y, w, _ = loc.isocalendar()
    monday = loc.date() - datetime.timedelta(days=loc.weekday())
    return f"{y}-W{w:02d} ({monday:%m-%d}..{monday + datetime.timedelta(days=6):%m-%d})"


def cache_write_share(stats: "Stats") -> float:
    """percent of the weighted usage that is cache writes (5 min and 1 h): a high hit rate does
    not make a conversation cheap when its context is written to the cache again and again"""
    return pct(stats.weighted_by_type["cache_write_5m"] + stats.weighted_by_type["cache_write_1h"],
               stats.weighted)


def cache_hit(tokens: Mapping[str, float]) -> Optional[float]:
    ctx = context_size(tokens)
    return pct(tokens["cache_read"], ctx) if ctx else None


def ctx_growth(stats: Stats) -> Optional[Tuple[float, float, str]]:
    """(avg weight per call in the largest reliable bucket above 100k, in 50-100k, label) or None"""
    base = stats.by_context["50-100k"]
    if base.calls < FEW_CALLS:
        return None
    for _, _, name in reversed(CTX_BUCKETS):
        b = stats.by_context[name]
        if b.calls >= FEW_CALLS and name in ("100-200k", "200-300k", "300k+"):
            return b.weighted / b.calls, base.weighted / base.calls, name
    return None


# --------------------------------------------------------------------------- aggregation

def _in_span(t: datetime.datetime, span: Tuple[Optional[datetime.date], Optional[datetime.date]]) -> bool:
    first, last = span
    if not (first or last):
        return True
    day = local_day(t)
    return not ((first and day < first) or (last and day > last))


def aggregate(calls: List[Call], sessions: Mapping[SessionKey, SessionMeta],
              namer: Namer, hotspots: bool = True,
              span: Tuple[Optional[datetime.date], Optional[datetime.date]] = (None, None)) -> Stats:
    """`span`: local days (both ends included) that count as the period for the user's requests,
    when `sessions` hold prompts from a wider window than `calls` (the dashboard loads everything)"""
    stats = Stats(n_calls=len(calls), span=span)
    by_file: DefaultDict[FileKey, List[Call]] = collections.defaultdict(list)
    for call in calls:
        _add_call(stats, call, sessions, namer)
        by_file[call.file_key].append(call)
    stats.rebuilds = _find_rebuilds(by_file, sessions)
    for meta in sessions.values():
        for r in rate_compactions([c for c in meta.compactions if _in_span(c[0], span)], by_file):
            stats.compact.extra += r.extra
            setattr(stats.compact, r.status, getattr(stats.compact, r.status) + 1)
    for key, sess in stats.by_session.items():
        meta = sessions.get(key)
        sess.compactions = sum(1 for c in meta.compactions if _in_span(c[0], span)) if meta else 0
        if meta:
            stats.turns += sum(1 for p in meta.prompts if p.kind in REQUEST_KINDS and _in_span(p.time, span))
        ttl = _ttl_kind(sess)
        if ttl:
            stats.ttl_sessions[ttl] += 1
        for counter, kind in ((stats.ttl_main, ttl_kind_main(sess)), (stats.ttl_sub, ttl_kind_sub(sess))):
            if kind:
                counter[kind] += 1
        if sess.long_calls:
            lc = stats.long_context
            lc.sessions += 1
            lc.calls += sess.long_calls
            lc.weighted += sess.long_weighted
            lc.uncompacted_sessions += not sess.compactions
    stats.overhead_tokens, stats.overhead_weighted, stats.overhead_raw = _overhead(calls, sessions)
    stats.rereads = _find_rereads(by_file, sessions, namer)
    if hotspots:
        stats.hotspots_hidden = namer.private
        stats.hotspots = [] if namer.private else find_hotspots(calls, sessions)
        stats.waste = find_waste(calls, sessions, span)
    stats.n_sessions = len(stats.by_session)
    stats.n_subagents = len({c.file_key for c in calls if c.is_subagent})
    return stats


def _add_call(stats: Stats, call: Call, sessions: Mapping[SessionKey, SessionMeta],
              namer: Namer) -> None:
    w, raw = call.weighted, call.raw
    stats.weighted += w
    stats.tokens.update(call.tokens)
    stats.weighted_by_type.update(call.weighted_by_type)

    activities = call_activities(call)
    for key, share in activities:
        key = namer.activity(key)  # --private: an anonymous MCP server (mcp-N), as in Tools
        stats.by_activity[key].add(w * share, raw * share)
        if call.is_subagent:
            stats.by_activity_sub[key].add(w * share, raw * share)
    stats.by_model[call.model].add(w, raw)
    project = namer.project(sessions.get(call.session_key), call.session_key[0])
    stats.by_project[project].add(w, raw)
    stats.by_side["sub" if call.is_subagent else "main"].add(w, raw, call.context)
    if call.is_subagent:
        agent_type = namer.agent_type(call.agent_type) if call.agent_type \
            else L("(nieznany typ)", "(unknown type)")
        stats.by_agent_type[agent_type].add(w, raw, call.context)

    loc = call.time.astimezone()
    day = stats.by_day[f"{loc:%Y-%m-%d} {weekday(loc.date())}"]
    day.date = loc.date()
    day.add(call, activities)
    week = stats.by_week[week_key(loc)]
    week.date = loc.date() - datetime.timedelta(days=loc.weekday())
    week.add(call, activities)

    for lo, hi, name in CTX_BUCKETS:
        if lo <= call.context < hi:
            b = stats.by_context[name]
            b.weighted += w
            b.raw += raw
            b.calls += 1
            b.reading += call.weighted_by_type["cache_read"] + call.weighted_by_type["input"]
            b.reading_raw += call.tokens["cache_read"] + call.tokens["input"]
            if call.is_subagent:
                b.sub_weighted += w
            break

    s = stats.by_session[call.session_key]
    s.weighted += w
    s.raw += raw
    s.calls += 1
    s.writes_5m += call.tokens["cache_write_5m"]
    s.writes_1h += call.tokens["cache_write_1h"]
    if call.is_subagent:
        s.subagent_weighted += w
        s.sub_writes_5m += call.tokens["cache_write_5m"]
        s.sub_writes_1h += call.tokens["cache_write_1h"]
    else:
        s.max_context = max(s.max_context, call.context)
        if call.context >= LONG_CONTEXT:
            s.long_calls += 1
            s.long_weighted += w
            s.long_raw += raw


def rewritten_tokens(call: Call, prev: Call) -> int:
    """raw tokens of a rebuild: what the call wrote to the cache beyond the growth of the context"""
    written = call.tokens["cache_write_5m"] + call.tokens["cache_write_1h"]
    return max(0, written - max(0, call.context - prev.context))


def iter_rebuilds(calls: Iterable[Call]) -> Iterator[Tuple[Call, Call, float, float, float]]:
    """(call, previous call of the same file, minutes between them, extra weight, lifetime of
    the cache in minutes) for every call where an expired cache made most of the context be
    written again. The extra weight counts only what had been in the cache before: the growth
    of the context since the previous call (new content) would have been written anyway. Only calls of `calls` are reported, but a loaded call takes its previous call
    and the lifetime from the whole loaded window (`Call.prev`, `Call.ttl_before`): the previous
    call may be left out by a filter. A call built by hand (no `prev`) uses the call before it
    in `calls`."""
    by_file: DefaultDict[FileKey, List[Call]] = collections.defaultdict(list)
    for call in calls:
        by_file[call.file_key].append(call)
    for file_calls in by_file.values():
        ttl: float = TTL_MINUTES["5m"]  # of the last cache write before `call` in `calls`
        before: Optional[Call] = None
        for call in file_calls:
            if before is not None:
                ttl = ttl_after(before.tokens, ttl)
            prev, life = call.prev, call.ttl_before
            if prev is None:
                prev, life = before, ttl
            before = call
            if prev is None:
                continue
            written = call.tokens["cache_write_5m"] + call.tokens["cache_write_1h"]
            if call.context < MIN_REBUILD_CTX or written < 0.5 * call.context:
                continue
            if call.tokens["cache_read"] >= 0.5 * prev.context:
                continue  # the cache hit: the new content is not a rebuild
            gap = (call.time - prev.time).total_seconds() / 60
            waste = cache_rewrite_waste(call.tokens, call.model) * rewritten_tokens(call, prev) / written
            yield call, prev, gap, waste, ttl if life is None else life


def rebuild_cause(prev: Call, call: Call, compactions: List[datetime.datetime],
                  ttl: float, prompts: Sequence[Prompt] = ()) -> str:
    """what made the cache miss: the transcript shows the model and compactions, and the pause
    against the lifetime of the cache; the rest changed the start of the conversation"""
    if prev.model != call.model:
        return CAUSE_MODEL
    if any(prev.time < t <= call.time for t in compactions):
        return CAUSE_COMPACT
    if (call.time - prev.time).total_seconds() / 60 > ttl:
        if call.is_subagent:
            return CAUSE_SUB_EXPIRED
        between = [p.kind for p in prompts if prev.time < p.time <= call.time]
        if "notif" in between and not any(k in REQUEST_KINDS for k in between):
            return CAUSE_BG_WAIT
        return CAUSE_EXPIRED
    return CAUSE_OTHER


def rate_compactions(compactions: Iterable[Sequence[Any]],
                     by_file: Mapping[FileKey, Sequence[Call]]) -> List[CompactRating]:
    """rates every /compact: the summarising call starts `duration` before the boundary record, and
    the cache is alive if the pause since the last call of the file is within its lifetime. A cold
    one reads the whole conversation (preTokens, else the context of the last call) at the price of
    a cache write instead of a cache read; the call is not in the transcript, so this is an
    estimate, kept apart from the logged cost. `compactions`: Compaction or (time, file_key)."""
    out = []
    for item in compactions:
        c = Compaction(*item)
        calls = by_file.get(c.file_key) or ()
        start = c.time - datetime.timedelta(milliseconds=c.duration_ms or 0)
        i = bisect.bisect_left([x.time for x in calls], start)  # calls before the start
        prev = calls[i - 1] if i else None
        if prev is None:
            out.append(CompactRating(c.time, c.file_key, COMPACT_UNKNOWN, c.trigger, c.pre, c.post,
                                     None, 0.0))
            continue
        gap = (start - prev.time).total_seconds() / 60
        ttl = ttl_after(prev.tokens, prev.ttl_before if prev.ttl_before is not None else TTL_MINUTES["5m"])
        cold = gap > ttl
        extra = compact_cold_extra(c.pre if c.pre else prev.context, prev.model, ttl) if cold else 0.0
        out.append(CompactRating(c.time, c.file_key, COMPACT_COLD if cold else COMPACT_WARM,
                                 c.trigger, c.pre, c.post, gap, extra))
    return out


def _find_rebuilds(by_file: Mapping[FileKey, List[Call]],
                   sessions: Mapping[SessionKey, SessionMeta]) -> Rebuilds:
    """expired cache: the context was mostly written again instead of read from the cache"""
    out = Rebuilds()
    all_calls = (c for calls in by_file.values() for c in calls)
    for call, prev, gap, waste, ttl in iter_rebuilds(all_calls):
        meta = sessions.get(call.session_key)
        compactions = [c[0] for c in meta.compactions if c[1] == call.file_key] if meta else []
        cause = rebuild_cause(prev, call, compactions, ttl, meta.prompts if meta else ())
        rewritten = rewritten_tokens(call, prev)
        out.count += 1
        out.waste += waste
        out.rewritten += rewritten
        out.rewritten_by_cause[cause] += rewritten
        out.by_gap[gap_bucket(gap)] += 1
        out.by_ttl_gap[TTL_PAST if gap > ttl else TTL_WITHIN] += 1
        out.by_cause[cause] += 1
        out.waste_by_cause[cause] += waste
        s = out.by_session[call.session_key]
        s.count += 1
        s.waste += waste
        s.rewritten += rewritten
        s.longest_gap = max(s.longest_gap, gap)
        out.top.append(RebuildEvent(waste, call.time, call.file_key, call.context, gap, cause,
                                    rewritten))
    out.top.sort(key=lambda e: -e.waste)
    out.top = out.top[:TOP_REBUILDS]
    return out


def _ttl_of(writes_5m: int, writes_1h: int) -> Optional[str]:
    """the cache lifetime the writes mostly used, None when there were none"""
    total = writes_5m + writes_1h
    if not total:
        return None
    if writes_1h >= 0.9 * total:
        return "1h"
    if writes_5m >= 0.9 * total:
        return "5m"
    return "mixed"


def _ttl_kind(s: SessionStats) -> Optional[str]:
    """the cache lifetime a session's writes (main conversation and subagents) mostly used"""
    return _ttl_of(s.writes_5m, s.writes_1h)


def ttl_kind_main(s: SessionStats) -> Optional[str]:
    """the cache lifetime the main conversation's writes mostly used"""
    return _ttl_of(s.writes_5m - s.sub_writes_5m, s.writes_1h - s.sub_writes_1h)


def ttl_kind_sub(s: SessionStats) -> Optional[str]:
    """the cache lifetime the subagents' writes mostly used"""
    return _ttl_of(s.sub_writes_5m, s.sub_writes_1h)


def _overhead(calls: List[Call], sessions: Mapping[SessionKey, SessionMeta]
              ) -> Tuple[float, float, float]:
    """(median context of the first call of a main conversation, weight of re-reading that part
    in every call, raw tokens of the same): the fixed part is system prompt, tools, CLAUDE.md and the skill list.

    Only conversations that truly start inside `calls` count: their first call ever (not merely
    the first one in the range) is among the calls, and the file does not open with a compact
    summary. Narrowed to the middle of a conversation, or after a resume, there is no start: 0."""
    first: Dict[FileKey, Call] = {}
    for call in calls:
        if not call.is_subagent and call.file_key[2] is None:
            first.setdefault(call.file_key, call)
    contexts = []
    for key, call in first.items():
        meta = sessions.get(call.session_key)
        if meta and call.context and key not in meta.continued and \
                meta.first_calls.get(key) == call.time:
            contexts.append(call.context)
    if not contexts:
        return 0.0, 0.0, 0.0
    contexts.sort()
    median = float(contexts[len(contexts) // 2])
    reread = raw = 0.0
    for call in calls:
        if call.context and not call.is_subagent and call.file_key[2] is None:
            share = min(1.0, median / call.context)
            reread += call.weighted_by_type["cache_read"] * share
            raw += call.tokens["cache_read"] * share
    return median, reread, raw


def _read_range(tool_input: Mapping) -> Tuple[float, float]:
    try:
        first = int(tool_input.get("offset") or 1)
        limit = tool_input.get("limit")
        return (first, first + int(limit) - 1) if limit else (first, float("inf"))
    except (TypeError, ValueError):
        return 1, float("inf")


_IMAGE_EXT = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp")


def _find_rereads(by_file: Mapping[FileKey, List[Call]],
                  sessions: Mapping[SessionKey, SessionMeta], namer: Namer) -> Rereads:
    """re-reads: Read of a line range that is already in context (no edit, compaction or Bash command
    naming the file since); images do not count, their name is usually reused for a new picture"""
    events: DefaultDict[FileKey, list] = collections.defaultdict(list)
    for file_key, calls in by_file.items():
        for call in calls:
            for tool_id, (name, tool_input) in call.tools.items():
                if name == "Bash":
                    # a command naming a file (a screenshot, a build, sed -i) may have changed it
                    events[file_key].append((call.time, "bash", str(tool_input.get("command") or ""),
                                             None, None))
                    continue
                path = str(tool_input.get("file_path") or "")
                if not path:
                    continue
                if name in _EDIT_TOOLS:
                    events[file_key].append((call.time, "edit", path, None, None))
                elif name == "Read":
                    events[file_key].append((call.time, "read", path, _read_range(tool_input),
                                             tool_id))
    for meta in sessions.values():
        for c in meta.compactions:
            t, file_key = c[0], c[1]
            if file_key in events:
                events[file_key].append((t, "compact", None, None, None))

    out = Rereads()
    for evs in events.values():
        evs.sort(key=lambda e: e[0])
        in_context: DefaultDict[str, list] = collections.defaultdict(list)
        for _t, kind, path, rng, tool_id in evs:
            if kind == "compact":
                in_context.clear()
            elif kind == "edit":
                in_context.pop(path, None)
            elif kind == "bash":
                for known in [p for p in in_context if os.path.basename(p) in path]:
                    del in_context[known]
            elif path.lower().endswith(_IMAGE_EXT):
                out.reads += 1  # the same image name read again is almost always a new picture
            else:
                out.reads += 1
                if any(max(rng[0], r[0]) <= min(rng[1], r[1]) for r in in_context[path]):
                    out.repeats += 1
                    out.files[namer.file(path)] += 1
                    out.repeat_ids.add(tool_id)
                in_context[path].append(rng)
    return out

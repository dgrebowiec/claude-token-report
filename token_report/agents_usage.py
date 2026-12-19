"""Subagent runs and skills: who was started, how often and what it cost.

A run is one subagent transcript (one `file_key`). A skill costs twice. Its header (the line of the
skill list) goes into every conversation and every subagent that can use skills, used or not, and
again after a /compact. Its text costs only when it is used: the text of SKILL.md goes into the conversation when the skill is loaded, the next call writes it to
the cache and every later call reads it again until /compact (the method of a tool result,
waste.py). The work done after the skill was loaded is not its cost. The raw number counts the
same text once for every call that had it in its context.

A run is credited to a skill when the skill was loaded in the conversation that started the run,
after the last request of the user and the last /compact before it. With two skills loaded the run
is credited to both, so these numbers do not add up; they are not a part of the skill's cost.
"""
from __future__ import annotations

import bisect
import collections
import datetime
from dataclasses import dataclass, field
from typing import (TYPE_CHECKING, Any, DefaultDict, Dict, List, Mapping, NamedTuple, Optional, Sequence, Set,
                    Tuple)

from .i18n import L
from .waste import (CHARS_PER_TOKEN, _day_in_span, compaction_times, iter_tool_results, kept_weight, result_raw,
                    result_weight)

if TYPE_CHECKING:
    from .naming import Namer
    from .transcripts import Call, FileKey, SessionKey, SessionMeta

Span = Tuple[Optional[datetime.date], Optional[datetime.date]]


@dataclass
class AgentRun:
    file_key: "FileKey"
    agent_type: str
    task: str  # "" with --private
    start: datetime.datetime
    end: datetime.datetime
    calls: int = 0
    weighted: float = 0.0
    raw: int = 0
    context: float = 0.0  # sum of the calls' context sizes
    max_context: int = 0
    tool_id: Optional[str] = None  # the Agent tool use that started it
    models: DefaultDict[str, float] = field(default_factory=lambda: collections.defaultdict(float))


def agent_name(call: "Call", namer: "Namer") -> str:
    return namer.agent_type(call.agent_type) if call.agent_type else L("(nieznany typ)", "(unknown type)")


def agent_runs(calls: Sequence["Call"], namer: "Namer") -> List[AgentRun]:
    """one row per subagent transcript with calls here, the costliest first"""
    runs: Dict["FileKey", AgentRun] = {}
    for c in calls:
        if not c.is_subagent:
            continue
        r = runs.get(c.file_key)
        if r is None:
            r = runs[c.file_key] = AgentRun(c.file_key, agent_name(c, namer), namer.topic(c.agent_task), c.time, c.time,
                                            tool_id=c.agent_tool)
        r.start, r.end = min(r.start, c.time), max(r.end, c.time)
        r.calls += 1
        r.weighted += c.weighted
        r.raw += c.raw
        r.context += c.context
        r.max_context = max(r.max_context, c.context)
        r.models[c.model] += c.weighted
    return sorted(runs.values(), key=lambda r: (-r.weighted, r.start))


class SkillEvent(NamedTuple):
    time: datetime.datetime
    skill: str
    uses: int


@dataclass
class SkillCost:
    """what a skill cost and started, in one session or in all of them"""
    uses: int = 0
    weighted: float = 0.0  # its text
    raw: float = 0.0
    head_weighted: float = 0.0  # its line in the skill list
    head_raw: float = 0.0
    agents: DefaultDict[str, int] = field(default_factory=lambda: collections.defaultdict(int))  # type -> runs
    agents_weighted: float = 0.0
    agents_raw: int = 0


@dataclass
class SkillUse(SkillCost):
    name: str = ""
    main_uses: int = 0  # Skill tool in the main conversation, or a typed /name
    sub_uses: int = 0  # in a subagent: the Skill tool, or preloaded by the agent's definition
    sizes: List[int] = field(default_factory=list)  # tokens of its text, one per known load
    loaded_by: DefaultDict[str, int] = field(default_factory=lambda: collections.defaultdict(int))
    # agent type -> uses, "" = the main conversation
    head_tokens: int = 0  # its longest line in a skill list
    head_contexts: Set["FileKey"] = field(default_factory=set)  # conversations and subagents that listed it
    sessions: Dict["SessionKey", SkillCost] = field(default_factory=dict)

    @property
    def total(self) -> float:
        return self.weighted + self.head_weighted

    @property
    def used_sessions(self) -> int:
        return sum(1 for s in self.sessions.values() if s.uses or s.weighted)


def _full_name(folder: str, known: Mapping[str, Any]) -> str:
    """the listed name of a skill directory: a plugin skill is listed as `plugin:folder`"""
    if folder in known:
        return folder
    return next((k for k in known if k.endswith(":" + folder)), folder)


def _writer(file_calls: Sequence["Call"], t: datetime.datetime) -> Optional["Call"]:
    """the call that wrote a text put into the conversation file at `t`; None when it is not in the
    filter (file_calls: the calls of that file here, in time order)"""
    i = bisect.bisect_left([c.time for c in file_calls], t)
    writer = file_calls[i] if i < len(file_calls) else None
    return None if writer is None or (writer.prev is not None and writer.prev.time >= t) else writer


def skill_usage(calls: Sequence["Call"], sessions: Mapping["SessionKey", "SessionMeta"], namer: "Namer",
                span: Span = (None, None), runs: Sequence[AgentRun] = ()
                ) -> Tuple[List[SkillUse], List[SkillEvent]]:
    """(one row per skill used or listed in these calls, the costliest first; every use in time)"""
    rows: Dict[str, SkillUse] = {}
    events: List[SkillEvent] = []
    starts: DefaultDict["FileKey", List[Tuple[datetime.datetime, str]]] = collections.defaultdict(list)
    by_file: DefaultDict["FileKey", List["Call"]] = collections.defaultdict(list)
    for c in calls:
        by_file[c.file_key].append(c)
    for file_calls in by_file.values():
        file_calls.sort(key=lambda c: c.time)
    keys = {c.session_key for c in calls}
    metas = {k: sessions[k] for k in keys if k in sessions}
    linked = {x.tool_id: x for m in metas.values() for x in m.skill_loads if x.tool_id}
    compactions = compaction_times(metas)

    def places(name: str, key: "SessionKey") -> Tuple[SkillUse, SkillCost]:
        name = namer.skill(name)
        r = rows.setdefault(name, SkillUse(name=name))
        return r, r.sessions.setdefault(key, SkillCost())

    def use(name: str, t: datetime.datetime, file_key: "FileKey", by: Optional["Call"] = None) -> None:
        """`by`: a call of the subagent that loaded it, None in the main conversation"""
        r, part = places(name, file_key[:2])
        r.uses += 1
        part.uses += 1
        if by is None:
            r.main_uses += 1
        else:
            r.sub_uses += 1
        r.loaded_by["" if by is None else agent_name(by, namer)] += 1
        events.append(SkillEvent(t, r.name, 1))
        starts[file_key].append((t, r.name))

    def text(name: str, key: "SessionKey", tokens: int, weighted: float, raw: float) -> None:
        places(name, key)[0].sizes.append(tokens)
        for x in places(name, key):
            x.weighted += weighted
            x.raw += raw

    for res in iter_tool_results(calls, sessions):
        name = str(res.input.get("skill") or "") if res.name == "Skill" else ""
        if not name:
            continue
        call = res.call
        use(name, call.time, call.file_key, call if call.is_subagent else None)
        load = linked.get(res.tool_id)
        if load:
            tokens = int(load.chars / CHARS_PER_TOKEN)
            text(name, call.session_key, tokens, result_weight(tokens, res), result_raw(tokens, res))

    for key, meta in metas.items():
        for p in meta.prompts:
            if p.kind == "skill_command" and _day_in_span(p.time, span):
                use(p.text.split()[0].lstrip("/"), p.time, (key[0], key[1], None))
        for load in meta.skill_loads:
            writer = None if load.tool_id else _writer(by_file.get(load.file_key) or [], load.time)
            if writer is None:
                continue
            name = _full_name(load.folder, meta.skills)
            if writer.is_subagent:  # in the main conversation the typed /name is already a use
                use(name, load.time, load.file_key, writer)
            tokens, later = int(load.chars / CHARS_PER_TOKEN), (writer.later or 0) + 1
            text(name, key, tokens, kept_weight(tokens, later, writer), tokens * later)
        for listing in meta.listings:
            writer = _writer(by_file.get(listing.file_key) or [], listing.time)
            if writer is None or _last(compactions.get(listing.file_key), writer.time) > listing.time:
                continue  # dropped by a /compact before any call read it
            later = (writer.later or 0) + 1
            per_token = kept_weight(1, later, writer)
            for name, chars in listing.skills.items():
                tokens = int(chars / CHARS_PER_TOKEN)
                r, part = places(name, key)
                r.head_tokens = max(r.head_tokens, tokens)
                r.head_contexts.add(listing.file_key)
                for x in (r, part):
                    x.head_weighted += tokens * per_token
                    x.head_raw += tokens * later

    _credit_runs(runs, calls, metas, compactions, starts, rows)
    return sorted(rows.values(), key=lambda r: (-r.total, -r.uses, r.name)), events


_NEVER = datetime.datetime.min.replace(tzinfo=datetime.timezone.utc)


def _last(times: Optional[Sequence[datetime.datetime]], t: datetime.datetime) -> datetime.datetime:
    """the last of the sorted `times` not after `t`"""
    i = bisect.bisect_right(times or [], t)
    return times[i - 1] if times and i else _NEVER


def _credit_runs(runs: Sequence[AgentRun], calls: Sequence["Call"],
                 metas: Mapping["SessionKey", "SessionMeta"],
                 compactions: Mapping["FileKey", List[datetime.datetime]],
                 starts: Mapping["FileKey", List[Tuple[datetime.datetime, str]]],
                 rows: Mapping[str, SkillUse]) -> None:
    """adds each run to the skills loaded in its parent conversation (see the module text)"""
    parents = {tid: c for c in calls for tid, (name, _) in c.tools.items() if name in ("Agent", "Task")}
    requests = {k: sorted(p.time for p in m.prompts if p.kind != "notif") for k, m in metas.items()}
    for run in runs:
        parent = parents.get(run.tool_id)
        if parent is None or parent.file_key not in starts:
            continue
        since = _last(compactions.get(parent.file_key), parent.time)
        if not parent.is_subagent:
            since = max(since, _last(requests.get(parent.session_key), parent.time))
        for name in {n for t, n in starts[parent.file_key] if since <= t < parent.time}:
            for x in (rows[name], rows[name].sessions[parent.session_key]):
                x.agents[run.agent_type] += 1
                x.agents_weighted += run.weighted
                x.agents_raw += run.raw

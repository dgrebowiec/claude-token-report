"""Habit card: every area of using Claude Code rated good / needs work / bad, with what it cost
and what to do about it — also when it is fine.

The status of an area comes from its cost as a share of the total usage (COST_GOOD_PCT /
COST_BAD_PCT), and that cost is also the headline `metric` (percent of usage); the old ratio of the
area (share of unused skills, tokens of overhead ...) is `detail`, and `cost_rule` says in one
sentence how the cost is counted. Only the project map has no cost (a count, rated by its own
rule). An area without enough data is "na", never "good": also when its own sample (MIN_SAMPLE:
main conversations, tool results or file reads) is below the minimum. `habits()` works on any set
of calls: the whole period, one session or one week (`hotspots=False` when `aggregate()` ran
without the project map and the shell / skill analysis: those areas are then "na").

`cost_weighted` is in weighted tokens and counts only the avoidable part: what the expired cache
cost over a live one, the part of a result above its limit (with its re-reads), the part of the
long context above the limit, what a cheaper model would save, the excess of searching or output
above its "good" limit.
"""
from __future__ import annotations

import collections
import math
import os
import re
from dataclasses import dataclass, field
from typing import (TYPE_CHECKING, Any, Collection, Counter, DefaultDict, Dict, Iterable, List, Mapping,
                    Optional, Sequence, Set, Tuple)

from .classify import EXPLORE_KEYS, activity_name, call_activities
from .formatting import fmt_num, fmt_tok_local, home_relative, pct
from .hotspots import LARGE_FILE, LONG_INSTRUCTIONS
from .i18n import L, plural
from .pricing import model_weight, weighted_by_type
from .report_text import cause_name
from .stats import CAUSE_COMPACT, CAUSE_EXPIRED, CAUSE_MODEL, FEW_CALLS, LONG_CONTEXT, Stats
from .tips import (CHEAP_MODEL, CHEAP_MODEL_NAME, cheaper_ratio, COST_GOOD_PCT, EXPENSIVE_MODEL_WEIGHT, EXPLORE_GOOD_PCT, HOTSPOT_TIP_PROJECTS,
                   OUTPUT_GOOD_TOKENS, REREAD_MIN_READS, SUB_GOOD_PCT, UNUSED_SKILLS_MIN,
                   action_bash_rule, action_cache, avoidable_count, avoidable_waste, action_explore,
                   action_large_file, action_long_context,
                   action_long_instructions, action_model, action_named_skill, action_output,
                   action_project_map, action_unused_skills, subagent_note)
from .tools_usage import tool_key
from .waste import CHARS_PER_TOKEN, NOISY_TOKENS, advice, iter_tool_results, result_weight

if TYPE_CHECKING:
    from .naming import Namer
    from .transcripts import Call, FileKey, SessionKey, SessionMeta

GOOD, MINOR, WARN, BAD, NA = "good", "minor", "warn", "bad", "na"
STATUS_ORDER = (BAD, WARN, MINOR, GOOD, NA)  # how the card lists them

# "good" limits of the shares that are partly unavoidable: the cost counts only what is above them
LONG_CTX_GOOD_PCT = 10  # share of usage in calls with a long context (LONG_CONTEXT)
# no tip for these: the fixed start of a conversation (system prompt, tools, CLAUDE.md, skills),
# Claude Code alone is ~15-20k tokens of it
OVERHEAD_GOOD_TOKENS = 25_000
# large results of tools other than Bash (Bash has its own area): only the part above this counts,
# re-read until the next /compact
BIG_RESULT_TOKENS = 5_000  # ≈ 10.5k characters (2.1 characters per token), about 250 lines of code
# subagents for broad searches: the share of the searching and reading that should be done in subagents
SUB_EXPLORE_MIN_PCT = 10  # below this share of usage there is little searching to hand over
SUB_SAVING = 0.5  # assumption: a subagent's search costs about half of the same in the main chat

# activities a cheaper model handles as well (model choice area)
SIMPLE_AGENT_SHARE = 0.8  # an agent is "simple" when this share of its usage is simple activities
SIMPLE_ACTIVITIES = frozenset(EXPLORE_KEYS | {"bash_git", "bash_fileops", "bash_wait", "bg",
                                              "todo"})

# the status of every rated area comes from its cost as a share of the total usage
MINOR_MIN_PCT = 0.1  # below: good (the habit costs next to nothing); from here: minor
COST_BAD_PCT = 5  # above: bad; in between: needs work

# the minimum sample of every area: ((unit, count), ...), all of them needed, checked in order. A
# heuristic like the rating limits, not a measurement: below it the area is "na" (no cost in the
# score, no advice), because one long conversation or a handful of tool results says little about
# a habit. The units are what the rating really comes from: the main conversations with calls in
# the range (how conversations go: their length, pauses, model, searching), the tool results /
# file reads (areas made of single results; they also need the conversations: a result's cost
# grows with how long it stays in its conversation, so one conversation still decides), the
# conversations with a skill listing. The card of one session (`habits(min_sample=False)`) skips
# the CONVERSATIONS minimum: it describes that conversation.
CONVERSATIONS, SKILL_CONVERSATIONS = "conversations", "skill_conversations"
BASH_RESULTS, TOOL_RESULTS, FILE_READS = "bash_results", "tool_results", "file_reads"
MIN_CONVERSATIONS = 3
MIN_RESULTS = 20
_CONV = (CONVERSATIONS, MIN_CONVERSATIONS)
MIN_SAMPLE: Dict[str, Tuple[Tuple[str, int], ...]] = {
    "cache": (_CONV,),  # a pause in one conversation is not a habit
    "long_context": (_CONV,),  # one long conversation is not a habit
    "bash_noise": (_CONV, (BASH_RESULTS, MIN_RESULTS)),
    "model": (_CONV,),  # the model is chosen per conversation / agent definition
    "skills": ((SKILL_CONVERSATIONS, MIN_CONVERSATIONS),),  # each conversation's own listing
    "project_map": (_CONV,),  # "looked up again" needs several conversations
    "rereads": (_CONV, (FILE_READS, REREAD_MIN_READS)),  # the same limit as the terminal tip
    "explore": (_CONV,),
    "output": (_CONV,),
    "overhead": (_CONV,),
    "big_results": (_CONV, (TOOL_RESULTS, MIN_RESULTS)),  # results other than Bash, known size
    "subagents": (_CONV,),
}

SCORE_TAU = 25  # score = 100 * exp(-sum of the rated costs in % / SCORE_TAU): each 1 pp takes ~4% off
DO_FIRST = 3
TOP_EVIDENCE = 3  # sessions linked from one area


def status_name(status: str) -> str:
    return {GOOD: L("dobrze", "good"), MINOR: L("drobne", "minor"), WARN: L("do poprawy", "needs work"),
            BAD: L("źle", "bad"), NA: L("brak danych", "no data")}[status]


@dataclass
class Habit:
    key: str
    title: str
    status: str  # GOOD / MINOR / WARN / BAD / NA
    metric: Dict[str, Any]  # the cost as % of usage {"value": 7.2, "unit": "%"}; value None when "na"
    thresholds: Dict[str, Any]  # {"good": 2, "bad": 5, "unit": "%", "rating": "cost", ...}
    cost_weighted: float  # weighted tokens it cost or could save; 0 when it cannot be counted
    why: str  # why it matters
    verdict: str  # what the data shows
    actions: List[str] = field(default_factory=list)
    evidence: List[Dict[str, str]] = field(default_factory=list)  # {"view": ..., "session": ...}
    detail: Optional[Dict[str, Any]] = None  # the area's own ratio: {"value", "unit", "label"}
    cost_rule: str = ""  # one sentence: how the cost is counted
    conclusion: str = ""  # one plain sentence by status (empty when "na")

    def to_json(self, total: float) -> Dict[str, Any]:
        value = self.metric.get("value")
        return {"key": self.key, "title": self.title, "status": self.status,
                "status_name": status_name(self.status),
                "metric": dict(self.metric, value=None if value is None else round(value, 2)),
                "thresholds": self.thresholds,
                "detail": None if self.detail is None else dict(
                    self.detail, value=None if self.detail["value"] is None
                    else round(self.detail["value"], 2)),
                "cost_rule": self.cost_rule, "conclusion": self.conclusion,
                "cost_weighted": round(self.cost_weighted, 1),
                "cost_pct": round(pct(self.cost_weighted, total), 2) if total else 0.0,
                "why": self.why, "verdict": self.verdict, "actions": self.actions,
                "evidence": self.evidence}


def _cost_status(cost: float, total: float) -> str:
    """the status of an area: what it costs as a share of the total usage (good below
    MINOR_MIN_PCT, minor below COST_GOOD_PCT, bad above COST_BAD_PCT); the ratio the card shows
    does not decide it. The costs are excess over a norm, so any real cost means the habit is off"""
    share = pct(cost, total) if total else 0.0
    return (GOOD if share < MINOR_MIN_PCT else MINOR if share < COST_GOOD_PCT
            else BAD if share > COST_BAD_PCT else WARN)


def conclusion_text(status: str, cost_pct: Optional[float], has_cost: bool = True,
                    few_calls: Optional[int] = None) -> str:
    """the one-sentence conclusion of an area by its status (cost_pct: its share of usage).
    few_calls: the number of calls when the sample is small (< FEW_CALLS): a bad or warn rating
    then does not say "start here" and is marked as indicative"""
    p = fmt_num(cost_pct or 0.0)
    if few_calls is not None and status in (WARN, BAD):
        head = L("Do poprawy" if status == WARN else "Źle", "Needs work" if status == WARN else "Bad")
        calls_pl = plural(few_calls, ("wywołanie", "wywołania", "wywołań"), ("call", "calls"))
        return L(f"{head}: kosztuje {p}% zużycia. Próbka jest mała ({few_calls} {calls_pl}), "
                 f"więc ocena jest orientacyjna.",
                 f"{head}: it costs {p}% of usage. The sample is small ({few_calls} {calls_pl}), "
                 f"so the rating is indicative.")
    if status == GOOD:
        return L("W porządku: nic tu nie trzeba zmieniać.", "Fine: nothing to change here.")
    if status == MINOR:
        if not has_cost:
            return L("Do drobnej poprawy: kosztu nie da się policzyć, ale uzupełnienie mapy "
                     "projektu oszczędzi Claude'owi szukania.",
                     "Minor fix: the cost cannot be counted, but completing the project map "
                     "saves Claude from searching.")
        return L(f"Do drobnej poprawy: nawyk nie jest idealny, ale kosztuje tylko {p}% zużycia. "
                 f"Popraw przy okazji, nie w pierwszej kolejności.",
                 f"Minor fix: the habit is not perfect, but it costs only {p}% of usage. "
                 f"Fix it along the way, not first.")
    if status == WARN:
        return L(f"Do poprawy: kosztuje {p}% zużycia. Od {COST_GOOD_PCT}% warto się tym zająć.",
                 f"Needs work: it costs {p}% of usage. From {COST_GOOD_PCT}% it is worth your time.")
    if status == BAD:
        return L(f"Źle: kosztuje {p}% zużycia. To jedno z miejsc, w których tracisz najwięcej. "
                 f"Zacznij od tego.",
                 f"Bad: it costs {p}% of usage. This is one of the places where you lose the "
                 f"most. Start here.")
    return ""


def _cost_limits() -> Dict[str, Any]:
    """the limits of an area rated by cost: its cost as % of usage (the metric)"""
    return {"minor": MINOR_MIN_PCT, "good": COST_GOOD_PCT, "bad": COST_BAD_PCT, "unit": "%",
            "higher_is_better": False, "rating": "cost"}


def _detail(value: float, unit: str, label: str) -> Dict[str, Any]:
    """the area's own ratio, shown under the cost"""
    return {"value": value, "unit": unit, "label": label}


def _rated(c: "_Ctx", key: str, title: str, status: str, cost: float, detail: Dict[str, Any],
           why: str, verdict: str, actions: List[str], evidence: List[Dict[str, str]],
           limits: Dict[str, Any]) -> Habit:
    """a rated area: the headline is its cost as % of usage"""
    return Habit(key, title, status, {"value": pct(cost, c.total) if c.total else 0.0, "unit": "%"},
                 limits, cost, why, verdict, actions, evidence, detail)


def _excess(value: float, good: float, total: float) -> float:
    """weighted tokens above the good limit of a share (percent of total)"""
    return max(0.0, value - good) / 100 * total


# --------------------------------------------------------------------------- facts from calls

@dataclass
class _Facts:
    """what the areas need beyond Stats, collected in one pass over the calls"""
    explore_main: float = 0.0
    explore_sub: float = 0.0
    simple: float = 0.0  # weighted tokens of the agents that did (almost) only simple activities
    simple_expensive: float = 0.0  # ... of those on a model of EXPENSIVE_MODEL_WEIGHT or more
    model_saving: float = 0.0  # what those would weigh less on CHEAP_MODEL
    simple_agents: int = 0  # how many such agents (a conversation or a subagent run)
    saving_by_type: Dict[str, float] = field(default_factory=dict)  # model_saving by agent type
    # ("" is the main conversation; a type of the user's is named by the Namer)
    known_results: int = 0  # tool results of a known size
    other_results: int = 0  # ... of them not from Bash (the large results area)
    conversations: Set["SessionKey"] = field(default_factory=set)  # with a main-conversation call
    reread_cost: float = 0.0  # result cost of the repeated Read results (Rereads.repeat_ids)
    out_main: float = 0.0  # weighted output tokens: main conversation
    out_sub: float = 0.0  # ... subagents
    out_parts: Dict[str, float] = field(default_factory=dict)  # weighted output by OUTPUT_PARTS
    main_reads: List[Any] = field(default_factory=list)  # (context, cache-read weight, session) per main call
    long_cost: float = 0.0  # the part of long-context calls (main conversation) above LONG_CONTEXT
    big_count: int = 0
    big_cost: float = 0.0
    big_tools: Counter[str] = field(default_factory=collections.Counter)
    big_by_session: DefaultDict["SessionKey", float] = field(
        default_factory=lambda: collections.defaultdict(float))

    @property
    def explore(self) -> float:
        return self.explore_main + self.explore_sub


# where the output tokens go. Thinking is not stored in transcripts, so it is the remainder after
# the estimated visible text and tool-call inputs (it also holds the small per-call overhead).
OUTPUT_PARTS = ("text", "edits", "bash", "agents", "tools", "thinking")
_EDIT_TOOLS = frozenset({"Write", "Edit", "MultiEdit", "NotebookEdit"})
_AGENT_TOOLS = frozenset({"Agent", "Task"})


def _string_chars(value: Any) -> int:
    if isinstance(value, str):
        return len(value)
    if isinstance(value, dict):
        return sum(_string_chars(v) for v in value.values())
    if isinstance(value, list):
        return sum(_string_chars(v) for v in value)
    return 0


def output_parts(call: "Call") -> Dict[str, float]:
    """the weighted output of one call split by OUTPUT_PARTS; characters become tokens at
    CHARS_PER_TOKEN (the same measured ratio as for tool results), scaled down if they would
    exceed the call's output"""
    out_tokens = call.tokens.get("output", 0)
    weighted = call.weighted_by_type.get("output", 0.0)
    chars = dict.fromkeys(OUTPUT_PARTS, 0.0)
    chars["text"] = float(call.text_chars)
    for name, tool_input in call.tools.values():
        part = ("edits" if name in _EDIT_TOOLS else "bash" if name == "Bash"
                else "agents" if name in _AGENT_TOOLS else "tools")
        chars[part] += _string_chars(tool_input)
    if not out_tokens or not weighted:
        return dict.fromkeys(OUTPUT_PARTS, 0.0)
    est = {k: v / CHARS_PER_TOKEN for k, v in chars.items() if k != "thinking"}
    total = sum(est.values())
    if total > out_tokens:
        est = {k: v * out_tokens / total for k, v in est.items()}
        total = out_tokens
    est["thinking"] = out_tokens - total
    return {k: weighted * v / out_tokens for k, v in est.items()}


def _collect(calls: Sequence["Call"],
             sessions: Optional[Mapping["SessionKey", "SessionMeta"]],
             namer: Optional["Namer"] = None,
             repeat_ids: Collection[Any] = ()) -> _Facts:
    facts = _Facts()
    # per agent (the conversation or one subagent run): its weighted tokens, those of simple
    # activities and the saving a cheaper model would give on them. The model is chosen per
    # agent, so only an agent that did simple things throughout is judged.
    units: Dict["FileKey", List[float]] = collections.defaultdict(lambda: [0.0, 0.0, 0.0, 0.0])
    unit_type: Dict["FileKey", str] = {}
    for call in calls:
        if call.file_key not in unit_type:
            unit_type[call.file_key] = ((namer.agent_type(call.agent_type) if namer else call.agent_type)
                                        if call.is_subagent and call.agent_type
                                        else L("(nieznany typ)", "(unknown type)") if call.is_subagent else "")
        ow = call.weighted_by_type.get("output", 0.0)
        if call.is_subagent:
            facts.out_sub += ow
        else:
            facts.conversations.add(call.session_key)
            facts.out_main += ow
            if call.context:
                facts.main_reads.append((call.context, call.weighted_by_type.get("cache_read", 0.0),
                                         call.session_key))
                if call.context >= LONG_CONTEXT:  # input side only: output does not grow with context
                    facts.long_cost += ((call.context - LONG_CONTEXT) / call.context
                                        * max(0.0, call.weighted - ow))
        for part, w in output_parts(call).items():
            facts.out_parts[part] = facts.out_parts.get(part, 0.0) + w
        expensive = model_weight(call.model) >= EXPENSIVE_MODEL_WEIGHT
        unit = units[call.file_key]
        unit[0] += call.weighted
        for key, share in call_activities(call):
            w = call.weighted * share
            if key in EXPLORE_KEYS:
                if call.is_subagent:
                    facts.explore_sub += w
                else:
                    facts.explore_main += w
            if key in SIMPLE_ACTIVITIES:
                unit[1] += w
                if expensive:
                    cheap = sum(weighted_by_type(call.tokens, CHEAP_MODEL).values())
                    unit[3] += max(0.0, call.weighted - cheap) * share
        if expensive:
            unit[2] += call.weighted
    for key, (total, simple, expensive_w, saving) in units.items():
        if total and simple / total >= SIMPLE_AGENT_SHARE:
            facts.simple_agents += 1
            facts.simple += total
            if expensive_w:
                facts.simple_expensive += expensive_w
                facts.model_saving += saving
                kind = unit_type[key]
                facts.saving_by_type[kind] = facts.saving_by_type.get(kind, 0.0) + saving

    # tool results: re-read by the later calls of the conversation up to the next /compact
    for res in iter_tool_results(calls, sessions):
        if res.tokens is None:
            continue
        facts.known_results += 1
        call = res.call
        if res.name == "Read" and res.tool_id in repeat_ids:
            facts.reread_cost += result_weight(res.tokens, res)
        if res.name == "Bash":
            continue
        facts.other_results += 1
        if res.tokens < BIG_RESULT_TOKENS:
            continue
        cost = result_weight(res.tokens - BIG_RESULT_TOKENS, res)
        facts.big_count += 1
        facts.big_cost += cost
        facts.big_tools[tool_key(res.name, namer)[1]] += 1
        facts.big_by_session[call.session_key] += cost
    return facts


# --------------------------------------------------------------------------- the areas

class _Ctx:
    def __init__(self, stats: Stats, facts: _Facts, namer: Optional["Namer"], hotspots: bool,
                 cwds: Sequence[str] = (), min_sample: bool = True, by_model: bool = False):
        self.by_model = by_model  # a model filter: requests cannot be attributed to one model
        self.stats, self.facts, self.namer, self.hotspots = stats, facts, namer, hotspots
        self.min_sample = min_sample  # False for the card of one session (see MIN_SAMPLE)
        self.cwds = cwds  # directories of the sessions in range (project CLAUDE.md lookup)
        self.total = stats.weighted
        # the status is the cost share of this usage, exact at any size: only no data is "na"
        self.few = stats.n_calls == 0 or self.total <= 0
        self.private = bool(namer and namer.private)


def _session_links(keys: Iterable["SessionKey"]) -> List[Dict[str, str]]:
    out, seen = [], set()
    for key in keys:
        if key[1] in seen:
            continue
        seen.add(key[1])
        out.append({"view": "session", "session": key[1]})
        if len(out) == TOP_EVIDENCE:
            break
    return out


def _na(key: str, title: str, why: str, reason: str, limits: Dict[str, Any], unit: str,
        actions: Optional[List[str]] = None) -> Habit:
    return Habit(key, title, NA, {"value": None, "unit": unit}, limits, 0.0, why, reason,
                 actions or [])


def _few(c: _Ctx) -> str:
    return L("Brak wywołań w tym zakresie.", "No calls in this range.")


def _not_computed() -> str:
    return L("Za mało danych: w tym widoku ten obszar nie jest liczony.",
             "Too little data: this area is not computed in this view.")


def _cache(c: _Ctx) -> Habit:
    key, title = "cache", L("Wygasły cache", "Expired cache")
    why = L("Po przerwie dłuższej niż czas życia cache (5 minut lub godzina) cała rozmowa jest "
            "zapisywana do cache od nowa, a zapis waży ponad 10 razy więcej niż odczyt.",
            "After a pause longer than the cache lifetime (5 minutes or an hour) the whole "
            "conversation is written to the cache again, and a write weighs over 10 times more "
            "than a read.")
    limits = _cost_limits()
    s = c.stats
    cached = s.tokens["cache_read"] + s.tokens["cache_write_5m"] + s.tokens["cache_write_1h"]
    if c.few:
        return _na(key, title, why, _few(c), limits, "%")
    if not cached:
        return _na(key, title, why, L("Za mało danych: wywołania nie korzystały z cache.",
                                      "Too little data: the calls did not use the cache."),
                   limits, "%")
    rb = s.rebuilds
    waste = avoidable_waste(rb)
    n_avoid = avoidable_count(rb)
    value = pct(waste, c.total)
    status = _cost_status(waste, c.total)
    actions = [action_cache()]
    if rb.count:
        n_exp, n_model = rb.by_cause[CAUSE_EXPIRED], rb.by_cause[CAUSE_MODEL]
        unavoidable = rb.count - n_avoid
        rest = ""
        if unavoidable:
            rest = L(f" Pozostałe {unavoidable}× liczymy osobno, bez kosztu. Zdarzyły się po /compact, "
                     f"w subagentach, przy czekaniu na zadanie w tle lub z nieznanej przyczyny.",
                     f" The other {unavoidable}× are counted separately, at no cost. They happened after "
                     f"/compact, in subagents, while waiting for a background task, or for an unknown cause.")
        if n_avoid:
            cause = max((CAUSE_EXPIRED, CAUSE_MODEL), key=lambda k: rb.waste_by_cause[k])
            verdict = L(f"Cache wygasł {n_exp}× po przerwie w głównej rozmowie, a model zmieniono "
                        f"{n_model}×. To {fmt_num(value, digits=1)}% zużycia ({fmt_tok_local(waste)} tokenów ważonych), "
                        f"którego dało się uniknąć. Najwięcej kosztowała przyczyna „{cause_name(cause)}”."
                        f"{rest}",
                        f"The cache expired {n_exp}× after a pause in the main conversation and the "
                        f"model was switched {n_model}×. That is {fmt_num(value, digits=1)}% of usage "
                        f"({fmt_tok_local(waste)} weighted tokens) that could have been avoided. The costliest "
                        f"cause was “{cause_name(cause)}”.{rest}")
            if cause == CAUSE_MODEL:
                actions.insert(0, L("Nie zmieniaj modelu (/model) w środku długiej rozmowy. Po zmianie "
                                    "cały kontekst zapisuje się od nowa. Zmień model przy nowej rozmowie.",
                                    "Do not switch the model (/model) in the middle of a long "
                                    "conversation. The whole context is written again after a switch. Switch it when "
                                    "you start a new conversation."))
            elif s.ttl_main["5m"] > s.ttl_main["1h"]:
                actions.append(L("Większość rozmów zapisuje cache na 5 minut. Jeśli pracujesz z przerwami, "
                                 "wróć do rozmowy przed upływem 5 minut albo zacznij nową od /clear.",
                                 "Most conversations write the cache for 5 minutes. If you work with "
                                 "breaks, return within 5 minutes or start a new one with /clear."))
        else:
            verdict = L(f"Rozmowa była zapisana od nowa {rb.count}×, ale żadnej z tych przebudów nie "
                        f"dało się uniknąć. Zdarzyły się po /compact, w subagentach, przy czekaniu na zadanie "
                        f"w tle lub z nieznanej przyczyny, więc nic nie kosztują.",
                        f"The conversation was written again {rb.count}×, but none of these rewrites could "
                        f"have been avoided. They happened after /compact, in subagents, while waiting for a "
                        f"background task, or for an unknown cause, so they cost nothing.")
            if rb.by_cause[CAUSE_COMPACT]:
                actions.append(L("Po /compact pierwszy zapis cache jest nieunikniony. Rób /compact na "
                                 "końcu etapu pracy, a nie co kilka wywołań.",
                                 "The first cache write after /compact is unavoidable. Run /compact at the "
                                 "end of a stage of work, not every few calls."))
    else:
        verdict = L("Cache ani razu nie wygasł w środku rozmowy.",
                    "The cache never expired in the middle of a conversation.")
    cp = s.compact
    if cp.warm + cp.cold:
        verdict += L(f" /compact przed przerwą: {cp.warm}×, po przerwie: {cp.cold}×"
                     + (f", co kosztowało szacunkowo {fmt_tok_local(cp.extra)} tokenów ważonych więcej (poza sumą)" if cp.cold else "") + ".",
                     f" /compact before a break: {cp.warm}×, after one: {cp.cold}×"
                     + (f", which cost about {fmt_tok_local(cp.extra)} weighted tokens more (not in the total)" if cp.cold else "") + ".")
    if cp.cold:
        actions.append(L("Rób /compact przed przerwą, póki cache żyje. Po przerwie płacisz za całą rozmowę od nowa.",
                         "Run /compact before a break, while the cache is alive. After a break you pay for the "
                         "whole conversation again."))
    evidence = [{"view": "cache"}] + _session_links(e.file_key[:2] for e in rb.top)
    return _rated(c, key, title, status, waste,
                  _detail(n_avoid, "count", plural(n_avoid, ("raz", "razy", "razy"), ("time", "times")) + L(
                      " cache wygasł w głównej rozmowie lub zmieniono model",
                      " the cache expired in the main conversation or the model changed")),
                  why, verdict, actions, evidence, limits)


def _long_context(c: _Ctx) -> Habit:
    key, title = "long_context", L("Długie rozmowy", "Long conversations")
    k = LONG_CONTEXT // 1000
    why = L(f"Każde wywołanie czyta całą dotychczasową rozmowę, więc przy kontekście od {k}k "
            f"jedno wywołanie obciąża limit kilka razy mocniej niż w krótkiej rozmowie.",
            f"Every call reads the whole conversation so far, so with {k}k of context or more one "
            f"call weighs several times more than in a short conversation.")
    limits = _cost_limits()
    if c.few:
        return _na(key, title, why, _few(c), limits, "%")
    s = c.stats
    value = pct(s.long_context_weighted(), c.total)
    lc = s.long_context
    cost = c.facts.long_cost
    verdict = L(f"Wywołania przy kontekście od {k}k to {value:.0f}% zużycia. Samo czytanie tej "
                f"części kontekstu, która przekraczała {k}k, to {fmt_num(pct(cost, c.total))}%.",
                f"Calls with {k}k of context or more are {value:.0f}% of usage. Reading just the "
                f"part of the context above {k}k is {fmt_num(pct(cost, c.total))}%.")
    if lc.sessions:
        verdict += L(f" Rozmowy, które przekroczyły {LONG_CONTEXT // 1000}k kontekstu: "
                     f"{lc.sessions}, w tym bez /compact: {lc.uncompacted_sessions}.",
                     f" Conversations that went past {LONG_CONTEXT // 1000}k of context: "
                     f"{lc.sessions}, of them without /compact: {lc.uncompacted_sessions}.")
    actions = [action_long_context()]
    if lc.uncompacted_sessions:
        actions.append(L(f"Gdy rozmowa przekroczy ok. {k}k, użyj /compact z krótką wskazówką, co "
                         f"zachować (np. /compact zostaw plan i otwarte błędy).",
                         f"When a conversation passes about {k}k, run /compact with a short hint "
                         "on what to keep (e.g. /compact keep the plan and open bugs)."))
    long_sessions = sorted((k for k, v in s.by_session.items() if v.long_calls),
                           key=lambda k: -s.by_session[k].long_weighted)
    evidence = [{"view": "context"}] + _session_links(long_sessions)
    return _rated(c, key, title, _cost_status(cost, c.total), cost,
                  _detail(value, "%", L(f"zużycia w wywołaniach z kontekstem od {k}k",
                                        f"of usage in calls with {k}k of context or more")),
                  why, verdict, actions, evidence, limits)


def _bash_noise(c: _Ctx) -> Habit:
    key, title = "bash_noise", L("Szum z poleceń Bash", "Bash output noise")
    why = L("Wynik polecenia zostaje w rozmowie i jest czytany ponownie przy każdym kolejnym "
            "wywołaniu, więc długie, nieograniczone wyjście kosztuje wielokrotnie.",
            "A command's result stays in the conversation and is read again on every following "
            "call, so long, unlimited output is paid for many times.")
    limits = _cost_limits()
    w = c.stats.waste
    if c.few:
        return _na(key, title, why, _few(c), limits, "%")
    if not c.hotspots:
        return _na(key, title, why, _not_computed(), limits, "%")
    if not w.bash_results:
        return _na(key, title, why, L("Za mało danych: brak wyników poleceń Bash.",
                                      "Too little data: no Bash results."), limits, "%")
    value = pct(w.noisy_weighted, c.total)
    verdict = L(f"Długie wyniki Bash bez ograniczenia wyjścia to {fmt_num(value)}% zużycia (ok. "
                f"{fmt_tok_local(w.noisy_tokens)} tokenów w {w.bash_results} wynikach poleceń).",
                f"Long Bash results with no output limit are {fmt_num(value)}% of usage (about "
                f"{fmt_tok_local(w.noisy_tokens)} tokens across {w.bash_results} command results).")
    actions = []
    if w.families:
        top = w.families[0]
        if c.private:
            actions.append(advice(top.name)[:1].upper() + advice(top.name)[1:] + ".")
        else:
            verdict += L(f" Najwięcej: {top.name} ({top.unlimited}×).",
                         f" The biggest: {top.name} ({top.unlimited}×).")
            actions.append(f"{top.name}: {advice(top.name)}.")
    actions.append(action_bash_rule())
    cost = w.noisy_excess_weighted
    excess = fmt_num(pct(cost, c.total))
    verdict += L(f" Część ponad próg {NOISY_TOKENS // 1000}k to {excess}%.",
                 f" The part above the {NOISY_TOKENS // 1000}k threshold is {excess}%.")
    return _rated(c, key, title, _cost_status(cost, c.total), cost,
                  _detail(value, "%", L("zużycia w długich wynikach Bash bez ograniczenia wyjścia",
                                        "of usage in long Bash results with no output limit")),
                  why, verdict, actions, [{"view": "tools", "tool": "Bash"}], limits)


def _model(c: _Ctx) -> Habit:
    key, title = "model", L("Wybór modelu", "Model choice")
    why = L(f"Drogi model obciąża limit ok. {cheaper_ratio():.0f}× szybciej niż {CHEAP_MODEL_NAME} "
            "(względem Haiku różnica jest dużo większa). Agent, który tylko czyta pliki, szuka "
            "albo robi git, zrobi to równie dobrze na tańszym modelu. Oceniamy cały przebieg "
            "agenta (rozmowę lub subagenta), a nie pojedyncze wywołania. Model wybiera się raz, "
            "na początku, bo zmiana w trakcie przebudowuje cache.",
            f"An expensive model uses the limit about {cheaper_ratio():.0f}× faster than "
            f"{CHEAP_MODEL_NAME} (compared with Haiku the difference is much larger). An agent that only reads "
            "files, searches or runs git does it just as well on a cheaper model. We judge a whole "
            "agent run (a conversation or a subagent), not single calls. The model is chosen once, "
            "at the start, because switching midway rewrites the cache.")
    limits = _cost_limits()
    f = c.facts
    if c.few:
        return _na(key, title, why, _few(c), limits, "%")
    if not f.simple:
        return _na(key, title, why, L("Za mało danych: żaden agent nie robił samych prostych czynności.",
                                      "Too little data: no agent did only simple activities."), limits, "%")
    value = pct(f.simple_expensive, f.simple)
    pc = int(SIMPLE_AGENT_SHARE * 100)
    verdict = L(f"Agenci, którzy robili niemal wyłącznie proste czynności (czytanie, szukanie, "
                f"git, pliki), czyli co najmniej {pc}% swojego zużycia: {f.simple_agents}. {value:.0f}% ich zużycia poszło "
                f"na drogi model. Rozmów z mieszaną pracą nie oceniamy.",
                f"Agents that did almost only simple activities (reading, searching, git, files), "
                f"meaning at least {pc}% of their usage: {f.simple_agents}. {value:.0f}% of their usage ran on an "
                f"expensive model. We do not judge conversations with mixed work.")
    if c.stats.by_model:
        top_model, top = max(c.stats.by_model.items(), key=lambda kv: kv[1].weighted)
        verdict += L(f" Najwięcej zużycia: {top_model} ({pct(top.weighted, c.total):.0f}%).",
                     f" Most usage: {top_model} ({pct(top.weighted, c.total):.0f}%).")
    if f.saving_by_type and f.model_saving > 0:
        kind, _ = max(f.saving_by_type.items(), key=lambda kv: kv[1])
        label = kind or L("główna rozmowa", "main conversation")
        verdict += L(f" Najwięcej oszczędności: {label}. Sprawdź, czy ten agent tylko pobiera dane, czy je ocenia.",
                     f" The biggest saving: {label}. Check whether this agent only fetches data or judges it.")
    actions = [action_model(),
               L("Subagentom do szukania ustaw tańszy model (pole model: w definicji agenta).",
                 "Give search subagents a cheaper model (the model: field of the agent definition).")]
    return _rated(c, key, title, _cost_status(f.model_saving, c.total), f.model_saving,
                  _detail(value, "%", L("zużycia prostych agentów na drogim modelu",
                                        "of the simple agents' usage on an expensive model")),
                  why, verdict, actions, [{"view": "overview"}], limits)


def _skills_cost(c: _Ctx) -> Optional[float]:
    """what the unused skills' descriptions cost: their share of each main-conversation call's
    context x its cache-read weight, with the unused skills of that call's own conversation;
    None without a skill listing; independent of the overhead estimate (the overhead area
    subtracts it). Needs only the skill usage, so it also works without the project map"""
    sk = c.stats.waste.skills
    if c.few or not sk.conversations or not sk.available:
        return None
    cache: Dict[Any, int] = {}
    total = 0.0
    for ctx, reads, key in c.facts.main_reads:
        if key not in cache:
            cache[key] = sk.unused_tokens_of(key)
        total += min(1.0, cache[key] / ctx) * reads
    return total


def _skills(c: _Ctx) -> Habit:
    key, title = "skills", L("Skille", "Skills")
    why = L("Opis każdego dostępnego skilla trafia do kontekstu rozmowy, w której jest na liście, "
            "także gdy skill nigdy nie jest używany. Skill, który pasował, a nie został wywołany, nie pomógł.",
            "Every available skill's description goes into the context of each conversation that "
            "lists it, even when the skill is never used. A skill that fitted but was not invoked did not "
            "help.")
    limits = _cost_limits()
    sk = c.stats.waste.skills
    if not c.min_sample:  # the card of one session: nearly every skill is unused in one conversation
        return _na(key, title, why, L(
            "Oceniane dla okresu, nie dla jednej rozmowy: w jednej rozmowie prawie każdy skill jest nieużywany.",
            "Rated for a period, not for one conversation: in one conversation almost every skill is unused."),
            limits, "%")
    if c.few:
        return _na(key, title, why, _few(c), limits, "%")
    if not c.hotspots:
        return _na(key, title, why, _not_computed(), limits, "%")
    if not sk.conversations or not sk.available:
        return _na(key, title, why, L("Za mało danych: transkrypty nie zawierają listy skilli.",
                                      "Too little data: the transcripts have no skill listing."),
                   limits, "%")
    unused = sk.unused()
    named = [r for r in unused if r.named_in]
    share = len(unused) / len(sk.available)
    value = share * 100
    many = len(sk.available) >= UNUSED_SKILLS_MIN
    unused_tokens = sk.mean_unused_tokens()
    cost = _skills_cost(c) or 0.0
    status = _cost_status(cost, c.total)
    verdict = L(f"{len(unused)} z {len(sk.available)} skilli nie zostało ani razu użytych "
                f"(średnio ok. {fmt_tok_local(unused_tokens)} tokenów opisów na rozmowę).",
                f"{len(unused)} of {len(sk.available)} skills were never used "
                f"(on average about {fmt_tok_local(unused_tokens)} tokens of descriptions per conversation).")
    actions = []
    if unused and many:
        actions.append(action_unused_skills())
    if named:
        top = max(named, key=lambda r: r.named_in)
        name = c.namer.skill(top.name) if c.namer else top.name
        where = plural(top.named_in, ("rozmowie", "rozmowach", "rozmowach"),
                       ("conversation", "conversations"))
        verdict += L(f" Skill „{name}” był wspomniany w {top.named_in} {where}, a nie został "
                     f"wywołany.",
                     f" The skill “{name}” was named in {top.named_in} {where} and was not "
                     f"invoked.")
        actions.append(action_named_skill(name))
    if not actions:
        actions.append(L("Nowym skillom pisz krótki, konkretny opis. Ładuje się on w każdej rozmowie, w której skill jest na liście.",
                         "Give new skills a short, concrete description. It loads in every "
                         "conversation that lists the skill."))
    return _rated(c, key, title, status, cost,
                  _detail(value, "%", L("nieużywanych skilli", "of skills unused")),
                  why, verdict, actions, [{"view": "tools", "tool": "Skill"}], limits)


def _project_map(c: _Ctx) -> Habit:
    key, title = "project_map", L("Mapa projektu i CLAUDE.md", "Project map and CLAUDE.md")
    why = L("Czego nie ma w CLAUDE.md, tego Claude szuka od nowa w każdej rozmowie. Za długi "
            "CLAUDE.md też kosztuje: ładuje się w całości przy każdym wywołaniu.",
            "What CLAUDE.md does not say, Claude looks up again in every conversation. A CLAUDE.md "
            "that is too long costs too: all of it loads with every call.")
    limits = {"good": 0, "bad": None, "unit": "count", "higher_is_better": False,
              "rating": "ratio"}  # no cost to count: the status comes from the findings
    s = c.stats
    if c.few:
        return _na(key, title, why, _few(c), limits, "count")
    if not c.hotspots:
        return _na(key, title, why, _not_computed(), limits, "count")
    if s.hotspots_hidden:
        return _na(key, title, why, L("Ukryte przy --private, bo nazwy plików i symboli zdradzają "
                                      "projekt.", "Hidden with --private, because file and symbol names "
                                      "would reveal the project."), limits, "count")
    if not c.facts.explore:
        return _na(key, title, why, L("Za mało danych: brak szukania i czytania kodu.",
                                      "Too little data: no searching or reading of code."),
                   limits, "count")
    missing = [(i, p) for p in s.hotspots[:HOTSPOT_TIP_PROJECTS] for i in p.missing()]
    missing.sort(key=lambda ip: -ip[0].uses)
    long_files = [(f, p) for p in s.hotspots for f in p.long_instructions()]
    large = [(i, p) for p in s.hotspots for i in p.files if (i.lines or 0) >= LARGE_FILE]
    parts, actions = [], []
    if missing:
        examples = ", ".join(f"{os.path.basename(i.name)} ({i.uses}×)" for i, _ in missing[:3])
        parts.append(L(f"Claude w kilku rozmowach szukał tych samych rzeczy ({len(missing)}), np. "
                       f"{examples}, a raport nie znalazł ich w CLAUDE.md.",
                       f"Claude looked up the same things in several conversations "
                       f"({len(missing)}), e.g. {examples}, and the report did not find them in "
                       f"CLAUDE.md."))
        actions.append(action_project_map() + L(". Szkic: claude-token-report --project-map.",
                                                ". A draft: claude-token-report --project-map."))
    for f, p in long_files:
        parts.append(L(f"{f.name} w {home_relative(p.root)} ma {f.lines} linii (zalecane < "
                       f"{LONG_INSTRUCTIONS}).",
                       f"{f.name} in {home_relative(p.root)} has {f.lines} lines (advised < "
                       f"{LONG_INSTRUCTIONS})."))
    if long_files:
        actions.append(action_long_instructions())
    if large:
        item, p = max(large, key=lambda ip: ip[0].uses)
        parts.append(L(f"{os.path.basename(item.name)} ({os.path.basename(p.root)}) ma {item.lines} "
                       f"linii i był czytany {item.uses}×.",
                       f"{os.path.basename(item.name)} ({os.path.basename(p.root)}) has "
                       f"{item.lines} lines and was read {item.uses}×."))
        actions.append(action_large_file())
    # its cost cannot be counted, so it is never rated above "minor"
    status = MINOR if long_files or missing or large else GOOD
    if not parts:
        parts.append(L("Claude nie szukał w kółko tych samych rzeczy, a CLAUDE.md ma rozsądną "
                       "długość.", "Claude did not look up the same things again and again, and "
                       "CLAUDE.md has a sensible length."))
        actions.append(L("Aktualizuj mapę projektu w CLAUDE.md, gdy zmienia się struktura kodu.",
                         "Update the project map in CLAUDE.md when the code layout changes."))
    return Habit(key, title, status, {"value": float(len(missing)), "unit": "count"}, limits, 0.0,
                 why, " ".join(parts), actions, [])


def _rereads(c: _Ctx) -> Habit:
    key, title = "rereads", L("Ponowne odczyty plików", "Repeated file reads")
    why = L("Claude już widzi fragment pliku, który jest w rozmowie i się nie zmienił. "
            "Ponowny odczyt dokłada te same tokeny drugi raz.",
            "Claude already sees a part of a file that is in the conversation and has not changed. "
            "Reading it again adds the same tokens a second time.")
    limits = _cost_limits()
    rr = c.stats.rereads
    if c.few:
        return _na(key, title, why, _few(c), limits, "%")
    if not rr.reads:
        return _na(key, title, why, L("Za mało danych: brak odczytów plików.",
                                      "Too little data: no file reads."), limits, "%")
    value = pct(rr.repeats, rr.reads)
    verdict = L(f"{value:.0f}% odczytów plików ({rr.repeats} z {rr.reads}) dotyczyło fragmentów, "
                f"które już były w rozmowie (plik nie zmienił się w międzyczasie).",
                f"{value:.0f}% of file reads ({rr.repeats} of {rr.reads}) were for parts already in "
                f"the conversation (the file did not change in between).")
    if rr.files:
        name, n = rr.files.most_common(1)[0]
        verdict += L(f" Najczęściej: {name} ({n}×).", f" Most often: {name} ({n}×).")
    actions = [L("Dopisz do CLAUDE.md: „nie czytaj ponownie pliku, który jest już w rozmowie i nie "
                 "był zmieniany”.",
                 "Add to CLAUDE.md: “do not read a file again if it is already in the "
                 "conversation and has not changed”."),
               L("Przy dużym pliku proś o konkretny fragment (Read z offset/limit).",
                 "For a large file ask for a specific part (Read with offset/limit).")]
    cost = c.facts.reread_cost
    return _rated(c, key, title, _cost_status(cost, c.total), cost,
                  _detail(value, "%", L("odczytów plików, które powtarzały już przeczytany fragment",
                                        "of file reads that repeated a part already read")),
                  why, verdict, actions, [{"view": "cache"}], limits)


def _explore(c: _Ctx) -> Habit:
    key, title = "explore", L("Szukanie i czytanie kodu", "Searching and reading code")
    why = L("Każdy odczyt i wynik szukania zostaje w rozmowie. Gdy Claude wie, gdzie patrzeć, "
            "czyta mniej i szybciej przechodzi do pracy.",
            "Every read and search result stays in the conversation. When Claude knows where to "
            "look, it reads less and gets to work sooner.")
    limits = _cost_limits()
    if c.few:
        return _na(key, title, why, _few(c), limits, "%")
    s, f = c.stats, c.facts
    parts = {k: s.by_activity[k].weighted for k in EXPLORE_KEYS if k in s.by_activity}
    # only the main conversation is judged: searching in a subagent keeps the results out of the
    # main context, which is the recommended practice (see "Subagents for broad searches")
    value = pct(f.explore_main, c.total)
    verdict = L(f"Szukanie i czytanie kodu w głównej rozmowie to {value:.0f}% zużycia "
                f"(subagentów nie liczymy: {pct(f.explore_sub, c.total):.0f}%).",
                f"Searching and reading code in the main conversation is {value:.0f}% of usage "
                f"(subagents are not counted: {pct(f.explore_sub, c.total):.0f}%).")
    if parts and sum(parts.values()):
        top = max(parts, key=lambda k: parts[k])
        verdict += L(f" Najwięcej: {activity_name(top)}.", f" The most: {activity_name(top)}.")
    cost = _excess(value, EXPLORE_GOOD_PCT, c.total)
    return _rated(c, key, title, _cost_status(cost, c.total), cost,
                  _detail(value, "%", L("zużycia na szukanie i czytanie kodu w głównej rozmowie",
                                        "of usage on searching and reading code in the main conversation")),
                  why, verdict, [action_explore()], [{"view": "overview"}], limits)


# a CLAUDE.md line that already asks for short answers (pl / en); only phrases about answers, not a
# bare "krótko" / "concise" (those also appear in "briefly describe the steps")
_CONCISE_RULE = re.compile(
    r"(concise|brief|terse|short)\s+(answers?|repl(y|ies)|responses?)"
    r"|(answer|repl[yi]|respon[ds])\w*\s+(\w+\s+){0,2}(concisely|briefly|tersely)"
    r"|(zwi[ęe][zź]\w*|krótk\w*)\s+(\w+\s+){0,2}odpowi"
    r"|odpowi\w*\s+(\w+\s+){0,2}(zwi[ęe][zź]\w*|krótko)", re.I)


def concise_rule_found(paths: Optional[Iterable[str]] = None,
                       cwds: Iterable[str] = ()) -> bool:
    """whether a CLAUDE.md already asks for concise answers: the files in `paths` (the global
    one by default) and the project CLAUDE.md / .claude/CLAUDE.md of each session directory"""
    if paths is None:
        base = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")
        paths = [os.path.join(base, "CLAUDE.md")]
    paths = list(paths)
    for cwd in cwds:
        paths += [os.path.join(cwd, "CLAUDE.md"), os.path.join(cwd, ".claude", "CLAUDE.md")]
    for path in paths:
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                if _CONCISE_RULE.search(f.read()):
                    return True
        except OSError:
            continue
    return False


def _part_names() -> Dict[str, str]:
    return {"text": L("widoczny tekst", "visible text"),
            "edits": L("kod i treść plików (Write/Edit)", "code and file content (Write/Edit)"),
            "bash": L("polecenia Bash i skrypty", "Bash commands and scripts"),
            "agents": L("prompty dla subagentów", "subagent prompts"),
            "tools": L("wejścia innych narzędzi", "inputs of other tools"),
            "thinking": L("myślenie i narzut (szacunek)", "thinking and overhead (estimate)")}


def _output(c: _Ctx) -> Habit:
    key, title = "output", L("Długość odpowiedzi", "Response length")
    why = L("Token odpowiedzi waży 5 razy więcej niż token wejścia. Odpowiedź to nie tylko tekst "
            "dla ciebie. To też myślenie, kod zapisywany przez Write/Edit, polecenia i skrypty "
            "oraz prompty dla subagentów.",
            "A response token weighs 5 times more than an input token. A response is not just "
            "text for you: it is also thinking, code written by Write/Edit, commands and "
            "scripts, and prompts for subagents.")
    limits = _cost_limits()
    if c.by_model:
        return _na(key, title, why,
                   L("Przy filtrze modelu nie da się przypisać próśb: jedna prośba uruchamia pracę "
                     "kilku modeli.",
                     "With a model filter the requests cannot be attributed: one request starts "
                     "work of several models."), limits, "%")
    if c.few:
        return _na(key, title, why, _few(c), limits, "%")
    f = c.facts
    turns = c.stats.turns
    out = f.out_main + f.out_sub
    if not turns or not out:
        return _na(key, title, why, L("Za mało danych: brak próśb użytkownika w tym okresie.",
                                      "Too little data: no user requests in this period."),
                   limits, "%")
    value = out / turns
    names = _part_names()
    share = {k: pct(f.out_parts.get(k, 0.0), out) for k in OUTPUT_PARTS}
    order = sorted(OUTPUT_PARTS, key=lambda k: -share[k])
    split = ", ".join(f"{names[k]} {share[k]:.0f}%" for k in order if share[k] >= 1)
    verdict = L(
        f"Wyjście modelu to ok. {fmt_tok_local(value)} tokenów ważonych na prośbę (główna rozmowa "
        f"{fmt_tok_local(f.out_main / turns)}, subagenci {fmt_tok_local(f.out_sub / turns)}). "
        f"To {pct(out, c.total):.0f}% zużycia. Podział: {split}.",
        f"Model output is about {fmt_tok_local(value)} weighted tokens per request (main conversation "
        f"{fmt_tok_local(f.out_main / turns)}, subagents {fmt_tok_local(f.out_sub / turns)}). "
        f"That is {pct(out, c.total):.0f}% of usage. Split: {split}.")
    sub_share = pct(f.out_sub, out)
    verdict += L(
        f" Suma na prośbę {'przekracza próg' if value > OUTPUT_GOOD_TOKENS else 'nie przekracza progu'}"
        f" {fmt_tok_local(OUTPUT_GOOD_TOKENS)}. Subagenci stanowią {sub_share:.0f}% wyjścia.",
        f" The per-request total {'exceeds' if value > OUTPUT_GOOD_TOKENS else 'does not exceed'}"
        f" the {fmt_tok_local(OUTPUT_GOOD_TOKENS)} threshold. Subagents account for {sub_share:.0f}% of the output.")
    if share["text"] < 15:
        verdict += L(f" Widoczny tekst to tylko {share['text']:.0f}% wyjścia, więc krótsze odpowiedzi "
                     f"prawie nic nie zmienią.",
                     f" Visible text is only {share['text']:.0f}% of the output, so shorter answers "
                     f"change little.")
    actions = _output_actions(share, pct(f.out_sub, out))
    if concise_rule_found(cwds=c.cwds):
        verdict += L(" W CLAUDE.md jest już reguła zwięzłych odpowiedzi.",
                     " CLAUDE.md already has a concise-answers rule.")
    elif share["text"] >= 15:
        actions.append(L("Wpisz do CLAUDE.md, jakich odpowiedzi chcesz (np. „zwięźle, bez "
                         "podsumowań na końcu”).",
                         "Say in CLAUDE.md what answers you want (e.g. “concise, no closing "
                         "summary”)."))
    cost = max(0.0, value - OUTPUT_GOOD_TOKENS) * turns
    return _rated(c, key, title, _cost_status(cost, c.total), cost,
                  _detail(value, "tokens", L("tokenów wyjścia na prośbę", "output tokens per request")),
                  why, verdict, actions, [{"view": "overview"}], limits)


def _output_actions(share: Dict[str, float], sub_share: float) -> List[str]:
    """advice for the parts of the output that are large; visible text is rarely one of them"""
    actions = []
    if share["thinking"] >= 35:
        actions.append(L("Myślenie to największa część wyjścia. To szacunek, bo transkrypt go nie zapisuje. "
                         "Do zwykłych zadań wybierz niższy effort (/effort medium). Wysoki zostaw na "
                         "trudne.",
                         "Thinking is the biggest part of the output. This is an estimate, because the "
                         "transcript does not store it. For routine tasks pick a lower effort "
                         "(/effort medium). Keep high for hard ones."))
    if share["edits"] >= 15:
        actions.append(L("Proś o małe, punktowe zmiany (Edit) zamiast przepisywania całych "
                         "plików.",
                         "Ask for small, targeted edits instead of rewriting whole files."))
    if share["bash"] >= 20:
        actions.append(L("Długie skrypty (heredoc, python -c) zapisz raz do pliku i uruchamiaj, "
                         "zamiast wklejać je w każdym poleceniu.",
                         "Save long scripts (heredoc, python -c) to a file once and run them, "
                         "instead of pasting them into every command."))
    if sub_share >= 50:
        actions.append(L(f"Subagenci piszą {sub_share:.0f}% wyjścia. Zlecaj im wąskie zadania i "
                         f"proś o krótki wynik.",
                         f"Subagents write {sub_share:.0f}% of the output. Give them narrow tasks "
                         f"and ask for a short result."))
    return actions or [action_output()]


def _overhead(c: _Ctx) -> Habit:
    key, title = "overhead", L("Stały narzut rozmowy", "Fixed conversation overhead")
    why = L("Prompt systemowy, narzędzia (także MCP), CLAUDE.md i lista skilli są na początku "
            "każdej rozmowy i są czytane przy każdym wywołaniu.",
            "The system prompt, tools (MCP too), CLAUDE.md and the skill list start every "
            "conversation and are read with every call.")
    limits = _cost_limits()
    s = c.stats
    if c.few:
        return _na(key, title, why, _few(c), limits, "%")
    if not s.overhead_tokens:
        return _na(key, title, why, L("Za mało danych: w tym zakresie nie zaczyna się żadna rozmowa. Jej pierwsze "
                                      "wywołanie jest poza zakresem albo to kontynuacja po /compact.",
                                      "Too little data: no conversation starts in this range. Its "
                                      "first call is outside it, or it continues after /compact."),
                   limits, "%")
    value = s.overhead_tokens
    share = pct(s.overhead_weighted, c.total)
    verdict = L(f"Stały początek rozmowy ma ok. {fmt_tok_local(value)} tokenów. Jego ponowne czytanie to "
                f"{share:.0f}% zużycia.",
                f"The fixed start of a conversation is about {fmt_tok_local(value)} tokens. Reading it "
                f"again is {share:.0f}% of usage.")
    actions = [L("Wyłącz serwery MCP, których nie używasz (/mcp): ich narzędzia ładują się w "
                 "każdej rozmowie.",
                 "Turn off the MCP servers you do not use (/mcp): their tools load in every "
                 "conversation."),
               action_long_instructions()]
    # the unused skill descriptions are part of the overhead and have their own card
    cost = max(0.0, s.overhead_weighted * max(0.0, value - OVERHEAD_GOOD_TOKENS) / value
               - (_skills_cost(c) or 0.0))
    return _rated(c, key, title, _cost_status(cost, c.total), cost,
                  _detail(value, "tokens", L("tokenów stałego początku rozmowy",
                                             "tokens of the fixed start of a conversation")),
                  why, verdict, actions, [{"view": "cache"}], limits)


def _big_results(c: _Ctx) -> Habit:
    key, title = "big_results", L("Duże wyniki narzędzi", "Large tool results")
    why = L("Duży wynik narzędzia (cały plik, pełna odpowiedź MCP, strona WWW) zostaje w rozmowie "
            "do /compact i jest czytany przy każdym kolejnym wywołaniu.",
            "A large tool result (a whole file, a full MCP answer, a web page) stays in the "
            "conversation until /compact and is read with every following call.")
    limits = _cost_limits()
    f = c.facts
    if c.few:
        return _na(key, title, why, _few(c), limits, "%")
    if not f.known_results:
        return _na(key, title, why, L("Za mało danych: brak wyników narzędzi o znanym rozmiarze.",
                                      "Too little data: no tool results of a known size."),
                   limits, "%")
    value = pct(f.big_cost, c.total)
    actions = []
    if f.big_count:
        tool, n = f.big_tools.most_common(1)[0]
        verdict = L(f"Wyniki narzędzi (poza Bash) ponad {BIG_RESULT_TOKENS // 1000}k tokenów: "
                    f"{f.big_count}. Razem z ponownym czytaniem do /compact "
                    f"kosztują ok. {fmt_num(value)}% zużycia. Liczymy tylko część ponad ten próg, "
                    f"więc to górne oszacowanie. Najwięcej: {tool} ({n}×).",
                    f"Tool results (other than Bash) over {BIG_RESULT_TOKENS // 1000}k tokens: "
                    f"{f.big_count}. With the re-reads until /compact "
                    f"they cost about {fmt_num(value)}% of usage. Only the part above that limit is "
                    f"counted, so this is an upper estimate. The most: {tool} ({n}×).")
        if tool == "Read":
            actions.append(L("Czytaj fragmenty: najpierw grep -n, potem Read z offset/limit, "
                             "zamiast całego dużego pliku.",
                             "Read parts: grep -n first, then Read with offset/limit, instead of "
                             "a whole large file."))
        elif tool.startswith("MCP"):
            actions.append(L("Zawężaj zapytania do narzędzi MCP (filtry, limit, mniej pól).",
                             "Narrow MCP tool queries (filters, a limit, fewer fields)."))
        elif tool in ("Agent", "Task"):
            actions.append(L("Proś subagenta o krótkie podsumowanie zamiast pełnego raportu.",
                             "Ask the subagent for a short summary instead of a full report."))
        elif tool in ("WebFetch", "WebSearch"):
            actions.append(L("Przy WebFetch pytaj o konkretną informację ze strony, nie o całą "
                             "treść.", "With WebFetch ask for a specific piece of the page, not "
                             "all of it."))
    else:
        verdict = L(f"Żaden wynik narzędzia (poza Bash) nie miał ponad {BIG_RESULT_TOKENS // 1000}k "
                    f"tokenów.", f"No tool result (other than Bash) had more than "
                    f"{BIG_RESULT_TOKENS // 1000}k tokens.")
    actions.append(L("Po pracy z dużymi wynikami użyj /compact, żeby Claude nie czytał ich przy kolejnych wywołaniach.",
                     "After working with large results run /compact so Claude does not read them on following calls."))
    top = sorted(f.big_by_session, key=lambda k: -f.big_by_session[k])
    return _rated(c, key, title, _cost_status(f.big_cost, c.total), f.big_cost,
                  _detail(f.big_count, "count", plural(
                      f.big_count, ("wynik narzędzia", "wyniki narzędzi", "wyników narzędzi"),
                      ("tool result", "tool results")) + f" {L('ponad', 'over')} {BIG_RESULT_TOKENS // 1000}k "
                      + L("tokenów", "tokens")),
                  why, verdict, actions, [{"view": "tools"}] + _session_links(top), limits)


def _subagents(c: _Ctx) -> Habit:
    key, title = "subagents", L("Subagenci do szerokiego szukania", "Subagents for broad searches")
    why = L("Subagent szuka we własnym kontekście i oddaje tylko wynik. " + subagent_note(),
            "A subagent searches in its own context and returns only the result. "
            + subagent_note())
    limits = _cost_limits()
    f = c.facts
    if c.few:
        return _na(key, title, why, _few(c), limits, "%")
    if not f.explore:
        return _na(key, title, why, L("Za mało danych: brak szukania i czytania kodu.",
                                      "Too little data: no searching or reading of code."),
                   limits, "%")
    value = pct(f.explore_sub, f.explore)
    explore_share = pct(f.explore, c.total)
    verdict = L(f"Subagenci wykonali {value:.0f}% szukania i czytania kodu "
                f"({fmt_tok_local(f.explore_sub)} z {fmt_tok_local(f.explore)} tokenów ważonych).",
                f"Subagents did {value:.0f}% of the searching and reading of code "
                f"({fmt_tok_local(f.explore_sub)} of {fmt_tok_local(f.explore)} weighted tokens).")
    actions = [L("Przy pytaniach „gdzie jest…”, „jak działa…” w dużym kodzie poproś: „użyj "
                 "subagenta Explore, żeby znalazł…”.",
                 "For “where is…” and “how does… work” questions in a large codebase ask: "
                 "“use the Explore subagent to find…”.")]
    if explore_share < SUB_EXPLORE_MIN_PCT:
        cost = 0.0
        status = GOOD
        verdict += L(f" Szukanie to tylko {explore_share:.0f}% zużycia, więc nie ma czego oddawać.",
                     f" Searching is only {explore_share:.0f}% of usage, so there is little to "
                     f"hand over.")
    else:
        cost = max(0.0, SUB_GOOD_PCT / 100 * f.explore - f.explore_sub) * SUB_SAVING
        status = _cost_status(cost, c.total)
    return _rated(c, key, title, status, cost,
                  _detail(value, "%", L("szukania i czytania kodu zrobili subagenci",
                                        "of the searching and reading of code was done by subagents")),
                  why, verdict, actions, [{"view": "overview"}], limits)


def cost_rule(key: str) -> str:
    """one plain sentence: how the cost of an area is counted"""
    k, big, noisy = LONG_CONTEXT // 1000, BIG_RESULT_TOKENS // 1000, NOISY_TOKENS // 1000
    rules = {
        "cache": L("o ile więcej kosztował ponowny zapis rozmowy do cache niż odczyt z żywego cache",
                   "how much more writing the conversation to the cache again cost than reading "
                   "it from a live cache"),
        "long_context": L(f"czytanie tej części kontekstu, która przekraczała {k}k (w wywołaniach "
                          f"głównej rozmowy, bez wyjścia)",
                          f"reading the part of the context above {k}k (in main-conversation "
                          f"calls, without the output)"),
        "bash_noise": L(f"część nieograniczonych wyników Bash ponad {noisy}k tokenów, razem z "
                        f"ponownym czytaniem do /compact",
                        f"the part of unlimited Bash results above {noisy}k tokens, with the "
                        f"re-reading until /compact"),
        "model": L(f"o ile mniej kosztowaliby ci agenci na {CHEAP_MODEL_NAME}",
                   f"how much less these agents would cost on {CHEAP_MODEL_NAME}"),
        "skills": L("ponowne czytanie opisów nieużywanych skilli przy każdym wywołaniu",
                    "re-reading the descriptions of unused skills on every call"),
        "project_map": L("bez kosztu: ocena z liczby powtarzanych szukań i długości CLAUDE.md",
                         "no cost: rated from the number of repeated searches and the length of "
                         "CLAUDE.md"),
        "rereads": L("rzeczywisty koszt powtórzonych odczytów (z ponownym czytaniem do "
                     "/compact)",
                     "the actual cost of the repeated reads (with the re-reading until "
                     "/compact)"),
        "explore": L(f"nadwyżka ponad {EXPLORE_GOOD_PCT}% zużycia",
                     f"the excess above {EXPLORE_GOOD_PCT}% of usage"),
        "output": L(f"nadwyżka wyjścia ponad {fmt_tok_local(OUTPUT_GOOD_TOKENS)} tokenów ważonych na prośbę",
                    f"the excess of output above {fmt_tok_local(OUTPUT_GOOD_TOKENS)} weighted tokens per "
                    f"request"),
        "overhead": L(f"ponowne czytanie stałego początku ponad {OVERHEAD_GOOD_TOKENS // 1000}k, "
                      f"bez opisów skilli (mają osobną ocenę)",
                      f"re-reading the fixed start above {OVERHEAD_GOOD_TOKENS // 1000}k, without "
                      f"the skill descriptions (they have their own rating)"),
        "big_results": L(f"część wyników ponad {big}k tokenów, razem z ponownym czytaniem do "
                         f"/compact",
                         f"the part of results above {big}k tokens, with the re-reading until "
                         f"/compact"),
        "subagents": L(f"połowa szukania, którego brakuje do {SUB_GOOD_PCT}% całego szukania "
                       f"zrobionego w subagentach. Zakładamy, że szukanie w subagencie kosztuje ok. połowę",
                       f"half of the searching missing to reach {SUB_GOOD_PCT}% of all searching "
                       f"done in subagents. We assume searching in a subagent costs about half"),
    }
    return rules[key]


AREAS = (_cache, _long_context, _bash_noise, _model, _skills, _project_map, _rereads, _explore,
         _output, _overhead, _big_results, _subagents)
AREA_KEYS = ("cache", "long_context", "bash_noise", "model", "skills", "project_map", "rereads",
             "explore", "output", "overhead", "big_results", "subagents")
NEEDS_HOTSPOTS = ("bash_noise", "skills", "project_map")  # "na" without the full aggregate()


def _sample_units() -> Dict[str, Tuple[Tuple[str, ...], Tuple[str, ...]]]:
    """the word forms (pl 1 / 2-4 / 5+, en 1 / more) of every MIN_SAMPLE unit"""
    return {
        CONVERSATIONS: (("rozmowa", "rozmowy", "rozmów"), ("conversation", "conversations")),
        SKILL_CONVERSATIONS: (("rozmowa z listą skilli", "rozmowy z listą skilli", "rozmów z listą skilli"),
                              ("conversation with a skill listing", "conversations with a skill listing")),
        BASH_RESULTS: (("wynik polecenia Bash", "wyniki poleceń Bash", "wyników poleceń Bash"),
                       ("Bash result", "Bash results")),
        TOOL_RESULTS: (("wynik narzędzia innego niż Bash", "wyniki narzędzi innych niż Bash",
                        "wyników narzędzi innych niż Bash"),
                       ("non-Bash tool result", "non-Bash tool results")),
        FILE_READS: (("odczyt pliku", "odczyty plików", "odczytów plików"), ("file read", "file reads")),
    }


def sample_of(c: _Ctx, unit: str) -> int:
    """how many of a MIN_SAMPLE unit these calls have"""
    s, f = c.stats, c.facts
    return {CONVERSATIONS: len(f.conversations), SKILL_CONVERSATIONS: s.waste.skills.conversations,
            BASH_RESULTS: s.waste.bash_results, TOOL_RESULTS: f.other_results,
            FILE_READS: s.rereads.reads}[unit]


def sample_text(unit: str, n: int, need: int) -> str:
    """'not enough data: 2 conversations (needs ≥ 3).'"""
    pl, en = _sample_units()[unit]
    return L(f"Za mało danych: {n} {plural(n, pl, en)} (potrzeba ≥ {need}).",
             f"Not enough data: {n} {plural(n, pl, en)} (needs ≥ {need}).")


def _below_sample(c: _Ctx, h: Habit) -> Habit:
    """a rated area whose sample is below MIN_SAMPLE becomes "na": no cost, no advice; the
    card says how much data there is and how much is needed. An area that is already "na" keeps
    its own reason (no calls, not computed in this view ...)"""
    if h.status == NA:
        return h
    short = next(((unit, n, need) for unit, need in MIN_SAMPLE.get(h.key, ())
                  if (c.min_sample or unit != CONVERSATIONS)
                  for n in (sample_of(c, unit),) if n < need), None)
    if short is None:
        return h
    text = sample_text(*short)
    out = _na(h.key, h.title, h.why, text + L(
        " Ocena z tak małej próbki byłaby przypadkowa. Jedna rozmowa albo jeden wynik waży tu za dużo.",
        " A rating from so small a sample would be chance. One conversation or one result weighs too "
        "much here."), h.thresholds, h.metric.get("unit", "%"))
    out.conclusion = text
    return out


def habits(stats: Stats, calls: Sequence["Call"],
           sessions: Optional[Mapping["SessionKey", "SessionMeta"]] = None,
           namer: Optional["Namer"] = None, hotspots: bool = True,
           min_sample: bool = True, by_model: bool = False) -> List[Habit]:
    """the habit card of these calls, in AREA_KEYS order. `stats` is aggregate() of the same
    calls; `hotspots` says whether it ran with the project map and the waste analysis.
    `min_sample=False`: the card of one session — the minimum number of conversations
    (MIN_SAMPLE) does not apply, and a card from fewer than FEW_CALLS calls is marked as
    indicative instead."""
    cwds = sorted({sessions[k].cwd for k in {c.session_key for c in calls} if sessions and k in sessions
                   and sessions[k].cwd})
    ctx = _Ctx(stats, _collect(calls, sessions, namer, stats.rereads.repeat_ids), namer, hotspots, cwds,
               min_sample, by_model)
    few = stats.n_calls if not min_sample and stats.n_calls < FEW_CALLS else None
    out = []
    for area in AREAS:
        h = area(ctx)
        h.cost_rule = cost_rule(h.key)
        h.conclusion = conclusion_text(h.status, pct(h.cost_weighted, ctx.total),
                                       h.thresholds.get("rating") != "ratio", few)
        out.append(_below_sample(ctx, h))
    return out


# --------------------------------------------------------------------------- overall score

@dataclass
class HabitScore:
    score: Optional[int]  # 0-100, None when no area is rated
    counts: Dict[str, int]  # status -> areas
    do_first: List[Habit]  # the DO_FIRST rated problems that cost the most


def habit_score(items: Sequence[Habit], total: float) -> HabitScore:
    """100 * exp(-S / SCORE_TAU), S = the sum of the rated areas' costs in % of `total` ("na" does not
    count): never zero, and a higher cost of any area never raises it (whatever its status becomes);
    None when no area is rated"""
    counts = {s: 0 for s in STATUS_ORDER}
    for h in items:
        counts[h.status] += 1
    rated = [h for h in items if h.status != NA]
    if not rated:
        return HabitScore(None, counts, [])
    loss = sum(pct(h.cost_weighted, total) for h in rated) if total else 0.0
    score = 100 * math.exp(-loss / SCORE_TAU)
    order = {h.key: i for i, h in enumerate(items)}
    problems = [h for h in rated if h.status in (BAD, WARN)]
    if not problems:
        problems = [h for h in rated if h.status == MINOR]
    problems.sort(key=lambda h: (-h.cost_weighted, h.status != BAD, order[h.key]))
    return HabitScore(int(round(score)), counts, problems[:DO_FIRST])


def habits_json(items: Sequence[Habit], total: float, n_calls: Optional[int] = None
                ) -> Dict[str, Any]:
    """the card as plain JSON types (the /api/habits answer without its filters); `rated` of
    `areas` were rated (the rest is "na": no data or below MIN_SAMPLE); `few` marks a card from
    fewer than FEW_CALLS calls (the session card shows it: there MIN_SAMPLE skips the
    conversations)"""
    sc = habit_score(items, total)
    statuses = [{"key": s, "name": status_name(s), "count": sc.counts[s]} for s in STATUS_ORDER]
    return {
        "score": sc.score,
        "statuses": statuses,
        "do_first": [{"key": h.key, "title": h.title, "status": h.status,
                      "cost_weighted": round(h.cost_weighted, 1),
                      "cost_pct": round(pct(h.cost_weighted, total), 2) if total else 0.0,
                      "action": h.actions[0] if h.actions else ""} for h in sc.do_first],
        "habits": [h.to_json(total) for h in items],
        "rated": sum(1 for h in items if h.status != NA),
        "areas": len(items),
        "total_weighted": round(total, 1),
        "calls": n_calls,
        "few": n_calls is not None and n_calls < FEW_CALLS,
        "few_calls": FEW_CALLS,
    }

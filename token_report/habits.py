"""Habit card: every area of using Claude Code rated good / needs work / bad, with what it cost
and what to do about it — also when it is fine.

The status of an area comes from its cost as a share of the total usage (COST_GOOD_PCT /
COST_BAD_PCT); the metric's own limits (the thresholds of tips.py as "bad", new "good" ones, see
docs/references/dashboard.md) are shown beside it and drawn in the trend. An area without enough data is "na", never
"good". `habits()` works on any set of calls: the whole period, one session or one week
(`hotspots=False` when `aggregate()` ran without the project map and the shell / skill analysis:
those areas are then "na").

`cost_weighted` is in weighted tokens: what the habit cost (expired cache, shell noise, large
results) or, for shares that are partly unavoidable (long conversations, searching, output), the
part above the "good" limit — what reaching that limit would save.
"""
from __future__ import annotations

import bisect
import collections
import os
import re
from dataclasses import dataclass, field
from typing import (TYPE_CHECKING, Any, Counter, DefaultDict, Dict, Iterable, List, Mapping,
                    Optional, Sequence)

from .classify import EXPLORE_KEYS, activity_name, call_activities
from .formatting import fmt_tok, home_relative, pct
from .hotspots import LARGE_FILE, LONG_INSTRUCTIONS
from .i18n import L
from .pricing import model_weight, weighted_by_type
from .report_text import cause_name
from .stats import CAUSE_COMPACT, CAUSE_EXPIRED, CAUSE_MODEL, FEW_CALLS, LONG_CONTEXT, Stats
from .tips import (EXPENSIVE_MODEL_WEIGHT, EXPLORE_PCT, HOTSPOT_TIP_PROJECTS, LONG_CTX_PCT,
                   NOISE_PCT, OUTPUT_BAD_TOKENS, OUTPUT_GOOD_TOKENS, REBUILD_WASTE_PCT, REREAD_MIN_READS, REREAD_PCT,
                   TOP_MODEL_PCT, UNUSED_SKILL_SHARE, UNUSED_SKILLS_MIN, action_bash_rule,
                   action_cache, action_explore, action_large_file, action_long_context,
                   action_long_instructions, action_model, action_named_skill, action_output,
                   action_project_map, action_unused_skills, subagent_note)
from .tools_usage import tool_key
from .waste import CHARS_PER_TOKEN, advice, iter_tool_results, result_weight

if TYPE_CHECKING:
    from .naming import Namer
    from .transcripts import Call, FileKey, SessionKey, SessionMeta

GOOD, WARN, BAD, NA = "good", "warn", "bad", "na"
STATUS_ORDER = (BAD, WARN, GOOD, NA)  # how the card lists them

# "good" limits (new; the "bad" ones are imported from tips.py). Each is roughly a third to a half
# of the tip threshold: a level the owner's own history shows is reachable with the advice applied.
REBUILD_GOOD_PCT = 1  # expired cache: tip above 3%
LONG_CTX_GOOD_PCT = 10  # calls with > 200k context: tip above 20%
NOISE_GOOD_PCT = 0.3  # long unlimited shell results: tip above 1%
TOP_MODEL_GOOD_PCT = 50  # simple activities on an expensive model: tip above 80%
UNUSED_SKILL_GOOD_SHARE = 0.25  # skills never used: tip at 50%
REREAD_GOOD_PCT = 10  # repeated reads: tip above 20%
EXPLORE_GOOD_PCT = 15  # searching and reading code: tip above 25%
# no tip for these: the fixed start of a conversation (system prompt, tools, CLAUDE.md, skills),
# Claude Code alone is ~15-20k tokens of it
OVERHEAD_GOOD_TOKENS, OVERHEAD_BAD_TOKENS = 25_000, 50_000
# large results of tools other than Bash (Bash has its own area); their cost is an upper estimate
# (re-read until the next /compact, which a long conversation may also cut short), hence the
# limits well above NOISE_PCT
BIG_RESULT_TOKENS = 5_000  # ≈ 20k characters, about 500 lines of code
BIG_RESULTS_GOOD_PCT, BIG_RESULTS_BAD_PCT = 5, 15
# subagents for broad searches: share of the searching and reading done in subagents
SUB_GOOD_PCT, SUB_BAD_PCT = 30, 10
SUB_EXPLORE_MIN_PCT = 10  # below this share of usage there is little searching to hand over
SUB_SAVING = 0.5  # assumption: a subagent's search costs about half of the same in the main chat

# activities a cheaper model handles as well (model choice area)
SIMPLE_AGENT_SHARE = 0.8  # an agent is "simple" when this share of its usage is simple activities
SIMPLE_ACTIVITIES = frozenset(EXPLORE_KEYS | {"bash_git", "bash_fileops", "bash_wait", "bg",
                                              "todo"})
CHEAP_MODEL = "claude-sonnet-5"  # what "a cheaper model" is priced as

# the status of every rated area comes from its cost as a share of the total usage
COST_GOOD_PCT = 2  # below: good
COST_BAD_PCT = 5  # above: bad; in between: needs work

SCORE_POINTS = {GOOD: 100, WARN: 50, BAD: 0}
SCORE_FLOOR = 0.1  # every rated area weighs at least this share of the most expensive one
DO_FIRST = 3
TOP_EVIDENCE = 3  # sessions linked from one area


def status_name(status: str) -> str:
    return {GOOD: L("dobrze", "good"), WARN: L("do poprawy", "needs work"),
            BAD: L("źle", "bad"), NA: L("brak danych", "no data")}[status]


@dataclass
class Habit:
    key: str
    title: str
    status: str  # GOOD / WARN / BAD / NA
    metric: Dict[str, Any]  # {"value": 7.2, "unit": "%"}; value None when "na"
    thresholds: Dict[str, Any]  # {"good": 1, "bad": 3, "higher_is_better": False}
    cost_weighted: float  # weighted tokens it cost or could save; 0 when it cannot be counted
    why: str  # why it matters
    verdict: str  # what the data shows
    actions: List[str] = field(default_factory=list)
    evidence: List[Dict[str, str]] = field(default_factory=list)  # {"view": ..., "session": ...}

    def to_json(self, total: float) -> Dict[str, Any]:
        value = self.metric.get("value")
        return {"key": self.key, "title": self.title, "status": self.status,
                "status_name": status_name(self.status),
                "metric": dict(self.metric, value=None if value is None else round(value, 2)),
                "thresholds": self.thresholds,
                "cost_weighted": round(self.cost_weighted, 1),
                "cost_pct": round(pct(self.cost_weighted, total), 2) if total else 0.0,
                "why": self.why, "verdict": self.verdict, "actions": self.actions,
                "evidence": self.evidence}


def _cost_status(cost: float, total: float) -> str:
    """the status of an area: what it costs as a share of the total usage (good below
    COST_GOOD_PCT, bad above COST_BAD_PCT); the ratio the card shows does not decide it"""
    share = pct(cost, total) if total else 0.0
    return GOOD if share < COST_GOOD_PCT else BAD if share > COST_BAD_PCT else WARN


def _limits(good: Optional[float], bad: Optional[float], unit: str,
            higher_is_better: bool = False, by_cost: bool = True) -> Dict[str, Any]:
    """`good` / `bad`: the limits of the metric shown (tips.py thresholds, the trend's reference
    line); `rating` says what decides the status: the cost (`cost_good` / `cost_bad`, percent of
    usage) or, for areas whose cost cannot be counted, the metric's own rule"""
    out: Dict[str, Any] = {"good": good, "bad": bad, "unit": unit,
                           "higher_is_better": higher_is_better,
                           "rating": "cost" if by_cost else "ratio"}
    if by_cost:
        out.update(cost_good=COST_GOOD_PCT, cost_bad=COST_BAD_PCT)
    return out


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
    known_results: int = 0  # tool results of a known size
    read_cost: float = 0.0  # result cost of all Read results
    out_main: float = 0.0  # weighted output tokens: main conversation
    out_sub: float = 0.0  # ... subagents
    out_parts: Dict[str, float] = field(default_factory=dict)  # weighted output by OUTPUT_PARTS
    main_reads: List[Any] = field(default_factory=list)  # (context, cache-read weight) per main call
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


def _compaction_times(sessions: Optional[Mapping["SessionKey", "SessionMeta"]]
                      ) -> Dict["FileKey", List[Any]]:
    out: DefaultDict["FileKey", List[Any]] = collections.defaultdict(list)
    for meta in (sessions or {}).values():
        for t, file_key in meta.compactions:
            out[file_key].append(t)
    for times in out.values():
        times.sort()
    return out


def _collect(calls: Sequence["Call"],
             sessions: Optional[Mapping["SessionKey", "SessionMeta"]]) -> _Facts:
    facts = _Facts()
    # per agent (the conversation or one subagent run): its weighted tokens, those of simple
    # activities and the saving a cheaper model would give on them. The model is chosen per
    # agent, so only an agent that did simple things throughout is judged.
    units: Dict["FileKey", List[float]] = collections.defaultdict(lambda: [0.0, 0.0, 0.0, 0.0])
    for call in calls:
        ow = call.weighted_by_type.get("output", 0.0)
        if call.is_subagent:
            facts.out_sub += ow
        else:
            facts.out_main += ow
            if call.context:
                facts.main_reads.append((call.context, call.weighted_by_type.get("cache_read", 0.0)))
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
    for total, simple, expensive_w, saving in units.values():
        if total and simple / total >= SIMPLE_AGENT_SHARE:
            facts.simple_agents += 1
            facts.simple += total
            if expensive_w:
                facts.simple_expensive += expensive_w
                facts.model_saving += saving

    # large results: re-read by the later calls of the conversation up to the next /compact
    compactions = _compaction_times(sessions)
    times: Dict["FileKey", List[Any]] = collections.defaultdict(list)
    for call in calls:
        times[call.file_key].append(call.time)
    for file_times in times.values():
        file_times.sort()
    for res in iter_tool_results(calls):
        if res.tokens is None:
            continue
        facts.known_results += 1
        call = res.call
        if res.name == "Read":
            facts.read_cost += result_weight(res.tokens, call.model, res.later)
        if res.name == "Bash" or res.tokens < BIG_RESULT_TOKENS:
            continue
        later = res.later
        file_comp = compactions.get(call.file_key)
        if file_comp:
            i = bisect.bisect_right(file_comp, call.time)
            if i < len(file_comp):
                file_times = times[call.file_key]
                index = len(file_times) - 1 - res.later
                later = min(later, max(0, bisect.bisect_left(file_times, file_comp[i]) - index - 1))
        cost = result_weight(res.tokens, call.model, later)
        facts.big_count += 1
        facts.big_cost += cost
        facts.big_tools[tool_key(res.name)[1]] += 1
        facts.big_by_session[call.session_key] += cost
    return facts


# --------------------------------------------------------------------------- the areas

class _Ctx:
    def __init__(self, stats: Stats, facts: _Facts, namer: Optional["Namer"], hotspots: bool):
        self.stats, self.facts, self.namer, self.hotspots = stats, facts, namer, hotspots
        self.total = stats.weighted
        self.few = stats.n_calls < FEW_CALLS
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
    return L(f"Za mało danych: {c.stats.n_calls} wywołań (ocena od {FEW_CALLS}).",
             f"Too little data: {c.stats.n_calls} calls (rated from {FEW_CALLS}).")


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
    limits = _limits(REBUILD_GOOD_PCT, REBUILD_WASTE_PCT, "%")
    s = c.stats
    cached = s.tokens["cache_read"] + s.tokens["cache_write_5m"] + s.tokens["cache_write_1h"]
    if c.few:
        return _na(key, title, why, _few(c), limits, "%")
    if not cached:
        return _na(key, title, why, L("Za mało danych: wywołania nie korzystały z cache.",
                                      "Too little data: the calls did not use the cache."),
                   limits, "%")
    rb = s.rebuilds
    value = pct(rb.waste, c.total)
    status = _cost_status(rb.waste, c.total)
    actions = [action_cache()]
    if rb.count:
        cause = max(rb.waste_by_cause, key=lambda k: rb.waste_by_cause[k])
        verdict = L(f"{rb.count} razy cache wygasł i rozmowa była zapisana od nowa: to {value:.1f}% "
                    f"zużycia ({fmt_tok(rb.waste)} tokenów ważonych). Najwięcej kosztowała "
                    f"przyczyna „{cause_name(cause)}” ({rb.by_cause[cause]}×).",
                    f"{rb.count} times the cache expired and the conversation was written again: "
                    f"{value:.1f}% of usage ({fmt_tok(rb.waste)} weighted tokens). The costliest "
                    f"cause: '{cause_name(cause)}' ({rb.by_cause[cause]}×).")
        if cause == CAUSE_MODEL:
            actions.insert(0, L("Nie zmieniaj modelu (/model) w środku długiej rozmowy: po zmianie "
                                "cały kontekst zapisuje się od nowa. Zmień model przy nowej rozmowie.",
                                "Do not switch the model (/model) in the middle of a long "
                                "conversation: the whole context is written again. Switch it when "
                                "you start a new conversation."))
        elif cause == CAUSE_COMPACT:
            actions.append(L("Po /compact pierwszy zapis cache jest nieunikniony: kompaktuj na "
                             "końcu etapu pracy, a nie co kilka wywołań.",
                             "The first cache write after /compact is unavoidable: compact at the "
                             "end of a stage of work, not every few calls."))
        elif cause == CAUSE_EXPIRED and s.ttl_sessions["5m"] > s.ttl_sessions["1h"]:
            actions.append(L("Większość rozmów zapisuje cache na 5 minut: przy pracy z przerwami "
                             "wróć do rozmowy przed upływem 5 minut albo zacznij nową od /clear.",
                             "Most conversations write the cache for 5 minutes: when you work with "
                             "breaks, return within 5 minutes or start a new one with /clear."))
    else:
        verdict = L("Cache ani razu nie wygasł w środku rozmowy.",
                    "The cache never expired in the middle of a conversation.")
    evidence = [{"view": "cache"}] + _session_links(e.file_key[:2] for e in rb.top)
    return Habit(key, title, status, {"value": value, "unit": "%"}, limits, rb.waste, why,
                 verdict, actions, evidence)


def _long_context(c: _Ctx) -> Habit:
    key, title = "long_context", L("Długie rozmowy", "Long conversations")
    why = L("Każde wywołanie czyta całą dotychczasową rozmowę, więc przy kontekście powyżej 200k "
            "jedno wywołanie obciąża limit kilka razy mocniej niż w krótkiej rozmowie.",
            "Every call reads the whole conversation so far, so with more than 200k of context one "
            "call weighs several times more than in a short conversation.")
    limits = _limits(LONG_CTX_GOOD_PCT, LONG_CTX_PCT, "%")
    if c.few:
        return _na(key, title, why, _few(c), limits, "%")
    s = c.stats
    value = pct(s.long_context_weighted(), c.total)
    lc = s.long_context
    verdict = L(f"Wywołania przy kontekście powyżej 200k to {value:.0f}% zużycia.",
                f"Calls with more than 200k of context are {value:.0f}% of usage.")
    if lc.sessions:
        verdict += L(f" Rozmowy, które przekroczyły {LONG_CONTEXT // 1000}k kontekstu: "
                     f"{lc.sessions}, w tym bez /compact: {lc.uncompacted_sessions}.",
                     f" Conversations that went past {LONG_CONTEXT // 1000}k of context: "
                     f"{lc.sessions}, of them without /compact: {lc.uncompacted_sessions}.")
    actions = [action_long_context()]
    if lc.uncompacted_sessions:
        actions.append(L("Gdy rozmowa przekroczy ok. 150k, użyj /compact z krótką wskazówką, co "
                         "zachować (np. /compact zostaw plan i otwarte błędy).",
                         "When a conversation passes about 150k, run /compact with a short hint "
                         "on what to keep (e.g. /compact keep the plan and open bugs)."))
    long_sessions = sorted((k for k, v in s.by_session.items() if v.long_calls),
                           key=lambda k: -s.by_session[k].long_weighted)
    evidence = [{"view": "context"}] + _session_links(long_sessions)
    return Habit(key, title, _cost_status(_excess(value, LONG_CTX_GOOD_PCT, c.total), c.total),
                 {"value": value, "unit": "%"}, limits,
                 _excess(value, LONG_CTX_GOOD_PCT, c.total), why, verdict, actions, evidence)


def _bash_noise(c: _Ctx) -> Habit:
    key, title = "bash_noise", L("Szum z poleceń Bash", "Bash output noise")
    why = L("Wynik polecenia zostaje w rozmowie i jest czytany ponownie przy każdym kolejnym "
            "wywołaniu, więc długie, nieograniczone wyjście kosztuje wielokrotnie.",
            "A command's result stays in the conversation and is read again on every following "
            "call, so long, unlimited output is paid for many times.")
    limits = _limits(NOISE_GOOD_PCT, NOISE_PCT, "%")
    w = c.stats.waste
    if c.few:
        return _na(key, title, why, _few(c), limits, "%")
    if not c.hotspots:
        return _na(key, title, why, _not_computed(), limits, "%")
    if not w.bash_results:
        return _na(key, title, why, L("Za mało danych: brak wyników poleceń Bash.",
                                      "Too little data: no Bash results."), limits, "%")
    value = pct(w.noisy_weighted, c.total)
    verdict = L(f"Długie wyniki Bash bez ograniczenia wyjścia to {value:.1f}% zużycia (ok. "
                f"{fmt_tok(w.noisy_tokens)} tokenów w {w.bash_results} wynikach poleceń).",
                f"Long Bash results with no output limit are {value:.1f}% of usage (about "
                f"{fmt_tok(w.noisy_tokens)} tokens across {w.bash_results} command results).")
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
    return Habit(key, title, _cost_status(w.noisy_weighted, c.total), {"value": value, "unit": "%"},
                 limits, w.noisy_weighted, why, verdict, actions,
                 [{"view": "tools", "tool": "Bash"}])


def _model(c: _Ctx) -> Habit:
    key, title = "model", L("Wybór modelu", "Model choice")
    why = L("Drogi model obciąża limit kilka razy szybciej. Agent, który tylko czyta pliki, szuka "
            "albo robi git, zrobi to równie dobrze na tańszym modelu. Oceniamy cały przebieg "
            "agenta (rozmowę lub subagenta), nie pojedyncze wywołania: model zmienia się raz, "
            "na początku, bo zmiana w trakcie przebudowuje cache.",
            "An expensive model uses the limit several times faster. An agent that only reads "
            "files, searches or runs git does it just as well on a cheaper model. We judge a whole "
            "agent run (a conversation or a subagent), not single calls: the model is chosen once, "
            "at the start, because switching midway rebuilds the cache.")
    limits = _limits(TOP_MODEL_GOOD_PCT, TOP_MODEL_PCT, "%")
    f = c.facts
    if c.few:
        return _na(key, title, why, _few(c), limits, "%")
    if not f.simple:
        return _na(key, title, why, L("Za mało danych: żaden agent nie robił samych prostych czynności.",
                                      "Too little data: no agent did only simple activities."), limits, "%")
    value = pct(f.simple_expensive, f.simple)
    pc = int(SIMPLE_AGENT_SHARE * 100)
    verdict = L(f"{f.simple_agents} agentów robiło niemal wyłącznie proste czynności (czytanie, "
                f"szukanie, git, pliki; ≥{pc}% zużycia); {value:.0f}% ich zużycia poszło na drogi "
                f"model. Rozmowy z mieszaną pracą nie są oceniane.",
                f"{f.simple_agents} agents did almost only simple activities (reading, searching, "
                f"git, files; ≥{pc}% of their usage); {value:.0f}% of their usage ran on an "
                f"expensive model. Conversations with mixed work are not judged.")
    if c.stats.by_model:
        top_model, top = max(c.stats.by_model.items(), key=lambda kv: kv[1].weighted)
        verdict += L(f" Najwięcej zużycia: {top_model} ({pct(top.weighted, c.total):.0f}%).",
                     f" Most usage: {top_model} ({pct(top.weighted, c.total):.0f}%).")
    actions = [action_model(),
               L("Subagentom do szukania ustaw tańszy model (pole model: w definicji agenta).",
                 "Give search subagents a cheaper model (the model: field of the agent definition).")]
    return Habit(key, title, _cost_status(f.model_saving, c.total),
                 {"value": value, "unit": "%"}, limits, f.model_saving, why, verdict, actions,
                 [{"view": "overview"}])


def _skills(c: _Ctx) -> Habit:
    key, title = "skills", L("Skille", "Skills")
    why = L("Opis każdego dostępnego skilla trafia do kontekstu każdej rozmowy, także gdy skill "
            "nigdy nie jest używany. Skill, który pasował, a nie został wywołany, nie pomógł.",
            "Every available skill's description goes into the context of every conversation, "
            "even when the skill is never used. A skill that fitted but was not invoked did not "
            "help.")
    limits = _limits(UNUSED_SKILL_GOOD_SHARE * 100, UNUSED_SKILL_SHARE * 100, "%")
    sk = c.stats.waste.skills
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
    unused_tokens = sk.unused_tokens()
    # the cost: re-reading the unused skills' descriptions in every main-conversation call (their
    # share of the call's context x the cache-read weight); independent of the overhead estimate
    cost = sum(min(1.0, unused_tokens / ctx) * reads for ctx, reads in c.facts.main_reads)
    status = _cost_status(cost, c.total)
    verdict = L(f"{len(unused)} z {len(sk.available)} skilli nie zostało ani razu użytych (ok. "
                f"{fmt_tok(unused_tokens)} tokenów opisów w każdej rozmowie).",
                f"{len(unused)} of {len(sk.available)} skills were never used (about "
                f"{fmt_tok(unused_tokens)} tokens of descriptions in every conversation).")
    actions = []
    if unused and many:
        actions.append(action_unused_skills())
    if named:
        top = max(named, key=lambda r: r.named_in)
        name = c.namer.skill(top.name) if c.namer else top.name
        verdict += L(f" Skill „{name}” był wspomniany w {top.named_in} rozmowach, a nie został "
                     f"wywołany.",
                     f" The skill '{name}' was named in {top.named_in} conversations and was not "
                     f"invoked.")
        actions.append(action_named_skill(name))
    if not actions:
        actions.append(L("Nowym skillom pisz krótki, konkretny opis: ładuje się w każdej rozmowie.",
                         "Give new skills a short, concrete description: it loads in every "
                         "conversation."))
    return Habit(key, title, status, {"value": value, "unit": "%"}, limits, cost, why, verdict,
                 actions, [{"view": "tools", "tool": "Skill"}])


def _project_map(c: _Ctx) -> Habit:
    key, title = "project_map", L("Mapa projektu i CLAUDE.md", "Project map and CLAUDE.md")
    why = L("Czego nie ma w CLAUDE.md, tego Claude szuka od nowa w każdej rozmowie. Za długi "
            "CLAUDE.md też kosztuje: ładuje się w całości przy każdym wywołaniu.",
            "What CLAUDE.md does not say, Claude looks up again in every conversation. A CLAUDE.md "
            "that is too long costs too: all of it loads with every call.")
    limits = _limits(0, None, "count", by_cost=False)
    s = c.stats
    if c.few:
        return _na(key, title, why, _few(c), limits, "count")
    if not c.hotspots:
        return _na(key, title, why, _not_computed(), limits, "count")
    if s.hotspots_hidden:
        return _na(key, title, why, L("Ukryte przy --private: nazwy plików i symboli zdradzają "
                                      "projekt.", "Hidden with --private: file and symbol names "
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
                       f"linii i był czytany {item.uses} razy.",
                       f"{os.path.basename(item.name)} ({os.path.basename(p.root)}) has "
                       f"{item.lines} lines and was read {item.uses} times."))
        actions.append(action_large_file())
    # its cost cannot be counted, so the status keeps the old rule, capped at "needs work"
    status = WARN if long_files or missing or large else GOOD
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
    why = L("Fragment pliku, który już jest w rozmowie i się nie zmienił, Claude ma przed oczami: "
            "ponowny odczyt dokłada te same tokeny drugi raz.",
            "A part of a file that is already in the conversation and has not changed is in front "
            "of Claude: reading it again adds the same tokens a second time.")
    limits = _limits(REREAD_GOOD_PCT, REREAD_PCT, "%")
    rr = c.stats.rereads
    if c.few:
        return _na(key, title, why, _few(c), limits, "%")
    if rr.reads < REREAD_MIN_READS:
        return _na(key, title, why, L(f"Za mało danych: {rr.reads} odczytów plików (ocena od "
                                      f"{REREAD_MIN_READS}).",
                                      f"Too little data: {rr.reads} file reads (rated from "
                                      f"{REREAD_MIN_READS})."), limits, "%")
    value = pct(rr.repeats, rr.reads)
    verdict = L(f"{value:.0f}% odczytów plików ({rr.repeats} z {rr.reads}) dotyczyło fragmentów, "
                f"które już były w rozmowie (bez zmian pomiędzy).",
                f"{value:.0f}% of file reads ({rr.repeats} of {rr.reads}) were for parts already in "
                f"the conversation (unchanged in between).")
    if rr.files:
        name, n = rr.files.most_common(1)[0]
        verdict += L(f" Najczęściej: {name} ({n}×).", f" Most often: {name} ({n}×).")
    actions = [L("Dopisz do CLAUDE.md: „nie czytaj ponownie pliku, który jest już w rozmowie i nie "
                 "był zmieniany”.",
                 "Add to CLAUDE.md: \"do not read a file again if it is already in the "
                 "conversation and has not changed\"."),
               L("Przy dużym pliku proś o konkretny fragment (Read z offset/limit).",
                 "For a large file ask for a specific part (Read with offset/limit).")]
    cost = c.facts.read_cost * rr.repeats / rr.reads
    return Habit(key, title, _cost_status(cost, c.total),
                 {"value": value, "unit": "%"}, limits, cost, why, verdict, actions,
                 [{"view": "cache"}])


def _explore(c: _Ctx) -> Habit:
    key, title = "explore", L("Szukanie i czytanie kodu", "Searching and reading code")
    why = L("Każdy odczyt i wynik szukania zostaje w rozmowie. Gdy Claude wie, gdzie patrzeć, "
            "czyta mniej i szybciej przechodzi do pracy.",
            "Every read and search result stays in the conversation. When Claude knows where to "
            "look, it reads less and gets to work sooner.")
    limits = _limits(EXPLORE_GOOD_PCT, EXPLORE_PCT, "%")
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
    return Habit(key, title, _cost_status(_excess(value, EXPLORE_GOOD_PCT, c.total), c.total),
                 {"value": value, "unit": "%"}, limits,
                 _excess(value, EXPLORE_GOOD_PCT, c.total), why, verdict, [action_explore()],
                 [{"view": "overview"}])


# a CLAUDE.md line that already asks for short answers (pl / en), so the card does not suggest it
_CONCISE_RULE = re.compile(r"concise|zwi[ęe][zź]|\bbrief\b|\bterse\b|short (replies|answers|responses)"
                           r"|krótki\w* odpowied|krótko", re.I)


def concise_rule_found(paths: Optional[Iterable[str]] = None) -> bool:
    """whether a CLAUDE.md (the global one by default) already asks for concise answers"""
    if paths is None:
        base = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")
        paths = [os.path.join(base, "CLAUDE.md")]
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
            "dla Ciebie: to też myślenie, kod zapisywany przez Write/Edit, polecenia i skrypty "
            "oraz prompty dla subagentów.",
            "A response token weighs 5 times more than an input token. A response is not just "
            "text for you: it is also thinking, code written by Write/Edit, commands and "
            "scripts, and prompts for subagents.")
    limits = _limits(OUTPUT_GOOD_TOKENS, OUTPUT_BAD_TOKENS, "tokens")
    if c.few:
        return _na(key, title, why, _few(c), limits, "tokens")
    f = c.facts
    turns = c.stats.turns
    out = f.out_main + f.out_sub
    if not turns or not out:
        return _na(key, title, why, L("Za mało danych: brak próśb użytkownika w tym okresie.",
                                      "Too little data: no user requests in this period."),
                   limits, "tokens")
    value = out / turns
    names = _part_names()
    share = {k: pct(f.out_parts.get(k, 0.0), out) for k in OUTPUT_PARTS}
    order = sorted(OUTPUT_PARTS, key=lambda k: -share[k])
    split = ", ".join(f"{names[k]} {share[k]:.0f}%" for k in order if share[k] >= 1)
    verdict = L(
        f"Wyjście modelu to ok. {fmt_tok(value)} tokenów ważonych na prośbę (główna rozmowa "
        f"{fmt_tok(f.out_main / turns)}, subagenci {fmt_tok(f.out_sub / turns)}) i "
        f"{pct(out, c.total):.0f}% zużycia. Z czego: {split}.",
        f"Model output is about {fmt_tok(value)} weighted tokens per request (main conversation "
        f"{fmt_tok(f.out_main / turns)}, subagents {fmt_tok(f.out_sub / turns)}) and "
        f"{pct(out, c.total):.0f}% of usage. Of it: {split}.")
    actions = _output_actions(share, pct(f.out_sub, out))
    if concise_rule_found():
        verdict += L(" W CLAUDE.md jest już reguła zwięzłych odpowiedzi.",
                     " CLAUDE.md already has a concise-answers rule.")
    elif share["text"] >= 15:
        actions.append(L("Wpisz do CLAUDE.md, jakich odpowiedzi chcesz (np. „zwięźle, bez "
                         "podsumowań na końcu”).",
                         "Say in CLAUDE.md what answers you want (e.g. \"concise, no closing "
                         "summary\")."))
    cost = max(0.0, value - OUTPUT_GOOD_TOKENS) * turns
    return Habit(key, title, _cost_status(cost, c.total),
                 {"value": value, "unit": "tokens"}, limits, cost, why, verdict, actions,
                 [{"view": "overview"}])


def _output_actions(share: Dict[str, float], sub_share: float) -> List[str]:
    """advice for the parts of the output that are large; visible text is rarely one of them"""
    actions = []
    if share["thinking"] >= 35:
        actions.append(L("Myślenie to największa część: do zwykłych zadań wybierz niższy effort "
                         "(/effort medium); wysoki zostaw na trudne.",
                         "Thinking is the biggest part: for routine tasks pick a lower effort "
                         "(/effort medium); keep high for hard ones."))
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
        actions.append(L(f"Subagenci piszą {sub_share:.0f}% wyjścia: zlecaj im wąskie zadania i "
                         f"proś o krótki wynik.",
                         f"Subagents write {sub_share:.0f}% of the output: give them narrow tasks "
                         f"and ask for a short result."))
    if share["text"] < 15:
        actions.append(L(f"Widoczny tekst to tylko {share['text']:.0f}% wyjścia, więc krótsze "
                         f"odpowiedzi prawie nic nie zmienią.",
                         f"Visible text is only {share['text']:.0f}% of the output, so shorter "
                         f"answers change little."))
    return actions or [action_output()]


def _overhead(c: _Ctx) -> Habit:
    key, title = "overhead", L("Stały narzut rozmowy", "Fixed conversation overhead")
    why = L("Prompt systemowy, narzędzia (także MCP), CLAUDE.md i lista skilli są na początku "
            "każdej rozmowy i są czytane przy każdym wywołaniu.",
            "The system prompt, tools (MCP too), CLAUDE.md and the skill list start every "
            "conversation and are read with every call.")
    limits = _limits(OVERHEAD_GOOD_TOKENS, OVERHEAD_BAD_TOKENS, "tokens")
    s = c.stats
    if c.few:
        return _na(key, title, why, _few(c), limits, "tokens")
    if not s.overhead_tokens:
        return _na(key, title, why, L("Za mało danych: w tym zakresie żadna rozmowa się nie zaczyna (jej pierwsze "
                                      "wywołanie jest poza zakresem albo to kontynuacja po /compact).",
                                      "Too little data: no conversation starts in this range (its "
                                      "first call is outside it, or it continues after /compact)."),
                   limits, "tokens")
    value = s.overhead_tokens
    share = pct(s.overhead_weighted, c.total)
    verdict = L(f"Stały początek rozmowy ma ok. {fmt_tok(value)} tokenów; jego ponowne czytanie to "
                f"{share:.0f}% zużycia.",
                f"The fixed start of a conversation is about {fmt_tok(value)} tokens; reading it "
                f"again is {share:.0f}% of usage.")
    actions = [L("Wyłącz serwery MCP, których nie używasz (/mcp): ich narzędzia ładują się w "
                 "każdej rozmowie.",
                 "Turn off the MCP servers you do not use (/mcp): their tools load in every "
                 "conversation."),
               action_long_instructions()]
    cost = s.overhead_weighted * max(0.0, value - OVERHEAD_GOOD_TOKENS) / value
    return Habit(key, title, _cost_status(cost, c.total),
                 {"value": value, "unit": "tokens"}, limits, cost, why, verdict, actions,
                 [{"view": "cache"}])


def _big_results(c: _Ctx) -> Habit:
    key, title = "big_results", L("Duże wyniki narzędzi", "Large tool results")
    why = L("Duży wynik narzędzia (cały plik, pełna odpowiedź MCP, strona WWW) zostaje w rozmowie "
            "do /compact i jest czytany przy każdym kolejnym wywołaniu.",
            "A large tool result (a whole file, a full MCP answer, a web page) stays in the "
            "conversation until /compact and is read with every following call.")
    limits = _limits(BIG_RESULTS_GOOD_PCT, BIG_RESULTS_BAD_PCT, "%")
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
        verdict = L(f"{f.big_count} wyników narzędzi (poza Bash) miało ponad "
                    f"{BIG_RESULT_TOKENS // 1000}k tokenów; z ponownym czytaniem to ok. "
                    f"{value:.1f}% zużycia (górne oszacowanie). Najwięcej: {tool} ({n}×).",
                    f"{f.big_count} tool results (other than Bash) had more than "
                    f"{BIG_RESULT_TOKENS // 1000}k tokens; with the re-reads that is about "
                    f"{value:.1f}% of usage (an upper estimate). The most: {tool} ({n}×).")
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
    actions.append(L("Po pracy z dużymi wynikami użyj /compact, żeby nie czytać ich dalej.",
                     "After working with large results run /compact so they are not read again."))
    top = sorted(f.big_by_session, key=lambda k: -f.big_by_session[k])
    return Habit(key, title, _cost_status(f.big_cost, c.total),
                 {"value": value, "unit": "%"}, limits, f.big_cost, why, verdict, actions,
                 [{"view": "tools"}] + _session_links(top))


def _subagents(c: _Ctx) -> Habit:
    key, title = "subagents", L("Subagenci do szerokiego szukania", "Subagents for broad searches")
    why = L("Subagent szuka we własnym kontekście i oddaje tylko wynik. " + subagent_note(),
            "A subagent searches in its own context and returns only the result. "
            + subagent_note())
    limits = _limits(SUB_GOOD_PCT, SUB_BAD_PCT, "%", higher_is_better=True)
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
                f"({fmt_tok(f.explore_sub)} z {fmt_tok(f.explore)} tokenów ważonych).",
                f"Subagents did {value:.0f}% of the searching and reading of code "
                f"({fmt_tok(f.explore_sub)} of {fmt_tok(f.explore)} weighted tokens).")
    actions = [L("Przy pytaniach „gdzie jest…”, „jak działa…” w dużym kodzie poproś: „użyj "
                 "subagenta Explore, żeby znalazł…”.",
                 "For \"where is…\" and \"how does… work\" questions in a large codebase ask: "
                 "\"use the Explore subagent to find…\".")]
    if explore_share < SUB_EXPLORE_MIN_PCT:
        cost = 0.0
        status = GOOD
        verdict += L(f" Szukanie to tylko {explore_share:.0f}% zużycia, więc nie ma czego oddawać.",
                     f" Searching is only {explore_share:.0f}% of usage, so there is little to "
                     f"hand over.")
    else:
        cost = max(0.0, SUB_GOOD_PCT / 100 * f.explore - f.explore_sub) * SUB_SAVING
        status = _cost_status(cost, c.total)
    return Habit(key, title, status, {"value": value, "unit": "%"}, limits, cost, why, verdict,
                 actions, [{"view": "overview"}])


AREAS = (_cache, _long_context, _bash_noise, _model, _skills, _project_map, _rereads, _explore,
         _output, _overhead, _big_results, _subagents)
AREA_KEYS = ("cache", "long_context", "bash_noise", "model", "skills", "project_map", "rereads",
             "explore", "output", "overhead", "big_results", "subagents")
NEEDS_HOTSPOTS = ("bash_noise", "skills", "project_map")  # "na" without the full aggregate()


def habits(stats: Stats, calls: Sequence["Call"],
           sessions: Optional[Mapping["SessionKey", "SessionMeta"]] = None,
           namer: Optional["Namer"] = None, hotspots: bool = True) -> List[Habit]:
    """the habit card of these calls, in AREA_KEYS order. `stats` is aggregate() of the same
    calls; `hotspots` says whether it ran with the project map and the waste analysis."""
    ctx = _Ctx(stats, _collect(calls, sessions), namer, hotspots)
    return [area(ctx) for area in AREAS]


# --------------------------------------------------------------------------- overall score

@dataclass
class HabitScore:
    score: Optional[int]  # 0-100, None when no area is rated
    counts: Dict[str, int]  # status -> areas
    do_first: List[Habit]  # the DO_FIRST rated problems that cost the most


def habit_score(items: Sequence[Habit]) -> HabitScore:
    """good = 100, needs work = 50, bad = 0, averaged with a weight that grows with the cost
    (each rated area weighs at least SCORE_FLOOR of the costliest one); "na" does not count"""
    counts = {s: 0 for s in STATUS_ORDER}
    for h in items:
        counts[h.status] += 1
    rated = [h for h in items if h.status != NA]
    if not rated:
        return HabitScore(None, counts, [])
    floor = max(SCORE_FLOOR * max(h.cost_weighted for h in rated), 1.0)
    weights = [h.cost_weighted + floor for h in rated]
    score = sum(w * SCORE_POINTS[h.status] for w, h in zip(weights, rated)) / sum(weights)
    order = {h.key: i for i, h in enumerate(items)}
    problems = [h for h in rated if h.status in (BAD, WARN)]
    problems.sort(key=lambda h: (-h.cost_weighted, h.status != BAD, order[h.key]))
    return HabitScore(int(round(score)), counts, problems[:DO_FIRST])


def habits_json(items: Sequence[Habit], total: float) -> Dict[str, Any]:
    """the card as plain JSON types (the /api/habits answer without its filters)"""
    sc = habit_score(items)
    statuses = [{"key": s, "name": status_name(s), "count": sc.counts[s]} for s in STATUS_ORDER]
    return {
        "score": sc.score,
        "statuses": statuses,
        "do_first": [{"key": h.key, "title": h.title, "status": h.status,
                      "cost_weighted": round(h.cost_weighted, 1),
                      "cost_pct": round(pct(h.cost_weighted, total), 2) if total else 0.0,
                      "action": h.actions[0] if h.actions else ""} for h in sc.do_first],
        "habits": [h.to_json(total) for h in items],
        "total_weighted": round(total, 1),
    }

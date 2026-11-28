"""Work done in the transcripts: commits, written lines, edited files, prompts that changed
something ("tasks") and sessions that changed something.

Everything is counted from the tool calls of the given calls (main conversation and subagents
together). Only what Claude did counts: work done outside Claude Code is not visible, and a
large task counts as much as a small one. The numbers say nothing about file paths or command
text, so they can be shown in --private mode as they are.
"""
from __future__ import annotations

import bisect
import collections
import datetime
import re
from typing import Any, Dict, Iterable, List, Mapping, NamedTuple, Optional, Set, Tuple

from .i18n import L
from .periods import local_day
from .transcripts import Call, SessionKey, SessionMeta

MEASURES = ("tasks", "commits", "lines", "files", "sessions")
FEW_UNITS = 5  # fewer units than this in one part of a comparison make its numbers uncertain

EDIT_TOOLS = ("Edit", "MultiEdit", "Write", "NotebookEdit")
_SEGMENT = re.compile(r"&&|;|\n|(?<!\|)\|(?!\|)")
_HEREDOC = re.compile(r"(<<-?[ \t]*(['\"]?)(\w+)\2[^\n]*)\n.*?(?:\n[ \t]*\3(?=\s|$)|\Z)", re.DOTALL)
_QUOTED = re.compile(r"\"(?:\\.|[^\"\\])*\"|'[^']*'")
_GIT_COMMIT = re.compile(r"^\s*(?:\w+=\S*\s+)*git\s+(?:-[Cc]\s+\S+\s+|--?[\w-]+(?:=\S+)?\s+)*commit(?:\s|$)")


def measure_name(key: str) -> str:
    return {
        "tasks": L("zadania", "tasks"),
        "commits": L("commity", "commits"),
        "lines": L("zmienione linie", "changed lines"),
        "files": L("edytowane pliki", "edited files"),
        "sessions": L("sesje z efektem", "sessions with an effect"),
    }[key]


def measure_unit(key: str) -> str:
    """the name of one unit, used in "tokens per …" """
    return {
        "tasks": L("zadanie", "task"),
        "commits": L("commit", "commit"),
        "lines": L("linię", "line"),
        "files": L("plik", "file"),
        "sessions": L("sesję", "session"),
    }[key]


def measure_definition(key: str) -> str:
    return {
        "tasks": L("Twoja prośba, po której w tej samej sesji, przed następną prośbą, Claude coś edytował "
                   "albo zrobił commit. Jeśli zlecił to subagentom (np. koordynator z wykonawcami), liczy się "
                   "każdy przebieg subagenta z edycją. Prośba bez żadnej zmiany (pytanie, rozmowa) się nie liczy.",
                   "A prompt of yours after which, in the same session and before your next prompt, Claude "
                   "edited something or made a commit. If the work went to subagents (e.g. a coordinator with "
                   "executors), every subagent run with an edit counts. A prompt with no change (a question, "
                   "a chat) does not count."),
        "commits": L("Polecenia Bash z „git commit” (bez --amend), także w subagentach. Nieudany commit też się liczy.",
                     "Bash commands with “git commit” (not --amend), subagents included. A failed commit counts too."),
        "lines": L("Linie tekstu zapisane przez Edit, MultiEdit, Write i NotebookEdit (nowa treść, nie różnica).",
                   "Lines of text written by Edit, MultiEdit, Write and NotebookEdit (the new text, not a diff)."),
        "files": L("Różne pliki edytowane danego dnia; ten sam plik w dwa dni liczy się dwa razy.",
                   "Distinct files edited on a day; the same file on two days counts twice."),
        "sessions": L("Sesje (z subagentami), w których była co najmniej jedna edycja albo commit.",
                      "Sessions (with their subagents) with at least one edit or commit."),
    }[key]


def limits() -> str:
    """what the measures of work cannot see (the "?" of the Efficiency view)"""
    return L("Liczy się tylko praca widoczna w transkryptach Claude Code: Twoja praca poza Claude i zmiany "
             "zrobione ręcznie nie wchodzą. Duże i małe zadanie liczą się tak samo, a linie to zapisany tekst, "
             "nie jakość zmian. Porównuj więc okresy o podobnym rodzaju pracy; przy kilku jednostkach w części "
             "wynik jest niepewny.",
             "Only work visible in the Claude Code transcripts counts: your work outside Claude and changes made "
             "by hand are not included. A large and a small task count the same, and lines are written text, not "
             "the quality of a change. So compare periods with a similar kind of work; with only a few units in a "
             "part the result is uncertain.")


COMMIT_RATIO_WARN = 0.25  # commits per editing session below this: commits are not the unit of work


def commit_warning(totals: Dict[str, int], few: int = FEW_UNITS) -> Optional[str]:
    """a warning when commits cannot be compared as a unit (a no-commit policy, agents that do not
    commit): far fewer commits than sessions with edits"""
    sessions = totals.get("sessions", 0)
    if sessions < few or totals.get("commits", 0) >= COMMIT_RATIO_WARN * sessions:
        return None
    return L(f"Commity: tylko {totals.get('commits', 0)} na {sessions} sesji z edycjami. Przy zasadzie "
             f"„agenci nie commitują” commity nie są miarą pracy; porównuj zadania, pliki lub linie.",
             f"Commits: only {totals.get('commits', 0)} for {sessions} sessions with edits. With a "
             f"“agents do not commit” policy commits are not a measure of work; compare tasks, files "
             f"or lines.")


def _lines(text: object) -> int:
    if isinstance(text, list):  # NotebookEdit may give the source as a list of lines
        text = "".join(str(x) for x in text)
    if not isinstance(text, str) or not text:
        return 0
    return text.count("\n") + (0 if text.endswith("\n") else 1)


def count_commits(command: object) -> int:
    """`git commit` commands in a Bash command line, without `--amend`"""
    if not isinstance(command, str) or "commit" not in command:
        return 0
    # a heredoc body and quoted text are not commands; `a || b` alternatives count as one commit
    command = _QUOTED.sub('""', _HEREDOC.sub(r"\1", command))
    n = 0
    for seg in _SEGMENT.split(command):
        if any(_GIT_COMMIT.search(alt) and "--amend" not in alt for alt in seg.split("||")):
            n += 1
    return n


class CallWork(NamedTuple):
    commits: int
    lines: int
    files: Tuple[str, ...]  # paths edited by the call (never sent to the page)

    @property
    def effect(self) -> bool:
        return bool(self.commits or self.files)


def call_work(call: Call) -> CallWork:
    commits = lines = 0
    files: List[str] = []
    for name, inp in call.tools.values():
        if not isinstance(inp, dict):
            continue
        if name == "Bash":
            commits += count_commits(inp.get("command"))
        elif name in EDIT_TOOLS:
            if name == "MultiEdit":
                lines += sum(_lines(e.get("new_string")) for e in inp.get("edits") or []
                             if isinstance(e, dict))
            elif name == "Write":
                lines += _lines(inp.get("content"))
            elif name == "NotebookEdit":
                lines += _lines(inp.get("new_source"))
            else:
                lines += _lines(inp.get("new_string"))
            path = inp.get("file_path") or inp.get("notebook_path")
            files.append(str(path) if path else "?")
    return CallWork(commits, lines, tuple(files))


class Unit(NamedTuple):
    """one unit of work: when it happened and how much of the measure it is"""
    time: datetime.datetime
    measure: str
    amount: int


def work_units(calls: Iterable[Call], sessions: Mapping[SessionKey, SessionMeta]) -> List[Unit]:
    """every unit of work of the calls, in time order. A task / session with an effect is
    placed at its first edit or commit, so it always falls inside the calls' period."""
    out: List[Unit] = []
    effects: Dict[SessionKey, List[datetime.datetime]] = collections.defaultdict(list)
    # first effect of every subagent run: a prompt that handed work to executors is one task per run
    runs: Dict[SessionKey, Dict[Any, datetime.datetime]] = collections.defaultdict(dict)
    seen_files: Set[Tuple[datetime.date, str]] = set()
    for c in calls:
        w = call_work(c)
        if not w.effect:
            continue
        effects[c.session_key].append(c.time)
        if c.is_subagent:
            runs[c.session_key].setdefault(c.file_key, c.time)
        if w.commits:
            out.append(Unit(c.time, "commits", w.commits))
        if w.lines:
            out.append(Unit(c.time, "lines", w.lines))
        day = local_day(c.time)
        new = 0
        for path in w.files:
            if (day, path) not in seen_files:
                seen_files.add((day, path))
                new += 1
        if new:
            out.append(Unit(c.time, "files", new))
    for key, times in effects.items():
        times.sort()
        out.append(Unit(times[0], "sessions", 1))
        meta = sessions.get(key)
        prompts = sorted(p.time for p in (meta.prompts if meta else []) if p.kind == "prompt")
        for i, start in enumerate(prompts):
            end = prompts[i + 1] if i + 1 < len(prompts) else None
            agent_times = sorted(t for t in runs[key].values()
                                 if t >= start and (end is None or t < end))
            if agent_times:  # a coordinator run: one task per executor run, not one per prompt
                out.extend(Unit(t, "tasks", 1) for t in agent_times)
                continue
            j = bisect.bisect_left(times, start)
            if j < len(times) and (end is None or times[j] < end):
                out.append(Unit(times[j], "tasks", 1))
    out.sort(key=lambda u: u.time)
    return out


def totals(units: Iterable[Unit]) -> Dict[str, int]:
    out = {m: 0 for m in MEASURES}
    for u in units:
        out[u.measure] += u.amount
    return out


def per_unit(weighted: float, n: int) -> Optional[float]:
    """weighted tokens per one unit of work (None without work)"""
    return weighted / n if n else None


def per_mtok(weighted: float, n: int) -> Optional[float]:
    """units of work per one million weighted tokens"""
    return n / weighted * 1e6 if weighted else None


def change_pct(before: Optional[float], after: Optional[float]) -> Optional[float]:
    if before is None or after is None or not before:
        return None
    return (after - before) / before * 100.0

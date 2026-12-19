"""Avoidable noise: shell commands that dump long output into the conversation, and skills
that are listed in every conversation but never used (or named in a request and not invoked).

Sizes are estimated from the text of tool results (≈ 2.1 characters per token); a result then
stays in the conversation and is re-read on every following call, which the weight accounts for.
"""
from __future__ import annotations

import bisect
import collections
import dataclasses
import datetime
import os
import re
from dataclasses import dataclass, field
from typing import (TYPE_CHECKING, Any, DefaultDict, Dict, Iterable, Iterator, List, Mapping,
                    NamedTuple, Optional, Set, Tuple)

from .classify import command_family, file_commands, limits_output
from .i18n import L
from .periods import local_day
from .pricing import REF_PRICE, W_WRITE_1H, W_WRITE_5M, price_for

if TYPE_CHECKING:
    from .transcripts import Call, SessionKey, SessionMeta

# Measured on real transcripts (context growth after one tool result / its characters):
# Bash median 2.0 characters per token, Read 2.15 -- Polish text, code and the current
# tokenizer give about half the classic "4 characters per token".
CHARS_PER_TOKEN = 2.1
NOISY_TOKENS = 2000  # a result this long (≈ 4200 characters) counts as noise ...
TOP_FAMILIES = 8
TOP_SKILLS = 10
MIN_NOISY_RUNS = 2  # ... and a command kind is reported after this many such results

# command family -> (pl, en) what to do instead
_ADVICE = {
    "git diff": ("najpierw `git diff --stat`, potem `git diff -- plik` tylko dla jednego pliku",
                 "start with `git diff --stat`, then `git diff -- file` for a single file"),
    "git log": ("`git log --oneline -n 20` zamiast pełnej historii",
                "`git log --oneline -n 20` instead of the full history"),
    "git show": ("`git show --stat <commit>` albo `git show <commit> -- plik`",
                 "`git show --stat <commit>` or `git show <commit> -- file`"),
    "cat": ("narzędzie Read z offset/limit albo `grep -n`/`head` zamiast całego pliku",
            "the Read tool with offset/limit, or `grep -n` / `head`, instead of the whole file"),
    "ls": ("zawęź ścieżkę albo użyj Glob; `| head` dla długich katalogów",
           "narrow the path or use Glob; `| head` for long directories"),
    "find": ("zawęź ścieżkę i `-maxdepth`, albo użyj Glob; `| head`",
             "narrow the path and `-maxdepth`, or use Glob; `| head`"),
    "tree": ("`tree -L 2` albo Glob zamiast pełnego drzewa",
             "`tree -L 2` or Glob instead of the full tree"),
    "grep": ("`-l` (tylko nazwy plików), `-m N` albo `| head`; przeszukuj konkretny katalog",
             "`-l` (file names only), `-m N` or `| head`; search a specific directory"),
    "rg": ("`-l`, `-m N` albo `| head`; przeszukuj konkretny katalog",
           "`-l`, `-m N` or `| head`; search a specific directory"),
    "curl": ("`-s` i `| jq '.pole'`, albo `-o plik` i czytaj fragmenty",
             "`-s` and `| jq '.field'`, or `-o file` and read parts"),
    "pip install": ("`-q`", "`-q`"),
    "npm install": ("`--silent --no-progress`", "`--silent --no-progress`"),
    "pytest": ("`-q -x` — tylko błędy, stop na pierwszym; przy niejasnej przyczynie uruchom "
               "ponownie bez filtra", "`-q -x` — failures only, stop at the first; if the cause "
               "is unclear, rerun without the filter"),
    "python -m pytest": ("`-q -x` — tylko błędy, stop na pierwszym",
                         "`-q -x` — failures only, stop at the first"),
    "npm test": ("`--silent` i `--bail`", "`--silent` and `--bail`"),
    "docker build": ("`--quiet` albo `--progress=plain 2>&1 | tail -n 30`",
                     "`--quiet` or `--progress=plain 2>&1 | tail -n 30`"),
    "docker logs": ("`--tail 100` i `| grep -E 'ERROR|WARN'`",
                    "`--tail 100` and `| grep -E 'ERROR|WARN'`"),
    "cargo build": ("`-q`", "`-q`"),
    "cargo test": ("`-q`", "`-q`"),
}
_DEFAULT_ADVICE = (
    "ogranicz wyjście: tryb cichy (`-q`/`--silent`), `| head`/`| tail` albo zapis do pliku "
    "i czytanie fragmentów (błędy zostaw w całości)",
    "cut the output: quiet mode (`-q`/`--silent`), `| head` / `| tail`, or write it to a file "
    "and read parts (keep errors whole)")
_GROUP_ADVICE = {  # fallback by first word, e.g. every "npm install ..."
    "npm": _ADVICE["npm install"], "pnpm": _ADVICE["npm install"], "yarn": _ADVICE["npm install"],
    "pip3": _ADVICE["pip install"], "uv": _ADVICE["pip install"],
}


def advice(family: str) -> str:
    pl_en = _ADVICE.get(family) or _GROUP_ADVICE.get(family.split()[0]) or _DEFAULT_ADVICE
    return L(*pl_en)


# --------------------------------------------------------------------------- results

@dataclass
class Family:
    """one kind of shell command (git diff, npm test ...)"""
    name: str
    runs: int = 0  # with a known result
    noisy: int = 0  # results of NOISY_TOKENS or more
    unlimited: int = 0  # noisy and the command did nothing to cut its output
    tokens: int = 0  # estimated tokens of the unlimited noisy results
    weighted: float = 0.0  # what they cost, counting the re-reads on later calls
    raw: float = 0.0  # the same in raw tokens: written once, then read on every later call
    biggest: int = 0  # largest unlimited result, tokens
    example: str = ""  # the largest unlimited command (not shown with --private)


class SkillRow(NamedTuple):
    name: str
    tokens: int  # its listing line, loaded into every conversation
    uses: int
    named_in: int  # conversations whose request / commands / files named it, without invoking it


@dataclass
class Skills:
    conversations: int = 0  # conversations with a skill listing in the period
    available: Dict[str, int] = field(default_factory=dict)  # skill -> listing tokens
    used: DefaultDict[str, int] = field(default_factory=lambda: collections.defaultdict(int))
    named: DefaultDict[str, int] = field(default_factory=lambda: collections.defaultdict(int))
    listings: Dict[Tuple, Dict[str, int]] = field(default_factory=dict)  # session -> skill -> tokens

    def unused_tokens_of(self, key: Tuple) -> int:
        """tokens of the unused skills' listing lines in one conversation (its own list: project
        and plugin skills are only in some conversations)"""
        return sum(t for n, t in self.listings.get(key, {}).items() if not self.used.get(n))

    def mean_unused_tokens(self) -> int:
        """the same, averaged over the conversations that have a skill listing"""
        if not self.listings:
            return 0
        return round(sum(self.unused_tokens_of(k) for k in self.listings) / len(self.listings))

    def mean_listing_tokens(self) -> int:
        """tokens of the whole skill listing in a conversation, averaged over those that have one"""
        if not self.listings:
            return 0
        return round(sum(sum(v.values()) for v in self.listings.values()) / len(self.listings))

    def unused(self) -> List[SkillRow]:
        rows = [SkillRow(n, t, 0, self.named.get(n, 0)) for n, t in self.available.items()
                if not self.used.get(n)]
        return sorted(rows, key=lambda r: (-r.named_in, -r.tokens, r.name))

    def used_rows(self) -> List[SkillRow]:
        rows = [SkillRow(n, self.available.get(n, 0), u, self.named.get(n, 0))
                for n, u in self.used.items()]
        return sorted(rows, key=lambda r: (-r.uses, r.name))

    def listing_tokens(self) -> int:
        return sum(self.available.values())

    def unused_tokens(self) -> int:
        return sum(t for n, t in self.available.items() if not self.used.get(n))


@dataclass
class Waste:
    bash_results: int = 0  # Bash calls whose result size is known
    bash_tokens: int = 0  # estimated tokens of all of them
    noisy_tokens: int = 0  # of the unlimited noisy ones
    noisy_weighted: float = 0.0
    noisy_raw: float = 0.0
    noisy_excess_weighted: float = 0.0  # the part of them above NOISY_TOKENS: what a limit would save
    families: List[Family] = field(default_factory=list)
    skills: Skills = field(default_factory=Skills)

    @property
    def has_data(self) -> bool:
        return bool(self.bash_results or self.skills.conversations or self.skills.used)


# --------------------------------------------------------------------------- bash noise

class ToolResult(NamedTuple):
    """one tool use of a call, with the estimated size of its result"""
    call: "Call"
    tool_id: Any
    name: str
    input: Dict[str, Any]
    tokens: Optional[int]  # None when the transcript has no result for it
    later: int  # calls after this one in the same conversation file (they re-read the result)


def compaction_times(sessions: Optional[Mapping["SessionKey", "SessionMeta"]]
                     ) -> Dict[Any, List[datetime.datetime]]:
    """/compact times per conversation file, sorted"""
    out: DefaultDict[Any, List[datetime.datetime]] = collections.defaultdict(list)
    for meta in (sessions or {}).values():
        for c in meta.compactions:
            out[c[1]].append(c[0])
    for times in out.values():
        times.sort()
    return out


def iter_tool_results(calls: Iterable["Call"],
                      sessions: Optional[Mapping["SessionKey", "SessionMeta"]] = None
                      ) -> Iterator[ToolResult]:
    """every tool use, conversation file by file in time order. The re-reads (`later`) of a
    loaded call come from the whole loaded window (`Call.later`: up to the next /compact, which
    drops the result), so a filter does not cut them; for a call built by hand they are counted
    in `calls`, and with `sessions` stop at the next /compact of the conversation."""
    compactions = compaction_times(sessions)
    by_file: DefaultDict[Tuple, List["Call"]] = collections.defaultdict(list)
    for call in calls:
        by_file[call.file_key].append(call)
    for file_key, file_calls in by_file.items():
        file_calls.sort(key=lambda c: c.time)
        comp = compactions.get(file_key)
        times = [c.time for c in file_calls] if comp else []
        for index, call in enumerate(file_calls):
            later = len(file_calls) - index - 1
            if comp:
                i = bisect.bisect_right(comp, call.time)
                if i < len(comp):
                    later = min(later, max(0, bisect.bisect_left(times, comp[i]) - index - 1))
            if call.later is not None:
                later = call.later
            for tool_id, (name, tool_input) in call.tools.items():
                chars = call.result_chars.get(tool_id)
                yield ToolResult(call, tool_id, name, tool_input or {},
                                 None if chars is None else int(chars / CHARS_PER_TOKEN), later)


def result_weight(tokens: float, res: ToolResult) -> float:
    """what a result costs in weighted tokens. The next call of the conversation writes it to
    the cache (1 h when that call writes the 1 h cache, else 5 min) and every call after that
    reads it again (`later - 1` reads), at the price of the writing call's model and prompt
    length. Nothing when no call follows. For a call built by hand (`Call.later` unknown) the
    write is assumed 5 min, at the result call's model without the long-prompt price."""
    later = res.later
    if later <= 0:
        return 0.0
    call = res.call
    writer = call.next if call.later is not None else None
    if call.later is not None and writer is None:
        return 0.0
    if writer is None:
        p_in, _p_out, p_cache_read = price_for(call.model)
        w_write = W_WRITE_5M
    else:
        return kept_weight(tokens, later, writer)
    return tokens * (p_in * w_write + p_cache_read * (later - 1)) / REF_PRICE


def kept_weight(tokens: float, later: int, writer: "Call") -> float:
    """weighted tokens of a text that the call `writer` writes to the cache and that is in the
    context of `later` calls (the writer included)"""
    p_in, _p_out, p_cache_read = price_for(writer.model, writer.context)
    w_write = W_WRITE_1H if writer.tokens.get("cache_write_1h", 0) > 0 else W_WRITE_5M
    return tokens * (p_in * w_write + p_cache_read * (later - 1)) / REF_PRICE


def result_raw(tokens: float, res: ToolResult) -> float:
    """the raw counterpart of result_weight(): every call that has the result in its context
    processes all its tokens once (the first writes it, the rest read it)"""
    return tokens * max(0, res.later)


def _bash_noise(calls: Iterable["Call"], out: Waste,
                sessions: Optional[Mapping["SessionKey", "SessionMeta"]] = None) -> None:
    families: Dict[str, Family] = {}
    for res in iter_tool_results(calls, sessions):
        if res.name != "Bash" or res.tokens is None:
            continue
        command = str(res.input.get("command") or "")
        tokens = res.tokens
        out.bash_results += 1
        out.bash_tokens += tokens
        fam = families.setdefault(command_family(command), Family(""))
        fam.runs += 1
        if tokens < NOISY_TOKENS:
            continue
        fam.noisy += 1
        if limits_output(command):
            continue
        weighted = result_weight(tokens, res)
        fam.unlimited += 1
        fam.tokens += tokens
        fam.weighted += weighted
        fam.raw += result_raw(tokens, res)
        out.noisy_excess_weighted += result_weight(tokens - NOISY_TOKENS, res)
        if tokens > fam.biggest:
            fam.biggest, fam.example = tokens, command
    for name, fam in families.items():
        fam.name = name
    reported = [f for f in families.values() if f.unlimited >= MIN_NOISY_RUNS]
    reported.sort(key=lambda f: -f.weighted)
    out.families = reported[:TOP_FAMILIES]
    out.noisy_tokens = sum(f.tokens for f in families.values())
    out.noisy_weighted = sum(f.weighted for f in families.values())
    out.noisy_raw = sum(f.raw for f in families.values())


# --------------------------------------------------------------------------- skills

def _session_mentions(skill_names: Iterable[str], prompts: str, tools: List[Tuple[str, dict]]
                      ) -> Set[str]:
    """skills named in the user's requests, as a command, or by a file extension (pdf, docx);
    a plain word as a name (run, plan) is too common in requests, so only names with - _ :"""
    text = " " + prompts.lower() + " "
    commands: Set[str] = set()
    extensions: Set[str] = set()
    for name, tool_input in tools:
        tool_input = tool_input or {}
        if name == "Bash":
            commands.update(os.path.basename(cmd[0])
                            for cmd in file_commands(tool_input.get("command", "")))
        path = str(tool_input.get("file_path") or "")
        if path:
            extensions.add(os.path.splitext(path)[1].lstrip(".").lower())
    found = set()
    for skill in skill_names:
        short = skill.split(":")[-1].lower()
        full = re.compile(r"(?<![\w:-])" + re.escape(skill.lower()) + r"(?![\w:-])")
        distinctive = any(c in skill for c in "-_:")
        if (distinctive and full.search(text)) or short in commands or short in extensions:
            found.add(skill)
    return found


def _skill_usage(calls: Iterable["Call"], sessions: Mapping["SessionKey", "SessionMeta"],
                 out: Waste, span: Tuple[Optional[datetime.date], Optional[datetime.date]] = (None, None)
                 ) -> None:
    """only the sessions that have calls here, and only their requests inside `span` (local days)"""
    tools_by_session: DefaultDict[Tuple, List[Tuple[str, dict]]] = collections.defaultdict(list)
    for call in calls:
        tools_by_session[call.session_key].extend(call.tools.values())

    skills = out.skills
    for key in tools_by_session:
        meta = sessions.get(key)
        if meta is None:
            continue
        meta = dataclasses.replace(meta, prompts=[p for p in meta.prompts
                                                  if _day_in_span(p.time, span)])
        used = {str((i or {}).get("skill") or "") for n, i in tools_by_session.get(key, [])
                if n == "Skill"}
        used.update(p.text.split()[0].lstrip("/") for p in meta.prompts  # typed /skill-name
                    if p.kind in ("command", "skill_command") and p.text.startswith("/")
                    and p.text.split()[0].lstrip("/") in meta.skills)
        used.discard("")
        for skill in used:
            skills.used[skill] += 1
        if not meta.skills:
            continue
        skills.conversations += 1
        skills.listings[key] = {skill: int(chars / CHARS_PER_TOKEN)
                                for skill, chars in meta.skills.items()}
        for skill, chars in meta.skills.items():
            skills.available[skill] = max(skills.available.get(skill, 0), int(chars / CHARS_PER_TOKEN))
        prompts = " ".join(p.text for p in meta.prompts if p.kind == "prompt")
        for skill in _session_mentions(meta.skills, prompts, tools_by_session.get(key, [])):
            if skill not in used:
                skills.named[skill] += 1


def _day_in_span(t: datetime.datetime,
                 span: Tuple[Optional[datetime.date], Optional[datetime.date]]) -> bool:
    first, last = span
    day = local_day(t)
    return not ((first and day < first) or (last and day > last))


def find_waste(calls: List["Call"], sessions: Mapping["SessionKey", "SessionMeta"],
               span: Tuple[Optional[datetime.date], Optional[datetime.date]] = (None, None)) -> Waste:
    out = Waste()
    _bash_noise(calls, out, sessions)
    _skill_usage(calls, sessions, out, span)
    return out


def bash_note() -> str:
    return L(
        "Rozmiary to szacunek z długości wyników narzędzi (ok. 2,1 znaku ≈ 1 token); wynik zostaje w "
        "rozmowie i jest czytany ponownie przy kolejnych wywołaniach (do /compact), stąd kolumna "
        "„ważone”. „Szum” = wynik ≥ " + str(NOISY_TOKENS) + " tokenów z polecenia bez flagi "
        "ciszy, filtra w potoku ani przekierowania; nie każdy taki wynik jest zbędny — czasem "
        "potrzebujesz całości. W łańcuchu poleceń (a && b) liczone jest ostatnie.",
        "Sizes are estimated from the length of tool results (about 2.1 characters ≈ 1 token); a result "
        "stays in the conversation and is re-read on later calls (until /compact), hence the "
        "'weighted' column. 'Noise' = a result of ≥ " + str(NOISY_TOKENS) + " tokens from a "
        "command with no quiet flag, pipe filter or redirect; not every such result is "
        "unnecessary — sometimes you need all of it. In a chain (a && b) the last command counts.")


def skills_note() -> str:
    return L(
        "Raport widzi skille, które Claude Code wpisał do transkryptu rozmowy; opis każdego "
        "trafia do kontekstu każdej rozmowy. „wspomniany” = nazwa skilla pada w prośbie (dla "
        "nazw z „-”, „_” lub „:”), w poleceniu lub jako rozszerzenie pliku, a skill nie został "
        "wywołany — to wskazówka, nie dowód, że pasował. Zwykłe słowa (run, plan) są pomijane.",
        "The report sees the skills Claude Code wrote into the conversation transcript; each "
        "one's description goes into the context of every conversation. 'named' = the skill's "
        "name appears in a request (for names with '-', '_' or ':'), in a command or as a file "
        "extension while the skill was not invoked — a hint, not proof that it fitted. Plain "
        "words (run, plan) are skipped.")

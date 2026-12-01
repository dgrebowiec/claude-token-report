"""Suggestions computed from the numbers ("what you could improve")."""
from __future__ import annotations

from typing import TYPE_CHECKING, List, Optional

import os

from .classify import EXPLORE_KEYS
from .formatting import home_relative, pct
from .hotspots import LARGE_FILE, LONG_INSTRUCTIONS
from .i18n import L
from .pricing import model_weight
from .stats import CAUSE_EXPIRED, CAUSE_MODEL, Stats, ctx_growth
from .waste import advice

if TYPE_CHECKING:
    from .context import ReportContext

# thresholds (percent of weighted tokens) above which a tip is shown
LONG_CTX_PCT = 20
REBUILD_WASTE_PCT = 3
# shares of usage shared with the habits card (habits imports them from here: one definition)
EXPLORE_GOOD_PCT = 15  # searching and reading code in the main conversation
SUB_GOOD_PCT = 30  # share of the searching and reading that should be done in subagents
COST_GOOD_PCT = 2  # a cost below this share of usage is minor; from here the area needs work
REREAD_MIN_READS, REREAD_PCT = 20, 20
# response length: weighted output tokens per user request (absolute, so a fall of the other costs
# does not move it, unlike a share of usage). Calibrated on the owner's data, 2026-10-19..11-21:
# weekly values 113k, 123k, 147k, 162k (full weeks); per day (>= 8 requests, n=33) the quartiles
# are 47k / 71k / 107k. "good" (<= 100k) is about the upper day quartile, "bad" (> 150k) is above
# three of the four full weeks. Re-measure with the script in docs/references/dashboard.md.
OUTPUT_GOOD_TOKENS, OUTPUT_BAD_TOKENS = 100_000, 150_000
TOP_MODEL_PCT, EXPENSIVE_MODEL_WEIGHT = 80, 0.8
CHEAP_MODEL = "claude-sonnet-5-5"  # what "a cheaper model" is priced as (the latest Sonnet)
CHEAP_MODEL_NAME = "Sonnet 5.5"
EXPENSIVE_MODEL = "claude-opus-5-5"  # the reference expensive model for the "×" ratio
HOTSPOT_TIP_PROJECTS = 2
NOISE_PCT = 1  # weighted percent of usage in long unlimited shell results
UNUSED_SKILLS_MIN, UNUSED_SKILL_SHARE = 5, 0.5  # skills listed / share of them never used


# --------------------------------------------------------------------------- shared advice
# sentences used both by tips() and by the habit card (habits.py), so the two never drift apart

def action_long_context() -> str:
    return L("Nowe, niezwiązane zadanie zaczynaj od /clear, a długą pracę skracaj przez /compact.",
             "Start unrelated tasks with /clear and shorten long work with /compact.")


def avoidable_waste(rb) -> float:
    """rebuild cost that could have been avoided: expired cache in the main conversation, model switch"""
    return sum(rb.waste_by_cause[k] for k in (CAUSE_EXPIRED, CAUSE_MODEL))


def avoidable_count(rb) -> int:
    return sum(rb.by_cause[k] for k in (CAUSE_EXPIRED, CAUSE_MODEL))


def action_cache() -> str:
    return L("Przed dłuższą przerwą zrób /compact. Póki cache żyje, kosztuje to co najmniej 10 razy mniej. "
             "Po przerwie /compact kosztuje tyle, ile i tak zapłaciłbyś za pierwszą wiadomość, bo płacisz "
             "za całą rozmowę od nowa. Mimo to się opłaca, jeśli chcesz jeszcze popracować: dalsze "
             "wiadomości będą tańsze. Jeśli nie musisz wracać do wątku, najtaniej wyjdzie /clear "
             "i krótkie przypomnienie w prośbie, czym się zajmujesz.",
             "Run /compact before a long break. While the cache is alive, it costs at least ten times less. "
             "After a break, /compact costs what you would pay for the first message anyway, because you "
             "pay for the whole conversation again. It still pays off if you plan to keep working: the "
             "messages after it are cheaper. If you do not need to pick up the thread, /clear with a short "
             "note on what you are doing is cheapest.")


def action_explore(delegate: bool = True) -> str:
    """delegate=False: subagents already do their share of the searching, so no advice to hand it over"""
    if not delegate:
        return L("Wskazuj w prośbie konkretne pliki lub funkcje i opisz strukturę projektu w CLAUDE.md.",
                 "Name concrete files or functions in your request and describe the project layout "
                 "in CLAUDE.md.")
    return L("Wskazuj w prośbie konkretne pliki lub funkcje, opisz strukturę projektu w "
             "CLAUDE.md, a szerokie przeszukiwanie zlecaj subagentowi (np. „użyj subagenta, "
             "żeby znalazł…”).",
             "Name concrete files or functions in your request, describe the project layout in "
             "CLAUDE.md, and hand broad searches to a subagent (e.g. “use a subagent to find…”).")


def subagent_note() -> str:
    return L("Jego robocze odczyty nie trafiają do głównej rozmowy, wraca tylko wynik.",
             "Its working reads stay out of the main conversation. Only the result comes back.")


def action_output() -> str:
    return L("Największe części wyjścia to myślenie, kod zapisywany przez Write/Edit i długie "
             "skrypty w poleceniach. Zmniejszysz je, wybierając niższy effort, robiąc małe zmiany "
             "zamiast przepisywania plików i trzymając skrypty w plikach. "
             "Sam widoczny tekst to zwykle kilka procent.",
             "The biggest parts of the output are thinking, code written by Write/Edit and long "
             "scripts in commands. You can reduce them with a lower effort, small edits instead of "
             "rewriting files, and scripts kept in files. Visible text alone is usually a few percent.")


def cheaper_ratio() -> float:
    """how many times more an expensive model weighs than CHEAP_MODEL"""
    return model_weight(EXPENSIVE_MODEL) / model_weight(CHEAP_MODEL)


def action_model() -> str:
    r = cheaper_ratio()
    return L(f"Tańszy model (Sonnet) zużywa limit ok. {r:.0f}× wolniej, a Haiku jeszcze dużo wolniej. "
             f"Do prostych zadań wybierz go przez /model.",
             f"A cheaper model (Sonnet) uses up the limit about {r:.0f}× more slowly, and Haiku much "
             f"more slowly still. Pick it via /model for simple tasks.")


def action_bash_rule() -> str:
    return L("Regułę „ogranicz wyjście poleceń” możesz wpisać do CLAUDE.md albo skilla.",
             "You can put a rule “limit command output” in CLAUDE.md or a skill.")


def action_unused_skills() -> str:
    return L("Usuń lub wyłącz te, których nie potrzebujesz (w projekcie albo w ~/.claude/skills).",
             "Remove or disable the ones you do not need (in the project or in ~/.claude/skills).")


def action_named_skill(skill: str) -> str:
    short = skill.split(":")[-1]
    return L(f"Jeśli pasował, poproś o niego wprost (/{short}) albo popraw jego opis, żeby Claude "
             f"go rozpoznawał.",
             f"If it fitted, ask for it explicitly (/{short}) or improve its description so "
             f"Claude recognises it.")


def action_project_map() -> str:
    """without the final punctuation: tips() goes on after it"""
    return L("Jeśli naprawdę ich brakuje, krótka mapa projektu oszczędzi to szukanie",
             "If they really are missing, a short project map saves that search")


def action_large_file() -> str:
    return L("Tak duży plik Claude czyta kawałkami, szukając właściwego miejsca. Podział na "
             "mniejsze pliki albo opis jego części w CLAUDE.md skraca te poszukiwania.",
             "Claude reads a file this big in pieces, looking for the right place. Splitting it "
             "or describing its parts in CLAUDE.md shortens that search.")


def action_long_instructions() -> str:
    return L("Wskazówki dla jednej części kodu przenieś do .claude/rules/ z polem paths:, a "
             "procedury do skilli.",
             "Move guidance for one part of the code to .claude/rules/ with a paths: field, and "
             "procedures to skills.")


def tips(stats: Stats, ctx: Optional["ReportContext"] = None) -> List[str]:
    """ctx says which sections the report shows: a tip about a hidden one ends with the flag"""
    def hint(section: str, flag: str) -> str:
        return "" if ctx is None or ctx.has(section) else L(f" Szczegóły: {flag}.",
                                                              f" Details: {flag}.")

    out = []
    total = stats.weighted or 1e-9

    long_ctx = pct(stats.long_context_weighted(), total)
    if long_ctx > LONG_CTX_PCT:
        growth = ctx_growth(stats)
        ratio = f" (~{growth[0] / growth[1]:.1f}x)" if growth else ""
        out.append(L(
            f"Długie rozmowy: wywołania przy kontekście powyżej 200k to {long_ctx:.0f}% "
            f"zużycia, a każde takie wywołanie obciąża limit mocniej niż przy krótkiej rozmowie"
            f"{ratio}. {action_long_context()}{hint('cache', '--cache')}",
            f"Long conversations: calls with more than 200k of context are {long_ctx:.0f}% "
            f"of usage, and each of them weighs more than a call in a short conversation"
            f"{ratio}. {action_long_context()}{hint('cache', '--cache')}"))

    rb = stats.rebuilds
    waste = avoidable_waste(rb)
    if avoidable_count(rb) and pct(waste, total) > REBUILD_WASTE_PCT:
        out.append(L(
            f"Wygasły cache: {avoidable_count(rb)} razy cała rozmowa była zapisywana od nowa. Zwykle działo się to po "
            f"przerwie dłuższej niż czas życia cache (5 minut lub godzina). To {pct(waste, total):.0f}% zużycia, którego "
            f"dało się uniknąć. {action_cache()}{hint('cache', '--cache')}",
            f"Expired cache: {avoidable_count(rb)} times the whole conversation was written again. Usually "
            f"this happened after a break longer than the cache lifetime (5 minutes or an hour). That is {pct(waste, total):.0f}% of "
            f"usage that could have been avoided. {action_cache()}{hint('cache', '--cache')}"))

    explore_all = sum(stats.by_activity[k].weighted for k in EXPLORE_KEYS if k in stats.by_activity)
    explore_sub = sum(stats.by_activity_sub[k].weighted for k in EXPLORE_KEYS if k in stats.by_activity_sub)
    explore = explore_all - explore_sub  # the main conversation only, as on the habits card
    if pct(explore, total) > EXPLORE_GOOD_PCT + COST_GOOD_PCT:
        delegate = pct(explore_sub, explore_all) < SUB_GOOD_PCT
        note = f" {subagent_note()}" if delegate else ""
        out.append(L(
            f"Szukanie i czytanie kodu w głównej rozmowie to {pct(explore, total):.0f}% zużycia. "
            f"{action_explore(delegate)}{note}",
            f"Searching and reading code in the main conversation is {pct(explore, total):.0f}% of usage. "
            f"{action_explore(delegate)}{note}"))

    out.extend(_hotspot_tips(stats, compact=ctx is not None and not ctx.has("map")))
    out.extend(_waste_tips(stats, total, hint))

    rr = stats.rereads
    if rr.reads >= REREAD_MIN_READS and pct(rr.repeats, rr.reads) > REREAD_PCT:
        out.append(L(
            f"{pct(rr.repeats, rr.reads):.0f}% odczytów plików dotyczyło fragmentów, które "
            f"już były w rozmowie (plik nie zmienił się w międzyczasie).{hint('cache', '--cache')}",
            f"{pct(rr.repeats, rr.reads):.0f}% of file reads were for parts already in the "
            f"conversation (the file did not change in between).{hint('cache', '--cache')}"))

    per_request = stats.weighted_by_type["output"] / stats.turns if stats.turns else 0.0
    if per_request > OUTPUT_BAD_TOKENS:
        out.append(L(
            f"Wyjście modelu (myślenie, kod, polecenia, tekst) to ok. {per_request / 1000:.0f}k "
            f"tokenów ważonych na prośbę ({pct(stats.weighted_by_type['output'], total):.0f}% "
            f"zużycia). {action_output()}",
            f"Model output (thinking, code, commands, text) is about {per_request / 1000:.0f}k "
            f"weighted tokens per request ({pct(stats.weighted_by_type['output'], total):.0f}% "
            f"of usage). {action_output()}"))

    if stats.by_model:
        top_model, top = max(stats.by_model.items(), key=lambda kv: kv[1].weighted)
        share = pct(top.weighted, total)
        if model_weight(top_model) >= EXPENSIVE_MODEL_WEIGHT and share > TOP_MODEL_PCT:
            out.append(L(
                f"{share:.0f}% zużycia to {top_model}. {action_model()}",
                f"{share:.0f}% of usage is {top_model}. {action_model()}"))

    if not out:
        out.append(L("Nic nie odstaje. Rozkład zużycia wygląda zdrowo.",
                     "Nothing stands out. The usage distribution looks healthy."))
    return out


def _hotspot_tips(stats: Stats, compact: bool = False) -> List[str]:
    out = []
    if compact:  # one line for all projects; --project-map has the tables and the draft
        found = [(i, p) for p in stats.hotspots[:HOTSPOT_TIP_PROJECTS] for i in p.missing()]
        found.sort(key=lambda ip: -ip[0].uses)
        if found:
            examples = ", ".join(f"{os.path.basename(i.name)} ({i.uses}×)" for i, _ in found[:3])
            out.append(L(
                f"Claude w kilku rozmowach szukał tych samych rzeczy, np. {examples}, a raport "
                f"nie znalazł ich w CLAUDE.md. {action_project_map()}. Szczegóły i szkic: "
                f"--project-map.",
                f"Claude looked up the same things in several conversations, e.g. {examples}, "
                f"and the report did not find them in CLAUDE.md. {action_project_map()}. "
                f"Details and a draft: --project-map."))
        stats_projects = []
    else:
        stats_projects = stats.hotspots[:HOTSPOT_TIP_PROJECTS]
    for project in stats_projects:
        missing = sorted(project.missing(), key=lambda i: -i.uses)
        if not missing:
            continue
        name = os.path.basename(project.root)
        examples = ", ".join(f"{os.path.basename(i.name)} ({i.uses}×)" for i in missing[:3])
        where = (L("raport nie znalazł ich w CLAUDE.md ani w mapach, do których odsyła",
                   "the report did not find them in CLAUDE.md or the maps it links to")
                 if project.instructions
                 else L("projekt nie ma CLAUDE.md (/init)", "the project has no CLAUDE.md (/init)"))
        out.append(L(
            f"{name}: Claude w kilku rozmowach szukał tych samych rzeczy, np. {examples}, a "
            f"{where}. {action_project_map()}. Szkic i ograniczenia sprawdzania są w sekcji "
            f"MAPA PROJEKTU.",
            f"{name}: Claude looked up the same things in several conversations, e.g. "
            f"{examples}, and {where}. {action_project_map()}. The PROJECT MAP section has a "
            f"draft and the limits of the check."))

    large = [(i, p) for p in stats.hotspots for i in p.files if (i.lines or 0) >= LARGE_FILE]
    if large:
        item, project = max(large, key=lambda ip: ip[0].uses)
        name = f"{os.path.basename(item.name)} ({os.path.basename(project.root)})"
        out.append(L(
            f"{name} ma {item.lines} linii i był czytany {item.uses} razy w {item.sessions} "
            f"rozmowach. {action_large_file()}",
            f"{name} has {item.lines} lines and was read {item.uses} times in {item.sessions} "
            f"conversations. {action_large_file()}"))

    for project in stats.hotspots:
        for f in project.long_instructions():
            out.append(L(
                f"{f.name} w {home_relative(project.root)} ma {f.lines} linii, a ładuje się w "
                f"każdej rozmowie (zalecane < {LONG_INSTRUCTIONS}). {action_long_instructions()}",
                f"{f.name} in {home_relative(project.root)} has {f.lines} lines and loads in "
                f"every conversation (advised < {LONG_INSTRUCTIONS}). {action_long_instructions()}"))
    return out


def _waste_tips(stats: Stats, total: float, hint) -> List[str]:
    out = []
    w = stats.waste
    if w.families and pct(w.noisy_weighted, total) > NOISE_PCT:
        top = w.families[0]
        out.append(L(
            f"Długie wyniki poleceń Bash bez ograniczenia to {pct(w.noisy_weighted, total):.1f}% "
            f"zużycia (ok. {w.noisy_tokens // 1000}k tokenów, czytane ponownie przy każdym "
            f"kolejnym wywołaniu). Najwięcej: {top.name} ({top.unlimited}×). {top.name}: {advice(top.name)}. "
            f"{action_bash_rule()}{hint('bash', '--bash')}",
            f"Long Bash results with no limit are {pct(w.noisy_weighted, total):.1f}% of usage "
            f"(about {w.noisy_tokens // 1000}k tokens, re-read on every following call). The "
            f"biggest: {top.name} ({top.unlimited}×). {top.name}: {advice(top.name)}. "
            f"{action_bash_rule()}{hint('bash', '--bash')}"))

    sk = w.skills
    unused = sk.unused()
    if sk.conversations and len(sk.available) >= UNUSED_SKILLS_MIN and \
            len(unused) >= UNUSED_SKILL_SHARE * len(sk.available):
        out.append(L(
            f"{len(unused)} z {len(sk.available)} skilli nie zostało ani razu użytych, a ich "
            f"opisy (średnio ok. {sk.mean_unused_tokens() // 1000 or 1}k tokenów na rozmowę) trafiają do kontekstu. "
            f"{action_unused_skills()}{hint('skills', '--skills')}",
            f"{len(unused)} of {len(sk.available)} skills were never used, and their descriptions "
            f"(on average about {sk.mean_unused_tokens() // 1000 or 1}k tokens per conversation) go into the context. "
            f"{action_unused_skills()}{hint('skills', '--skills')}"))
    named = [r for r in unused if r.named_in]
    if named:
        top = max(named, key=lambda r: r.named_in)
        out.append(L(
            f"Skill „{top.name}” był wspomniany w {top.named_in} rozmowach (w prośbie, poleceniu "
            f"lub przez typ pliku), a nie został wywołany. {action_named_skill(top.name)}",
            f"The skill “{top.name}” was named in {top.named_in} conversations (in a request, a "
            f"command or by file type) and was not invoked. {action_named_skill(top.name)}"))
    return out

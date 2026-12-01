"""`claude-token-report install-skills`: copy the optional Claude Code skills into ~/.claude/skills.

Explicit and opt-in only: nothing in this package writes to ~/.claude/skills on its own (a pip/pipx/uv
update never does). The command lists every file it would write, asks [y/N] (a non-interactive run needs
--yes), never overwrites a skill it did not write without asking, and --uninstall removes only the files
carrying our marker. The same SKILL.md files are served by the plugin in this repository.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

from . import i18n
from .i18n import L

SKILLS = ("token-dashboard", "token-session", "token-optimize")
MARKER = "installed-by: claude-token-report"  # a line of the frontmatter of every SKILL.md we ship
ASSETS = Path(__file__).resolve().parent / "assets" / "skills"


def skills_dir() -> Path:
    return Path.home() / ".claude" / "skills"


def _source(name: str) -> str:
    return (ASSETS / name / "SKILL.md").read_text(encoding="utf-8")


def _read(path: Path) -> Optional[str]:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, ValueError):
        return None


def _ours(text: Optional[str]) -> bool:
    return text is not None and MARKER in text


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="claude-token-report install-skills",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=L(
            "Opcjonalnie: instaluje w Claude Code polecenia /token-dashboard, /token-session i /token-optimize\n"
            f"(pliki {skills_dir()}/<nazwa>/SKILL.md). Nic nie jest instalowane samo — tylko to polecenie.\n"
            "Pokazuje listę plików i pyta [y/N]. Lokalnie, niczego nie wysyła.",
            "Optional: installs the Claude Code commands /token-dashboard, /token-session and /token-optimize\n"
            f"(files {skills_dir()}/<name>/SKILL.md). Nothing is installed automatically — only this command.\n"
            "Lists the files and asks [y/N]. Local only, sends nothing."))
    ap.add_argument("--uninstall", action="store_true",
                    help=L("usuń tylko pliki zapisane przez to polecenie", "remove only the files this command wrote"))
    ap.add_argument("--dry-run", action="store_true",
                    help=L("pokaż, co zostałoby zapisane/usunięte, i nic nie rób", "show what would be written/removed, do nothing"))
    ap.add_argument("--yes", "-y", action="store_true",
                    help=L("nie pytaj (wymagane bez terminala); obcych skilli i tak nie nadpisuje",
                           "don't ask (required without a terminal); never overwrites a foreign skill"))
    ap.add_argument("--lang", "-l", choices=list(i18n.SUPPORTED), default="en",
                    help=L("język komunikatów", "message language"))
    return ap


def _confirm(question: str) -> bool:
    try:
        return input(question + " [y/N] ").strip().lower() in ("y", "yes", "t", "tak")
    except EOFError:
        return False


def plan_install(base: Path) -> List[Tuple[str, str, Path]]:
    """(name, action, path): action is new | update | same | foreign"""
    out = []
    for name in SKILLS:
        path = base / name / "SKILL.md"
        have = _read(path)
        if have is None and not path.exists():
            action = "new"
        elif have == _source(name):
            action = "same"
        elif _ours(have):
            action = "update"
        else:
            action = "foreign"
        out.append((name, action, path))
    return out


def install(base: Path, *, dry_run: bool, yes: bool, interactive: bool) -> int:
    plan = plan_install(base)
    labels = {"new": L("nowy", "new"), "update": L("aktualizacja", "update"),
              "same": L("bez zmian", "unchanged"),
              "foreign": L("ISTNIEJE inny skill o tej nazwie", "a DIFFERENT skill with this name EXISTS")}
    print(L("Pliki do zapisania:", "Files to write:"))
    for name, action, path in plan:
        print(f"  {path}  ({labels[action]})")
    todo = [p for p in plan if p[1] in ("new", "update")]
    foreign = [p for p in plan if p[1] == "foreign"]
    if dry_run:
        print(L("(--dry-run: nic nie zapisano)", "(--dry-run: nothing written)"))
        return 0
    if not todo and not foreign:
        print(L("Nic do zrobienia.", "Nothing to do."))
        return 0
    if not yes and not interactive:
        print(L("Brak terminala: nic nie zapisano. Dodaj --yes, aby zapisać bez pytania.",
                "No terminal: nothing written. Add --yes to write without asking."), file=sys.stderr)
        return 1
    write = [p for p in todo]
    if todo and not yes and not _confirm(L("Zapisać te pliki?", "Write these files?")):
        write = []
        print(L("Anulowano.", "Cancelled."))
    for name, _, path in foreign:
        if yes or not interactive:
            print(L(f"Pomijam {path}: to nie nasz plik (nie nadpisuję bez pytania).",
                    f"Skipping {path}: not our file (never overwritten without asking)."))
        elif _confirm(L(f"Nadpisać obcy {path}?", f"Overwrite the foreign {path}?")):
            write.append((name, "foreign", path))
    for name, _, path in write:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(_source(name), encoding="utf-8")
        print(L(f"zapisano {path}", f"wrote {path}"))
    if write:
        print(L("Gotowe. Polecenia: /token-dashboard, /token-session, /token-optimize (od nowej sesji lub od razu).",
                "Done. Commands: /token-dashboard, /token-session, /token-optimize (new session, or right away)."))
    return 0


def uninstall(base: Path, *, dry_run: bool, yes: bool, interactive: bool) -> int:
    ours = [(n, base / n / "SKILL.md") for n in SKILLS if _ours(_read(base / n / "SKILL.md"))]
    if not ours:
        print(L("Nie ma nic do usunięcia (nie znaleziono skilli zainstalowanych przez to polecenie).",
                "Nothing to remove (no skills installed by this command found)."))
        return 0
    print(L("Pliki do usunięcia:", "Files to remove:"))
    for _, path in ours:
        print(f"  {path}")
    if dry_run:
        print(L("(--dry-run: nic nie usunięto)", "(--dry-run: nothing removed)"))
        return 0
    if not yes and not interactive:
        print(L("Brak terminala: nic nie usunięto. Dodaj --yes.", "No terminal: nothing removed. Add --yes."),
              file=sys.stderr)
        return 1
    if not yes and not _confirm(L("Usunąć te pliki?", "Remove these files?")):
        print(L("Anulowano.", "Cancelled."))
        return 0
    for _, path in ours:
        path.unlink()
        try:
            path.parent.rmdir()  # only when nothing else is in the folder
        except OSError:
            pass
        print(L(f"usunięto {path}", f"removed {path}"))
    return 0


def main(argv: Optional[Sequence[str]] = None) -> None:
    argv = sys.argv[1:] if argv is None else list(argv)
    i18n.set_lang(i18n.detect_lang(argv))
    args = build_parser().parse_args(argv)
    run = uninstall if args.uninstall else install
    code = run(skills_dir(), dry_run=args.dry_run, yes=args.yes, interactive=sys.stdin.isatty())
    if code:
        sys.exit(code)

Nie opublikowane w 1.4.0 — planowane na kolejną wersję (gałąź next-skills).

# Polecenia Claude Code (opcjonalne)

Trzy polecenia dla użytkowników Claude Code. **Nigdy nie są instalowane automatycznie**: aktualizacja pakietu
(pip / pipx / uv) nic nie zapisuje w `~/.claude`. Trzeba je dodać samemu.

| skill | wpisujesz (plugin) | wpisujesz (`install-skills`) | działanie |
|---|---|---|---|
| dashboard | `/token:dashboard [--days N]` | `/token-dashboard` | `claude-token-dashboard` w tle (zapas: `python3 -m token_report.dashboard`), jedna linia z adresem; opis skilla: „Local only — reads ~/.claude/projects transcripts, sends nothing anywhere” (bez twierdzenia o tokenach modelu: wywołanie skilla je zużywa) |
| session | `/token:session` | `/token-session` | `claude-token-report skill-data session` (kilka linii) + dashboard na bieżącej sesji; odpowiedź 3-4 zdania |
| optimize | `/token:optimize` | `/token-optimize` | `claude-token-report skill-data optimize`, potem lista zmian z diffem; nic nie jest edytowane bez zgody na każdą zmianę |

## Skąd nazwy

Skille z pluginu mają zawsze prefiks `/<plugin>:<skill>` (dokumentacja Claude Code), więc plugin nazywa się
`token`, a skille `dashboard`, `session`, `optimize`. Skille z `install-skills` leżą w `~/.claude/skills`, bez
prefiksu, więc mają nazwy `token-dashboard` itd. Źródło treści jest jedno: `token_report/assets/skills/<nazwa>/SKILL.md`;
kopie w `plugins/token/skills/<krótka>/SKILL.md` różnią się tylko linią `name:` (pilnuje tego test).

## Plugin

Pliki: `.claude-plugin/marketplace.json` (marketplace `claude-token-report`, wpis `token` ze źródłem
`./plugins/token`) i `plugins/token/.claude-plugin/plugin.json` (bez `version`, więc użytkownicy śledzą commity).

```text
/plugin marketplace add dgrebowiec/claude-token-report
/plugin install token@claude-token-report          # albo: /plugin install token --marketplace dgrebowiec/claude-token-report
/plugin marketplace update claude-token-report     # aktualizacja ręczna (auto-update włącza się w /plugin → Marketplaces)
/plugin uninstall token@claude-token-report
```

W powłoce: `claude plugin marketplace add dgrebowiec/claude-token-report`, `claude plugin install token@claude-token-report`,
`claude plugin update token@claude-token-report`, `claude plugin uninstall token@claude-token-report`,
`claude plugin marketplace remove claude-token-report`. Walidacja: `claude plugin validate .`.

## `claude-token-report install-skills`

Zapisuje trzy pliki `~/.claude/skills/<nazwa>/SKILL.md`. Opcje: `--dry-run` (tylko lista), `--yes` (bez pytania,
wymagane bez terminala), `--uninstall`, `-l pl|en`.

- Zawsze wypisuje listę plików i pyta `[y/N]`; bez terminala bez `--yes` odmawia (kod 1).
- Skill o tej samej nazwie, którego nie zapisało to polecenie (brak znacznika `installed-by: claude-token-report`
  we frontmatterze), nigdy nie jest nadpisywany bez osobnego pytania; z `--yes` jest pomijany.
- `--uninstall` usuwa tylko pliki ze znacznikiem i katalog, jeśli zrobił się pusty.
- Po aktualizacji pakietu uruchom je ponownie, żeby odświeżyć pliki (pliki same się nie zmieniają).

## Koszt tokenów i prywatność

Wszystkie trzy mają `disable-model-invocation: true`: opis nie trafia do kontekstu modelu, więc stały koszt to 0
tokenów; treść ładuje się dopiero po wpisaniu polecenia. `skill-data` (przyjmuje `-l en` i `-l=en`) drukuje kilka linii zamiast dużego JSON-a
dashboardu. `skill-data optimize` podaje wynik nawyków projektu z liczbą ocenionych obszarów („ocenione X z Y
obszarów”); obszary poniżej minimalnej próbki (`habits.MIN_SAMPLE`, np. mniej niż 3 rozmowy) nie są oceniane, a bez
żadnego ocenionego obszaru drukuje „za mało danych, by oceniać nawyki”. `skill-data session` ocenia jedną sesję bez
minimum rozmów, podaje czas aktywny („490 min aktywnie (rozpiętość 23 h)”) osobno od rozpiętości sesji; przy mniej niż 30 wywołaniach drukuje „za mało wywołań, by oceniać nawyki”. Dane tylko lokalne (`~/.claude/projects`), nic nie jest wysyłane; `/token:optimize` niczego nie zmienia
bez wyraźnej zgody na każdą zmianę.

## Powiadomienie

Jednorazowa nowość na górze raportów (`token_report/news.py`, id `skills-1.4.0`, wyłączana `--no-news`) wspomina
o poleceniach i obu sposobach instalacji.

## Źródła (dokumentacja Claude Code)

- https://code.claude.com/docs/en/skills (nazwy, `disable-model-invocation`, `allowed-tools`)
- https://code.claude.com/docs/en/plugins/components.md (nazwa polecenia pluginu `/<plugin>:<katalog>`, `name` zastępuje ostatni człon)
- https://code.claude.com/docs/en/plugins/create-marketplace.md, https://code.claude.com/docs/en/plugins/install.md,
  https://code.claude.com/docs/en/plugins/host-marketplace.md (marketplace.json, instalacja, aktualizacje)

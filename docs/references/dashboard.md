# Dashboard (`claude-token-report dashboard`)

Interaktywny dashboard w przeglądarce, który pomaga przeglądać zużycie tokenów (cache, kontekst, narzędzia,
modele, projekty, sesje) i uczy oszczędnego korzystania z Claude Code. W przeciwieństwie do raportów
`--html` / `--md` nie jest jednorazowym plikiem: lokalny serwer przelicza dane na bieżąco i działa,
dopóki polecenie jest uruchomione.

## Uruchomienie

```bash
claude-token-report dashboard            # otwiera przeglądarkę
python3 -m token_report dashboard -l pl  # to samo z kodu źródłowego, po polsku
claude-token-report dashboard --no-browser --port 8765   # tylko wypisuje adres
```

Po starcie polecenie wypisuje adres `http://127.0.0.1:<port>/` i (bez `--no-browser`) otwiera go przez
moduł `webbrowser`. Ctrl+C zatrzymuje serwer z komunikatem „zatrzymano” / „stopped”, bez stack trace.

`dashboard` musi być **pierwszym** argumentem (`claude-token-report dashboard -l pl`, nie
`claude-token-report -l pl dashboard`). Ma własny parser opcji; opcje raportu (`--days` w znaczeniu okna
raportu, `--html`, `--only` itd.) go nie dotyczą.

## Opcje

| opcja | znaczenie |
|---|---|
| `--port N` | port serwera; domyślnie `0`, czyli dowolny wolny port. Zajęty port → czytelny błąd i kod wyjścia ≠ 0 |
| `--no-browser` | nie otwieraj przeglądarki, tylko wypisz adres |
| `--days N` | wczytaj tylko ostatnie N dni (domyślnie cała historia) |
| `--dir KATALOG` | katalog transkryptów (domyślnie `~/.claude/projects`); brak katalogu → ten sam komunikat co w raporcie |
| `--private` | ukryj nazwy projektów i treść próśb |
| `-l pl\|en` | język interfejsu (domyślnie `en`) |

## Bezpieczeństwo

Transkrypty zawierają treść rozmów, więc serwer słucha **wyłącznie na `127.0.0.1`** i nie ma opcji nasłuchu
na innym adresie. Każda odpowiedź ma nagłówki `Cache-Control: no-store` i `X-Content-Type-Options: nosniff`.
Pliki strony są serwowane tylko z białej listy nazw (`ASSET_TYPES` w `server.py`), więc żadna ścieżka
(np. `/assets/../cli.py`) nie wyjdzie poza katalog strony — wszystko spoza listy to 404. Narzędzie niczego
nie wysyła i nie zużywa tokenów; strona nie ładuje nic z zewnętrznych domen.

## Endpointy

| ścieżka | odpowiedź |
|---|---|
| `GET /` (i `/index.html`) | strona dashboardu; serwer wstawia w szablon język (`{{lang}}`) i tekst ładowania (`{{loading}}`) |
| `GET /assets/<plik>` | pliki strony z białej listy |
| `GET /api/ping` | `{"ok": true, "version": "<wersja>"}` |

## Układ plików

- `token_report/cli.py` — `main()` przekazuje `dashboard …` do `token_report.dashboard.server.main()`,
  zanim zbuduje parser raportu.
- `token_report/dashboard/server.py` — parser opcji (`build_parser()`), `DashboardServer`
  (`ThreadingHTTPServer` na `127.0.0.1`, trzyma `root`, `days`, `private`, `lang`), `Handler` (routing,
  nagłówki, biała lista), `main()`.
- `token_report/assets/dashboard/` — pliki strony (`index.html`); w `pyproject.toml` objęte
  `package-data` (`assets/dashboard/*`), a pakiet `token_report.dashboard` jest na liście `packages`.
- Testy: `tests/test_dashboard_server.py`.

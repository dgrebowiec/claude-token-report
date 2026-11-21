# Postęp: interaktywny dashboard `claude-token-report dashboard`

Plan: [dashboard.md](dashboard.md)

## 2026-11-21 — Krok 1: Polecenie `dashboard`: lokalny serwer i otwarcie przeglądarki — DONE

- **Zrobiono:** polecenie `dashboard` z własnym parserem (`--port`, `--no-browser`, `--days`, `--dir`, `--private`,
  `-l`); serwer `ThreadingHTTPServer` tylko na `127.0.0.1`; `GET /`, `GET /assets/<plik>` (biała lista),
  `GET /api/ping`; nagłówki `no-store` i `nosniff`; Ctrl+C → „zatrzymano”; zajęty port → czytelny błąd;
  szkielet `index.html` (serwer wstawia język i „ładowanie…”); przykład w `epilog` `--help`.
- **Zmienione pliki:** `token_report/cli.py` — przekierowanie `argv[0] == "dashboard"` i przykład w epilogu;
  `token_report/dashboard/__init__.py`, `token_report/dashboard/server.py` — nowe;
  `token_report/assets/dashboard/index.html` — nowy; `pyproject.toml` — `packages` + `token_report.dashboard`,
  `package-data` + `assets/dashboard/*`; `tests/test_dashboard_server.py` — 8 testów;
  `docs/references/dashboard.md` — nowy.
- **Weryfikacja:** `python3 -m unittest` → 127 testów, OK (było 119). Ręcznie:
  `python3 -m token_report dashboard --no-browser --port 8765 -l pl` → `dashboard: http://127.0.0.1:8765/`;
  `curl /api/ping` → `{"ok": true, "version": "1.3.0"}`; `curl /` → strona z `lang="pl"` i „ładowanie…”;
  SIGINT → „stopped”, kod 0; `--help` raportu działa i ma linię `dashboard`.
- **Problemy:** `.gitignore` ma `*.html` (wygenerowane raporty), co ignorowało `index.html`; dodano wyjątek `!/token_report/assets/dashboard/*.html`.
- **Decyzje / odstępstwa od planu:** w `pyproject.toml` oprócz `package-data` trzeba było dopisać podpakiet
  `token_report.dashboard` do `packages` (inaczej `pip install` by go pominął — sprawdzi to krok 11).
  `dashboard` rozpoznawane tylko jako pierwszy argument (zgodnie z planem); `-l pl dashboard` nie działa —
  opisane w dokumentacji. `--days` i `--private` są na razie tylko zapisane w `DashboardServer` — użyje ich
  `DataStore` w kroku 2.
- **Dalej:** krok 2 — JSON API z filtrami.

## 2026-11-21 — Krok 2: JSON API z filtrami (okres, projekt, model) — DONE

- **Zrobiono:** `DataStore` (wczytanie raz, `reload()`, `threading.Lock`, cache `aggregate()` wg `Filters`),
  parsowanie filtrów `from`/`to`/`project`/`model` z 400 dla złych wartości, endpointy `GET /api/meta`,
  `/api/overview`, `/api/cache`, `/api/context`, `POST /api/reload`; serializacja `*_json(stats)` z kluczami
  technicznymi obok nazw.
- **Zmienione pliki:** `token_report/dashboard/api.py` — nowy; `token_report/dashboard/server.py` — `store`
  w `DashboardServer`, `_api()`, `do_POST`, sprawdzenie `Host`, komunikat „wczytuję transkrypty…”,
  `--days ≤ 0` → błąd parsera; `tests/test_dashboard_api.py` — 11 testów; `docs/references/dashboard.md` —
  sekcja „API”.
- **Weryfikacja:** `python3 -m unittest` → 138 testów, OK (było 127).
- **Decyzje / odstępstwa od planu:** dodano sprawdzenie nagłówka `Host` (403 dla obcych hostów) przeciw
  DNS rebinding — bez tego obca strona mogłaby czytać API z transkryptami; nie było w planie, ale to
  ochrona założenia „tylko localhost”. Filtr `project` przyjmuje nazwę wyświetlaną (przy `--private`
  `project-N`), bo tylko taką zna strona. Nieznany parametr query to też 400 (`parse_filters(extra=…)`
  pozwoli dopuścić np. `sort` w kroku 8). Nazwy projektów ustalane raz w kolejności czasu, żeby
  `project-N` był stały między filtrami.
- **Pułapka:** w `Rebuilds.top` jest `file_key` z katalogiem projektu (`-home-user-myproj`) — przy
  `--private` nie wolno go serializować; API zwraca tylko id sesji i nazwę z `Namer`.
- **Dalej:** krok 3 — statystyki użycia narzędzi (`/api/tools`: wpis w `_ENDPOINTS`).

## 2026-11-21 — Krok 3: Statystyki użycia narzędzi — DONE

- **Zrobiono:** `tool_usage()` (wiersz na narzędzie: użycia, sesje, znane wyniki, suma/mediana/maks.
  tokenów wyniku, udział w tokenach ważonych wg `call_activities`, koszt wyniku, szczegóły Skill/Agent),
  `top_results()` z opisem wejścia (`describe_input`, prywatność przez `Namer`), endpoint `GET /api/tools`.
- **Zmienione pliki:** `token_report/tools_usage.py` — nowy; `token_report/waste.py` — wydzielone
  `iter_tool_results()` i `result_weight()`, `_bash_noise` na nich; `token_report/dashboard/api.py` —
  `DataStore.tools(f)` z cache, `tools_json`, `RLock`, buildery dostają `f`; `tests/test_tools_usage.py` —
  8 testów; `tests/test_dashboard_api.py` — `test_tools`, `tools` w teście prywatności;
  `docs/references/dashboard.md` — sekcja „Narzędzia”.
- **Weryfikacja:** `python3 -m unittest` → 147 testów, OK (było 138). `--bash --days 30` na prawdziwych danych:
  wynik identyczny bajt w bajt przed i po zmianie (`cmp`). `/api/tools` na 7 dniach prawdziwych danych: ok. 1,9 s
  (z `aggregate()`), 24 narzędzia.
- **Decyzje / odstępstwa od planu:** sygnatura builderów endpointów to teraz `(stats, store, f)` — `tools_json`
  potrzebuje filtrów, żeby wybrać wywołania; blokada `DataStore` zmieniona na `RLock`, bo builder działa pod nią
  i woła `tools()`. Koszt wyniku liczony dla wszystkich wyników (w `--bash` tylko dla długich bez ograniczenia
  wyjścia). Przy `--private` z wejścia zostaje tylko zanonimizowana nazwa pliku, skill i typ subagenta; wzorce
  Grep, URL-e i opisy zadań też ukryte (mogą zawierać treść projektu).
- **Pułapka:** koszt wyniku nie uwzględnia `/compact` — przy długich rozmowach to górne oszacowanie.
- **Dalej:** krok 4 — karta oceny nawyków.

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

## 2026-11-21 — Krok 4: Karta oceny nawyków — DONE

- **Zrobiono:** `habits()` z 12 obszarami (cache, długie rozmowy, szum Bash, wybór modelu, skille, mapa
  projektu / CLAUDE.md, ponowne odczyty, szukanie, długość odpowiedzi, stały narzut, duże wyniki narzędzi,
  subagenci do szukania), `habit_score()` (0–100 ważone kosztem, „zrób najpierw” — 3 najdroższe `bad`/`warn`),
  `habits_json()`, endpoint `GET /api/habits` z cache w `DataStore.habits(f)`.
- **Zmienione pliki:** `token_report/habits.py` — nowy; `token_report/tips.py` — zdania porad wydzielone
  do funkcji `action_*()` / `subagent_note()` (wspólne z kartą); `token_report/dashboard/api.py` —
  `DataStore.habits()`, `habits_json`, wpis w `_ENDPOINTS`; `tests/test_habits.py` — 21 testów;
  `tests/test_dashboard_api.py` — `test_habits`, `habits` w teście prywatności i cache;
  `docs/references/dashboard.md` — sekcja „Karta nawyków”.
- **Weryfikacja:** `python3 -m unittest` → 169 testów, OK (było 147). `tips()` przed i po refaktorze:
  porównanie starego modułu (z `git show HEAD`) z nowym na prawdziwych danych — 92 porady (pl/en, z i bez
  `--private`, 4 wycinki wywołań) + 14 z ukrytymi sekcjami i wariant `compact` mapy projektu: 0 różnic;
  test `TipsTextTest` zamraża teksty. `/api/habits` na 30 dniach prawdziwych danych: `habits()` 0,17 s
  (22 tys. wywołań), cała odpowiedź ~9 s, prawie w całości pierwsze `aggregate()` (potem z cache).
- **Decyzje / odstępstwa od planu:** API: `habits(stats, calls, sessions=None, namer=None, hotspots=True)` —
  `calls` potrzebne do wyboru modelu, subagentów i dużych wyników; `sessions` do liczenia ponownego czytania
  dużego wyniku tylko do najbliższego `/compact`; przy `hotspots=False` obszary `NEEDS_HOTSPOTS` (szum Bash,
  skille, mapa — wymagają `find_waste`/`find_hotspots`) mają `na`. Koszt obszarów „udziałowych” (długie
  rozmowy, szukanie, odpowiedzi) = nadwyżka ponad próg „dobrze”. Skille: „źle” przy ≥ 50% nieużywanych
  (reguła `tips.py` z `>=`). Duże wyniki liczone bez Bash (Bash ma własny obszar). `evidence` ma też
  `{"view": "tools", "tool": "Bash"}`. Mapa projektu — patrz „Zmiany planu”.
- **Lekcje / liczby:** na danych właściciela (30 dni) wynik 25: źle — cache 12%, model 90% prostych czynności
  na Opus, skille 31/50 nieużywane, szukanie 45%; „zrób najpierw”: szukanie (29,5% nadwyżki), model (16,4%),
  cache (12,1%). Nadwyżka przy szukaniu jest duża, choć subagenci robią 67% szukania — to górna granica;
  gdyby dominowała zbyt często w „zrób najpierw”, warto ją przyciąć (np. liczyć tylko szukanie w głównej
  rozmowie) — do oceny przy widoku w kroku 7.
- **Dalej:** krok 5 — strona dashboardu.

## 2026-11-21 — Krok 5: Strona dashboardu: układ, nawigacja, filtry, własne wykresy SVG — DONE

- **Zrobiono:** `index.html` (pasek boczny z 8 widokami, górny pasek filtrów: 7 dni / 30 dni / wszystko / zakres
  z polami daty, projekt, model, „Odśwież”, przełącznik motywu; stopka z trybem prywatnym, czasem wczytania,
  liczbą wywołań, wersją), `dashboard.css` (jasny/ciemny motyw wg `prefers-color-scheme` + `localStorage`,
  karty, panele, tabele, statusy z ikoną i tekstem, stany ładowania/błędu/braku danych, układ od 360 px),
  `charts.js` (`Charts.stacked/line/bars/donut/spark` + wspólny tooltip, przerysowanie przy zmianie szerokości),
  `dashboard.js` (słownik pl/en, routing w hashu, filtry, `fetch` z `AbortController`, licznik „Liczę… N s”,
  sortowalne tabele `Dash.table`, pomoc „?”, widok Przegląd z kartami; pozostałe widoki — „w przygotowaniu”).
- **Zmienione pliki:** `token_report/assets/dashboard/index.html`, `dashboard.css`, `charts.js`, `dashboard.js`
  (nowe 3); `token_report/dashboard/server.py` — 3 pliki w `ASSET_TYPES`, `DashboardServer.handle_error`;
  `token_report/dashboard/api.py` — `help` w `/api/meta`; `tests/test_dashboard_server.py` — 3 testy (assety
  z typem i podpięte w stronie, brak URL-i, anulowane zapytanie bez tracebacku); `tests/test_dashboard_api.py`
  — `help` w `test_meta`; `docs/references/dashboard.md` — sekcja „Strona”.
- **Weryfikacja:** `python3 -m unittest` → 172 testy, OK (było 169). Przeglądarka (`agent-browser`, prawdziwe
  dane, cała historia 23,6 tys. wywołań): brak błędów w konsoli; 30 dni → 279.8M, „7 dni” → 45.1M (hash
  `#/overview?p=7d`), po odświeżeniu strony widok i filtr zostają; filtr projektu przelicza karty; zakres
  2020-01 → „Brak danych w tym okresie”; nieznany widok/projekt z linku jest pomijany; „Odśwież” → toast
  „Reloaded: 12 704 calls”; serwer zatrzymany → „Brak połączenia z serwerem”; wszystkie komponenty wykresów
  i tabela (sortowanie, `aria-sort`) sprawdzone przez wstrzyknięcie na danych `/api/overview`; EN + `--private`
  (plakietka trybu prywatnego); 360 px bez poziomego przewijania (menu jako szuflada). Żądania sieciowe:
  tylko `127.0.0.1`; `grep -E "https?://"` w assetach — tylko przestrzeń nazw SVG. Zrzuty (poza repo):
  `/tmp/claude-1000/dashboard-shots/` — `overview-light.png`, `overview-dark.png`, `charts-dark.png`,
  `charts-light.png`, `mobile-light.png`, `mobile-menu.png`, `en-private-light.png`, `empty-light.png`,
  `error-light.png`.
- **Decyzje / odstępstwa od planu:** `help` (teksty „?” z `tooltips.py`) dodane do `/api/meta` już teraz
  (w planie krok 6, pkt 6) — karty Przeglądu go potrzebują. Domyślny okres strony to 30 dni (pierwsze
  `aggregate()` całej historii trwa długo); okresy 7/30 dni liczone od dzisiaj. Wartości domyślne nie trafiają
  do hasha (`#/overview` = 30 dni). Ranking `Charts.bars` to wiersze HTML (lepsze zawijanie i obcinanie
  etykiet), reszta wykresów to SVG. Serie `--s5`, `--s6` dopisane do palety (5 rodzajów tokenów).
  `DashboardServer.handle_error` pomija `ConnectionError`: strona anuluje zapytania przy zmianie filtra,
  a serwer wypisywał wtedy traceback `BrokenPipeError`.
- **Pułapki:** `.btn.icon` ma wyższą specyficzność niż `.menu-btn` — ukrycie przycisku menu wymaga `.top .menu-btn`.
  Proces w tle uruchomiony przez `nohup … &` ignoruje SIGINT — zatrzymuj go SIGTERM, a `pkill -f` z nawiasem
  (`[t]oken_report`) i w osobnym wywołaniu, bo inaczej dopasuje własną powłokę.
- **Dalej:** krok 6 — widoki eksploracji (`Dash.view(...)`, wykresy z `Charts`, `help` już jest w meta).

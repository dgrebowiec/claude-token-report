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

## 2026-11-21 — Krok 6: Widoki eksploracji: przegląd, cache, kontekst, narzędzia, modele i projekty — DONE

- **Zrobiono:** nowy `views.js` z pięcioma widokami: Przegląd (karty, 3 sygnały z karty nawyków z linkiem do
  Nawyków, zużycie w czasie wg 5 rodzajów tokenów, ranking czynności, donut główna/subagenci), Cache (karty,
  skład kontekstu, TTL sesji, przebudowy wg przyczyny i przerwy, najdroższe przebudowy z linkiem do sesji,
  ponownie czytane pliki, stały narzut), Kontekst (karty, czytanie/reszta wg kubełków, średni koszt wywołania,
  tabela kubełków z „mało danych”, rozmowy z długim kontekstem z ostrzeżeniem „bez /compact”), Narzędzia
  (karty, donut udziałów, koszt wyników, sortowalna tabela, największe wyniki, szum Bash, skille), Modele
  i projekty (ranking + tabela, klik ustawia filtr, „Wyczyść filtr”). Każdy panel ma objaśnienie „co to znaczy /
  co robić”, „?” z `/api/meta` → `help`. Zaślepka widoku `session`. API: `models[].weight`, `unknown_models`,
  `context.few_calls`, `context.long_sessions`, `tools.total_weighted`, `tools.bash`, `tools.skills`.
- **Zmienione pliki:** `token_report/assets/dashboard/views.js` (nowy), `dashboard.js` (Przegląd przeniesiony do
  `views.js`), `dashboard.css` (panele widoków, sygnały, pasek filtra, `split`), `index.html` (skrypt),
  `token_report/dashboard/server.py` (`views.js` w `ASSET_TYPES`), `token_report/dashboard/api.py`,
  `tests/test_dashboard_api.py` (nowe pola + `test_long_sessions`), `docs/references/dashboard.md` (API,
  sekcja „Widoki”).
- **Weryfikacja:** `python3 -m unittest` → 173 testy, OK. Przeglądarka (`agent-browser`, prawdziwe dane):
  5 widoków pl (30 dni) i en `--private` bez błędów w konsoli; pusty okres (2020-01) → „Brak danych w tym
  okresie” we wszystkich 5; filtry 7 dni oraz „wszystko” + mały projekt — wszystkie widoki się renderują; klik
  w sesję → `#/session/<id>` (zaślepka), w projekt → filtr projektu, w słupek modelu → filtr modelu;
  `--private`: nazwy `project-N`, `skill-N`, `agent-N`, bez tematów i przykładowych poleceń; 360 px bez
  poziomego przewijania strony. Zrzuty (poza repo): `/tmp/claude-1000/dashboard-shots/` —
  `{overview,cache,context,tools,models}-{pl,en}.png`, `cache-en-mobile.png`.
- **Zgodność z raportem `--days 30 --full`** (po `POST /api/reload`, ten sam moment): Przegląd — ważone 281.1M,
  cache 96.7%, opus-5-5 230.6M / 18 029 wywołań, FlowForge 135.2M / 10 439; Cache — 244 przebudowy, nadmiar
  33.9M (12.1%), zmiana modelu 11× / 973k, ponowne odczyty 483 z 6 512, narzut 48k; Kontekst — 200-300k 2 133
  wywołań / 37.8M, 300k+ 434 / 11.0M, wzrost ×2.6, długie rozmowy 43 (29 bez /compact); Narzędzia — 16 139
  wyników Bash, ~179k tokenów szumu (0.3%), cat 21/378, skille 50 / ~7k / 31 nieużywanych; Modele —
  `wykonawca` 76.6M / 7 716 wywołań / 110k kontekstu. Wszystko zgodne.
- **Decyzje:** widoki w osobnym `views.js` (patrz „Zmiany planu”). W `--private` nazwy rodzin poleceń Bash
  zostają (jak w raporcie HTML), ukryty jest tylko przykład polecenia. Długie tabele pokazują 10–15 wierszy
  z przyciskiem „Pokaż wszystkie”.
- **Usterka poza zakresem:** karta „Twoje prośby” (`summary.turns`) pokazuje 709, a raport tekstowy „prośby
  użytkownika” 662 dla tych samych 30 dni — `aggregate()` liczy prośby całych sesji, które mają wywołania
  w okresie, raport chyba tylko prośby z okresu. Do wyjaśnienia (krok 7/11).
- **Pułapki:** `agent-browser screenshot <względna ścieżka>` zapisuje względem katalogu demona (trafił do
  repo) — podawaj ścieżki bezwzględne. Tabele w połówkach siatki potrzebują `min-width:0` (`.grid2 table.tbl`).
- **Dalej:** krok 7 — widok Nawyki.

## 2026-11-21 — Krok 7: Widok nawyków: karta oceny na stronie — DONE

- **Zrobiono:** widok `habits` w `views.js`: nagłówek (wskaźnik kołowy wyniku 0–100 z podpisem pasma, liczniki
  statusów, „Zrób najpierw” z działaniem i oszczędnością w tokenach ważonych i % zużycia, klik przewija do karty),
  panel „Robisz dobrze”, karty obszarów w grupach źle → do poprawy → dobrze → bez oceny (status, metryka na pasku
  stref z granicami, koszt, co widać, co zrobić, dlaczego — zwinięte, „pokaż dane” z `evidence`). Polecenia
  w działaniach jako `code` z przyciskiem „kopiuj”. Ikony `copy`, `check`, `spark` w `dashboard.js`, style
  w `dashboard.css` (sekcja „habits view”).
- **Weryfikacja:** `python3 -m unittest` → 173 testy, OK. Przeglądarka (`agent-browser`, prawdziwe dane, serwery
  na 8790 en / 8792 pl): 12 kart = 12 obszarów z `/api/habits`, brak błędów w konsoli; en jasny, pl ciemny, 360 px
  (en jasny, pl ciemny) bez poziomego przewijania; odnośnik „Cache →” przy `p=7d` → `#/cache?p=7d`, narzędzia
  → `#/tools?p=7d&tool=Skill`, sesje → `#/session/<id>?p=7d`; „kopiuj” → toast „Copied: /compact”; okres 2020-01
  → „No data in this period”. Zrzuty (poza repo): `/tmp/claude-1000/dashboard-shots/habits-{en-light,pl-dark,
  pl-dark-360,en-light-360-top,en-light-360-card}.png`.
- **Decyzje:** pasma podpisu wyniku (≥ 75 / ≥ 40) to tylko etykieta na stronie. Parametr `tool` z `evidence`
  trafia do hasha widoku Narzędzia, ale widok go jeszcze nie używa (np. do podświetlenia wiersza).
- **Dalej:** krok 8 — sesje (zastąpi zaślepkę `#/session/<id>`, do której prowadzą odnośniki kart).

## 2026-11-21 — Krok 8: Sesje: lista i drill-down z osią czasu jednej sesji — DONE

- **Zrobiono:** `GET /api/sessions` (filtry + `sort`/`dir`/`offset`/`limit`/`q`, sortowanie i stronicowanie na
  serwerze, wiersze cache'owane na filtr) i `GET /api/session/<id>` (prefiks jak `find_session`, cała sesja
  niezależnie od filtrów: `session_detail()` w JSON, oś czasu wywołań z narzędziami i przebudową + przyczyną,
  prośby — bez treści przy `--private`, kompaktowania, narzędzia sesji, największe wyniki, karta nawyków sesji)
  w `api.py` (`DataStore.session_rows/sessions_list/find_session/session`, `session_json()`), routing
  w `server.py`. Strona: widok Sesje (wyszukiwarka, tabela sortowana przez serwer, stronicowanie) i widok sesji
  (karty, nowy wykres `Charts.timeline`, wnioski, najdroższe wywołania, narzędzia, modele, subagenci, pliki,
  prośby). Zaślepka `#/session/<id>` usunięta; menu podświetla „Sesje” także w widoku sesji.
- **Weryfikacja:** `python3 -m unittest` → 181 testów, OK (nowe: lista sesji, sortowanie/stronicowanie/400,
  szczegóły sesji zgodne z `session_detail()`, przebudowa we właściwym wywołaniu, prywatność). Prawdziwe dane:
  sesja `2d743d8d` — API i `--session 2d743d8d` zgodne (2 003 wywołania, 23.3M ważonych, 282.5M surowych,
  maks. kontekst 235k, 16 próśb, 14 przebudów / 2.0M nadmiaru, najdłuższa przerwa 601 min). Przeglądarka
  (`agent-browser`, serwery 8794 pl i 8796 en `--private`): lista, wyszukiwanie („dashboard” → 2, fokus
  zostaje), sort po starcie, klik w sesję z widoku Cache → widok sesji, brak błędów w konsoli, w `--private`
  brak nazw projektów/tematów, 360 px bez poziomego przewijania. Zrzuty (poza repo):
  `/tmp/claude-1000/dashboard-shots/{sessions-pl,session-pl,session-tl,session-hints-pl,session-en-private,session-pl-360}.png`.
- **Pomiar:** `/api/session/<id>` dla 2 003 wywołań — 0,37 s, 1,1 MB JSON (z `aggregate()` i kartą nawyków).
- **Decyzje:** wnioski sesji jako zwarte wiersze (status, metryka, koszt, werdykt, pierwsze działanie) zamiast
  pełnych kart — 12 kart zajmowało kilka ekranów; pełne karty są w widoku Nawyki. Oś czasu po numerze wywołania
  (nie po zegarze), przerwy ≥ 5 min jako pionowe kreski z podpisem — długie przerwy nie ściskają reszty sesji.
  Powyżej 600 wywołań słupki jednym kolorem (główna / subagent) zamiast skumulowanych wg rodzaju.
- **Usterka poza zakresem:** `session_detail()` liczy skille po prawdziwych nazwach, a raport HTML/tekst przy
  `--private --session` wypisuje je bez `Namer.skill` (możliwy wyciek nazw skilli). W dashboardzie zamieniane
  w `_detail_json()`.
- **Dalej:** krok 9 — trend poprawy.

## 2026-11-21 — Krok 9: Trend poprawy: wskaźniki nawyków tydzień po tygodniu — DONE

- **Zrobiono:** `token_report/dashboard/trends.py` (podział na tygodnie ISO, karta tygodnia przez
  `aggregate(..., hotspots=False)`, okna porównania `min(4, n // 2)`, kierunek zmiany z tolerancją),
  `DataStore.trends()` + `_week_card()` w `api.py` (cache odpowiedzi na filtr; karty zakończonych tygodni przeżywają
  `reload()`), trasa `/api/trends` w `server.py` (bez pełnego `aggregate()` okresu). Widok `trend` w `views.js`
  zastąpił zaślepkę: wykres wyniku ogólnego, porównanie „ostatnie k tyg. a k wcześniejsze”, karty obszarów ze
  sparkline w kolorze zmiany, stan „Za mało historii”; style w `dashboard.css`.
- **Weryfikacja:** `python3 -m unittest` → 191 testów, OK (nowy `tests/test_trends.py`: dwa tygodnie z różnym
  kosztem przebudów → cache `good` / `bad`, `change: worse`; jeden tydzień → `enough_history: false`; tydzień
  niepewny; pusty okres; cache tygodni po `reload()`; `change()`, `compare_windows()`, luki tygodni; 400 na złe
  parametry). Przeglądarka (`agent-browser`, serwery 8798 pl i 8799 en): pl jasny całość, en 7 dni przy 360 px
  (bez poziomego przewijania), en ciemny jeden tydzień („Too little history”), brak błędów w konsoli. Zrzuty
  (poza repo): `/tmp/claude-1000/dashboard-shots/{trend-pl,trend-en-7d-360,trend-en-oneweek-dark}.png`.
- **Pomiar `/api/trends`** (cała historia, 23,9 tys. wywołań, 6 tygodni): pierwsze wywołanie po starcie ~9 s —
  w większości jednorazowe parsowanie poleceń Bash (`shlex` w `classify._split_commands`, `lru_cache`), które
  i tak płaci pierwszy `aggregate()` dowolnego widoku; z rozgrzanym parserem 2,6 s, po `reload()` 1,7 s (cel < 3 s
  po pierwszym wczytaniu spełniony). Około połowy czasu to dwie karty okien porównania.
- **Decyzje:** tolerancja „bez zmian” = 10% mniejszej wartości, min. 0,5 p.p. / 1000 tokenów / 3 pkt, maks.
  3 p.p. / 5 pkt (bez limitu 84% → 93% wychodziło „bez zmian”). Okna porównania przy krótkiej historii zmniejszają
  się do `n // 2` tygodni zamiast wymagać 8 tygodni. Bieżący (niepełny) tydzień wchodzi do serii i do okna
  „ostatnie”.
- **Dalej:** krok 10 — wykres wyniku w zakładce Nawyki może użyć `weeks[].score` z `/api/trends`.

## 2026-11-21 — Krok 10: Wykresy w czasie w każdej zakładce — DONE

- **Zrobiono:** w `token_report/dashboard/api.py` klasa `Axis` (oś `timeline_kind()` jak w Przeglądzie: dni albo
  tygodnie, kubełek = lokalny dzień / poniedziałek), `_top_series()` (5 największych + „inne”), buildery
  `cache_series`, `context_series`, `tools_series`, `models_series`, `sessions_series` i cache
  `DataStore.series(name, f, build)`; pole `series` w `/api/overview`, `cache`, `context`, `tools`, `sessions`.
  W `tools_usage.py` wydzielony generator `iter_tool_weights()` (ten sam podział tokenów co `tool_usage()`).
  W `views.js` panel `overTime()` pod kartami w Cache, Kontekst, Narzędzia, Modele i projekty, Sesje (nad listą)
  oraz `scoreOverTime()` w Nawykach (wynik z `/api/trends`, ładowany osobno); style `.ot` w `dashboard.css`.
- **Weryfikacja:** `python3 -m unittest` → 193 testy, OK (nowe: `test_series_follow_the_timeline` — długość serii
  = kubełki osi, sumy modeli / projektów = tokeny ważone okresu, nadmiar przebudów = `rebuilds.waste`, narzędzia =
  `totals.weighted`, wyniki = `totals.tokens`, filtry daty i modelu; `test_axis_by_week_and_other` — oś tygodniowa
  i „inne”). Przeglądarka (`agent-browser`, serwery 8811 pl i 8812 en `--private`): 30 dni wszystkie zakładki,
  cała historia (oś tygodniowa), 7 dni + projekt przy 360 px (bez poziomego przewijania), pusty filtr → stan
  „No data”, brak błędów w konsoli, brak ścieżek w `--private`. Zrzuty (poza repo):
  `/tmp/claude-1000/dashboard-shots/ot-{cache,context,tools,models,sessions,habits}-pl.png`,
  `ot-grid.png`, `ot-tools-en-private-360.png`, `ot-models-en-all.png`.
- **Pomiar:** serie liczone raz na filtr; `/api/tools` (z serią) 0,5 s, `context` / `overview` / `sessions` < 0,1 s
  po rozgrzanym `aggregate()`.
- **Decyzje:** kontekst w czasie liczony tylko dla głównej rozmowy (subagenci zaniżaliby średnią), średni koszt
  wywołania — dla wszystkich. Sesja trafia do kubełka swojego pierwszego wywołania w filtrze. Seria sesji ignoruje
  wyszukiwanie i stronicowanie (pokazuje okres). Narzędzia jako tokeny ważone (skumulowane), nie % — sumy
  dają się sprawdzić z tabelą.
- **Dalej:** krok 11 — efektywność.

## 2026-11-21 — Krok 11: Efektywność: ile pracy za tokeny, w czasie i przed/po zmianie — DONE

- **Zrobiono:** nowy moduł `token_report/work.py` (miary: zadania, commity, zmienione linie, edytowane pliki,
  sesje z efektem; definicje i ograniczenia w `L()`), `DataStore.work()` / `work_of()` + `work_json()` w `api.py`
  (cache na filtr i `split`), trasa `GET /api/work` w `server.py`, pole `work` w `/api/overview`. Strona: zakładka
  **Efektywność** (`#/work`, po Nawykach) — przełącznik miary, karty, panel „Przed / po” z polem daty
  (`localStorage` `ctr-work-split` + `split` w hashu), werdykt, wykres praca (słupki) + tokeny (prawa oś),
  wykres tokenów na jednostkę, tabela wszystkich miar; karta „Tokeny na zadanie” w Przeglądzie. `charts.js`:
  `opts.marker` (stacked, line) i `opts.line` (stacked, druga oś) zamiast osobnego wykresu.
- **Weryfikacja:** `python3 -m unittest` → 198 testów, OK (nowy `tests/test_work.py`: commit liczony, `--amend`
  i `grep "git commit"` nie, linie z Edit/Write, prośba bez edycji nie jest zadaniem, commit subagenta, podział
  `split` liczy obie części, połowy okresu bez `split`, 400 na złą datę, `--private` bez ścieżek, karta Przeglądu).
  Przeglądarka (`agent-browser`, serwery 8821 pl i 8822 en `--private`): 30 dni pl, zmiana daty podziału (hash
  i `localStorage`), miara commity z zapamiętaną datą, cała historia en przy 360 px (oś tygodniowa, bez poziomego
  przewijania, brak `/home/` w treści), karta w Przeglądzie; brak błędów w konsoli. Zrzuty (poza repo):
  `/tmp/claude-1000/dashboard-shots/{work-pl,work-pl-commits-split,work-en-private-all-360,work-overview-card-pl,work-overview-card-en}.png`.
- **Commity za 7 dni:** API 21; ręcznie (skrypt po `.jsonl`, Bash z „git commit” bez `--amend`, unikalne id) 22,
  z czego 1 to `grep "git commit"` — po odjęciu 21, zgodnie.
- **Decyzje:** zadanie i sesja z efektem są liczone w chwili pierwszej zmiany (zawsze w osi filtra); średnie
  dzienne na dni kalendarzowe części, okres do `to` albo dziś; bez daty — połowy okresu; „bez zmian” dla tokenów
  na jednostkę w ±5%. Na 30 dniach właściciela: przed 139 zadań / 680k tok. na zadanie, po 144 / 1,3M (+94%).
- **Dalej:** krok 12 — README.

## 2026-11-21 — krok 12: README i dokumentacja

- README: sekcja „Dashboard” (uruchomienie, tabela opcji, widoki, prywatność) ze zrzutem `docs/dashboard.png`
  (Przegląd, serwer z `--private`, bez nazw projektów i treści próśb); wersja 1.4.0; `python3 -m unittest` OK (198).
- Pułapka: `agent-browser` bez własnej sesji używa wspólnej przeglądarki (inny agent trzymał kartę na innym porcie)
  — zrzut wyszedł z cudzego serwera bez `--private`; użyj `AGENT_BROWSER_SESSION=<nazwa>` i sprawdź `get url`.
- **Dalej:** krok 13 — weryfikacja końcowa.

## 2026-11-21 — Krok 13: Weryfikacja końcowa — DONE

- **Testy:** `python3 -m unittest` → 199 OK (po poprawkach niżej; wcześniej 198).
- **Instalacja:** `pip install` do venv w scratchpadzie (poza repo) i `claude-token-report dashboard --no-browser`
  z zainstalowanego pakietu: strona i `/assets/{dashboard.js,views.js,charts.js,dashboard.css}` → 200 (package-data OK).
  Uwaga: wykonano `pip install .`, nie `-e` (edytowalna instalacja nie sprawdza package-data).
- **Przeglądarka (`agent-browser`, sesja `final13`):** wszystkie 9 widoków + `#/session/<id>` w: en jasny 1280 px,
  pl `--private` ciemny 360 px, en jasny 360 px, pusty zakres (`p=custom` 2027-01) — brak `undefined`/`NaN`,
  brak `/home/` w `--private`, brak błędów konsoli, pusty zakres → „Brak danych w tym okresie”.
  Zrzuty (poza repo): `/tmp/claude-1000/dashboard-shots/final-*.png` (en-light-*, pl-private-dark-360-*,
  pl-private-session, empty-range*, cold-habits, en-light-360-models{,2}).
- **Wydajność (zimne, cała historia ~24 tys. wywołań):** habits 7,1 s (wcześniej szacowane 25 s), trends 2,8 s,
  tools 7 dni 2,9 s, overview 2,4 s, work 0,2 s. Przy zimnym otwarciu zakładki widać szkielet kart i pasek
  postępu (zrzut `final-cold-habits.png`) — nie wygląda na zawieszoną; przyspieszania nie robiono.
- **Naprawione:** (1) „Twoje prośby” 714 vs 667 w raporcie tekstowym: dashboard ładuje całą historię, więc
  `aggregate()` liczył wszystkie prośby sesji, także sprzed okresu. Nowy parametr `span` w `stats.aggregate()`
  (używany w `DataStore.stats()`), test `test_turns_outside_the_span_are_not_counted`; po poprawce 667 = 667.
  (2) 360 px, en, „Modele i projekty”: przycisk legendy z długą nazwą projektu rozpychał stronę (366 > 345 px);
  `.legend button` dostał `max-width:100%` i łamanie wyrazów.
- **Kryteria „Cel i definicja”:** polecenie i `python3 -m token_report dashboard` + `--no-browser` — OK;
  widoki pl/en z filtrami także `--private` — OK; unittest OK; README i dokumentacja — OK (sekcja „Ograniczenia”
  w `docs/references/dashboard.md`); sprawdzenie w przeglądarce — OK.
- **Dalej:** plan ukończony.

# Plan: interaktywny dashboard `claude-token-report dashboard`, który uczy oszczędnego korzystania z Claude

## Statusy kroków

| # | Krok | Status |
|---|------|--------|
| 1 | Polecenie `dashboard`: lokalny serwer i otwarcie przeglądarki | DONE |
| 2 | JSON API z filtrami (okres, projekt, model) na istniejących obliczeniach | DONE |
| 3 | Statystyki użycia narzędzi | DONE |
| 4 | Karta oceny nawyków (logika: dobrze / do poprawy / źle, koszt, co zrobić) | DONE |
| 5 | Strona dashboardu: układ, nawigacja, filtry, własne wykresy SVG | DONE |
| 6 | Widoki eksploracji: przegląd, cache, kontekst, narzędzia, modele i projekty | DONE |
| 7 | Widok nawyków: karta oceny na stronie | DONE |
| 8 | Sesje: lista i drill-down z osią czasu jednej sesji | TODO |
| 9 | Trend poprawy: wskaźniki nawyków tydzień po tygodniu | TODO |
| 10 | Wykresy w czasie w każdej zakładce | TODO |
| 11 | Efektywność: ile pracy za tokeny, w czasie i przed/po zmianie | TODO |
| 12 | README i dokumentacja dashboardu | TODO |
| 13 | Weryfikacja końcowa | TODO |

Statusy: `TODO` — nie zaczęty, `IN_PROGRESS` — w trakcie (może być tylko jeden), `DONE` — ukończony i zweryfikowany.

## Jak korzystać z tego planu

- **Człowiek:** przeczytaj „Kontekst” i „Cel”; stan prac widać w tabeli wyżej, szczegóły
  w [`dashboard_progress.md`](dashboard_progress.md), dokumentację funkcjonalności
  w [`docs/references/dashboard.md`](../references/dashboard.md) (powstaje w kroku 1).
- **Agent, polecenie „kontynuuj PLAN”:** jeśli jest krok `IN_PROGRESS`, dokończ go
  (najpierw przeczytaj jego ostatni wpis w `dashboard_progress.md`); jeśli nie ma, weź pierwszy `TODO`,
  którego zależności są `DONE`. Realizuj **jeden krok**, potem zrelacjonuj wynik i zatrzymaj się.
- Przed rozpoczęciem kroku ustaw mu `IN_PROGRESS`; `DONE` ustaw dopiero, gdy spełnione są
  wszystkie kryteria akceptacji i przeszła weryfikacja.
- W trakcie prowadź równolegle: dziennik `dashboard_progress.md` (co zrobiono, wyniki, problemy)
  oraz dokumentację `docs/references/dashboard.md`.
- Nie zmieniaj po cichu treści kroków. Odstępstwo → wpis w dzienniku i w sekcji „Zmiany planu”.
- **Nie twórz issues ani epików na GitHubie.** W tym projekcie cały plan żyje w repo (decyzja właściciela),
  także wtedy, gdy ma ponad 5 kroków.

## Kontekst (skąd ten plan)

`claude-token-report` (pakiet `token_report/`, polecenie `claude-token-report` z `pyproject.toml`,
tylko biblioteka standardowa Pythona ≥ 3.8) liczy zużycie tokenów Claude Code z lokalnych transkryptów
(`~/.claude/projects`). Wynik idzie do terminala, do HTML (`--html`) albo do Markdown (`--md`). To jednorazowe,
statyczne raporty: żeby zobaczyć inny okres albo inny projekt, trzeba uruchomić polecenie jeszcze raz z innymi
flagami. Nie ma też widoku, który zbiera nawyki w jednym miejscu i mówi wprost, co jest dobrze, a co źle.

Właściciel chce interaktywnego dashboardu: „po wykonaniu komendy `claude-token-report dashboard` otwiera się piękny
dashboard, gdzie mogę przeglądać i analizować np. korzystanie z cache, użycie narzędzi itp. Głównym celem jest
nauczenie użytkowników oszczędnego korzystania z Claude, a narzędzie ma pomóc znaleźć błędy i pokazać, co robione
jest dobrze i co warto poprawić w użytkowaniu”.

Dużą część analiz kod już liczy, a dashboard ma z nich korzystać, nie pisać ich od nowa:
- `token_report/stats.py` → `aggregate()` zwraca `Stats`: czynności, modele, projekty, dni i tygodnie, kubełki
  długości kontekstu, sesje, przebudowy cache (`Rebuilds`, przyczyny `CAUSE_*`, przerwy `GAP_BUCKETS`), długie
  rozmowy (`LongContext`), ponowne odczyty (`Rereads`), stały narzut (`overhead_*`), TTL cache (`ttl_sessions`),
  mapę projektu (`hotspots`) i szum Bash oraz skille (`waste`).
- `token_report/tips.py` → `tips()` zawiera progi (`LONG_CTX_PCT`, `REBUILD_WASTE_PCT`, `EXPLORE_PCT`, `REREAD_*`,
  `OUTPUT_PCT`, `TOP_MODEL_PCT`, `NOISE_PCT`, `UNUSED_SKILL*`) i teksty porad, ale zwraca tylko problemy
  i nie mówi, co jest dobrze.
- `token_report/session_detail.py` → `session_detail()` zwraca szczegóły jednej sesji.
- `token_report/transcripts.py` → `load()`, `Call` (m.in. `tools`, `result_chars`, `context`, `weighted`,
  `weighted_by_type`, `effort`), `SessionMeta` (`prompts`, `compactions`, `skills`).
- `token_report/naming.py` → `Namer(private)` ukrywa nazwy przy `--private`.
- `token_report/i18n.py` → `L(pl, en)`, `set_lang()`; cały interfejs jest dwujęzyczny.

**Decyzje użytkownika:**
- Uruchomienie: `claude-token-report dashboard` otwiera dashboard w przeglądarce.
- Architektura: „Lokalny serwer”. Mały serwer HTTP z biblioteki standardowej na `127.0.0.1` otwiera przeglądarkę;
  filtry przelicza istniejący kod Pythona przez JSON API, dane można odświeżyć. Dashboard działa, dopóki polecenie
  jest uruchomione.
- Zakres pierwszej wersji (wszystkie cztery wskazane przez właściciela):
  1. karta oceny nawyków: ocena każdego obszaru (cache, długość rozmów, szum Bash, wybór modelu, skille, CLAUDE.md,
     ponowne odczyty) jako dobrze / do poprawy / źle, z wyjaśnieniem, ile to kosztowało i co konkretnie zrobić;
  2. eksploracja danych: wykresy w czasie, filtry, sortowalne tabele czynności, narzędzi, modeli, projektów, sesji;
  3. drill-down do sesji: kliknięcie sesji pokazuje jej oś czasu (wywołania, kontekst, przebudowy cache, narzędzia);
  4. trend poprawy: wskaźniki nawyków tydzień po tygodniu.
- Dashboard ma być „piękny”, czyli dopracowany wizualnie, a nie surowa tabelka.

**Odrzucone warianty:**
- Statyczny plik HTML z danymi wszystkich wywołań w JSON i filtrami w JavaScripcie: logikę analiz trzeba by
  częściowo przepisać na JS, a przy dużej historii plik robi się ciężki. Właściciel wybrał lokalny serwer.

**Ograniczenia i założenia:**
- Zero nowych zależności (`dependencies = []` w `pyproject.toml`): serwer to `http.server.ThreadingHTTPServer`,
  przeglądarkę otwiera `webbrowser`. Na stronie nie ma CDN ani zewnętrznych bibliotek: wykresy rysuje własny,
  mały kod SVG w czystym JS, a pliki strony leżą w `token_report/assets/dashboard/`
  (`package-data` obejmuje dziś `assets/*`, więc trzeba go rozszerzyć o podkatalog).
- Serwer słucha **tylko na `127.0.0.1`**, bo transkrypty zawierają treść rozmów. Nie ma opcji nasłuchu na innym
  adresie.
- Narzędzie nadal niczego nie wysyła i nie zużywa tokenów.
- `-l pl|en`, `--dir`, `--private` działają w dashboardzie tak jak w raporcie.
- Python ≥ 3.8: bez składni nowszej niż 3.8, tak jak reszta kodu (`from __future__ import annotations`).
- Założenie: transkrypty wczytujemy raz przy starcie (cała historia albo `--days N`) i trzymamy w pamięci.
  Filtry liczą `aggregate()` na podzbiorze wywołań, a „Odśwież” wczytuje transkrypty od nowa. Wyniki
  `find_hotspots` (czyta pliki projektu z dysku) cache'ujemy na czas jednego wczytania.
- Założenie: istniejące tryby (`text`, `--html`, `--md`) nie zmieniają zachowania; `dashboard` to nowe polecenie
  obok nich.

**Mapa: prośba → krok**

| prośba | krok |
|---|---|
| komenda `claude-token-report dashboard` otwiera dashboard | 1 |
| przeglądać i analizować (filtry, dane) | 2, 5, 6 |
| korzystanie z cache | 6 (widok Cache), 4 |
| użycie narzędzi | 3, 6 (widok Narzędzia) |
| pokazać błędy, co jest dobrze, co poprawić | 4, 7 |
| drill-down do sesji | 8 |
| trend poprawy | 9 |
| „piękny” dashboard | 5, 6, 11 |

## Zatwierdzanie zmian

Domyślnie: commit na gałęzi `dashboard` (utworzonej od `main`) po każdym kroku, bez PR. Commity po angielsku,
rozmowa po polsku. Bez `push` i bez merge do `main`, dopóki właściciel o to nie poprosi. Wyjątki (data — ustalenie):
- brak

## Cel i definicja ukończenia całości

`claude-token-report dashboard` uruchamia lokalny serwer i otwiera w przeglądarce dopracowany wizualnie dashboard.
Można w nim filtrować dane i przeglądać cache, kontekst, narzędzia, modele, projekty i sesje. Karta nawyków mówi,
co użytkownik robi dobrze, co źle, ile to kosztuje i co zmienić, a trend pokazuje, czy nawyki się poprawiają.

Plan jest skończony, gdy:
- `claude-token-report dashboard` (i `python3 -m token_report dashboard`) otwiera stronę, a `--no-browser` tylko
  wypisuje adres;
- wszystkie widoki z kroków 6–9 działają po polsku i angielsku, z filtrami okresu, projektu i modelu, także przy
  `--private`;
- `python3 -m unittest` przechodzi, a nowe moduły mają testy;
- README i `docs/references/dashboard.md` opisują dashboard;
- strona jest sprawdzona w przeglądarce (zrzuty w kroku 11, poza repo).

## Poza zakresem

- Dostęp z sieci, logowanie, wielu użytkowników.
- Zapisywanie danych dashboardu (baza, historia ocen); wszystko liczy się na bieżąco z transkryptów.
- Zmiany w trybach terminal / `--html` / `--md` poza wspólnym kodem, który da się wydzielić bez zmiany ich wyniku.
- Odświeżanie na żywo (watch plików); wystarczy przycisk „Odśwież”.
- Eksport dashboardu do pliku (do tego jest `--html`).

## Mapa kodu

- `token_report/cli.py` — `build_parser()`, `main()`, `run()`; tu dochodzi polecenie `dashboard`.
- `token_report/stats.py` — `aggregate()`, `Stats`, `cache_hit()`, `ctx_growth()`, `iter_rebuilds()`, `CTX_BUCKETS`, `CAUSES`.
- `token_report/tips.py` — progi i teksty porad (źródło dla karty nawyków).
- `token_report/waste.py` — `Waste`, `Family`, `Skills`, `advice()`, `CHARS_PER_TOKEN`.
- `token_report/classify.py` — `call_activities()`, `activity_name()`, `classify_tool()`, `EXPLORE_KEYS`.
- `token_report/session_detail.py` — `session_detail()`, `SessionDetail`.
- `token_report/transcripts.py` — `load()`, `Call`, `SessionMeta`, `default_root()`.
- `token_report/naming.py`, `token_report/i18n.py`, `token_report/formatting.py`, `token_report/pricing.py`.
- `token_report/report_html.py`, `token_report/assets/report.css` — wzór kolorów (`--s1..--s4`) i tooltipów (`tooltips.py`).
- Do utworzenia: `token_report/dashboard/__init__.py`, `server.py`, `api.py`, `token_report/tools_usage.py`,
  `token_report/habits.py`, `token_report/assets/dashboard/index.html`, `dashboard.css`, `dashboard.js`, `charts.js`;
  testy `tests/test_dashboard_server.py`, `tests/test_dashboard_api.py`, `tests/test_tools_usage.py`,
  `tests/test_habits.py`; dokumentacja `docs/references/dashboard.md`.
- Testy: `python3 -m unittest` (dziś 119 testów, wszystkie OK); syntetyczne transkrypty jak w `tests/test_end_to_end.py`.
- Uruchomienie: `python3 -m token_report dashboard -l pl` (albo `claude-token-report dashboard` po `pip install -e .`).

## Kroki

### Krok 1: Polecenie `dashboard`: lokalny serwer i otwarcie przeglądarki

- **Po co:** daje punkt wejścia, czyli komendę, która startuje serwer i otwiera stronę.
- **Zależy od:** brak
- **Wejście (wiążące):** `token_report/cli.py:236–404` — `main()`, obsługa poleceń osobnych i `run()`;
  `token_report/cli.py:36–60` — początek `build_parser()`; `pyproject.toml:23–33` — skrypt i `package-data`;
  `token_report/report_html.py:30–38` — jak czytane są assety.
- **Model:** opus
- **Co zrobić:**
  1. W `main()` rozpoznaj `argv[0] == "dashboard"` przed `build_parser()` i przekaż resztę do
     `token_report/dashboard/server.py:main(argv)` z osobnym parserem: `--port N` (domyślnie 0, czyli wolny port),
     `--no-browser`, `--days N` (domyślnie cała historia), `--dir`, `--private`, `-l/--lang`. Zostaw istniejący
     parser bez zmian; w jego `epilog` dopisz jedną linię przykładu `%(prog)s dashboard`.
  2. `server.py`: `ThreadingHTTPServer(("127.0.0.1", port), Handler)`. `GET /` serwuje
     `assets/dashboard/index.html`, `GET /assets/<plik>` serwuje pliki z tego katalogu (tylko whitelist nazw, bez
     `..`), `GET /api/ping` zwraca `{"ok": true, "version": ...}`. Wszystkie odpowiedzi mają nagłówki
     `Cache-Control: no-store` i `X-Content-Type-Options: nosniff`.
  3. Po starcie wypisz adres (`L(...)`, jak w `_write_file`) i, o ile nie ma `--no-browser`, wywołaj
     `webbrowser.open(url)`. Ctrl+C kończy pracę bez stack trace z komunikatem „zatrzymano”.
  4. Przy starcie sprawdź katalog transkryptów tym samym komunikatem co `main()` (brak katalogu → `sys.exit`).
  5. Szkielet `index.html` z tytułem i tekstem „ładowanie…”; w `pyproject.toml` dodaj `assets/dashboard/*`
     do `package-data`.
  6. Testy `tests/test_dashboard_server.py`: serwer na porcie 0 w wątku, `GET /`, `GET /api/ping`, odmowa dla
     `/assets/../cli.py` (404), bind wyłącznie na `127.0.0.1`.
- **Kryteria akceptacji:** `python3 -m token_report dashboard --no-browser` wypisuje `http://127.0.0.1:<port>/`,
  a `curl` na ten adres zwraca stronę; `python3 -m token_report --help` działa jak dotąd; testy przechodzą.
- **Weryfikacja:** testy: `python3 -m unittest`; ręcznie `python3 -m token_report dashboard --no-browser`
  i `curl -s http://127.0.0.1:<port>/api/ping`.
- **Dokumentacja:** `docs/references/dashboard.md` — utwórz plik: do czego służy, uruchomienie, opcje,
  bezpieczeństwo (tylko localhost), układ plików.
- **Uwaga:** `i18n.detect_lang(argv)` musi zadziałać także dla `dashboard -l pl`. Port zajęty przy jawnym
  `--port` → czytelny błąd, nie traceback.

### Krok 2: JSON API z filtrami (okres, projekt, model) na istniejących obliczeniach

- **Po co:** strona dostaje gotowe liczby z istniejącego kodu Pythona, bez powielania logiki w JS.
- **Zależy od:** 1
- **Wejście (wiążące):** `token_report/stats.py:161–266` — `Stats` i `aggregate()`;
  `token_report/transcripts.py:374–382` — `load()`; `token_report/cli.py:341–375` — jak `main()` składa
  wczytanie, okno i `aggregate`; `token_report/naming.py` — `Namer`.
- **Model:** opus
- **Co zrobić:**
  1. `token_report/dashboard/api.py`: klasa `DataStore(root, days, private)` wczytuje `load()` raz, trzyma
     `calls`, `sessions`, `Namer` i czas wczytania; `reload()` wczytuje od nowa. Dostęp z wątków serwera chroni
     `threading.Lock`.
  2. Filtry `Filters(from_: date|None, to: date|None, project: str|None, model: str|None)` parsowane
     z query string (`from`, `to` w formacie RRRR-MM-DD, `project`, `model`); nieznane wartości → 400 z komunikatem.
     `select(filters)` zwraca podzbiór wywołań; wyniki `aggregate()` cache'uj w słowniku kluczowanym filtrami,
     czyszczonym przy `reload()`.
  3. Endpointy: `GET /api/meta` (zakres dat danych, lista projektów i modeli z liczbą wywołań, język, `private`,
     wersja, czas wczytania); `GET /api/overview?…` (karty podsumowania, rodzaje tokenów, seria dzienna lub tygodniowa
     wg `timeline_kind`, czynności, modele, projekty, główna sesja vs subagenci, typy subagentów);
     `GET /api/cache?…` (trafienie cache, przebudowy: liczba, koszt, `by_cause`, `waste_by_cause`, `by_gap`, `top`,
     TTL sesji, ponowne odczyty, stały narzut); `GET /api/context?…` (`by_context` z `reading`, `long_context`,
     `ctx_growth`); `POST /api/reload`.
  4. Serializacja: funkcje `*_json(stats)` zwracają tylko typy JSON (liczby zaokrąglone, daty ISO, nazwy
     czynności przez `activity_name()`, nazwy projektów przez `Namer`). Klucze techniczne zostają obok nazw
     wyświetlanych (np. `{"key": "bash_git", "name": "git"}`), żeby frontend mógł filtrować.
  5. Testy `tests/test_dashboard_api.py` na syntetycznych transkryptach (wzór z `tests/test_end_to_end.py`):
     sumy z `/api/overview` równe `aggregate()` na tych samych wywołaniach, filtr projektu i modelu zawęża dane,
     zły parametr daje 400, `--private` nie wypuszcza nazwy projektu ani treści prośby w żadnym endpoincie.
- **Kryteria akceptacji:** każdy endpoint zwraca poprawny JSON (`json.loads`), liczby zgadzają się z `aggregate()`;
  testy przechodzą.
- **Weryfikacja:** testy: `python3 -m unittest`.
- **Dokumentacja:** `docs/references/dashboard.md` — sekcja „API”: endpointy, parametry, kształt odpowiedzi
  (skrótowo), cache wyników.
- **Uwaga:** `aggregate(..., hotspots=True)` woła `find_hotspots`, które czyta pliki z dysku. Wynik licz raz na
  wczytanie dla danego zestawu filtrów. Przy `private` `find_hotspots` i tak jest pomijane (`stats.py:261`).

### Krok 3: Statystyki użycia narzędzi

- **Po co:** właściciel chce widzieć „użycie narzędzi”; dziś raport ma czynności, ale nie ma liczb na narzędzie
  (ile wywołań, jak duże wyniki, ile kosztowały).
- **Zależy od:** 2
- **Wejście (wiążące):** `token_report/transcripts.py:45–64` — `Call.tools`, `Call.result_chars`;
  `token_report/waste.py:140–182` — jak `_bash_noise` liczy wyniki i ich koszt z ponownymi odczytami;
  `token_report/classify.py:185–220` — `classify_tool`, `call_activities`.
- **Model:** opus
- **Co zrobić:**
  1. `token_report/tools_usage.py`: `tool_usage(calls) -> List[ToolRow]`, gdzie `ToolRow` ma: nazwę narzędzia
     (narzędzia MCP grupowane po serwerze i narzędziu, `Agent`/`Task` osobno, `Skill` z nazwą skilla w szczegółach),
     liczbę użyć, liczbę sesji, sumę szacowanych tokenów wyników (`result_chars // CHARS_PER_TOKEN`), medianę
     i maksimum wyniku, udział w tokenach ważonych (z `call_activities`: ten sam podział co czynności) oraz
     „koszt wyniku”, czyli szacowany ciężar ponownego czytania wyniku w kolejnych wywołaniach tej samej rozmowy,
     liczony tą samą metodą co `_bash_noise` (wydziel wspólną funkcję zamiast kopiować).
  2. `top_results(calls, n)` zwraca n największych pojedynczych wyników: narzędzie, sesja, czas, tokeny, krótki
     opis wejścia (ścieżka, polecenie obcięte do 120 znaków; przy `private` przez `Namer`, a polecenie ukryte).
  3. Endpoint `GET /api/tools?…` w `api.py`.
  4. Testy `tests/test_tools_usage.py`: liczności, grupowanie MCP, wynik bez znanego rozmiaru, prywatność.
- **Kryteria akceptacji:** dla syntetycznej sesji z Read, Bash, Grep i narzędziem MCP liczby się zgadzają;
  `--bash` w raporcie tekstowym daje ten sam wynik co przed zmianą (wspólna funkcja nie zmienia `_bash_noise`);
  testy przechodzą.
- **Weryfikacja:** testy: `python3 -m unittest`.
- **Dokumentacja:** `docs/references/dashboard.md` — sekcja „Narzędzia”: co znaczą kolumny i jak liczony jest
  koszt wyniku.

### Krok 4: Karta oceny nawyków (logika: dobrze / do poprawy / źle, koszt, co zrobić)

- **Po co:** to rdzeń celu „uczyć oszczędnego korzystania”. Każdy obszar ma ocenę, koszt, wyjaśnienie
  i konkretne działanie, także gdy jest dobrze.
- **Zależy od:** 3
- **Wejście (wiążące):** `token_report/tips.py:1–212` — progi i teksty porad; `token_report/stats.py:97–155` —
  `Rebuilds`, `LongContext`, `Rereads`; `token_report/waste.py:85–142` — `Family`, `Skills`, `Waste`;
  `token_report/hotspots.py:84–137` — `Item`, `ProjectHotspots`.
- **Model:** opus
- **Effort:** high
- **Co zrobić:**
  1. `token_report/habits.py`: `Habit` (dataclass) z polami `key`, `title`, `status` (`good` / `warn` / `bad` /
     `na`, gdy za mało danych), `metric` (wartość + jednostka, np. `{"value": 7.2, "unit": "%"}`), `thresholds`
     (granica good/warn i warn/bad), `cost_weighted` (tokeny ważone, które ten nawyk kosztował lub mógł
     zaoszczędzić; 0, gdy nie da się policzyć), `why` (dlaczego to ważne, 1–2 zdania), `verdict` (co widać
     w danych), `actions` (lista konkretnych kroków, np. `/clear`, `/compact`, `head`, CLAUDE.md), `evidence`
     (odnośniki do widoków / sesji: `{"view": "cache", "session": "<id>"}`).
  2. Obszary (minimum): wygasły cache (udział `rebuilds.waste`, z podziałem na przyczyny), długie rozmowy
     (udział `long_context_weighted`, sesje bez `/compact`), szum Bash (`waste.noisy_weighted`), wybór modelu
     (udział drogiego modelu przy prostych czynnościach), skille (nieużywane skille w kontekście; skille
     wspomniane, ale niewywołane), mapa projektu / CLAUDE.md (szukanie tych samych rzeczy, długi CLAUDE.md),
     ponowne odczyty (`rereads`), szukanie i czytanie kodu (`EXPLORE_KEYS`), długość odpowiedzi (`output`),
     stały narzut (`overhead_tokens`), duże wyniki narzędzi (z kroku 3), użycie subagentów do szerokiego
     szukania (udział `sub` w szukaniu).
  3. Progi „źle” biorą wartości z `tips.py` (importuj stałe, nie kopiuj liczb). Progi „dobrze” dopisz jako nowe
     stałe obok, z komentarzem, skąd wartość. Nowe progi to założenie, opisz je w dokumentacji.
  4. `habit_score(habits)` liczy ogólny wynik 0–100 ważony kosztem: obszary `na` się nie liczą, a obszar
     z większym kosztem waży więcej. Zwróć też listę „zrób najpierw”: 3 obszary o największym możliwym
     oszczędzeniu.
  5. Teksty dwujęzyczne przez `L()`. Treść porad ma się zgadzać z `tips.py`; tam, gdzie się da, użyj wspólnej
     funkcji, żeby teksty się nie rozjechały.
  6. Endpoint `GET /api/habits?…`.
  7. Testy `tests/test_habits.py`: dla każdego obszaru przypadek good / bad / na na danych syntetycznych,
     wynik ogólny w 0–100, „zrób najpierw” posortowane po koszcie.
- **Kryteria akceptacji:** każdy obszar z punktu 2 ma test z co najmniej dwoma statusami; obszar bez danych
  ma `na`, nie `good`; `tips()` zwraca te same teksty co przed zmianą (test lub porównanie wyjścia `--md` przed
  i po na tych samych danych).
- **Weryfikacja:** testy: `python3 -m unittest`.
- **Dokumentacja:** `docs/references/dashboard.md` — sekcja „Karta nawyków”: tabela obszarów (metryka, progi,
  skąd koszt, działania), jak liczony jest wynik ogólny.
- **Uwaga:** nie oceniaj na siłę: przy małej liczbie wywołań (`FEW_CALLS` w `stats.py`) albo braku danych
  status ma być `na` z wyjaśnieniem „za mało danych”.

### Krok 5: Strona dashboardu: układ, nawigacja, filtry, własne wykresy SVG

- **Po co:** tworzy wygląd i szkielet, na którym stoją widoki z kroków 6–9.
- **Zależy od:** 2
- **Wejście (wiążące):** `token_report/assets/report.css` — paleta i serie `--s1..--s4`;
  `token_report/assets/tooltip.js` — wzór tooltipów; `token_report/tooltips.py` — teksty pomocy „?”;
  `token_report/dashboard/api.py` — kształt `/api/meta` i `/api/overview`.
- **Model:** opus
- **Effort:** high
- **Co zrobić:**
  1. `assets/dashboard/index.html`: pasek boczny z widokami (Przegląd, Nawyki, Cache, Kontekst, Narzędzia,
     Modele i projekty, Sesje, Trend), górny pasek filtrów (okres: 7 dni / 30 dni / wszystko / własny zakres;
     projekt; model), przycisk „Odśwież” (`POST /api/reload`), informacja o czasie wczytania i trybie prywatnym.
     Routing przez hash (`#/cache?from=…`), żeby link i odświeżenie strony zachowały widok i filtry.
  2. `dashboard.css`: ciemny i jasny motyw (`prefers-color-scheme` + przełącznik zapamiętany w `localStorage`),
     siatka kart, czytelna typografia, kolory statusów good / warn / bad dostępne także dla daltonistów (ikona
     i tekst, nie sam kolor), responsywność od 360 px.
  3. `charts.js`: małe, własne komponenty SVG bez bibliotek: wykres słupkowy skumulowany w czasie, liniowy,
     poziome słupki (ranking), donut, sparkline, z tooltipem i legendą. Wspólne API, np.
     `Charts.stacked(el, series, opts)`.
  4. `dashboard.js`: pobieranie z API (`fetch`, obsługa błędu i stanu ładowania), formatowanie liczb jak
     `fmt_tok` (k / M), sortowalne tabele (klik w nagłówek), teksty interfejsu z jednego słownika pl/en
     wybieranego według `/api/meta`.
  5. Pierwszy widok „Przegląd” tylko z kartami podsumowania, żeby sprawdzić szkielet end-to-end.
  6. Pliki serwowane przez whitelist z kroku 1, więc dopisz do niej nowe nazwy.
- **Kryteria akceptacji:** strona ładuje się bez błędów w konsoli przeglądarki; zmiana filtra przelicza karty;
  hash w adresie zachowuje widok po odświeżeniu; brak żądań do zewnętrznych domen (sprawdź w zakładce Network
  albo `grep -E "https?://" token_report/assets/dashboard/*`, gdzie nie ma URL-i poza komentarzami).
- **Weryfikacja:** urządzenie: przeglądarka przez skill `agent-browser`; zrzuty jasnego i ciemnego motywu
  zapisz w katalogu tymczasowym poza repo; testy: `python3 -m unittest`.
- **Dokumentacja:** `docs/references/dashboard.md` — sekcja „Strona”: pliki, routing, motywy, jak dodać widok
  i wykres.

### Krok 6: Widoki eksploracji: przegląd, cache, kontekst, narzędzia, modele i projekty

- **Po co:** przeglądanie i analiza danych, czyli druga część zakresu wybranego przez właściciela.
- **Zależy od:** 3, 5
- **Wejście (wiążące):** `token_report/assets/dashboard/dashboard.js`, `charts.js`; `token_report/dashboard/api.py`
  — `/api/overview`, `/api/cache`, `/api/context`, `/api/tools`; `token_report/report_html.py:232–620` — co
  pokazuje dzisiejszy raport HTML w tych sekcjach (wzór treści i objaśnień).
- **Model:** opus
- **Co zrobić:**
  1. **Przegląd:** karty, zużycie w czasie (skumulowane rodzaje tokenów), ranking czynności, podział
     główna sesja / subagenci, 3 najważniejsze sygnały z karty nawyków (link do widoku Nawyki; jeśli krok 4 nie
     jest gotowy, pomiń ten element).
  2. **Cache:** trafienie cache (donut + liczba), przebudowy wg przyczyny i wg długości przerwy, koszt
     przebudów jako % zużycia, TTL sesji (5m / 1h / mieszany), lista najdroższych przebudów z linkiem do sesji,
     ponowne odczyty plików (top pliki), stały narzut. Każdy wykres ma krótki tekst „co to znaczy / co robić”.
  3. **Kontekst:** zużycie i średni koszt wywołania w kubełkach `CTX_BUCKETS`, ile poszło na samo czytanie
     rozmowy (`reading`), `ctx_growth`, sesje z długim kontekstem bez `/compact`.
  4. **Narzędzia:** sortowalna tabela z kroku 3, wykres udziałów, największe pojedyncze wyniki, szum Bash
     (rodziny poleceń z `advice()`), skille używane i nieużywane.
  5. **Modele i projekty:** tabele i wykresy modeli, projektów, typów subagentów; klik w projekt lub model ustawia
     filtr.
  6. Pomoc „?” przy kluczowych pojęciach z tekstami z `tooltips.py`: wystaw je w `/api/meta`, nie kopiuj.
- **Kryteria akceptacji:** każdy widok działa z każdym filtrem i przy pustym wyniku (komunikat „brak danych
  w tym okresie”, nie pusty wykres); liczby w widokach zgadzają się z raportem tekstowym `--full` dla tego samego
  okresu (sprawdź ręcznie 3 liczby na widok i zapisz w dzienniku).
- **Weryfikacja:** urządzenie: `agent-browser`, zrzuty każdego widoku (pl i en) poza repo; testy:
  `python3 -m unittest`.
- **Dokumentacja:** `docs/references/dashboard.md` — opis każdego widoku: co pokazuje, skąd dane.

### Krok 7: Widok nawyków: karta oceny na stronie

- **Po co:** pokazuje użytkownikowi wprost, co robi dobrze, co źle i co zmienić, czyli główny cel dashboardu.
- **Zależy od:** 4, 5
- **Wejście (wiążące):** `token_report/habits.py` — `Habit`, `habit_score`; `token_report/dashboard/api.py` —
  `/api/habits`; `token_report/assets/dashboard/dashboard.js`, `charts.js`, `dashboard.css`.
- **Model:** opus
- **Co zrobić:**
  1. Nagłówek: wynik ogólny 0–100 (wskaźnik kołowy), liczba obszarów dobrze / do poprawy / źle, sekcja „Zrób
     najpierw” z 3 działaniami i szacowaną oszczędnością w tokenach ważonych oraz jako % zużycia.
  2. Karty obszarów pogrupowane: najpierw `bad`, potem `warn`, `good`, `na`. Na karcie: status (ikona + tekst),
     metryka na tle progów (pasek z zaznaczonymi granicami), koszt, „dlaczego to ważne”, „co widać”, „co zrobić”
     (lista działań; polecenia jak `/compact` w `code` z przyciskiem „kopiuj”), odnośniki „pokaż dane” do widoku
     lub sesji (`evidence`).
  3. Sekcja „Robisz dobrze” z wyróżnieniem obszarów `good`, żeby dashboard chwalił, a nie tylko wytykał.
- **Kryteria akceptacji:** każdy obszar z `/api/habits` ma kartę; odnośniki `evidence` przenoszą do właściwego
  widoku z zachowaniem filtrów; widok czytelny przy 360 px i w obu motywach.
- **Weryfikacja:** urządzenie: `agent-browser`, zrzuty (pl, en, ciemny, jasny, wąski ekran) poza repo.
- **Dokumentacja:** `docs/references/dashboard.md` — sekcja „Widok Nawyki”.

### Krok 8: Sesje: lista i drill-down z osią czasu jednej sesji

- **Po co:** pozwala znaleźć konkretne miejsce, gdzie poszły tokeny (np. przerwa, po której cache wygasł,
  albo jeden ogromny wynik Bash).
- **Zależy od:** 3, 5
- **Wejście (wiążące):** `token_report/session_detail.py:27–255` — `SessionDetail`, `session_detail()`;
  `token_report/stats.py:320–352` — `iter_rebuilds()`, `rebuild_cause()`; `token_report/transcripts.py:25–64` —
  `Prompt`, `SessionMeta`, `Call`; `token_report/report_html.py:386–520` — dzisiejsza tabela najcięższych sesji
  i szczegóły sesji.
- **Model:** opus
- **Co zrobić:**
  1. `GET /api/sessions?…`: sesje z filtrów (temat przez `Namer`, projekt, start, czas trwania, wywołania,
     tokeny ważone, % subagentów, maks. kontekst, kompaktowania, liczba i koszt przebudów, TTL), sortowanie
     i paginacja po stronie serwera (`sort`, `dir`, `offset`, `limit`).
  2. `GET /api/session/<id>`: `session_detail()` w JSON i oś czasu: każde wywołanie (czas, model, kontekst,
     tokeny ważone wg rodzaju, narzędzia z rozmiarem wyniku, czy subagent, czy przebudowa i jej przyczyna), prośby
     użytkownika (przy `private` bez treści), kompaktowania. Prefiks id działa jak w `find_session`.
  3. Strona: tabela sesji (sortowalna, wyszukiwarka po temacie, gdy nie `private`); widok sesji z wykresem
     kontekstu w czasie, słupkami tokenów ważonych na wywołanie, znacznikami próśb, kompaktowań i przebudów
     (tooltip z przyczyną i przerwą), listą najdroższych wywołań i narzędzi; krótkie wnioski dla tej sesji
     (karty nawyków liczone dla jednej sesji przez `habits.py`).
  4. Testy w `tests/test_dashboard_api.py`: kształt `/api/session/<id>`, znacznik przebudowy we właściwym
     wywołaniu, prywatność.
- **Kryteria akceptacji:** klik w sesję z dowolnej listy (Cache, Nawyki, Sesje) otwiera jej widok; liczby sesji
  zgadzają się z `python3 -m token_report --session <id>`; testy przechodzą.
- **Weryfikacja:** testy: `python3 -m unittest`; urządzenie: `agent-browser`, zrzut widoku sesji poza repo.
- **Dokumentacja:** `docs/references/dashboard.md` — sekcja „Sesje”.

### Krok 9: Trend poprawy: wskaźniki nawyków tydzień po tygodniu

- **Po co:** pokazuje, czy użytkownik się uczy, czyli czy wskaźniki z karty nawyków poprawiają się w czasie.
- **Zależy od:** 4, 7
- **Wejście (wiążące):** `token_report/habits.py`; `token_report/stats.py:206–214` — `timeline_kind`, `week_key`;
  `token_report/dashboard/api.py`; `token_report/assets/dashboard/charts.js`.
- **Model:** opus
- **Co zrobić:**
  1. `GET /api/trends?…`: dla każdego tygodnia ISO w zakresie liczy karty nawyków na wywołaniach tego tygodnia
     (`aggregate(..., hotspots=False)` dla szybkości; obszary wymagające hotspots w trendzie pomija) i zwraca
     serię metryki i statusu na obszar oraz wynik ogólny; tygodnie z mniej niż `FEW_CALLS` wywołaniami oznacza
     jako niepewne.
  2. Strona: wykres wyniku ogólnego w czasie, małe wykresy (sparkline) na obszar z kolorem trendu, porównanie
     „ostatnie 4 tygodnie vs 4 wcześniejsze” z komunikatem w stylu „wygasły cache: z 9% do 3%, dobra zmiana”.
  3. Cache wyników tygodni w `DataStore` (tydzień zamknięty się nie zmienia).
  4. Testy: dwa tygodnie syntetycznych danych z różnym kosztem przebudów dają różne statusy.
- **Kryteria akceptacji:** trend działa przy jednym tygodniu danych (komunikat „za mało historii”) i przy wielu;
  czas odpowiedzi `/api/trends` dla całej historii właściciela podany w dzienniku (cel: < 3 s po pierwszym
  wczytaniu).
- **Weryfikacja:** testy: `python3 -m unittest`; urządzenie: `agent-browser`, zrzut poza repo.
- **Dokumentacja:** `docs/references/dashboard.md` — sekcja „Trend”.

### Krok 10: Wykresy w czasie w każdej zakładce

- **Po co:** właściciel (2026-11-21): „chcę w poszczególnych zakładkach również mieć wykres w czasie dotyczący
  danej kategorii” — żeby widzieć, czy dany obszar się poprawia, a nie tylko stan za okres.
- **Zależy od:** 6, 7, 8
- **Wejście (wiążące):** `token_report/dashboard/api.py:232–430` — `timeline_json`, buildery widoków;
  `token_report/stats.py:206–214` — `timeline_kind`, `week_key`; `token_report/assets/dashboard/views.js`,
  `charts.js` — `Charts.line/stacked`.
- **Model:** opus
- **Co zrobić:**
  1. Wspólna funkcja w `api.py` dzieląca wybrane wywołania na kubełki dzień/tydzień tak jak `timeline_kind`
     (ten sam podział osi we wszystkich zakładkach) i licząca serię wskazanej miary; każdy builder dostaje pole
     `series` z etykietami osi i seriami.
  2. Serie na zakładkę: **Cache** — trafienie cache % i koszt przebudów (% zużycia) w czasie; **Kontekst** —
     średni i maksymalny kontekst oraz średni koszt wywołania; **Narzędzia** — udział tokenów ważonych 5
     największych narzędzi (skumulowane) i rozmiar wyników; **Modele i projekty** — tokeny ważone wg modelu
     i wg 5 największych projektów (reszta „inne”); **Nawyki** — wynik ogólny (z kroku 9, jeśli gotowy; inaczej
     pomiń); **Sesje** — liczba sesji i mediana tokenów na sesję.
  3. Na stronie wykres w czasie na górze każdej zakładki, pod kartami, z krótkim „co to znaczy”; pusty okres →
     komunikat „brak danych w tym okresie”.
  4. Testy w `tests/test_dashboard_api.py`: `series` ma tyle punktów, ile kubełków osi, i sumy zgadzają się
     z wartościami za cały okres (dla tokenów).
- **Kryteria akceptacji:** każda zakładka (poza Przeglądem, który już ma oś czasu) ma wykres w czasie swojej
  kategorii; filtry projekt/model/okres działają na wykres; testy przechodzą.
- **Weryfikacja:** testy: `python3 -m unittest`; urządzenie: `agent-browser`, zrzuty zakładek poza repo.
- **Dokumentacja:** `docs/references/dashboard.md` — przy każdym widoku opis wykresu w czasie.

### Krok 11: Efektywność: ile pracy za tokeny, w czasie i przed/po zmianie

- **Po co:** właściciel (2026-11-21): „chcę widzieć w czasie nie tylko ilość zużytych tokenów, ale proporcję, ile
  zrealizowałem pracy za te tokeny — np. przed optymalizacją 20 dużych zadań, po optymalizacji 30”. Sam spadek
  tokenów nie mówi, czy to oszczędność, czy po prostu mniej pracy.
- **Zależy od:** 2, 5
- **Wejście (wiążące):** `token_report/transcripts.py:25–75` — `Prompt`, `SessionMeta`, `Call.tools` (nazwa
  i wejście narzędzia); `token_report/dashboard/api.py`; `token_report/assets/dashboard/views.js`, `charts.js`.
- **Model:** opus
- **Co zrobić:**
  1. Nowy moduł `token_report/work.py`: miary wykonanej pracy z transkryptów, liczone na wywołaniach z filtrów
     (główna sesja i subagenci razem): **commity** (polecenia Bash z `git commit`, bez `--amend`), **zmienione
     linie** (linie `new_string` w Edit/MultiEdit i `content` w Write; NotebookEdit tak samo), **edytowane pliki**
     (unikalne ścieżki na dzień), **zadania** = prośby użytkownika (`Prompt.kind == "prompt"`), po których w tej
     samej sesji przed następną prośbą była co najmniej jedna edycja albo commit (prośba „z efektem”), **sesje
     z efektem**. Każda miara ma krótką definicję w `L(pl, en)`; ograniczenia (praca poza Claude się nie liczy,
     duże i małe zadania liczą się tak samo) w dokumentacji i w „?” na stronie.
  2. `GET /api/work?…` (te same filtry): sumy za okres, seria w czasie (dzień/tydzień jak oś Przeglądu) z pracą
     i tokenami ważonymi, wskaźniki **tokenów ważonych na jednostkę** i **jednostek na 1M tokenów ważonych**
     dla każdej miary; parametr `split=RRRR-MM-DD` zwraca porównanie „przed / po” (dzienna średnia pracy, tokenów
     i tokenów na jednostkę w obu częściach, zmiana %), bez `split` — porównanie pierwszej i drugiej połowy okresu.
  3. Nowa zakładka **Efektywność**: przełącznik miary (domyślnie „zadania”; commity, linie, pliki, sesje),
     wykres praca (słupki) i tokeny (linia, druga oś) w czasie, wykres tokenów na jednostkę w czasie (niżej =
     lepiej), sekcja „Przed / po” z wyborem daty podziału (pole daty; data zapamiętana w `localStorage`), pionowa
     kreska tej daty na wykresach i karty „przed: 20 zadań, 1,2M tok./zadanie → po: 30 zadań, 0,7M tok./zadanie
     (−42%)”. Wynik przy małej liczbie jednostek (< 5 w części) oznaczony jako niepewny.
  4. Na Przeglądzie karta „tokeny na zadanie” z odnośnikiem do Efektywności.
  5. Testy `tests/test_work.py`: syntetyczne transkrypty — commit liczony, `--amend` nie, linie z Edit/Write,
     prośba bez edycji nie jest zadaniem, podział `split` liczy obie części poprawnie.
- **Kryteria akceptacji:** zakładka pokazuje pracę i tokeny w czasie oraz porównanie przed/po dla wybranej daty;
  liczba commitów za 7 dni zgadza się z ręcznym przeliczeniem (`grep` po transkryptach, wynik w dzienniku);
  `--private` nie ujawnia ścieżek plików ani treści poleceń; testy przechodzą.
- **Weryfikacja:** testy: `python3 -m unittest`; urządzenie: `agent-browser`, zrzuty (pl, en) poza repo.
- **Dokumentacja:** `docs/references/dashboard.md` — sekcja „Efektywność” (definicje miar, ograniczenia).

### Krok 12: README i dokumentacja dashboardu

- **Po co:** użytkownik ma wiedzieć, że dashboard istnieje i jak go używać.
- **Zależy od:** 6, 7, 8, 9, 10, 11
- **Wejście (wiążące):** `README.md` — spis treści i sekcje użycia; `docs/references/dashboard.md`;
  `token_report/__init__.py` — wersja.
- **Model:** sonnet
- **Co zrobić:** dopisz do README sekcję „Dashboard” (uruchomienie, opcje, widoki w 1–2 zdaniach każdy, karta
  nawyków, prywatność / localhost) z jednym zrzutem ekranu w `docs/` (zrzut z danymi syntetycznymi albo przy
  `--private`); uporządkuj `docs/references/dashboard.md`; podbij wersję do 1.4.0.
- **Kryteria akceptacji:** README opisuje wszystkie opcje `dashboard`; zrzut w README nie pokazuje prawdziwych
  nazw projektów ani treści próśb.
- **Weryfikacja:** brak (przegląd treści).
- **Dokumentacja:** `README.md`, `docs/references/dashboard.md`.

### Krok 13: Weryfikacja końcowa

- **Po co:** potwierdza, że całość działa i wygląda dobrze na prawdziwych danych.
- **Zależy od:** 1–12
- **Wejście (wiążące):** ten plan (kryteria kroków 1–12); `dashboard_progress.md`; `docs/references/dashboard.md`.
- **Model:** sonnet
- **Effort:** medium
- **Co zrobić:**
  1. `python3 -m unittest`, wszystko zielone.
  2. `pip install -e .` w katalogu tymczasowym venv i `claude-token-report dashboard --no-browser` z poziomu
     zainstalowanego pakietu (sprawdza `package-data`).
  3. Przejście po wszystkich widokach w przeglądarce (`agent-browser`) na prawdziwych danych: pl/en,
     jasny/ciemny, 360 px, `--private`, pusty zakres dat. Zrzuty poza repo, lista w dzienniku.
  4. Napraw porażki z jasną przyczyną; nietrywialną regresję opisz w dzienniku i w „Otwarte pytania”.
- **Kryteria akceptacji:** wszystkie kryteria „Cel i definicja ukończenia całości” spełnione i odhaczone
  w dzienniku.
- **Weryfikacja:** urządzenie (przeglądarka) + testy.
- **Dokumentacja:** `docs/references/dashboard.md` — sekcja „Ograniczenia” uzupełniona o to, co wyszło w testach.

## Zmiany planu

- 2026-11-21 (krok 2): serwer sprawdza nagłówek `Host` (tylko `127.0.0.1:<port>` / `localhost:<port>`,
  inaczej 403) — ochrona przed DNS rebinding, dopełnia założenie „tylko localhost”.
- 2026-11-21 (krok 4): mapa projektu ocenia „źle” tylko za CLAUDE.md > 200 linii; rzeczy szukane
  w kilku rozmowach i duży plik to „do poprawy”, bo porada w `tips.py` sama jest warunkowa („jeśli naprawdę
  ich brakuje”) i nie ma progu liczbowego.
- 2026-11-21 (krok 5): `help` (teksty „?” z `tooltips.py`) w `/api/meta` dodane w kroku 5 zamiast 6 —
  potrzebne już kartom Przeglądu; krok 6 pkt 6 jest przez to częściowo zrobiony (zostaje użycie w widokach).
- 2026-11-21 (krok 6): widoki są w nowym pliku `token_report/assets/dashboard/views.js` (na białej liście,
  ładowany po `dashboard.js`), a nie w `dashboard.js` — ten miałby ponad 1300 linii. Odnośniki do sesji
  prowadzą na `#/session/<id>` (zaślepka „w przygotowaniu” do kroku 8; adres w `sessionHref()`).

- 2026-11-21 (prośba właściciela): dodane kroki 10 (wykresy w czasie w każdej zakładce) i 11 (efektywność:
  praca za tokeny, przed/po); README i weryfikacja końcowa przesunięte na 12 i 13.

## Otwarte pytania

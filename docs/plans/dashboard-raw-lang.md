# Plan: dashboard — tokeny surowe w nawiasie i przełącznik języka PL/EN

## Statusy kroków

| # | Krok | Status |
|---|------|--------|
| 1 | Przełącznik języka PL/EN w nagłówku dashboardu | DONE |
| 2 | Przełącznik „surowe” — liczba tokenów surowych w nawiasie przy ważonych | DONE |
| 3 | Weryfikacja końcowa | DONE |

Statusy: `TODO` — nie zaczęty, `IN_PROGRESS` — w trakcie (może być tylko jeden), `DONE` — ukończony i zweryfikowany.

## Jak korzystać z tego planu

- **Człowiek:** przeczytaj „Kontekst” i „Cel”; stan prac widać w tabeli wyżej, szczegóły
  w `dashboard-raw-lang_progress.md`, dokumentację w `docs/references/dashboard.md`.
- **Agent, polecenie „kontynuuj PLAN”:** jeśli jest krok `IN_PROGRESS` — dokończ go
  (najpierw przeczytaj jego ostatni wpis w `dashboard-raw-lang_progress.md`); jeśli nie ma — weź pierwszy `TODO`.
  Realizuj **jeden krok**, potem zrelacjonuj wynik i zatrzymaj się.
- **Kolejność względem innych planów:** ten plan startuje dopiero, gdy plan
  `docs/plans/dashboard-critique-fixes.md` ma wszystkie kroki `DONE` (dotyka tych samych plików).
- Przed rozpoczęciem kroku ustaw mu `IN_PROGRESS`; `DONE` ustaw dopiero, gdy spełnione są
  wszystkie kryteria akceptacji i przeszła weryfikacja.
- W trakcie prowadź równolegle dziennik `dashboard-raw-lang_progress.md` oraz `docs/references/dashboard.md`.
- Nie zmieniaj po cichu treści kroków. Odstępstwo → wpis w dzienniku i w sekcji „Zmiany planu”.

## Kontekst (skąd ten plan)

Dashboard (`claude-token-dashboard`) pokazuje zużycie w **tokenach ważonych** (input x1, cache read x0,1,
cache write x1,25, output x5, razy waga modelu z cennika). Użytkownik chce widzieć także **tokeny surowe**
(zwykła suma tokenów) oraz zmieniać **język interfejsu** bez restartu serwera. Dziś język ustawia się tylko
opcją `-l pl|en` przy starcie; teksty powstają po obu stronach: w Pythonie (`L("pl", "en")`, globalny
`_lang` w `token_report/i18n.py`) i w JS (słowniki `I18N.pl/en` w `dashboard.js` i `views.js`,
`lang` brany z `meta.lang`).

**Decyzje użytkownika:**
- „możliwość wyświetlania dashboardu z widokiem tokenów surowych … na początek, aby było prościej,
  wyświetlanie w nawiasie ile było surowych, by nie zmieniać przeliczeń” → wybrany wariant:
  **przełącznik w nagłówku**; po włączeniu przy liczbach ważonych pojawia się „(surowe: X)”.
  Przeliczenia, wykresy, oceny nawyków — bez zmian. Stan zapamiętany w przeglądarce.
- „możliwość wyboru języka pl/en bezpośrednio w dashboardzie” → przełącznik PL/EN w nagłówku, bez restartu.
- Realizacja **po** planie `dashboard-critique-fixes` (kroki 12–16), żeby nie mieszać zmian w commitach.

**Odrzucone warianty:**
- Surowe zawsze w nawiasie, bez przełącznika — za dużo liczb na ekranie.
- Pełna zamiana widoku na surowe (wykresy, sortowanie) — serwer musiałby liczyć dwie wersje wszystkiego,
  a oceny nawyków i tak zostają na ważonych. Ewentualnie później, osobnym planem.

**Ograniczenia i założenia:**
- Serwer jest wielowątkowy (`ThreadingHTTPServer`), a `i18n._lang` jest globalny — język na żądanie
  musi być lokalny dla wątku, inaczej dwa żądania w różnych językach pomieszają teksty.
- `DataStore` trzyma w pamięci gotowe wyniki z tekstami (`_habits`, `_session_json`, `_trends`, `_series`,
  `_work`, `_weeks`, `_stats`, `_tools`) — po zmianie języka nie mogą zwracać tekstów w starym języku.
- `-l` przy starcie zostaje jako język domyślny (gdy przeglądarka nie wybrała innego).
- Komunikaty w konsoli serwera — w języku z `-l`, bez zmian.

**Mapa: prośba → krok**

| prośba | krok |
|---|---|
| widok tokenów surowych (w nawiasie) | 2 |
| wybór języka pl/en w dashboardzie | 1 |

## Zatwierdzanie zmian

Domyślnie: commit na gałęzi `dashboard` po każdym kroku, bez PR, bez push. Wiadomości commitów po angielsku.
Wyjątki: brak.

## Cel i definicja ukończenia całości

W nagłówku dashboardu są dwa nowe przełączniki: język (PL/EN) i „surowe”. Plan jest skończony, gdy:
zmiana języka przełącza wszystkie teksty (JS i z API) bez restartu i przetrwa odświeżenie strony;
włączenie „surowe” pokazuje liczbę surowych przy tokenach ważonych w kartach, tabelach i podpowiedziach
wykresów, nie zmieniając żadnej innej liczby; testy przechodzą.

## Poza zakresem

- Pełny widok „tylko surowe” (wykresy, sortowanie po surowych).
- Raport statyczny (`claude-token-report`, HTML/MD/tekst) — bez zmian.
- Nowe języki poza pl/en.

## Mapa kodu

- `token_report/i18n.py` — `L()`, `set_lang()`, `get_lang()`; globalny `_lang`.
- `token_report/dashboard/server.py:155–200` — `Handler`: `_asset()` wstawia `{{lang}}` w `index.html`, `_api()`;
  `:250–265` `DashboardServer(lang=…)`; `:311–312` `main()` ustawia język z `-l`.
- `token_report/dashboard/api.py:99–139` — `DataStore.reload()` i słowniki pamięci podręcznej;
  `:475–493` `meta()` (`"lang": get_lang()`, `help`); pola `"raw"` już są m.in. w `summary_json`,
  `_bucket_json`, `session_rows`, `timeline_json`, kubełkach kontekstu, szczegółach sesji.
- `token_report/assets/dashboard/dashboard.js` — `I18N`, `t()`, `lang` (`:69`), przełącznik motywu
  `toggleTheme()`/`syncTheme()` (`:595–610`, wzór dla nowych przełączników, `localStorage 'ctr-theme'`),
  `setMeta()` (`:735–738`), `start()` (`:755+`).
- `token_report/assets/dashboard/views.js` — widoki; formatowanie `tok(...)`, kolumny `col_raw`/`col_weighted`.
- `token_report/assets/dashboard/charts.js` — podpowiedzi wykresów (`title(i)`), `pl()` (`:224`).
- `token_report/assets/dashboard/index.html` — `<header class="top">` z `#filters`.
- Testy: `python -m unittest tests.test_dashboard_api tests.test_dashboard_server tests.test_dashboard_js`;
  całość `python -m unittest`. Uruchomienie: `claude-token-dashboard` (albo `python -m token_report.dashboard`).

## Kroki

### Krok 1: Przełącznik języka PL/EN w nagłówku dashboardu

- **Po co:** zmiana języka bez restartu serwera z `-l`.
- **Zależy od:** plan `dashboard-critique-fixes` zakończony.
- **Wejście (wiążące):** `token_report/i18n.py:1–40`; `token_report/dashboard/server.py:140–200,250–265`;
  `token_report/dashboard/api.py:99–139,475–493`. Z JS czytaj tylko `dashboard.js:595–612` i `:730–785`.
- **Model:** opus
- **Co zrobić:**
  1. `i18n.py`: język lokalny dla wątku (`threading.local` albo `contextvars`) nad domyślnym z `set_lang()`;
     `get_lang()`/`L()`/`plural()`/`weekday()` czytają najpierw wartość wątku. Dodać kontekst
     `use_lang(lang)` (ustawia i przywraca). Raport CLI działa jak dotąd.
  2. `server.py`: język żądania = ciasteczko `ctr-lang` (`pl`/`en`), inaczej `server.lang`; każde żądanie
     (`/`, `/api/*`) obsługiwane w `use_lang(...)`. `{{lang}}` w `index.html` też z języka żądania.
  3. `api.py`: pamięć podręczna `DataStore` rozdzielona per język (np. `self._cache[lang]` ze wszystkimi
     słownikami, także `_weeks`), żeby wynik z tekstami w jednym języku nie wracał w drugim.
     `meta()` zwraca `lang` żądania i `help` w tym języku.
  4. `dashboard.js`: w nagłówku (obok przełącznika motywu) przycisk/segment „PL | EN”; klik zapisuje
     ciasteczko `ctr-lang=<lang>; path=/; max-age=31536000; SameSite=Lax` i przeładowuje stronę
     (`location.reload()` — zachowuje hash, czyli widok i filtry). Etykieta i `aria-label` przez `t()`.
     Styl w `dashboard.css` jak przycisk motywu.
- **Kryteria akceptacji:**
  - `curl -s --cookie ctr-lang=pl http://127.0.0.1:<port>/api/meta` → `"lang": "pl"`, a z `ctr-lang=en` → `"en"`
    na tym samym serwerze uruchomionym z `-l en`; bez ciasteczka → język z `-l`.
  - Te same filtry: `/api/overview` z `pl` i z `en` zwraca teksty w odpowiednich językach także przy drugim
    wywołaniu (pamięć podręczna nie miesza języków).
  - Test równoległy: dwa wątki z różnymi językami wywołują `L()` naprzemiennie — każdy dostaje swój.
  - Klik „EN”/„PL” w przeglądarce przełącza wszystkie teksty, widok i filtry zostają; po F5 język zostaje.
- **Weryfikacja:** testy — nowe testy w `tests/test_dashboard_server.py` (ciasteczko → język, `{{lang}}`)
  i `tests/test_dashboard_api.py` (pamięć per język, wątki); `python -m unittest tests.test_dashboard_api
  tests.test_dashboard_server tests.test_dashboard_js`. Zrzut nagłówka w PL i EN — agent `weryfikator`.
- **Dokumentacja:** `docs/references/dashboard.md` — opcja `-l` jako język domyślny, ciasteczko `ctr-lang`,
  przełącznik w nagłówku; w opisie `/api/meta` „`lang` — język żądania”.
- **Uwaga:** `SimpleCookie` z `http.cookies` do parsowania nagłówka `Cookie`; nieznana wartość → język domyślny.
  Komunikaty błędów API (`FilterError`) też muszą powstać w `use_lang`.

### Krok 2: Przełącznik „surowe” — liczba tokenów surowych w nawiasie przy ważonych

- **Po co:** widać, ile tokenów faktycznie przeszło, bez zmiany obliczeń i wykresów.
- **Zależy od:** 1 (te same pliki JS; teksty przełącznika w obu językach).
- **Wejście (wiążące):** `token_report/assets/dashboard/dashboard.js:595–612` (wzór przełącznika motywu);
  `token_report/assets/dashboard/views.js` — miejsca z `weighted`/`tok(` (znajdź `grep -n "weighted" views.js`);
  `token_report/dashboard/api.py:570–630,968–1000,1015–1030` (gdzie brakuje pola `raw`).
- **Model:** opus
- **Co zrobić:**
  1. `dashboard.js`: przełącznik „surowe” w nagłówku (wzór: motyw), stan w `localStorage 'ctr-raw'`
     (`'1'`/brak), domyślnie wyłączony; po zmianie widok rysuje się ponownie (bez nowych żądań).
     Pomocnik `D.wtok(weighted, raw)` → `tok(weighted)` albo `tok(weighted) + " (" + t('raw_short') + ": " + tok(raw) + ")"`
     (`raw_short`: „surowe” / „raw”); gdy `raw` nieznane — sam `tok(weighted)`.
  2. `views.js`: użyć `D.wtok` tam, gdzie API już daje `raw` obok `weighted`: karta „Tokeny ważone”
     w Przeglądzie, tabele aktywności/modeli/projektów, oś czasu (podpowiedź słupka), kubełki kontekstu,
     lista sesji i szczegóły sesji (w tym modele sesji). Kolumna „surowe” tam, gdzie już jest, zostaje.
  3. `api.py`: dopisać `raw` tylko tam, gdzie wiersz ma `weighted`, a surowe da się policzyć z tych samych
     wywołań bez nowego podziału (np. `long_sessions`, kubełki `by_context` jeśli brak); miejsc z wagą
     dzieloną między narzędzia (Narzędzia, nawyki, cache „do uniknięcia”) **nie ruszać** — tam nawiasu nie ma.
  4. Wykresy (`charts.js`): tylko podpowiedzi, gdy seria ma dane surowe; osie i słupki bez zmian.
- **Kryteria akceptacji:**
  - Przełącznik wyłączony → dashboard wygląda identycznie jak przed zmianą.
  - Włączony → w miejscach z pkt 2 przy liczbie ważonej widać „(surowe: X)”, gdzie X = pole `raw` z API;
    żadna inna liczba, sortowanie ani wykres się nie zmienia; stan zostaje po F5.
  - `python -m unittest tests.test_dashboard_api tests.test_dashboard_js` przechodzi (nowe pola `raw` w testach API).
- **Weryfikacja:** testy jw.; zrzuty Przeglądu, Sesji i Kontekstu z włączonym przełącznikiem (PL i EN) — agent `weryfikator`.
- **Dokumentacja:** `docs/references/dashboard.md` — przełącznik „surowe”, gdzie działa, gdzie nie i dlaczego
  (waga dzielona między narzędzia nie ma odpowiednika w surowych); nowe pola `raw` w opisie odpowiedzi API.
- **Uwaga:** na wąskim ekranie nawias może łamać karty — skrócony format `tok()` (np. „1,2 mln”) i `white-space: nowrap`.

### Krok 3: Weryfikacja końcowa

- **Po co:** potwierdzić obie funkcje razem na prawdziwych danych.
- **Zależy od:** 1, 2.
- **Wejście (wiążące):** ten plan (sekcja „Cel”); `docs/plans/dashboard-raw-lang_progress.md`.
- **Model:** sonnet
- **Effort:** medium
- **Co zrobić:** `python -m unittest` (całość); uruchomić dashboard; agent `weryfikator`: zrzuty wszystkich
  widoków w PL i EN, z „surowe” wł./wył., także szerokość mobilna; sprawdzić, że po przełączeniu języka
  nie zostały teksty w starym języku (np. podpowiedzi „?”, nawyki, tydzień w Trendach). Naprawić drobne
  porażki z jasną przyczyną; nietrywialne → wpis w „Otwarte pytania”.
- **Kryteria akceptacji:** wszystkie testy zielone; warunki z „Cel i definicja ukończenia” spełnione.
- **Weryfikacja:** urządzenie (przeglądarka) + testy.
- **Dokumentacja:** `docs/references/dashboard.md` — poprawki, jeśli weryfikacja coś wykaże.

## Zmiany planu

- 2026-12-01 (decyzja koordynatora): w tabelach z osobną kolumną „surowe” (kontekst, rankingi modeli/projektów/narzędzi-wierszy, lista sesji) nie pokazujemy nawiasu „(surowe: X)” w kolumnie ważonych — liczba surowych nie może być dwa razy w wierszu. Nawias zostaje w kartach, podpowiedziach i tabelach bez kolumny surowych (szczegóły sesji).
- 2026-12-01 (na prośbę właściciela): przełącznik „surowe” w nagłówku usunięty (przycisk, teksty, `localStorage ctr-raw`, przerysowanie); surowe tokeny w nawiasie są zawsze widoczne tam, gdzie API podaje `raw` (reguły miejsc bez zmian).

## Otwarte pytania

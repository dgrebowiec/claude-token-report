# Dashboard (`claude-token-report dashboard`)

Interaktywny dashboard w przeglądarce, który pomaga przeglądać zużycie tokenów (cache, kontekst, narzędzia,
modele, projekty, sesje) i uczy oszczędnego korzystania z Claude Code. W przeciwieństwie do raportów
`--html` / `--md` nie jest jednorazowym plikiem: lokalny serwer przelicza dane na bieżąco i działa,
dopóki polecenie jest uruchomione.

## Uruchomienie

```bash
claude-token-report dashboard            # otwiera przeglądarkę
python3 -m token_report dashboard -l pl  # to samo z kodu źródłowego, po polsku
claude-token-report dashboard --no-browser --port 9000   # tylko wypisuje adres, jawny port
claude-token-dashboard --session current     # skrót: te same opcje; też `python3 -m token_report.dashboard`
```

**Ponowne użycie.** Domyślny port to `8765`. Serwer (bez `--port` na 8765, z `--port N` ≠ 0 na N) najpierw odpytuje `GET http://127.0.0.1:N/api/ping`
(timeout 1 s). Odpowiedź `{"app": "claude-token-report", "ok", "version", "private", "days"}` oznacza nasz
dashboard: polecenie wypisuje „Dashboard already running at http://localhost:N/ — opening it”, otwiera
przeglądarkę (bez `--no-browser`) i kończy z kodem 0; ustawienia (`--days`) działającego serwera zostają
(gdy `--days` się różni, wypisuje o tym linię). Żądanie z `--private` do serwera bez `--private` jest
odrzucane (kod ≠ 0), bo nazwy projektów nie mogą wyciec. Port zajęty przez coś innego → z jawnym `--port N` błąd z podpowiedzią `--port`; bez `--port` (domyślne 8765) jedna linia „port 8765 is used by another program — using a free port” i start na dowolnym wolnym porcie (tak samo, gdy na 8765 działa nasz dashboard bez `--private`, a prosisz o `--private`).

**Sesja.** `--session current` = najnowsza główna sesja projektu bieżącego katalogu
(`~/.claude/projects/<cwd z każdym znakiem poza A-Za-z0-9 zamienionym na ->/*.jsonl`, bez subagentów);
`--session ID` przyjmuje pełne id lub jego początek (min. 6 znaków; fragment ze środka id nie pasuje; `/api/session/<id>` tak samo). Przeglądarka otwiera `http://…/#/session/<id>` (adres jest
wypisywany) — przy nowym i przy działającym serwerze. Brak sesji → komunikat i otwarcie przeglądu.

Po starcie polecenie wypisuje adres `http://127.0.0.1:<port>/` i (bez `--no-browser`) otwiera go przez
moduł `webbrowser`. Ctrl+C zatrzymuje serwer z komunikatem „zatrzymano” / „stopped”, bez stack trace.

`dashboard` musi być **pierwszym** argumentem (`claude-token-report dashboard -l pl`, nie
`claude-token-report -l pl dashboard`). Ma własny parser opcji; opcje raportu (`--days` w znaczeniu okna
raportu, `--html`, `--only` itd.) go nie dotyczą.

## Oś czasu (przegląd)

Oś (`timeline_json`, `Axis`) jest przycięta do `period_span`: od pierwszego dnia danych całego magazynu (`from` wcześniejszy go nie przesuwa; filtr projektu zaczynającego później zostawia puste dni na początku) do dziś (`to` w przyszłości kończy się dziś); rodzaj osi (dzień/tydzień) wynika z przyciętego okresu. Otwarty koniec bez `to` kończy się na ostatnim dniu danych. Raporty CLI nie przycinają (`day_range(stats)` bez `clip`).

`timeline_json` i `Axis` (`api.py`) biorą dni (lub tygodnie) z `stats.filled_periods`: **każdy** dzień
zakresu filtra (od `from` do `to`; otwarty koniec albo „all” = pierwszy / ostatni dzień z danymi), dni bez
wywołań mają zera — sparkline i wykresy nie gubią przerw. Rodzaj osi (dzień / tydzień) zależy od długości
zakresu (> 31 dni → tygodnie, od poniedziałku). Raporty tekstowe i HTML nadal pokazują tylko dni z danymi.

Tydzień osi jest **niepełny** (`partial`), gdy zakres okresu zaczyna się albo kończy w jego środku: początek =
`max(from, początek danych magazynu)` (`DataStore.period_span()`; początek danych = `load_start` albo dzień
pierwszego wywołania magazynu), koniec = `min(to albo dziś, dziś)`. Projekt użyty pierwszy raz w piątek, przy okresie
od poniedziałku, nie daje więc tygodnia niepełnego. Tydzień w całości poza zakresem (pusty, sprzed początku danych
przy `from` wcześniejszym niż dane) nie jest niepełny. Ten sam zakres dostają `timeline_json` (z `overview_json`)
i `Axis` każdego widoku (`DataStore.series()` podaje go budowniczym serii — Cache, Kontekst, Narzędzia, Modele,
Sesje — a `work_of` serii Pracy); bez zakresu (`week_coverage` / `Axis` wywołane wprost) liczy się od pierwszego
i ostatniego dnia z danymi.

Rysowanie: `Charts.stacked`, `Charts.line` i `Charts.spark` przyjmują `opts.partial` (tablica bool na całą oś,
przed powiększeniem) — słupki niepełnych tygodni są jaśniejsze (`.col.partial`, `fill-opacity`), odcinki linii
dochodzące do nich przerywane (`.partial-ln`), a ich punkty puste (`.partial-pt`). Przegląd przekazuje flagi
`timeline.periods[].partial` do sparkline'a karty i wykresu „w czasie” i dopisuje pod nim notkę
(`ot_partial_bars`), gdy jakiś tydzień jest niepełny.

## Opcje

**Kolejność wyboru portu:** `--port N` (ścisły) > zmienna `CLAUDE_TOKEN_REPORT_PORT` > zapisane `dashboard_port` > `8765`. Port ze zmiennej lub z ustawień zachowuje się jak domyślny (nasz działający dashboard jest używany ponownie, a port zajęty przez inny program → wolny port + jedna linia). Gdy źródło ≠ domyślne, jedna linia je podaje; wartość spoza 1–65535 lub nie-liczba → jedno ostrzeżenie i pominięcie. Konfigurator raportu nie ma pola na port (zapis tylko przez `--save-port`), ale zachowuje zapisaną wartość.

| opcja | znaczenie |
|---|---|
| `--port N` | port serwera; domyślnie `8765`: nasz dashboard tam jest używany ponownie, a port zajęty przez inny program → wolny port + jedna linia o tym. Jawne `--port N`: zajęty przez inny program → błąd i kod ≠ 0; nasz dashboard jest używany ponownie; `--port 0` = dowolny wolny port |
| `--save-port` | tylko z `--port N`: zapisuje N jako domyślny port (klucz `dashboard_port` w pliku ustawień, `~/.claude/claude-token-report.json` lub `CLAUDE_TOKEN_REPORT_CONFIG`) i uruchamia. Bez `--port` błąd |
| `--no-browser` | nie otwieraj przeglądarki, tylko wypisz adres |
| `--days N` | wczytaj tylko ostatnie N dni kalendarzowych, licząc dziś (domyślnie cała historia); `N ≤ 0` → błąd |
| `--dir KATALOG` | katalog transkryptów (domyślnie `~/.claude/projects`); brak katalogu → ten sam komunikat co w raporcie |
| `--private` | ukryj nazwy projektów, serwerów MCP (`mcp-N`) i treść próśb |
| `--session ID\|current` | od razu otwórz sesję (patrz wyżej) |
| `-l pl\|en` | język domyślny interfejsu (domyślnie `en`), gdy przeglądarka nie wybrała innego przełącznikiem PL/EN w nagłówku (ciasteczko `ctr-lang`); komunikaty w konsoli serwera zawsze w tym języku |

## Bezpieczeństwo

Transkrypty zawierają treść rozmów, więc serwer słucha **wyłącznie na `127.0.0.1`** i nie ma opcji nasłuchu
na innym adresie. Każda odpowiedź ma nagłówki `Cache-Control: no-store` i `X-Content-Type-Options: nosniff`.
Pliki strony są serwowane tylko z białej listy nazw (`ASSET_TYPES` w `server.py`), więc żadna ścieżka
(np. `/assets/../cli.py`) nie wyjdzie poza katalog strony — wszystko spoza listy to 404. Narzędzie niczego
nie wysyła i nie zużywa tokenów; strona nie ładuje nic z zewnętrznych domen.

Tryb `--private` ukrywa nazwy projektów, plików, skilli i agentów, treść próśb oraz nazwy serwerów MCP
(`/api/tools` i oś czasu sesji pokazują `MCP mcp-1: <narzędzie>`, klucz `mcp__mcp-1__<narzędzie>`; aktywności
w Przeglądzie i w raporcie terminalowym, także `--daily` — `mcp:mcp-1`, przez `Namer.activity()`; numeracja
w kolejności pojawiania się, wspólna dla wszystkich miejsc). Typy wbudowanych subagentów zostają jawne.

Serwer odpowiada tylko na żądania z nagłówkiem `Host` równym `127.0.0.1:<port>` albo `localhost:<port>`;
inny `Host` dostaje 403. Chroni to przed DNS rebinding (obca strona, której domena wskazuje na 127.0.0.1,
nie odczyta danych z API).

## Endpointy

| ścieżka | odpowiedź |
|---|---|
| `GET /` (i `/index.html`) | strona dashboardu; serwer wstawia w szablon język żądania (`{{lang}}`) i tekst ładowania (`{{loading}}`) |
| `GET /assets/<plik>` | pliki strony z białej listy |
| `GET /api/ping` | `{"ok": true, "version": "<wersja>"}` |
| `GET /api/meta` | dane o wczytaniu i wartości filtrów (bez parametrów) |
| `GET /api/overview?…` | przegląd zużycia |
| `GET /api/cache?…` | trafienie cache, przebudowy, TTL, ponowne odczyty, stały narzut |
| `GET /api/context?…` | zużycie wg długości kontekstu, długie rozmowy, wzrost kosztu |
| `GET /api/tools?…` | użycie narzędzi i największe pojedyncze wyniki (sekcja „Narzędzia”) |
| `GET /api/definition?kind=…&name=…` | cała treść jednego skilla albo agenta, na żądanie (sekcja „Agenci i skille”) |
| `GET /api/agents?…` | subagenci (typy, uruchomienia) i skille (użycia, koszt treści) (sekcja „Agenci i skille”) |
| `GET /api/habits?…` | karta oceny nawyków i wynik ogólny (sekcja „Karta nawyków”) |
| `GET /api/sessions?…` | lista sesji z filtrami, wyszukiwaniem, sortowaniem i stronicowaniem (sekcja „Sesje”) |
| `GET /api/session/<id>` | jedna sesja: szczegóły, oś czasu, narzędzia, karta nawyków; 404 bez dopasowania (sekcja „Sesje”) |
| `GET /api/trends?…` | karta nawyków tydzień po tygodniu i porównanie ostatnich tygodni z wcześniejszymi (sekcja „Trend”) |
| `GET /api/work?…[&split=RRRR-MM-DD]` | praca wykonana za tokeny: sumy, seria w czasie, porównanie przed / po (sekcja „Efektywność”) |
| `POST /api/reload` | wczytuje transkrypty od nowa, zwraca to co `/api/meta` |

## API

Kod: `token_report/dashboard/api.py`. Liczby pochodzą z `aggregate()` (`stats.py`) — tej samej funkcji co
w raportach; API niczego nie liczy po swojemu, tylko zamienia `Stats` na typy JSON (`*_json(stats)`).

**Fragment a cała rozmowa.** Liczby fragmentu (filtr dat, modelu lub projektu, `calls=a-b` sesji) liczą
odbudowy cache i późniejsze odczyty wyników z kontekstu całej rozmowy: `load()` zapisuje w każdym wywołaniu
poprzednie i następne wywołanie tego samego pliku (`Call.prev`, `Call.next`), liczbę późniejszych wywołań do
najbliższego `/compact` (`Call.later`) i czas życia cache z ostatniego zapisu przed nim (`Call.ttl_before`).
`stats.iter_rebuilds()` i `waste.iter_tool_results()` biorą je stamtąd, więc odbudowa w pierwszym wywołaniu
fragmentu (np. po zmianie modelu przy filtrze `model=`) jest widoczna, a wynik czytany po końcu filtra `to=`
kosztuje tyle samo co bez filtra. Pierwsze wywołanie wczytanego okna (`--days`) nie ma poprzednika.

**Wczytanie i cache.** `DataStore(root, days, private)` przy starcie serwera wczytuje transkrypty raz
(`load()`; przy `--days N` od północy N−1 dni temu) i trzyma w pamięci wywołania, metadane sesji, jeden
`Namer` i czas wczytania. Nazwę projektu każdej sesji ustala raz, w kolejności czasu, więc przy `--private`
`project-1` oznacza ten sam projekt we wszystkich odpowiedziach. Wynik `aggregate()` (z `hotspots=True`)
jest cache'owany w słowniku kluczowanym filtrami (`Filters`) aż do `POST /api/reload`. Dostęp z wątków
serwera chroni `threading.RLock`; liczenie `aggregate()` i statystyk narzędzi (`DataStore.tools(f)`,
i karty nawyków (`DataStore.habits(f)`) — osobne cache z tym samym kluczem — też odbywa się pod blokadą (współdzielony `Namer` nie jest bezpieczny
wątkowo). Blokada jest re-entrant, bo builder endpointu działa pod nią i może wołać `tools()`.
Gotowe wyniki zawierają teksty, więc każdy język ma własny zestaw pamięci podręcznej (`DataStore._cache(name)`
→ `_caches[lang][name]`; `_stats`, `_tools`, `_habits`, `_session_rows`, `_session_json`, `_trends`, `_series`,
`_work` to właściwości zwracające słownik języka bieżącego wątku; karty skończonych tygodni `_weeks_by_lang`
przetrwają `reload()`).

**Język żądania.** Każde żądanie (`GET`, `HEAD`, `POST`) serwer obsługuje w `i18n.use_lang(lang)`: `lang` to
wartość ciasteczka `ctr-lang` (`pl`/`en`, parsowane `http.cookies.SimpleCookie`), a przy braku, nieznanej
wartości albo zepsutym nagłówku `Cookie` — język z `-l`. `use_lang()` ustawia język tylko w bieżącym wątku
(`threading.local`); `get_lang()`, `L()`, `plural()`, `weekday()` czytają najpierw język wątku, potem domyślny
z `set_lang()`. Dzięki temu równoległe żądania w różnych językach się nie mieszają, a teksty błędów
(`FilterError`, 404 sesji) też są w języku żądania.

**Filtry** (query string endpointów `overview`, `cache`, `context`, `tools`, `habits`; wszystkie opcjonalne, pusta wartość =
brak filtra):

| parametr | znaczenie |
|---|---|
| `from`, `to` | dni kalendarzowe `RRRR-MM-DD` w czasie lokalnym, oba końce włącznie |
| `project` | nazwa wyświetlana projektu z `/api/meta` (`projects[].key`; przy `--private` `project-N`) |
| `model` | identyfikator modelu z `/api/meta` (`models[].key`) |

Błąd → `400 {"error": "<komunikat w języku interfejsu>"}`: zła data, `from` po `to`, nieznany projekt
lub model, parametr podany dwa razy, nieznany parametr (także dowolny parametr w `/api/meta`).
Nieznana ścieżka `/api/…` → 404.

**Kształt odpowiedzi** (skrótowo; liczby ważone zaokrąglone do 0,1, udziały `share`/`pct` w % do 0,01,
daty ISO). Pozycje list mają klucz techniczny obok nazwy wyświetlanej (`{"key": "bash_git", "name": "git"}`),
żeby strona mogła po nich filtrować. Każda odpowiedź z filtrami ma też `filters` (zastosowane wartości)
i `empty` (`true`, gdy filtr nie objął żadnego wywołania — liczby są wtedy zerami, nie błędem).

- `/api/meta`: `version`, `lang` (język żądania), `private`, `days`, `loaded_at`, `n_calls`, `range {from, to}`,
  `projects [{key, name, calls}]`, `models [{key, name, calls}]` (malejąco wg liczby wywołań),
  `help {klucz: tekst}` (teksty pomocy „?” z `tooltips.py` w języku interfejsu).
- `/api/overview`: `summary` (`calls`, `weighted`, `raw`, `sessions`, `subagents`, `turns`, `cache_hit`, `cache_write_share` (% zużycia ważonego z zapisów do cache),
  `first_day`, `last_day`, `active_days`); `tokens [{key, name, tokens, weighted, share}]` dla
  `TOKEN_TYPES`; `timeline {kind: day|week, periods [{key: data poniedziałku/dnia, label, weighted, raw,
  calls, weighted_by_type}]}` (`kind` wg `timeline_kind()`); `activities`, `models`, `projects`
  `[{key, name, weighted, raw, calls, share}]` malejąco (`models` także z `weight` — waga modelu
  z `pricing.model_weight()` — oraz `weight_long` i `long_from`: waga powyżej progu długiego promptu i ten próg w tokenach
  z `pricing.long_prompt_weight()`, dla haiku-5-5 0,1 i 100000, dla pozostałych `null`); `unknown_models` (modele spoza cennika liczone z wagą Opus 5); `approx_models` (modele dopasowane tylko do ogólnego wzorca `opus-4` / `sonnet` / `haiku` — cena przybliżona; to samo pole mają też `/api/cache` i `/api/context`, a widoki Modele, Cache i Kontekst pokazują notkę); `sides`
  (`main`/`sub`, z `avg_context`); `agent_types` (z `avg_context`).
- `/api/cache`: `cache_hit`, `cache_write_share`, `tokens` (surowe wg rodzaju), `rebuilds {count, waste, waste_pct,
  avoidable_pct (% tokenów ważonych do uniknięcia: przerwy w głównej rozmowie i zmiany modelu, jak koszt karty nawyku `cache`),
  by_cause [{key, name, count, waste}], by_gap [{key: "within"|"past", name, count}], top [{waste, time, session, project,
  subagent, context, gap_minutes, cause, cause_name}], sessions}`, `ttl_sessions {main: {5m, 1h, mixed}, sub: {5m, 1h, mixed}}`,
  `rereads {reads, repeats, pct, files [{name, count}]}` (10 plików), `overhead {tokens, weighted, pct}`.
- `/api/context`: `by_context [{key, calls, weighted, raw, reading, avg_weighted, share}]` dla
  `CTX_BUCKETS`; `long_buckets_weighted`, `long_buckets_pct` (kubełki 200k+, wszystkie wywołania), `long_buckets_sub_pct` (część z nich od subagentów, % `long_buckets_weighted`); `long_context {threshold,
  calls, weighted, pct, sessions, uncompacted_sessions}`; `ctx_growth` (`null` przy za małej liczbie
  wywołań, inaczej `{bucket, avg_weighted, base_avg_weighted, ratio}`); `few_calls` (`FEW_CALLS` — kubełki
  z mniejszą liczbą wywołań strona oznacza „mało danych”); `long_sessions` — do 15 sesji, których główna
  rozmowa doszła do `LONG_CONTEXT`, malejąco wg `long_weighted`: `{session, project, topic, long_calls,
  long_weighted, long_raw, weighted, raw, max_context, compactions}` (`long_raw` — surowe tokeny tych samych
  długich wywołań, `SessionStats.long_raw`; `raw` — całej sesji) (`topic` = pierwsza prośba, 120 znaków; pusty przy
  `--private`).
- `/api/tools` i `/api/habits` — sekcje „Narzędzia” i „Karta nawyków” niżej.

**Serie w czasie (`series`).** `/api/overview`, `/api/cache`, `/api/context`, `/api/tools` i `/api/sessions`
mają pole `series` — miary swojej kategorii w kolejnych dniach albo tygodniach. Oś (`Axis` w `api.py`) jest ta sama
co `timeline` Przeglądu: `timeline_kind()` (dni; tygodnie, gdy okres ma ponad `MAX_TIMELINE_DAYS` = 31 dni
z danymi), kubełki tylko dla dni / tygodni z wywołaniami, wywołanie trafia do swojego lokalnego dnia albo
poniedziałku tygodnia. Wspólne klucze: `kind`, `keys` (data dnia / poniedziałku, ISO), `labels` (jak w `timeline`);
każda lista ma tyle punktów, ile `keys`. `null` = brak danych w kubełku. Seria liczona raz na filtr
(`DataStore.series(name, f, build)`, cache do `reload()`).

| endpoint | pola `series` |
|---|---|
| `overview` | `models`, `projects` — `[{key, name, values}]`: tokeny ważone `TOP_SERIES` (5) największych modeli / projektów za okres, reszta jako `{key: "", name: "inne"}`; suma serii = `summary.weighted` |
| `cache` | `hit` (trafienie cache % kontekstu kubełka, `cache_hit()`), `rebuilds` (liczba przebudów), `waste` (nadmiar z `iter_rebuilds()`; suma = `rebuilds.waste`), `waste_pct` (% tokenów ważonych kubełka) |
| `context` | `avg_context`, `max_context` (kontekst głównej rozmowy — bez subagentów), `avg_weighted` (średni koszt wywołania, wszystkie wywołania) |
| `tools` | `tools` — tokeny ważone 5 narzędzi o największym `weighted` + „inne” (podział jak w `tool_usage()`, wspólny generator `iter_tool_shares()`; suma = `totals.weighted`); `result_tokens` (szacowane tokeny wyników; suma = `totals.tokens`) |
| `sessions` | `sessions` (sesje rozpoczęte w kubełku — wg pierwszego wywołania w filtrze), `median_weighted` (mediana tokenów ważonych tych sesji), `median_raw` (mediana tokenów surowych), `median_ratio` (mediana stosunku ważone/surowe liczonego dla każdej sesji osobno, ułamek np. 0.1166; sesje bez surowych tokenów pomijane); liczone z całej listy okresu, bez wyszukiwania `q` i stronicowania |
| `agents` | `agents` (tokeny 5 największych typów + „inne”), `skills` (liczba użyć 5 najczęstszych skilli + „inne”) |

Serie tokenów ważonych mają obok surowe: `raw` w pozycjach `[{key, name, values}]`, `raw_by_type` w `timeline`, `avg_raw` (kontekst),
`rewritten` (cache: tokeny zapisane od nowa).

Nawyki nie mają `series`: wykres wyniku w czasie bierze `weeks[].score` z `/api/trends` (zawsze tygodnie).

**Prywatność.** Przy `--private` nazwy projektów, plików i typów subagentów idą przez `Namer`; w `top`
przebudów jest tylko id sesji i nazwa projektu z `Namer` (nigdy katalog projektu z `file_key`), a treść
próśb nie trafia do żadnego endpointu.

**Dodanie endpointu:** funkcja `<nazwa>_json(stats, store, f)` (`f` — zastosowane `Filters`) w `api.py` i wpis w `_ENDPOINTS`; serwer
obsłuży `GET /api/<nazwa>` z filtrami automatycznie (`ENDPOINTS`).

## Narzędzia

Kod: `token_report/tools_usage.py` — `tool_usage(calls, namer)`, `top_results(calls, n, namer)`,
`describe_input()`; endpoint `GET /api/tools?…` (filtry jak wyżej).

Wiersz na narzędzie (`tools [...]`, malejąco wg kosztu wyniku):

| pole | znaczenie |
|---|---|
| `key`, `name` | nazwa z transkryptu i wyświetlana; narzędzia MCP osobno dla każdej pary serwer + narzędzie (`mcp__github__get_pr` → „MCP github: get_pr”, `server: "github"`); `Agent` i `Task` to osobne wiersze |
| `activity`, `activity_name` | czynność z `classify_tool()` (dla Bash — z pierwszego użycia), do powiązania z widokiem czynności |
| `uses` | liczba użyć (każde `tool_use` w odpowiedzi modelu) |
| `sessions` | w ilu sesjach (główna rozmowa + jej subagenci = jedna sesja) |
| `results` | użycia ze znanym rozmiarem wyniku; brak wyniku w transkrypcie (np. przerwane) nie wlicza się do rozmiarów ani kosztu wyniku |
| `tokens`, `median`, `max` | suma, mediana i maksimum szacowanych tokenów wyników (`znaki wyniku / 2,1`) |
| `weighted`, `share` | udział narzędzia w tokenach ważonych wywołań, które go użyły — waga wywołania dzielona po równo między jego narzędzia (ten sam podział co czynności, `call_activities()`); `share` w % wszystkich tokenów ważonych w filtrze |

Udział (`share`) to zużycie wywołań z danym narzędziem, nie koszt samego narzędzia (widok: „Zużycie wywołań z danym narzędziem”).
Wywołania bez narzędzi (odpowiedź tekstowa) nie mają wiersza; donut pokazuje je jako „bez narzędzi (odpowiedź tekstowa)” =
`total_weighted` − suma wierszy, a pierścień jest pełny (`total`). `sub_share` w odpowiedzi to udział subagentów w zużyciu
(jak `sides` w Przeglądzie): praca subagentów jest rozliczona na ich własne narzędzia, więc wiersz „Agent” nie oddaje jej
kosztu — podpowiedź sekcji podaje łączny udział. Domyślne sortowanie tabeli: koszt wyniku; karta „Koszt wyników” jest
oznaczona jako szacunek („≈”).
| `result_cost` | koszt wyniku (niżej) |
| `details [{name, uses}]` | `Skill`: który skill; `Agent`/`Task`: typ subagenta (przy `--private` przez `Namer`) |

`totals {uses, results, tokens, result_cost, weighted, share}` sumuje wiersze.

**Koszt wyniku.** Wynik narzędzia zostaje w rozmowie: zapisuje go do cache następne wywołanie tego samego pliku
rozmowy, a każde kolejne czyta go ponownie (do `/compact` model widzi go dalej). Szacunek w tokenach ważonych:
`tokeny × (cena wejścia × waga zapisu + cena odczytu cache × (later − 1)) / REF_PRICE`, gdzie `later` to liczba
późniejszych wywołań w pliku, a waga zapisu to `W_WRITE_1H` (2,0), gdy następne wywołanie zapisuje cache 1 h,
inaczej `W_WRITE_5M` (1,25). Ceny są modelu następnego (zapisującego) wywołania przy długości jego promptu
(`price_for(model, context)`, np. wyższa cena haiku-5-5 powyżej 100k). Bez następnego wywołania (`later = 0`,
wynik w ostatnim wywołaniu albo tuż przed `/compact`) koszt wynosi 0. Dla `Call` zbudowanego ręcznie (bez
`Call.next`/`Call.later`) zapis to 5 min po cenie modelu samego wywołania bez progu. To ta sama funkcja (`waste.result_weight()`, iteracja `waste.iter_tool_results()`), której
używa analiza szumu poleceń Bash (`--bash`); dla Bash różnica jest tylko taka, że `--bash` liczy koszt wyłącznie
długich wyników bez ograniczenia wyjścia, a `/api/tools` — wszystkich. Liczba późniejszych wywołań
(`Call.later`) kończy się na najbliższym `/compact` tego pliku i liczy też wywołania spoza filtra.

Dalej `total_weighted` (tokeny ważone filtra, mianownik udziałów na stronie), `bash` i `skills` — te same dane
co sekcje `--bash` i `--skills` raportu (`stats.waste`):
- `bash {results, tokens, noisy_tokens, noisy_weighted, noisy_pct, families [{name, runs, noisy, unlimited,
  tokens, weighted, biggest, advice, example}], note}` — `advice` z `waste.advice()`, `example` (największe
  polecenie bez ograniczenia, 160 znaków) jest puste przy `--private`, `note` = `waste.bash_note()`;
- `skills {conversations, available, listing_tokens, unused_count, unused_tokens, used [{name, uses, tokens}],
  unused [{name, named_in, tokens}], note}` — nazwy przez `Namer.skill` (`skill-N` przy `--private`),
  `note` = `waste.skills_note()`.

**Największe wyniki** (`top`, 20 pozycji): `{tool, name, session, project, subagent, time, tokens,
result_cost, input, hidden}`. `input` to krótki opis wejścia: ścieżka pliku (z `~` zamiast katalogu
domowego), wzorzec Grep/Glob ze ścieżką, polecenie, URL lub zapytanie — jednolinijkowo, obcięte do 120 znaków.
Przy `--private` z wejścia zostaje tylko zanonimizowana nazwa pliku (`file-N.ext`), nazwa skilla
(`skill-N`) i typ subagenta; polecenia, wzorce, URL-e i opisy zadań są ukryte (`input: ""`, `hidden: true`).

## Agenci i skille

Kod: `token_report/agents_usage.py` — `agent_runs(calls, namer)`, `skill_usage(calls, sessions, namer, span, runs)`; endpoint
`GET /api/agents?…` (filtry jak wyżej, wynik w cache `DataStore.agents(f)`).

- `types [{name, runs, sessions, calls, calls_per_run, avg_context, models, weighted, raw, share, per_run, per_run_raw, max_run, skills}]` —
  jeden wiersz na typ subagenta; suma wierszy = `sub` (zużycie wszystkich subagentów).
- `runs [...]` — jedno uruchomienie = jeden plik transkryptu subagenta; od najdroższego, najwyżej `TOP_AGENT_RUNS` (1000), `n_runs` to
  pełna liczba.
- `sides` — główna rozmowa i subagenci (jak w Przeglądzie).
- `skills {…pola listy skilli jak w /api/tools, rows, uses, used_count, contexts, weighted, raw, share}` oraz te same trzy sumy z
  przedrostkiem `text_` (treść), `head_` (nagłówki), `idle_` (nagłówki nieużytych skilli). `rows` ma każdy skill użyty lub obecny na
  liście: `weighted`/`raw`/`share` = treść + nagłówek, części w `text_*` i `head_*`, `loaded_by [{name, uses}]` (`""` = główna rozmowa),
  `agents`, `agent_runs`, `agents_weighted`, `agents_raw`, `contexts` (ile rozmów i subagentów dostało nagłówek), `in_sessions` (do
  `TOP_SKILL_SESSIONS`; `share` liczony od zużycia sesji). `/api/session/<id>` ma to samo w `skills`, dla jednej sesji.

**Użycie skilla** to wywołanie narzędzia `Skill`, wpisane `/nazwa` albo skill wczytany z definicji subagenta. **Koszt skilla** to
nagłówek i treść. **Nagłówek** (linia na liście skilli, rekord `skill_listing`) trafia do każdej głównej rozmowy i każdego subagenta z
dostępem do skilli, także bez użycia, i ponownie po `/compact`. **Treść** dochodzi przy użyciu (rekord „Base directory for this skill:”): następne wywołanie zapisuje ją do cache, a każde kolejne czyta aż do
`/compact` — metoda jak przy wyniku narzędzia. Praca wykonana po wczytaniu skilla nie jest jego kosztem. Przy `--private` zadania
są puste, a typy własnych agentów i skille mają nazwy zastępcze.

**Opisy** (`description` w `types` i `skills.rows`) to ostatni tekst, jaki dostał Claude: z `skill_listing` i `agent_listing_delta`,
najpierw z sesji objętych filtrem. Bez wpisu w transkryptach i przy `--private` pole jest puste.

**Cała treść** (`token_report/definitions.py`, `GET /api/definition?kind=skill|agent&name=…`) jest czytana dopiero po kliknięciu. Użyty
skill: tekst ostatniego wczytania z transkryptu (`source: "transcript"`, `time`). Nieużyty skill i agent: plik (`source: "file"`,
`path`) projektu, w którym był na liście, użytkownika albo zainstalowanej wtyczki. `text: null`, gdy pliku nie ma (wbudowane).
Serwer szuka tylko nazw obecnych w transkryptach; nieznana nazwa i tryb `--private` dają 404.

**Agenci uruchomieni przy skillu**: skill wczytano w rozmowie, która uruchomiła agenta (`toolUseId`), po ostatniej prośbie użytkownika i
ostatnim `/compact` przed uruchomieniem. Przy dwóch wczytanych skillach agent liczy się przy obu, więc tych liczb się nie sumuje; nie są
częścią kosztu skilla. Karta „Skille” w Nawykach podaje mniejszy koszt: liczy tylko ponowne czytanie opisów w głównych rozmowach.

## Karta nawyków

Kod: `token_report/habits.py` — `habits(stats, calls, sessions=None, namer=None, hotspots=True, min_sample=True)` zwraca
listę `Habit` w kolejności `AREA_KEYS`, `habit_score(habits)` → `HabitScore(score, counts, do_first)`,
`habits_json(habits, total)`; endpoint `GET /api/habits?…` (filtry jak wyżej, wynik cache'owany w
`DataStore.habits(f)`). `stats` to `aggregate()` tych samych wywołań. Ta sama funkcja liczy kartę dla jednej
sesji (wywołania sesji) i dla tygodnia (`aggregate(..., hotspots=False)` i `habits(..., hotspots=False)`:
obszary z `NEEDS_HOTSPOTS` — szum Bash, skille, mapa projektu — mają wtedy `na`). Karta jednej sesji
(`DataStore.session`) woła `habits(..., min_sample=False)`.

**Minimalna próbka** (`MIN_SAMPLE` w `habits.py`: obszar → ((jednostka, liczba), …), wszystkie wymagane,
sprawdzane po kolei; stałe `MIN_CONVERSATIONS` = 3, `MIN_RESULTS` = 20; heurystyka, jak progi ocen). Udział kosztu
jest dokładny przy każdej liczbie wywołań, ale z jednej długiej rozmowy albo kilku wyników narzędzi nie widać
nawyku (np. dzień z 77 wywołaniami, w którym „długi kontekst: źle 22%” pochodzi z jednej rozmowy). Dlatego każdy
obszar ma minimum liczone w jednostkach, z których naprawdę wynika jego ocena (`sample_of()`):

| obszar (`key`) | jednostka i minimum | dlaczego |
|---|---|---|
| `cache`, `long_context`, `model`, `explore`, `output`, `overhead`, `subagents`, `project_map` | ≥ 3 rozmowy główne z wywołaniami w zakresie (`CONVERSATIONS`: różne `session_key` wywołań nie-subagentów) | ocena zależy od przebiegu rozmów (przerwy, długość, model, szukanie, początek rozmowy); przerwa czy długi kontekst w jednej rozmowie to nie nawyk; „szukał w kilku rozmowach” wymaga kilku rozmów |
| `skills` | ≥ 3 rozmowy z listą skilli (`SKILL_CONVERSATIONS`: `Skills.conversations`) | koszt liczony z listy skilli każdej rozmowy |
| `bash_noise` | ≥ 3 rozmowy główne i ≥ 20 wyników poleceń Bash o znanym rozmiarze (`BASH_RESULTS`: `Waste.bash_results`) | ocena składa się z pojedynczych wyników, a koszt wyniku rośnie z tym, jak długo zostaje w swojej rozmowie — więc i tak decyduje jedna rozmowa, gdy jest tylko jedna |
| `big_results` | ≥ 3 rozmowy główne i ≥ 20 wyników narzędzi innych niż Bash o znanym rozmiarze (`TOOL_RESULTS`) | j.w. |
| `rereads` | ≥ 3 rozmowy główne i ≥ 20 odczytów plików (`FILE_READS`: `Rereads.reads`; `REREAD_MIN_READS`, ten sam próg co wskazówka terminalowa) | j.w. |

Dla cache wybrano rozmowy, nie liczbę przebudów/przerw: zero przebudów to też informacja („cache nie wygasł”),
a liczby przerw stats nie trzymają. Poniżej minimum (`_below_sample()` w `habits()`, po policzeniu obszaru) obszar ma
`na`: `metric.value: null`, `cost_weighted: 0` (nie wchodzi do wyniku ani do „Zrób najpierw”), bez działań i
dowodów; `conclusion` = `sample_text()` dla pierwszej niespełnionej jednostki — „Za mało danych: 2 rozmowy
(potrzeba ≥ 3).” / „Not enough data: 2 conversations (needs ≥ 3).” (odmiana `i18n.plural`), `verdict` = to samo +
„Ocena z tak małej próbki byłaby przypadkowa…”. Obszar, który już ma `na` z własnego powodu (brak wywołań, brak
danych, nieliczony w tym widoku), zachowuje swój powód. Karta jednej sesji (`min_sample=False`) pomija minimum
rozmów (opisuje tę jedną rozmowę), obszar `skills` ma tam zawsze `na` („Oceniane dla okresu, nie dla jednej rozmowy…”), a minima wyników i odczytów obowiązują. Skutek: dzień z jedną rozmową nie ma
na Nawykach żadnej oceny ani wyniku — ocenę tej rozmowy daje strona sesji. Trend liczy karty tygodni tą samą
funkcją, więc tydzień ma te same statusy co Nawyki dla tych samych wywołań.

**Koszt nieużywanych skilli** (karta `skills`, odejmowany od „Stałego narzutu rozmowy”): `Skills.listings`
pamięta listę skilli każdej rozmowy; każde wywołanie główne płaci za nieużywane skille **swojej** rozmowy
(`min(1, tokeny / kontekst) × odczyt z cache`), nie za sumę list ze wszystkich rozmów. Teksty podają średnią
na rozmowę (`Skills.mean_unused_tokens()`). Tygodniowa karta Trendu liczy tanio samo użycie skilli
(`waste._skill_usage` w `trends.card_of`), więc „Stały narzut rozmowy” ma w Trendzie i w Nawykach ten sam
wynik dla tych samych danych.

**Habit** (pola JSON): `key`, `title`, `status` (`good` / `minor` / `warn` / `bad` / `na`) i `status_name` (PL „drobne”, EN „minor”), `conclusion` (jedno zdanie wniosku wg statusu, patrz niżej),
`metric {value, unit}` — **nagłówek karty = koszt obszaru jako % zużycia** (`unit: "%"`; `value: null` przy
`na`), `detail {value, unit, label}` — dawny wskaźnik obszaru pod nagłówkiem (np. 92% „nieużywanych skilli”,
60 000 „tokenów stałego początku rozmowy”; `null` dla `project_map`), `cost_rule` — jedno zdanie, jak
liczony jest koszt (PL/EN, ze stałymi z kodu), `thresholds {minor, good, bad, unit, higher_is_better, rating}`
(dla obszarów z kosztem: `minor` = 0,1, `good` = 2, `bad` = 5, `unit` `%`, `higher_is_better` false, `rating` `"cost"`),
`cost_weighted` i `cost_pct` (% tokenów ważonych w filtrze; `metric.value` równa się `cost_pct`), `why`
(dlaczego to ważne), `verdict` (co widać w danych; przy `na` — dlaczego brak oceny), `actions` (konkretne
kroki), `evidence` (`{"view": "cache"|"context"|"tools"|"overview"}`, przy narzędziach też `"tool"`, albo
`{"view": "session", "session": "<id>"}` — do 3 sesji).

**Statusy.** Status obszaru wynika z jego **kosztu** (`cost_weighted`) jako % całego zużycia w filtrze
(`cost_pct`): `good` poniżej `MINOR_MIN_PCT` = 0,1%, `minor` („drobne”) od 0,1% do 2%, `warn` od 2% do 5% włącznie,
`bad` powyżej `COST_BAD_PCT` = 5% (stałe w `habits.py`; `COST_GOOD_PCT` = 2% to dolna granica `warn`). Koszty są
nadwyżką ponad normę, więc koszt > 0 znaczy, że nawyk nie jest idealny: `good` oznacza „koszt pomijalny”, a `minor` —
„nawyk do poprawy, ale tani” (np. 77% nieużywanych skilli przy 0,2% zużycia). Ten sam koszt jest nagłówkiem karty i punktem na wykresie w
Trendzie (koszt % tygodnia, niżej = lepiej, linia „dobrze” przy 2%). Wyjątek: `project_map` — jego koszt
jest zawsze 0 (nie da się policzyć), więc `metric` to liczba (`unit: "count"`), a status wynika z dawnej reguły,
co najwyżej `minor` (gdzie dawniej było `warn`; `thresholds.rating = "ratio"`). `na` dostaje obszar
bez wywołań, bez danych dla niego albo poniżej minimalnej próbki (wyżej) — nigdy `good`. Przy mniej niż `FEW_CALLS`
(30) wywołaniach JSON ma `few: true` (oraz `calls`, `few_calls`); pokazuje to tylko karta sesji („Wnioski dla tej
sesji”: komunikat `s_hints_uncertain`, a wnioski `warn`/`bad` mówią „mała próbka (N wywołań), ocena orientacyjna”),
bo tam minimum rozmów nie obowiązuje. Karta zakresu (Nawyki, Przegląd, Trend) opiera się na `MIN_SAMPLE` i nie
dubluje tego ostrzeżenia.

**Wniosek** (`conclusion`): jedno zdanie wg statusu (PL/EN), z % kosztu: `good` „W porządku: nic tu nie trzeba
zmieniać.”; `minor` „Do drobnej poprawy: … kosztuje tylko X% zużycia. Popraw przy okazji, nie w pierwszej kolejności.”
(dla `project_map` bez kosztu: „kosztu nie da się policzyć, ale uzupełnienie mapy projektu oszczędzi Claude'owi
szukania”); `warn` „Do poprawy: kosztuje X% zużycia (od 2% warto się tym zająć).”; `bad` „Źle: kosztuje X% zużycia.
To jedno z miejsc, gdzie tracisz najwięcej; zacznij od tego.”; `na` — pusty (werdykt już mówi dlaczego). Karta i
„Wnioski dla tej sesji” pokazują go pod tytułem, przed werdyktem; działania (`actions`) widać dla `minor`, `warn` i
`bad`, nie dla `good`.

**Koszt liczy tylko to, co da się zaoszczędzić**, w tokenach ważonych. Ponowne czytanie wyniku, który zostaje
w rozmowie, liczy `waste.result_weight` po cenach modelu (zapis 5 min × cena wejścia + cena odczytu z cache ×
liczba późniejszych wywołań) i kończy się na najbliższym `/compact` (`waste.iter_tool_results(calls, sessions)`:
dotyczy szumu Bash, kosztu Read dla ponownych odczytów i dużych wyników).

| obszar (`key`) | jak liczony koszt (`cost_rule`) | wskaźnik (`detail`) | działania |
|---|---|---|---|
| wygasły cache (`cache`) | koszt tylko odbudów, których dało się uniknąć: przyczyny `expired` (przerwa w głównej rozmowie) i `model`; odbudowy po `/compact`, w subagentach (`expired_sub`), po czekaniu na zadanie w tle (`bg_wait`) i `other` opisane w werdykcie osobno, bez kosztu; to samo liczy wskazówka terminalowa (próg 3%) | liczba tych odbudów | `/compact` przed przerwą (odczyt z cache kosztuje 2,5–10% zwykłego wejścia, zależnie od modelu); po przerwie kosztuje tyle co pierwsza wiadomość bez niego, ale kolejne są tańsze; bez potrzeby ciągłości `/clear` z podsumowaniem; werdykt podaje też liczbę kompaktowań przed i po przerwie; wg przyczyny o największym koszcie: nie zmieniaj `/model` w środku rozmowy, kompaktuj na końcu etapu, wróć przed 5 min |
| długie rozmowy (`long_context`) | dla wywołań głównej rozmowy z kontekstem ≥ `LONG_CONTEXT` (200k, ten sam próg co kubełki 200k+ widoku Kontekst): `(kontekst − 200k) / kontekst` × wejściowa część ważonych tokenów wywołania (bez wyjścia) | % zużycia w takich wywołaniach | `/clear` przy nowym zadaniu, `/compact` z wskazówką (gdy są rozmowy 200k+ bez `/compact`) |
| szum Bash (`bash_noise`) | `waste.noisy_excess_weighted`: część nieograniczonych wyników Bash ponad `NOISY_TOKENS` (2k), z ponownym czytaniem do `/compact` | % zużycia w całych takich wynikach (`noisy_weighted`, jak w widoku Narzędzia) | rada dla najdroższej rodziny poleceń (`waste.advice()`), reguła w CLAUDE.md. Werdykt podaje obie liczby: całość i „z czego ponad próg” (koszt karty) |
| wybór modelu (`model`) | o ile mniej ważyłyby wywołania agentów (rozmowa lub przebieg subagenta), w których ≥ 80% (`SIMPLE_AGENT_SHARE`) to proste czynności (`SIMPLE_ACTIVITIES`), na modelu o wadze ≥ 0,8, gdyby szły na `CHEAP_MODEL` (`claude-sonnet-5-5`, Sonnet 5.5); część wywołania wg `call_activities`; mieszane rozmowy nie są oceniane; werdykt wskazuje typ agenta z największą oszczędnością (`saving_by_type`; główna rozmowa osobno, typ użytkownika przez `Namer`) i prosi o sprawdzenie, czy agent tylko pobiera dane, czy je ocenia | % zużycia prostych agentów na drogim modelu | `/model` do prostych zadań, tańszy model subagentów (`model:` w definicji agenta) |
| skille (`skills`) | ponowne czytanie opisów nieużywanych skilli (tokeny opisów, nie więcej niż kontekst) w każdym wywołaniu głównej rozmowy × waga odczytu z cache; nie zależy od narzutu | % nieużywanych skilli z listy | usuń/wyłącz nieużywane, poproś o skill wprost lub popraw jego opis |
| mapa projektu i CLAUDE.md (`project_map`) | brak kosztu (0); `metric` = liczba rzeczy szukanych w kilku rozmowach, których nie ma w CLAUDE.md (2 główne projekty); `good` bez takich rzeczy, `warn`, gdy są albo gdy często czytany plik ma ≥ 800 linii, `bad`, gdy plik instrukcji ma > 200 linii (`LONG_INSTRUCTIONS`) | — | mapa projektu (`--project-map`), `.claude/rules/` z `paths:`, podział dużego pliku |
| ponowne odczyty (`rereads`) | rzeczywisty koszt powtórzonych odczytów: suma `result_weight` wyników dokładnie tych Read, które `_find_rereads` uznał za powtórki (`Rereads.repeat_ids`), z ponownym czytaniem do `/compact`; ocena od 20 odczytów (`REREAD_MIN_READS`) | % odczytów fragmentów już w rozmowie | reguła w CLAUDE.md, Read z offset/limit |
| szukanie i czytanie (`explore`) | nadwyżka udziału `EXPLORE_KEYS` w głównej rozmowie (subagenci nie są liczeni) ponad 15% zużycia (`EXPLORE_GOOD_PCT`) | % zużycia na szukanie w głównej rozmowie | wskazuj pliki i funkcje, mapa w CLAUDE.md, subagent do szukania (rada o subagencie znika, gdy subagenci robią ≥ `SUB_GOOD_PCT` szukania) |
| długość odpowiedzi (`output`) | nadwyżka wyjścia ponad 100k (`OUTPUT_GOOD_TOKENS`) tokenów ważonych **na prośbę użytkownika** × liczba próśb | tokeny ważone wyjścia na prośbę (bezwzględnie, nie udział w zużyciu); zdanie o progu porównuje z nim **sumę** na prośbę i podaje udział subagentów; przy filtrze modelu obszar jest `na` (prośby nie da się przypisać jednemu modelowi) | zależnie od największej części wyjścia: niższy effort (myślenie), punktowe zmiany zamiast przepisywania plików, skrypty w plikach, wąskie zadania dla subagentów; reguła zwięzłych odpowiedzi tylko gdy widoczny tekst ≥ 15% i nie ma jej w `~/.claude/CLAUDE.md` ani w projektowym `CLAUDE.md` |
| stały narzut (`overhead`) | `overhead_weighted` × część ponad 25k (`OVERHEAD_GOOD_TOKENS`) **minus koszt skilli** (opisy nieużywanych skilli są częścią narzutu i mają osobną kartę; nie mniej niż 0; gdy `skills` ma `na`, nic się nie odejmuje) | `overhead_tokens`: mediana kontekstu pierwszego wywołania rozmów, które naprawdę zaczynają się w analizowanych wywołaniach (pierwsze wywołanie pliku w ogóle — `SessionMeta.first_calls` — i plik nie zaczyna się od podsumowania compact, `SessionMeta.continued`; gdy żadna rozmowa się nie zaczyna w zakresie, 0 i `na`) | wyłącz nieużywane MCP (`/mcp`), skróć CLAUDE.md |
| duże wyniki narzędzi (`big_results`) | dla wyników (poza Bash) ≥ `BIG_RESULT_TOKENS` (5k): koszt części ponad 5k, z ponownym czytaniem do `/compact` | liczba takich wyników | wg narzędzia: Read fragmentami, węższe zapytania MCP, krótkie podsumowanie subagenta, konkretne pytanie w WebFetch; `/compact` po pracy z dużymi wynikami |
| subagenci do szukania (`subagents`) | `(30% szukania − szukanie w subagentach) × 0,5` (`SUB_GOOD_PCT`, `SUB_SAVING`; połowa to założenie, zapisane w regule kosztu karty); 0, gdy szukanie to < 10% zużycia | % szukania wykonanego w subagentach | „użyj subagenta Explore, żeby znalazł…” |

Długość odpowiedzi — szczegóły. Wskaźnik (`detail`) = (tokeny ważone wyjścia wszystkich wywołań) / (prośby użytkownika: wpisane i skille wywołane przez `/nazwa`; komendy `/clear`, `/compact`, `/model`… nie są prośbami). Opis karty pokazuje podział na głównych rozmowę i subagentów oraz na części wyjścia: widoczny tekst (`Call.text_chars`), wejścia narzędzi (Write/Edit/MultiEdit/NotebookEdit, Bash, Agent, inne) liczone ze znaków przez `CHARS_PER_TOKEN` (2,1; przy przekroczeniu wyjścia skalowane w dół) oraz reszta = myślenie + narzut (szacunek; treść myślenia nie jest w transkryptach). Progi z danych (2026-10-19..11-21): tygodnie pełne 113k / 123k / 147k / 162k, dni z ≥ 8 prośbami (n = 33) mają kwartyle 47k / 71k / 107k; „dobrze” ≤ 100k ≈ górny kwartyl dni, „źle” > 150k = powyżej trzech z czterech pełnych tygodni. Typowy podział: widoczny tekst 4–9%, Write/Edit 15–24%, Bash 25–32%, myślenie i narzut ~40–47%; subagenci to ~2/3 wyjścia. Werdykt mówi osobno, czy główna rozmowa i czy subagenci przekraczają 100k na prośbę (status karty bez zmian), a zdanie „Widoczny tekst to tylko X% wyjścia…” jest w werdykcie, nie w radach; rada o effort zaczyna się od „Szacunkowo (myślenia nie ma w transkrypcie)…”. Jeśli `~/.claude/CLAUDE.md` (albo `$CLAUDE_CONFIG_DIR`) albo projektowy `CLAUDE.md` / `.claude/CLAUDE.md` katalogu `cwd` którejś sesji z zakresu zawiera już regułę o zwięzłych odpowiedziach (frazy o odpowiedziach: „zwięzł… odpowiedz…”, „krótk… odpowied…”, „odpowiadaj zwięźle/krótko”, „concise/short/brief answers/replies/responses”; goły „krótko” / „concise” nie wystarcza), karta to mówi zamiast ją proponować. Koszt = nadwyżka tego wskaźnika ponad 100k × liczba próśb.

**Szukanie: jedna definicja.** Wskazówka terminalowa i karta `explore` liczą tylko szukanie głównej rozmowy
(`Stats.by_activity` minus `Stats.by_activity_sub`, czynności subagentów). Wskazówka pokazuje się, gdy karta byłaby
co najmniej „do poprawy” (udział > `EXPLORE_GOOD_PCT` + `COST_GOOD_PCT`). Stałe `EXPLORE_GOOD_PCT`, `SUB_GOOD_PCT`,
`COST_GOOD_PCT` żyją w `tips.py` (`habits.py` je importuje).

**Założenia.** `SUB_SAVING = 0,5` zakłada, że szukanie w subagencie kosztuje około połowy tego samego w głównej
rozmowie. Koszt dużych wyników zakłada, że wynik zostaje w rozmowie do `/compact` albo końca pliku, więc to górne
oszacowanie. Przy szukaniu i odpowiedziach koszt to nadwyżka ponad próg „dobrze”, więc to raczej górna granica.
Progi porad w `tips.py` (`*_PCT`) nie wpływają na kartę.


**Wynik ogólny** (`score`, 0–100; `habit_score(items, total)`): `round(100 · e^(−S/τ))`, τ = `SCORE_TAU` = 25,
gdzie S to suma `cost_pct` (koszt `cost_weighted` w % `total`) ocenionych obszarów. Każdy 1 p.p. straty odbiera
ok. 4% wyniku (S = 22% → 41, S = 0 → 100); wynik nie spada do zera (zaokrąglony daje 0 dopiero przy S ok. 130%)
i jest monotoniczny: wzrost kosztu dowolnego obszaru nigdy go nie podnosi, także gdy zmienia się przy tym status.
Status obszaru nie wchodzi do wzoru, więc obszar oceniany bez kosztu (`project_map`, `thresholds.rating == "ratio"`)
nie wpływa na wynik. Obszary `na` się nie liczą; bez ocenionych obszarów `score: null`. Koszty kart częściowo się
pokrywają, więc S to miara do porównań, nie dokładna kwota straty. Pasy 40 / 75 (`scoreBand`: poniżej 40 źle, od 75
dobrze) bez zmian. Ten sam wzór liczy wynik tygodnia w Trendzie (`trends.card_of`, `total` = `stats.weighted`)
i wykres „Wynik nawyków w czasie” w widoku Nawyki; podpowiedzi „?” (`h_score_hint`, `ot_score_hint`,
`tr_score_hint`) podają wzór, „1 p.p. ≈ 4%” i przykład 22% → 41.

**Zrób najpierw** (`do_first`, do 3): obszary `bad` i `warn` o największym `cost_weighted` (przy równym koszcie
`bad` przed `warn`); gdy ich nie ma, do 3 obszarów `minor`: `{key, title, status, cost_weighted, cost_pct, action}` (`action` = pierwsze działanie).

Odpowiedź `/api/habits`: `score`, `statuses [{key, name, count}]` (kolejność `bad`, `warn`, `minor`, `good`, `na`),
`do_first`, `habits [...]` (z `detail` i `cost_rule`), `rated` (ile obszarów ocenionych) i `areas` (ile wszystkich),
`total_weighted`, `calls`, `few`, `few_calls`.

**Teksty.** Zdania porad wspólne z raportem są funkcjami w `tips.py` (`action_cache()`, `action_long_context()`,
`action_explore()`, `subagent_note()`, `action_model()`, `action_bash_rule()`, `action_unused_skills()`,
`action_named_skill()`, `action_project_map()`, `action_large_file()`, `action_long_instructions()`,
`action_output()`); `tips()` składa z nich te same teksty co wcześniej. Przy `--private` karta nie pokazuje
nazwy rodziny poleceń Bash, nazwy skilli idą przez `Namer`, nazwy plików ponownych odczytów — przez `Namer`
w `aggregate()`, a mapa projektu ma `na` (jak w raporcie).

## Ocena kompaktowań

Każde `/compact` (rekord `compact_boundary`, pola `compactMetadata`: `trigger`, `preTokens`, `postTokens`, `durationMs`; w starych transkryptach mogą brakować) jest oceniane względem cache (`stats.rate_compactions`):

- start wywołania streszczającego = czas rekordu − `durationMs` (bez niego: czas rekordu); przerwa = start − ostatnie wywołanie tego samego pliku;
- `warm` (przerwa ≤ czas życia cache poprzedniego wywołania, 5 min albo 1 h) — optymalnie: streszczenie czyta rozmowę po cenie odczytu z cache (2,5–10% wejścia, zależnie od modelu); `cold` — cache wygasł, rozmowa czytana po cenie zapisu (1,25× albo 2×); `unknown` — brak wcześniejszego wywołania;
- szacunek „drożej” dla `cold` = `preTokens` (bez tego kontekst poprzedniego wywołania) × (cena zapisu dla tego TTL − cena odczytu) modelu poprzedniego wywołania, w tokenach ważonych (`pricing.compact_cold_extra`). Samo wywołanie streszczające nie ma śladu w transkrypcie, więc szacunek jest osobno: nie wchodzi do żadnej sumy, kosztu karty ani oceny nawyków.

Gdzie widać: `/api/session/<id>` → `compactions[]` (`status`, `trigger`, `pre`, `post`, `gap_min`, `extra`); widok Sesja — panel „Kompaktowania a cache” i pomarańczowy znacznik na osi czasu dla `cold` (fioletowy dla pozostałych); `/api/cache` → `compact` (`warm`, `cold`, `unknown`, `extra`) — karta w widoku Cache; karta nawyku `cache` dopisuje do werdyktu liczby przed/po przerwie, a przy `cold` radę „kompaktuj przed przerwą”. Po przerwie `/compact` kosztuje tyle co pierwsza wiadomość bez niego, ale kolejne wiadomości czytają tylko krótkie streszczenie, więc opłaca się przy dalszej pracy; gdy ciągłość niepotrzebna, najtańszy jest `/clear`.

## Sesje

**`GET /api/sessions`** — `DataStore.sessions_list(query)`. Parametry: filtry (`from`, `to`, `project`, `model`)
oraz `sort` (`start`, `duration`, `active`, `calls`, `weighted` — domyślnie, `sub_pct`, `max_context`, `compactions`,
`rebuilds`, `rebuild_waste`, `prompts`, `project`, `topic`, `raw`, `ratio`), `dir` (`asc`/`desc`; domyślnie `desc`, dla
`project`/`topic` `asc`), `offset` (≥ 0), `limit` (1–500, domyślnie 50), `q` (wyszukiwanie: prefiks id sesji
albo fragment tematu bez rozróżniania wielkości liter; przy `--private` tylko id). Zła wartość → 400.
Sortowanie i stronicowanie robi serwer; remisy — nowsze sesje pierwsze. Odpowiedź: `{total, offset, limit,
sort, dir, q, searchable, total_weighted, rows, points, series, filters, empty}`; `points` — wszystkie sesje z
filtrów (bez stronicowania i wyszukiwania; tylko z tokenami ważonymi > 0) jako tablice `[session, start, weighted,
ratio, prompts, topic]` (wykres rozrzutu); wiersz: `{session, project, topic (≤ 160
znaków, "" przy --private), start, end, duration (min), active (min), continued, calls, weighted, raw, sub_pct,
max_context, compactions, prompts, rebuilds, rebuild_waste, ttl, ttl_sub ("5m"/"1h"/"mixed"/null; główna rozmowa / subagenci)}`. Liczby dotyczą wywołań
sesji w filtrach (`aggregate()` → `by_session`, `rebuilds.by_session`); kompaktowania i prośby — całej sesji
(z `SessionMeta`); `prompts` liczy prośby (`REQUEST_KINDS`: także skill wywołany przez `/nazwa`). Wiersze są cache'owane na zestaw filtrów do `reload`.

- `start` — prawdziwy początek sesji: najwcześniejsze z `SessionMeta.first_calls` (pierwsze wywołania głównej
  rozmowy, zapisywane także poza oknem wczytania), inaczej pierwsze wywołanie sesji w magazynie; nie późniejsze niż
  pierwsze wywołanie w filtrach. `continued: true`, gdy ten początek jest przed `from` — tabela pokazuje przy starcie
  znacznik „kontynuacja” / „continued”. `end` — ostatnie wywołanie w filtrach.
- `duration` — **rozpiętość**: od pierwszego do ostatniego wywołania sesji w filtrach, razem z przerwami (kolumna
  „rozpiętość” / „span”). `active` — **czas aktywny** (`active_minutes()`, próg `ACTIVE_GAP` = 5 min): suma przerw
  krótszych niż 5 min między kolejnymi wywołaniami w filtrach; dłuższe przerwy się nie liczą (kolumna „aktywnie” /
  „active”).
- `series.sessions` (wykres „Ile sesji zaczęło się w danym dniu”) liczy tylko sesje rozpoczęte w zakresie: wiersze
  z `continued` i sesje zaczęte przed osią są pomijane; mediany serii są z tych samych sesji.
- `offset` za końcem listy daje `total > 0` i puste `rows`; widok pokazuje wtedy zdanie „Strona poza zakresem
  listy.” i przycisk „Ostatnia strona” zamiast „Żadna sesja nie pasuje…”.

**`GET /api/session/<id>[?calls=a-b]`** — `DataStore.session(ident, query)`. `id` może być prefiksem albo fragmentem: jak
`find_session()` w `transcripts.py` (dokładne > prefiks > zawiera, przy remisie sesja z najpóźniejszym
wywołaniem; `latest` = najnowsza). Pokazuje **całą sesję**, niezależnie od filtrów strony (filtry są tylko
sprawdzane, żeby link z przefiltrowanego widoku działał), więc liczby są te same co w
`claude-token-report --session <id>` (o ile sesja mieści się w `--days`). Wynik cache'owany na sesję (i zakres).
Opcjonalne `calls=a-b` (0-indeksowane numery wywołań osi czasu, oba końce włącznie; `b` za końcem jest
przycinane, `a` za końcem, `a > b` albo zły format → 400, całość `0-(n-1)` = cała sesja) zawęża **wszystko poza
filtrami** do tych wywołań: karty, modele, subagenci, pliki, wyszukiwania, narzędzia, najdroższe wyniki,
karta nawyków (liczona z samych wybranych wywołań i z meta przyciętej do nich: liczba próśb, kompaktowania; stały narzut jest `na`, gdy zakres nie obejmuje początku rozmowy), prośby i kompaktowania (prośba należy do pierwszego wywołania po niej — jak znaczniki na osi
czasu, `_slice_session()`). `timeline[].i` i `top_results[].i` zostają numerami w całej sesji; odpowiedź ma
dodatkowo `range {from, to, n}`. Przyczyny przebudów liczone są ze wszystkich kompaktowań sesji, ale przebudowa
na pierwszym wywołaniu zakresu nie jest widoczna (brak poprzedniego wywołania). Pola:

- `detail` — `session_detail()` jako JSON: `id, project, topic, branch, version, start, end, duration, active, calls,
  weighted, raw, max_context, requests, notifications, compactions, rebuilds {count, waste, waste_pct,
  longest_gap}, long_context {threshold, calls, weighted}, models [{model, calls, sub_calls, weighted, raw,
  share, tokens}], efforts, fast, ultracode, agents [{id, type, task, models, calls, weighted, share}], skills
  [{name, uses}] (przy `--private` przez `Namer.skill`), files (top 15) + n_files, searches`. `duration` to
  rozpiętość (karta „Rozpiętość”), `active` — czas aktywny wywołań strony (próg 5 min, karta „Czas aktywny”).
- `timeline` — każde wywołanie w kolejności czasu: `{i, time, model, context, weighted, raw, by_type (tylko
  niezerowe rodzaje), sub, agent, agent_type, effort, tools [{key, name, tokens|null, input, hidden}], rebuild}`;
  `rebuild` (z `iter_rebuilds()` + `rebuild_cause()` z czasami kompaktowań tego samego pliku co wywołanie) to `{cause, cause_name, gap
  (min), waste, ttl}` albo `null`. Opis wejścia narzędzia — `describe_input()` (przy `--private` tylko
  zanonimizowane nazwy plików).
- `prompts` — `[{time, kind ("prompt" = prośba wpisana; "skill_command" = skill wywołany przez `/nazwa`, np. `/koordynator plan.md` — nazwa jest na liście skilli tej sesji (`SessionMeta.skills`), rozpoznawany po wczytaniu pliku, bo lista może przyjść po poleceniu; "command" = inna komenda ukośnikowa /clear, /compact, /model opus — nie jest prośbą; "notif"), text ≤ 300 znaków}]`; w `/api/session/<id>` `skill_command` jest podawany jako `kind: "prompt"` (strona sesji liczy go jak prośbę), `detail.requests` też. Prośba to `kind` z `transcripts.REQUEST_KINDS` (`prompt` + `skill_command`): tak liczą `stats.turns` (prośby w raporcie, Przeglądzie i karcie nawyków), a skill z `skill_command` jest „użyty” w `Skills.used`, przy `--private` `text: ""`;
  `compactions` — `[{time, sub}]`.
- `tools` — `tool_usage()` sesji (jak wiersze `/api/tools`), `top_results` — 10 największych wyników z `i`
  (numer wywołania).
- `habits` — karta nawyków policzona tylko dla tej sesji (`aggregate()` + `habits()` na jej wywołaniach,
  format `/api/habits`, `habits(..., min_sample=False)`: bez minimum rozmów); poniżej `FEW_CALLS` wywołań karta jest
  oceniana, z `few: true`.

Pomiar (prawdziwe dane): sesja z 2 003 wywołaniami — 0,37 s, 1,1 MB JSON.

**Widok Sesje** (`#/sessions?sort=…&dir=…&o=…&q=…`): licznik sesji, pole wyszukiwania (opóźnienie 300 ms,
fokus i wpisany tekst zostają po przerysowaniu; przy `--private` tylko po id), tabela sortowana przez serwer
(`serverTable()` — klik w nagłówek zmienia hash), 50 wierszy na stronę z „Poprzednie / Następne”. Klik w wiersz
otwiera sesję, klik w projekt ustawia filtr projektu. Kolumny „surowe” (`raw`) i „ważone/surowe” (`ratio`) są sortowalne;
`ratio` = tokeny ważone / surowe sesji (0 przy braku surowych) — średnia „cena” przetworzonego tokenu. Spada, gdy
działa cache, model jest tańszy i jest mniej odpowiedzi, ale obniżają ją też długie rozmowy (dużo tanich odczytów
z cache), więc niski stosunek sam nie znaczy oszczędności; porównuj z tokenami ważonymi (tooltip `help.ratio`).
Wykres „Mediana … na sesję” ma przełącznik Ważone / Surowe / Stosunek ważone/surowe (tylko przerysowanie z już
pobranej serii; wybór zostaje przy zmianie filtrów, ale nie po przeładowaniu strony); stosunek pokazany w %.

**Wykres rozrzutu sesji** (panel „Cena tokena a zużycie na prośbę” pod wykresami w czasie, `sessionScatter()`):
jedna kropka = sesja z `points` (wszystkie sesje z filtrów, nie tylko bieżąca strona tabeli). Oś X to `ratio`
(ważone / surowe, liniowa; kilka skrajnych wartości powyżej ~1,6 × 97. percentyla ląduje na prawej krawędzi),
oś Y to tokeny ważone na jedną prośbę (`weighted / prompts`, skala **logarytmiczna**, bo rozrzut sięga kilku
rzędów wielkości), wielkość kropki ∝ √tokeny ważone sesji. **Sesje bez próśb (`prompts` = 0) są pominięte** —
nie ma na co dzielić; ich liczba jest w opisie panelu. Przerywane linie to mediany X i Y wszystkich kropek;
dzielą wykres na cztery pola: lewy dolny „tani token, mało na prośbę” (długie sesje są zwykle po lewej), lewy górny „rozdęty kontekst” (tanie tokeny, ale dużo
ich na prośbę — długie rozmowy), prawy dolny „drogie tokeny” (przebudowy cache, restarty, droższy model, dużo
wyjścia), prawy górny „drogo”. Tooltip: temat (przy `--private` `#id`), data, ważone, ważone/surowe, ważone na
prośbę, prośby. Klik w kropkę otwiera sesję; na dotyku pierwsze stuknięcie pokazuje tooltip, drugie otwiera.

**Widok sesji** (`#/session/<id>`): link „Wszystkie sesje”, temat (albo „Sesja bez tematu”), id, projekt,
gałąź, czas, wersja Claude Code; karty (tokeny ważone, czas trwania, maks. kontekst i liczba wywołań ≥ 200k,
przebudowy cache z nadmiarem, prośby i powiadomienia, kompaktowania, subagenci i ich udział); **oś czasu**
(`Charts.timeline`): kolumna = wywołanie; u góry kontekst głównej rozmowy (linia + pole) i subagentów (kropki),
przerywana linia progu `LONG_CONTEXT`; pośrodku rząd znaczników próśb (trójkąty, puste = powiadomienia)
i kompaktowań (kwadraty + pionowa linia); u dołu słupki tokenów ważonych (do 600 wywołań skumulowane wg rodzaju
tokenów, powyżej jednym kolorem: główna / subagent), przebudowy na czerwono z trójkątem; pionowe kreski to
przerwy ≥ 5 min (podpis czasu, mocniejsze > 60 min); legenda pod wykresem domyślnie jest zwarta (sam znacznik i nazwa, opis w podpowiedzi `title`); link „Pokaż opisy” / „Zwiń opisy” przełącza pełną wersję (wybór w `localStorage`, klucz `ctr-legend-full`); pełna legenda opisuje każdy znacznik zdaniem
(co oznacza i gdzie go szukać, np. pełny trójkąt = Twoja wiadomość, pusty = powiadomienie: zadanie w tle
skończyło się i samo uruchomiło model); przeciągnięcie po wykresie zawęża cały ekran sesji do wybranych wywołań (`calls=a-b`, sekcja „Strona”); tooltip: numer, czas, model, kontekst, tokeny wg rodzaju,
narzędzia z rozmiarem wyniku, przebudowa (przyczyna, przerwa, nadmiar). Dalej: „Wnioski dla tej sesji” (oceniane
obszary: status, metryka, koszt, werdykt, pierwsze działanie; link do Nawyków), najdroższe wywołania (10),
narzędzia sesji (ranking) i największe wyniki, modele, „O sesji” (effort, ultracode, fast, skille),
subagenci, pliki, wyszukiwania, prośby (przy `--private` tylko liczba).

## Trend

**`GET /api/trends?…`** — `DataStore.trends(query)`, logika w `token_report/dashboard/trends.py`. Parametry:
filtry (`from`, `to`, `project`, `model`) i opcjonalnie `split=YYYY-MM-DD` — własna data podziału porównania:
„przed” = wszystkie pełne tygodnie kończące się przed datą, „po” = wszystkie pełne tygodnie od niej (tydzień
zawierający datę i tygodnie niepełne nie liczą się; gdy po którejś stronie nie ma tygodnia, `compare: null` i
`message` to mówi). Bez `split` zostaje domyślne porównanie ostatnich k tygodni z k wcześniejszymi. Odpowiedź ma
`split` (też w `compare`). Zła data to 400. Obsługiwane osobno w `server.py` (nie liczy pełnego `aggregate()`
okresu).

Data podziału w widoku (wspólna z Efektywnością, `chosenSplit()` w `views.js`): `split` z hasha ma pierwszeństwo;
bez niego widok bierze datę zapamiętaną w `localStorage` (`ctr-work-split`), ale tylko gdy leży w okresie
(`początek < data ≤ koniec`; początek = `from` albo początek danych, koniec = `to` albo dziś). Zapamiętana data
spoza okresu nie jest wysyłana — porównanie domyślne i ostrzeżenie „zapamiętana data {d} jest poza okresem”.
Zmiana pola daty zapisuje ją w `localStorage` i w hashu; „Domyślnie” kasuje oba. Wykres wyniku i sparkline'y
obszarów dostają `opts.partial` z `weeks[].partial` (rysowanie — „Oś czasu (przegląd)”).

- Wybrane wywołania dzielone są na lokalne tygodnie kalendarzowe pon.–niedz. (`split_weeks()`; tygodnie bez wywołań
  między pierwszym a ostatnim też są, z `calls: 0`). Dla każdego tygodnia `card_of()` liczy
  `aggregate(..., hotspots=False)` i `habits(..., hotspots=False)` na wywołaniach tego tygodnia; przebudowa
  na początku tygodnia jest widoczna, bo poprzednie wywołanie bierze się z całej rozmowy (`Call.prev`). Obszary wymagające pełnej
  analizy (`NEEDS_HOTSPOTS`: szum Bash, skille, mapa projektu) są pominięte (`skipped`), więc wynik tygodnia
  może się różnić od wyniku z `/api/habits`. Druga, mniejsza różnica (±2 pkt przy tych samych obszarach): bez
  analizy skilli „Stały narzut rozmowy” nie odejmuje kosztu opisów nieużywanych skilli (`_skills_cost()` w
  `habits.py` wymaga pełnego `aggregate()`), więc ma wyższy koszt i bywa oceniany gorzej. Wynik tygodnia służy do
  porównań między tygodniami, nie z kartą Nawyków — tak mówią podpowiedzi wykresów wyniku (Trend i Przegląd,
  `sc_skip` z listą `skipped`).
- Wynik tygodnia: `habit_score(card, stats.weighted)` — ten sam wzór co karta Nawyków (`100 · e^(−S/25)`, S = suma
  kosztów ocenionych obszarów tygodnia w % jego zużycia; 1 p.p. ≈ 4% wyniku, 22% → 41, nie spada do zera,
  monotoniczny); linie pasów 40 / 75 na wykresie bez zmian.
- „Teraz” obszaru (`areas[].now: {week, value, status}`): ostatni tydzień, który nie jest niepełny i ma wartość —
  liczba, status i stopka karty biorą ten sam tydzień. `areas[].current`: ostatni tydzień, gdy jest niepełny
  (bieżący, w toku), inaczej `null`.
- Tygodnie niepełne (zakres okresu zaczyna się albo kończy w ich środku — nie dane po filtrze; `partial_weeks(weeks, start, end)`, zakres z `DataStore.period_span()`) są oznaczone `partial`/`days` i nie wchodzą do okien porównania.
- Tydzień z mniej niż `FEW_CALLS` (30) wywołaniami ma `uncertain: true` (jedno zdarzenie waży w nim dużo). Obszary
  poniżej minimalnej próbki (`MIN_SAMPLE`, np. tydzień z mniej niż 3 rozmowami) mają w tym tygodniu `na` i nie wchodzą
  do jego wyniku; `weeks[].rated` / `weeks[].areas` mówią, z ilu obszarów jest wynik (podpowiedź punktu wykresu:
  „ocenione: 5 z 9 obszarów”).
- Porównanie: ostatnie `k = min(4, n // 2)` tygodni z `k` tygodniami przed nimi (`compare_windows()`); karta
  każdego okna liczona na wszystkich jego wywołaniach razem. Przy `n < 2` tygodniach `enough_history: false`,
  `compare: null` i `message` („za mało historii”).
- Kierunek zmiany (`change()`): `better` / `worse` / `same` według `higher_is_better` progu obszaru. „Bez zmian”,
  gdy różnica ≤ 10% mniejszej wartości, ale co najmniej `STABLE_ABS` (1 p.p., 1000 tokenów, 3 pkt wyniku)
  i najwyżej `STABLE_CAP` (3 p.p., 5 pkt) — założenie o szumie tydzień do tygodnia (0,3–2 p.p. na danych właściciela).
  Przy `k = 1` (jeden pełny tydzień a poprzedni) strzałki porównania są neutralne (bez koloru dobrze/źle),
  a nagłówek dopisuje „jeden tydzień — orientacyjnie”.
- Cache: odpowiedź na zestaw filtrów do `reload()`; karty zakończonych tygodni (`DataStore._weeks`, klucz:
  poniedziałek, faktyczny pierwszy i ostatni dzień po przycięciu filtrami i `--days`, projekt, model) przeżywają
  `reload()`. Bieżący tydzień liczony jest od nowa.

Odpowiedź:

```
{"weeks": [{"key": "2026-W46", "label": "2026-W46 (11-09..11-15)", "start": "2026-11-09", "end": "2026-11-15",
            "calls", "weighted", "uncertain", "score": 0-100|null, "counts": {"bad", "warn", "minor", "good", "na"}}],
 "areas": [{"key", "title", "unit", "thresholds", "values": [na tydzień, null przy na], "statuses": [...],
            "costs": [tokeny ważone], "earlier": {"value", "status"}, "recent": {...},
            "now": {"week": "2026-W47", "value", "status"} | null, "current": {...} | null,
            "change": "better"|"worse"|"same"|null}],
 "compare": {"earlier": {"from", "to", "weeks"}, "recent": {...},
             "score": {"earlier", "recent", "change"}} | null,
 "enough_history", "message", "skipped": [{"key", "title"}], "few_calls", "filters", "empty"}
```

`weeks[].score` jest seria wyniku ogólnego do użycia w innych widokach (np. wykres w zakładce Nawyki).

**Pomiar** (cała historia właściciela, 23,9 tys. wywołań, 6 tygodni): pierwsze wywołanie po starcie serwera
~9 s (w większości jednorazowe parsowanie poleceń Bash przez `shlex`, wspólne z pierwszym `aggregate()` innych
widoków), z rozgrzanym parserem ~2,6 s, po `reload()` (zakończone tygodnie z cache) ~1,7 s, okres od 2026-10-25
~1,5 s; drugie wywołanie z tymi samymi filtrami — z cache.

**Widok Trend** (`#/trend`, `views.js`): u góry pole daty „Data zmiany” (parametr `split` w hashu adresu, np.
`#/trend?split=2026-11-02`) i przycisk „Domyślnie” (czyści ją); panel porównania ma wtedy tytuł „Przed … a od …”.
Przy jednym tygodniu stan „Za mało historii”; wykres liniowy wyniku
ogólnego (pasma: źle < 40, do poprawy < 75, dobrze; przerywana zielona kreska „dobrze od 75”) z podpowiedzią tygodnia (zakres, wywołania, „niepewne”);
panel „Ostatnie k tyg. a k wcześniejsze” (przy k = 1 „Ostatni tydzień a poprzedni”) z wierszami „Obszar: z X do Y,
poprawa / pogorszenie / bez zmian” — najpierw pogorszenia, potem poprawy; karty obszarów z dwiema osobnymi
ocenami: przy wartości z `now` (ostatni pełny tydzień) „teraz: źle / do poprawy / drobne / dobrze” (progi karty
nawyków), w rogu „trend: poprawa / pogorszenie / bez zmian” (ostatnie k tygodni wobec k wcześniejszych); stopka
„tydzień 16.11 – 22.11 · trend: X → Y” mówi, z którego tygodnia jest „teraz”; pod wartością, gdy jest `current`,
osobny wiersz „bieżący tydzień (w toku): X · status”; sparkline w kolorze trendu (zielony / czerwony / niebieski) z przerywaną zieloną kreską progu „dobrze” obszaru (`thresholds.good` z `/api/trends`, podpis „próg: ≤ 10%”, „≥” dla obszarów, gdzie więcej = lepiej, np. subagenci; bez kreski, gdy obszar nie ma progu; skala sparkline obejmuje próg), link „Karta →”
do widoku Nawyki; notka o pominiętych obszarach. Style w `dashboard.css` (sekcja „trend view”).

## Efektywność

Odpowiada na pytanie „ile pracy zrobiłem za te tokeny”, bo sam spadek tokenów nie mówi, czy to oszczędność,
czy po prostu mniej pracy.

**Miary** (`token_report/work.py`, liczone na wywołaniach z filtrów, sesja główna i subagenci razem):

| klucz | miara | definicja |
|---|---|---|
| `tasks` | zadania | prośba użytkownika (`Prompt.kind` z `REQUEST_KINDS`: wpisana albo skill wywołany przez `/nazwa`; komendy `/clear`, `/compact`… nie są prośbami), po której w tej samej sesji, przed następną prośbą, była co najmniej jedna edycja albo commit; liczona w chwili pierwszej takiej zmiany |
| `commits` | commity | segmenty polecenia Bash (podział po `&&`, `;`, `\|`, nowej linii; treść heredoc i tekst w cudzysłowie nie jest poleceniem; alternatywy `a \|\| b` liczą się jako jeden commit) zaczynające się od `git … commit` (także `git -C <dir>`, zmienne środowiska przed), bez `--amend` (`count_commits()`) |
| `lines` | zapisane linie | linie `new_string` (Edit, każdy wpis MultiEdit), `content` (Write), `new_source` (NotebookEdit) — zapisany tekst, nie różnica |
| `files` | edytowane pliki | różne ścieżki edytowane danego (lokalnego) dnia; ten sam plik w dwa dni liczy się dwa razy |
| `sessions` | sesje z efektem | sesje z co najmniej jedną edycją albo commitem; liczone przy pierwszej zmianie |

Gdy prośba zlecona jest subagentom (koordynator z wykonawcami), zadaniem jest każdy przebieg subagenta z edycją, nie cała prośba. `commit_warning` w `/api/work` (i w częściach porównania) ostrzega, gdy commitów jest mniej niż 1/4 liczby sesji z edycjami (`COMMIT_RATIO_WARN`); druga połowa porównania kończy się na ostatnim dniu z danymi (bez dzisiejszego niepełnego dnia; wtedy `compare.today_left_out = true`, a panel pisze „dzisiejsze zadania pominięte”). Gdy któraś połówka ma mniej niż 7 dni, panel dopisuje „krótkie połówki ({n} dni) — porównanie orientacyjne”; kolor werdyktu `per_unit` zostaje.

Tygodnie na osi (`Axis`, `timeline`) mają `days` (dni z danymi) i `partial` (zakres okresu zaczyna się albo kończy w środku tygodnia); wykres opisuje je „tydzień niepełny”, a `/api/trends` pomija je w oknach porównania (`partial_weeks()`); definicja tygodnia niepełnego — w „Oś czasu (przegląd)”.

**Ograniczenia** (`work.limits()`, pokazywane na stronie): liczy się tylko praca widoczna w transkryptach Claude
Code (praca ręczna i poza Claude nie wchodzi); duże i małe zadanie liczą się tak samo; linie to zapisany tekst,
nie jakość; nieudany commit albo nieudana edycja też się liczą (wynik narzędzia nie jest sprawdzany); wynik przy
mniej niż `FEW_UNITS` = 5 jednostkach w części porównania jest oznaczony jako niepewny.

**API** — `GET /api/work` z filtrami okresu, projektu i modelu oraz opcjonalnym `split=RRRR-MM-DD` (inna data
albo nieznany parametr → 400). Odpowiedź (cache na filtr i `split` do `reload()`):

```
{"measures": [{"key", "name", "unit", "definition"}], "limits", "few_units",
 "totals": {miara: n}, "weighted", "per_unit": {miara: tokeny ważone na jednostkę | null},
 "per_mtok": {miara: jednostki na 1M tokenów ważonych | null},
 "series": {"kind", "keys", "labels", "weighted": [...], "work": {miara: [...]}, "per_unit": {miara: [...]}},
 "compare": {"split", "auto", "outside", "weighted_per_day": zmiana %,
             "before"/"after": {"from", "to", "days", "active_days", "calls", "weighted", "weighted_per_day",
                                "work", "work_per_day", "per_unit", "per_mtok", "uncertain"},
             "change": {miara: {"work_per_day": %, "per_unit": %}}} | null,
 "filters", "empty"}
```

Oś serii jest ta sama co w Przeglądzie (`Axis`: dni albo tygodnie). Okres porównania: od `from` (albo pierwszego wywołania **po filtrze**, nie wcześniej niż początek danych magazynu) do `to` (albo ostatniego dnia z danymi); dzisiejszy niepełny dzień jest ucięty także wtedy, gdy `to` ≥ dziś (klucz cache zawiera dzisiejszą datę); bez `split` dzielony na połowy (druga o dzień dłuższa przy nieparzystej liczbie dni),
`auto: true`. „Przed” to dni < `split`, „po” — od `split`. Średnie dzienne liczone na dni kalendarzowe części
(`active_days` dla informacji); tokeny części to wszystkie wywołania części, także bez efektu. `outside: true`, gdy
`split` leży poza okresem (jedna część pusta). Odpowiedź nie zawiera ścieżek plików ani treści poleceń, więc
`--private` niczego nie musi ukrywać. `/api/overview` ma pole `work: {tasks, per_task, definition}` (karta „Tokeny na zadanie”
w Przeglądzie z odnośnikiem do Efektywności i znakiem „?” z definicją zadania oraz uwagą, że liczą się wszystkie tokeny okresu, także rozmów bez efektu).
W Efektywności znacznik zmiany „zadań na dzień” jest neutralny (bez koloru dobry/zły), „tokeny na zadanie” zostaje kolorowane.
W Cache: donut „Skład kontekstu (surowe tokeny)”, podpowiedź czasu życia mówi, że o nim decyduje Claude Code (`promptCacheTtl`, `subagentPromptCacheTtl`), karta „Stały narzut” pokazuje wartość z „≈”; próg ~90% to heurystyka.

**Widok Efektywność** (`#/work`, w menu po Nawykach): przełącznik miary (`?m=commits|lines|files|sessions`,
domyślnie zadania) z „?” definicji; karty: tokeny na jednostkę, wykonana praca, praca na 1M tokenów, tokeny
ważone; panel **Przed / po** — pole daty zmiany (zapisane w `localStorage` pod `ctr-work-split` i w hashu jako
`split`; ta sama data i ta sama zasada co w Trendzie: hash ma pierwszeństwo, zapamiętana data spoza okresu nie jest
stosowana — połowy okresu i ostrzeżenie `split_stored_out`), przycisk „Połowa okresu” (kasuje datę), dwie karty „Przed” / „Po” (zakres, dni, praca i praca dziennie,
tokeny na jednostkę, tokeny dziennie; po stronie „Po” plakietki zmiany: praca dziennie — wzrost zielony,
tokeny na jednostkę — spadek zielony, ±5% szare) i werdykt jednym zdaniem; wykres **Praca i tokeny w czasie**
(słupki pracy + linia tokenów na prawej osi, `Charts.stacked` z `opts.line`); wykres **Tokeny na jednostkę
w czasie** (niżej = lepiej); na obu przerywana pionowa kreska daty podziału (`opts.marker`, przy osi tygodniowej
przed tygodniem, w którym wypada data); tabela **Wszystkie miary** (przed, po, zmiana dziennie, tokeny na
jednostkę przed / po / zmiana; klik w wiersz zmienia miarę; „*” = niepewne) i ograniczenia.

**Sprawdzenie liczby commitów** (2026-11-21, ostatnie 7 dni): `/api/work?from=2026-11-15` → 21 commitów;
ręcznie (skrypt po surowych `.jsonl`: `tool_use` Bash z „git commit”, bez `--amend`, unikalne id) — 22, z czego
jedno trafienie to polecenie `grep "git commit"` (nie commit), więc zgodnie 21. Czas `/api/work` dla całej
historii ~1,5 s ponad gotowe `aggregate()` filtra.

## Strona

**Formatowanie liczb:** tokeny (`Charts.fmtTok`, w CLI `fmt_tok`) to `k` / `M` / `B`; liczba jest najpierw
zaokrąglana do dokładności jednostki, dopiero potem wybierana jednostka (999 600 → „1.0M”, 999 960 000 → „1.00B”,
nigdy „1000k”). W interfejsie po polsku `fmtTok`, `fmt.num` i `fmt.pct` dają przecinek dziesiętny („1,0M”, „12,5%”);
CLI zostaje z kropką. Wyniki `fmt.num`/`fmt.pct` są tylko tekstem do wyświetlenia — nie wracają do obliczeń.
Procenty legend donutów i słupków (`charts.js`, `pctText`) i waga modelu („x0,8”) też mają przecinek. Wyjątek:
tokeny wstawiane w werdykty nawyków po stronie serwera (`fmt_tok`, np. „1.4M z 1.8M”) zostają z kropką.
Odmiana: na stronie `{n|jeden|kilka|wiele}` w tekstach `t()`, w Pythonie `i18n.plural(n, pl_formy, en_formy)`
(werdykty nawyków; liczba przy „×” nie wymaga odmiany).
Test: `tests/test_dashboard_js.py` (wymaga `node`, bez niego jest pomijany).

Pliki w `token_report/assets/dashboard/` (wszystkie na białej liście `ASSET_TYPES`, bez CDN i bibliotek):

| plik | zawartość |
|---|---|
| `index.html` | szkielet: pasek boczny (`#nav`, `#side-foot`), górny pasek (`#title`, `#filters`), treść widoku (`#view`), `#tip`, `#toast`; mały skrypt w `<head>` ustawia zapamiętany motyw przed pierwszym malowaniem |
| `dashboard.css` | motywy, układ, karty, panele, tabele, statusy, wykresy, stany (ładowanie, błąd, brak danych) |
| `charts.js` | `window.Charts` — własne wykresy SVG i wspólny tooltip |
| `dashboard.js` | `window.Dash` — słownik pl/en, routing, filtry, API, tabele, karty, zaślepki widoków |
| `views.js` | widoki (Przegląd, Nawyki, Efektywność, Cache, Kontekst, Narzędzia, Agenci i skille, Modele i projekty, Sesje, sesja); dopisuje swoje teksty do `Dash.i18n`; ładowany po `dashboard.js`, który rysuje pierwszy widok dopiero po `DOMContentLoaded` |

**Układ.** Pasek boczny z widokami: Przegląd, Nawyki, Efektywność, Cache, Kontekst, Narzędzia, Agenci i skille, Modele i projekty, Sesje,
Trend; na dole tryb prywatny (gdy `--private`), czas wczytania, liczba wywołań i zakres (`--days`), wersja.
Górny pasek: tytuł widoku, okres (7 dni / 30 dni / wszystko / własny zakres z dwoma polami daty), projekt,
model (listy z `/api/meta`), „Odśwież” (`POST /api/reload`, potem nowe `meta` i ponowne pobranie widoku)
przełącznik języka „PL | EN” (aktywny pogrubiony; klik zapisuje ciasteczko
`ctr-lang=<lang>; path=/; max-age=31536000; SameSite=Lax` i przeładowuje stronę — hash, czyli widok i filtry,
zostaje) i przełącznik motywu. Poniżej 900 px pasek boczny chowa się pod przyciskiem menu, poniżej 560 px filtry
zajmują całą szerokość; strona działa od 360 px.

**Ważone i surowe obok siebie.** Wszędzie, gdzie jest koszt w tokenach, stoją obie liczby; przełącznika nie ma (usunięty 2026-12-01 na
prośbę właściciela). Sortowanie, wysokość słupków i oceny nawyków zostają na ważonych. Sposoby zapisu: karta — `card({raw})`
(„126,0M ważone 1,53B surowe”); tabela — kolumny „ważone” i „surowe” (`wrCols()`), a przy kosztach „na coś” liczba surowych drobno pod
ważoną (`pairFmt()`); paski i donut — kolumny z nagłówkiem (`opts.heads`, `item.cells`); wykresy w czasie — dwie kolumny w dymku i surowe
w legendzie (`series[].raw`); zdania — `Dash.wpair(w, raw)`.
Odpowiedniki surowe szacunków: wynik narzędzia lub treść skilla = tokeny × liczba późniejszych wywołań, które mają je w kontekście
(`waste.result_raw()`); przebudowa cache = tokeny zapisane od nowa ponad przyrost kontekstu (`stats.rewritten_tokens()`). Rozmiar kontekstu,
wyniku i opisu skilla jest z natury surowy i tak podpisany. Tylko ważone mają koszty nawyków („do uniknięcia”).

**Routing.** Widok i filtry są w hashu: `#/<widok>[/<argument>]?p=7d|30d|all|custom&from=…&to=…&project=…&model=…`
(wartości domyślne — `p=7d`, brak projektu i modelu — są pomijane), więc link i odświeżenie strony zachowują
stan. Dashboard otwiera się na ostatnich 7 dniach (serwer i tak wczytuje całą historię, chyba że `--days N`); stare zakładki
`#/…` bez `p`, które znaczyły 30 dni, od teraz znaczą 7 dni (30 dni to `p=30d`). Wyjątek: widok Trend bez `p` w hashu
obejmuje całą wczytaną historię (tygodnie potrzebują historii), a przycisk „Wszystko” jest wtedy zaznaczony i nad widokiem
jest szara linijka z zakresem; jawny `p` (także `p=7d`) działa jak wszędzie. Przejście z Przeglądu na Trend z domyślnym
okresem otwiera więc Trend bez `p`, a z `p=30d` zostawia 30 dni. „Wynik nawyków w czasie” w Nawykach przy okresie 7 dni
rysuje całą historię (inaczej byłyby ≤ 2 tygodnie). Okresy 7 i 30 dni liczone są wstecz od dzisiaj (`from` = dziś − 6 / − 29), „wszystko” nie ma filtra dat,
„zakres” przekazuje `from`/`to`. Nieznany widok, projekt lub model z linku jest pomijany (adres poprawiany przez
`history.replaceState`). Inne parametry trafiają do `ctx.extra` widoku (np. sortowanie w kroku 8).

**Ładowanie i błędy.** Każde przejście anuluje poprzednie zapytanie (`AbortController`). Nowy widok pokazuje
szkielet kart, zmiana filtra w tym samym widoku przyciemnia starą treść; u góry jest pasek postępu, a po 2 s
licznik „Liczę dane dla tego filtra… N s” (pierwsze zapytanie z nowym filtrem liczy `aggregate()`). Błąd API
pokazuje komunikat z odpowiedzi (`error`) albo „brak połączenia z serwerem” i przycisk „Spróbuj ponownie”.
Odpowiedź z `empty: true` daje stan „Brak danych w tym okresie” z przyciskiem „Pokaż całą historię”.
Zapytanie anulowane przez stronę serwer kończy bez tracebacku w terminalu (`DashboardServer.handle_error`
pomija `ConnectionError`, np. `BrokenPipeError`).

**Motywy.** Jasny i ciemny; domyślnie wg `prefers-color-scheme`, przełącznik zapisuje wybór w `localStorage`
(`ctr-theme`) i ustawia `data-theme` na `<html>`. Paleta i serie `--s1..--s4` jak w raporcie HTML
(`assets/report.css`), plus `--s5`, `--s6` dla wykresów z większą liczbą serii. Statusy `good` / `minor` /
`warn` / `bad` / `na` (`Dash.status()`; `minor` w spokojnym turkusie `--minor`) mają ikonę o innym kształcie (koło z ✓, koło z !, trójkąt z !, ośmiokąt z ✕,
przerywany okrąg) i tekst, więc nie zależą od samego koloru. `prefers-reduced-motion` wyłącza animacje.

**Teksty.** Interfejs ma jeden słownik `I18N {pl, en}` w `dashboard.js` (`Dash.t(key, vars)`); język wybiera
`/api/meta` (`lang` — język żądania: ciasteczko `ctr-lang` z przełącznika PL/EN albo `-l`). Pomoc „?” (`Dash.help(key)`) bierze teksty z `/api/meta` → `help`, czyli
z `token_report/tooltips.py` (`HELP`) — bez kopiowania. Liczby: `Dash.fmt.tok` jak `fmt_tok` (k / M / B),
`int` ze spacją tysięcy, `pct`, `date`, `datetime`.

**Wykresy** (`charts.js`, każdy przerysowuje się przy zmianie szerokości kontenera, `opts.fmt` formatuje
wartości, `opts.empty` to tekst przy braku danych):

| funkcja | wykres |
|---|---|
| `Charts.stacked(el, {labels, series: [{name, values, color?}]}, opts)` | słupki skumulowane w czasie; tooltip z wartościami serii i sumą, legenda z sumami (klik ukrywa serię), `opts.label(i)` / `opts.title(i)` / `opts.onClick(i)` |
| `Charts.line(el, {labels, series}, opts)` | linie (`null` = przerwa), `opts.area`, `opts.yMax`, `opts.bands [{from, to, color}]` (np. pasy progów), prowadnica i tooltip |
| `opts.refLine {value, label}` (line, spark) | pozioma przerywana kreska z podpisem przy prawej krawędzi (próg „dobrze” w Trendzie); w sparkline skala obejmuje wartość kreski, podpis jest elementem HTML (svg jest rozciągany) |
| `opts.marker {index, label}` (stacked, line) | przerywana pionowa kreska przed kolumną `index` z podpisem (data podziału w Efektywności) |
| `opts.line {name, values, color?, fmt?}` (stacked) | linia na słupkach z własną prawą osią; w tooltipie i legendzie (klik ukrywa); `opts.totalLabel: false` usuwa sumę z tooltipu |
| `Charts.bars(el, [{label, value, color?, sub?}], opts)` | poziomy ranking (wiersze HTML), `opts.onClick(item)` — klik / Enter, `opts.limit`, `opts.tip(item)` |
| `Charts.donut(el, [{label, value, color?}], opts)` | donut z legendą i %, `opts.total` (np. 100 — reszta pierścienia pusta), `opts.center {value, label}`, `opts.size` |
| `Charts.spark(el, values, opts)` | sparkline; z `opts.labels` tooltip punktu |
| `Charts.scatter(el, [{x, y, size?, color?, tip}], opts)` | wykres rozrzutu: `opts.log` (Y logarytmiczna), `xFmt` / `yFmt`, `xTitle` / `yTitle`, przerywane mediany (`medians: false` wyłącza, `medianLabel`), `quadrants {bl, tl, br, tr}` (podpisy czterech pól), `onClick(point)`; wielkość kropki z `size` (√), tooltip z `point.tip` (jak `Charts.tip.show`), mediany liczone ze wszystkich punktów |
| `Charts.timeline(el, d, opts)` | oś czasu sesji (widok sesji); `opts.legend` — lista pozycji albo funkcja `(widoczne wywołania) → lista` |
| pozycja legendy `{label, color, shape?, note?, keys?}` | `shape` rysuje znacznik jak na wykresie (`line`, `dots`, `dot`, `tri`, `tri-o`, `compact`, `gap`, `thr`, `rb`, domyślnie kwadrat); z `note` legenda jest siatką opisów („etykieta — wyjaśnienie”), `keys [{color, label}]` dopisuje kolorowe klucze |

**Zawężanie widoku z wykresu** (`opts.onRange(a, b)`, `opts.onReset()`, `opts.zoomed()` w `stacked` / `line` /
`timeline`): wykres w czasie z kluczami dat kolumn (`views.js` `rangeOpts(keys, kind)`, `keys` i `kind` z osi API)
nie powiększa się sam, tylko przekazuje zaznaczone kolumny stronie. `Dash.zoomDates(keys, kind, a, b)` zamienia je
na zakres dat — kolumna dnia to ten dzień, kolumna tygodnia to poniedziałek–niedziela — przycięty do okresu z
paska filtrów i do dziś, i zapisuje go w hashu jako `z=OD_DO` (`#/cache?z=2026-11-06_2026-11-15`). `apiFilters()`
podmienia `from`/`to` na ten zakres, więc **każdy panel widoku** pobiera dane od nowa i wszystkie wykresy
rysują się dla zaznaczonego zakresu (`render()` ma `z` w kluczu odświeżenia). Okres w pasku filtrów (7 dni /
30 dni / Wszystko / Zakres, projekt, model) zostaje bez zmian i nadal zaznaczony; u góry widoku pojawia się pasek
„Zawężono do 12–18 lis (zaznaczenie na wykresie) · ↺ Wróć do wybranego zakresu”. Powrót (przycisk albo dwuklik
na wykresie) usuwa `z`. Zawężenie trafia do historii przeglądarki (zmiana hasha), więc „wstecz” je cofa.
`z` znika przy zmianie widoku (menu, odnośniki do innych widoków) i okresu; zostaje przy zmianie projektu / modelu
w tym samym widoku, a numer strony listy (`o`) jest zerowany. Widok sesji używa tego samego `z`, ale jako
`z=a-b` (numery wywołań osi czasu): `ctx.zoom.calls` → parametr `calls` tego endpointu, pasek „Zawężono do
wywołań 453–678”, powrót „↺ Pokaż całą sesję”; wykres osi czasu pokazuje wtedy tylko wybrane wywołania.
Wykresy bez kluczy dat (kubełki kontekstu itd.) i bez `onRange` zachowują powiększenie tylko tego wykresu:

**Powiększanie pojedynczego wykresu** (`stacked`, `line`, `timeline` bez `onRange`): przeciągnięcie myszą po wykresie zaznacza fragment
i pokazuje tylko te kolumny (`el._zoom = [od, do)`, przy przerysowaniu przy zmianie szerokości zostaje).
Nad wykresem pojawia się pasek „Powiększenie: <od> – <do>” z przyciskiem „Pokaż cały zakres”; to samo
robi dwuklik. Każde nowe wywołanie funkcji wykresu (zmiana filtrów, dat) zaczyna bez powiększenia, więc
„cały zakres” to zawsze wybrany w filtrach okres. Dotyk nie powiększa (palec przewija stronę); przeciągnięcie
nie wywołuje `opts.onClick`. Oś czasu po powiększeniu do ≤ 600 wywołań pokazuje słupki wg rodzaju tokenów
i legenda się do tego dostosowuje.

`Charts.tip.show(x, y, treść)` / `hide()` to wspólny tooltip (tekst albo `{title, rows: [{color, label,
value, value2?}], head?, foot: [etykieta, wartość, wartość2?]}`; zawartość zawsze przez `textContent`).

**Tabele.** `Dash.table(cols, rows, {sort, dir, onRow, limit, sel, detail})`: `detail(row)` rozwija szczegóły pod klikniętym wierszem (drugi klik zwija, może być otwartych kilka); klik w nagłówek sortuje (drugi klik odwraca,
`aria-sort`), kolumna `{key, label, num?, fmt(v, row)?, value(row)?, help?, sort: false?, cls?}`; `onRow`
robi wiersze klikalne (także Enter). Gdy tabela nie mieści się na szerokość, cień przy krawędzi pokazuje, że są dalsze kolumny,
a pierwsza kolumna zostaje przy przewijaniu. Najważniejsze kolumny (ważone, surowe, %) stoją zaraz po nazwie.

## Widoki

Każdy widok pobiera swoje endpointy z bieżącymi filtrami; przy `empty: true` zamiast wykresów jest stan „Brak
danych w tym okresie”. Panele mają krótkie objaśnienie „co to znaczy / co robić” (teksty w `views.js`), a znaki
„?” — teksty z `tooltips.py` (`/api/meta` → `help`). Odnośniki do sesji (Cache, Kontekst, Narzędzia,
Nawyki, Sesje) prowadzą na `#/session/<id>` z zachowaniem filtrów — funkcja `sessionHref()` w `views.js`. Nazwa projektu w tabelach to link, który ustawia filtr projektu w bieżącym widoku.

| widok | co pokazuje | dane |
|---|---|---|
| Przegląd | karty (tokeny ważone ze sparkline, trafienie cache, wywołania, sesje + subagenci, prośby (przy filtrze modelu karta nazywa się „Prośby w sesjach z tym modelem” — liczy prośby całych sesji, więc bez „wywołań na prośbę”), tokeny na zadanie z odnośnikiem do Efektywności, aktywne dni); „Najważniejsze sygnały” — do 3 obszarów z karty nawyków (`do_first`: status, koszt w % zużycia, pierwsze działanie, wynik ogólny, link do Nawyków); zużycie w czasie (słupki skumulowane wg 5 rodzajów tokenów); ranking czynności (10); donut sesja główna / subagenci ze średnim kontekstem | `/api/overview`, `/api/habits` |
| Cache | (przebudowa = zapis ≥ 50% kontekstu i odczyt < 50% kontekstu poprzedniego wywołania; kompaktowanie jako przyczyna tylko z tego samego pliku) karty: trafienie cache, przebudowy (w ilu sesjach), nadmiar przez przebudowy (% i tokeny; drugi wiersz „do uniknięcia X%” z `rebuilds.avoidable_pct`), ponowne odczyty plików, stały narzut; donut składu kontekstu (odczyt / zapis 5 min / zapis 1 h / wejście); czas życia cache w sesjach osobno dla głównej rozmowy i subagentów (dwie grupy słupków 5 min / 1 h / mieszany; rodzaj z ≥ 90% zapisów danej strony, `Stats.ttl_main` / `ttl_sub`, `cache_json.ttl_sessions.main` / `.sub`) — razem dawałyby fałszywe „mieszany”, bo główna rozmowa pisze 1 h, a subagenci 5 min; przebudowy wg przyczyny (liczba + nadmiar; przyczyny: zmiana modelu, po kompakcji, przerwa w subagencie (`expired_sub` — wywołanie subagenta po przerwie dłuższej niż czas życia cache, zwykle długie narzędzie; koszt strukturalny, rada „dokończ wątek” dotyczy tylko głównej rozmowy), przerwa dłuższa niż cache, czekanie na zadanie w tle (`bg_wait` — główna rozmowa po przerwie dłuższej niż czas życia cache, w której nie było prośby, tylko ≥ 1 powiadomienie `notif` o zadaniu w tle; poza „do uniknięcia” i kosztem karty `cache`; `rebuild_cause(..., prompts)`), inne) i wg przerwy: dwa słupki „w czasie życia cache” (przerwa ≤ czas życia cache tego zdarzenia, `Call.ttl_before`) i „po czasie życia” (dłuższa), `Rebuilds.by_ttl_gap`; suma = liczba przebudów; stałe kubełki `GAP_BUCKETS` / `Rebuilds.by_gap` zostają tylko dla raportów CLI; nadmiar przebudowy = `max(0, zapis − max(0, kontekst − kontekst poprzedniego wywołania)) × (waga zapisu − waga odczytu)` — przyrost kontekstu to nowa treść, zapisana i tak; tabela najdroższych przebudów (czas, sesja, projekt, gdzie, kontekst, przerwa, przyczyna, nadmiar); top 10 ponownie czytanych plików; notka o stałym narzucie | `/api/cache` |
| Kontekst | jeden próg długiego kontekstu: `LONG_CONTEXT` = 200k. Populacje: kubełki — wszystkie wywołania (główna rozmowa i subagenci); długie rozmowy i średni koszt wywołania na osi czasu — tylko główna rozmowa. Karty: udział kubełków ≥ 200k (z dopiskiem „w tym subagenci X%” z `long_buckets_sub_pct`), udział czytania rozmowy (`Σ reading / Σ weighted`), wzrost kosztu wywołania (`ctx_growth`, tylko kubełki powyżej 100k z co najmniej `few_calls` wywołań; inaczej brak karty), długie rozmowy (≥ 200k, główna rozmowa) i ile z nich bez `/compact` w tym okresie; słupki kubełków z podziałem czytanie / reszta; średni koszt wywołania na kubełek; tabela kubełków (z oznaczeniem „mało danych” poniżej `few_calls`); tabela rozmów z długim kontekstem (sesja, projekt, temat — kolumna znika przy `--private`, maks. kontekst, długie wywołania, ich koszt, `/compact` albo ostrzeżenie „bez /compact w tym okresie”) | `/api/context` |
| Narzędzia | karty: użycia, tokeny wyników, koszt wyników (% zużycia), szum Bash (%); paski zużycia wywołań z danym narzędziem; 10 najdroższych wyników wg `result_cost`; sortowalna tabela wszystkich narzędzi (15 wierszy + „Pokaż wszystkie”); największe pojedyncze wyniki (10 + „Pokaż wszystkie”); szum z Bash (rodziny poleceń — treść heredoca `<<EOF` nie jest liczona jako polecenia, tylko linia nagłówka; porada `advice()`, największe polecenie, notka) | `/api/tools` |
| Agenci i skille | zakładka „Agenci”: karty (praca subagentów, uruchomienia, średni koszt uruchomienia), typy w czasie, tabela typów (klik rozwija pod wierszem uruchomienia), najdroższe uruchomienia (klik otwiera sesję), główna rozmowa a subagenci; zakładka „Skille” (`tab=skills`): karty (koszt skilli, treść, nagłówki, użycia, nieużywane), lista używanych / nieużywanych / wszystkich z kosztem, uruchomionymi agentami i tym, kto wczytał (klik rozwija pod wierszem udział w sesjach), użycia w czasie | `/api/agents` |
| Modele i projekty | modele (tabela z wagą i paskiem udziału — dla haiku-5-5 także „x0,1 > 100k” — notka o nieznanych i przybliżonych modelach, ta druga także na Cache i Kontekście), projekty (tabela), odnośnik do Agentów i skilli; klik w wiersz modelu / projektu ustawia filtr (`Dash.go`), a pasek „Aktywny filtr … Wyczyść filtr” go zdejmuje | `/api/overview` |

### Widok Nawyki

Dane: `/api/habits` (karta z `habits.py`, patrz „Karta nawyków”). Układ od góry:

- **Wynik ogólny** — wskaźnik kołowy 0–100 (`Charts.donut` z `total: 100`), opis pasma (≥ 75 „dobre nawyki”,
  ≥ 40 „jest co poprawić”, niżej „dużo do zyskania” — tylko podpis na stronie, nie próg z `habits.py`), liczba
  „ocenione: X z Y obszarów” (`rated` z `areas`) i liczniki statusów (`statuses`; „brak oceny” tylko gdy > 0). Przy
  `score: null` — „za mało danych”. Pomoc panelu mówi, że obszary bez oceny — także poniżej minimalnej próbki — się
  nie liczą, że koszty kart częściowo się pokrywają (nie sumować) i że progi ocen to heurystyki dobrane na danych
  autora. Mała próbka widać na kartach obszarów („Za mało danych: N rozmów (potrzeba ≥ 3).”), nie w osobnym
  komunikacie pod wynikiem.
- **Zrób najpierw** — `do_first` (do 3): tytuł (klik przewija do karty obszaru i ją podświetla), status, pierwsze
  działanie, szacowana oszczędność w tokenach ważonych i jako % zużycia (`cost_pct`).
- **Robisz dobrze** — obszary `good` z wartością metryki i werdyktem; gdy żadnego nie ma, zachęta do „Zrób najpierw”.
- **Karty obszarów** pogrupowane `bad` → `warn` → `minor` → `good` → `na`, w grupie od największego kosztu. Karta:
  tytuł i status (ikona + tekst), pod nim wniosek (`conclusion`), nagłówek = koszt w % zużycia (`metric`) na pasku ze strefami 0,1% / 2% / 5%
  (`thresholds`; dla `project_map` liczba i jego własne granice), pod nim przyciszona linia `detail`
  (wartość + etykieta) i „Jak liczony koszt: …” (`cost_rule`),
  koszt (`cost_weighted` + `cost_pct`, przy 0 „nie do policzenia”), „co widać” (`verdict`), „co zrobić”
  (`actions`), „dlaczego to ważne” (`why`, zwinięte w `<details>`), „pokaż dane” (`evidence`: widok — z dodatkowymi
  kluczami, np. `tool`, w parametrach hasha — albo sesja; zawsze z bieżącymi filtrami, `Dash.link`).
- Polecenia w działaniach (`/compact`, tekst w `` ` ``, `claude-token-report --…`) są wyróżnione jako `code`
  z przyciskiem „kopiuj” (Clipboard API, zapasowo `execCommand('copy')`, potwierdzenie w toaście) — `richText()`
  w `views.js`.

**Wykres w czasie w każdej zakładce** (poza Przeglądem, który ma własną oś czasu) — panel pod kartami, nad
resztą widoku: tytuł, krótkie „co to znaczy”, dwa wykresy obok siebie (jeden pod drugim na wąskim ekranie)
i notka o osi (dni / tygodnie, filtry projektu i modelu działają). Pusty `series` → „Brak danych w tym okresie”.

| widok | wykresy w czasie |
|---|---|
| Cache | trafienie cache % (linia, pas ≥ 90% na zielono) · nadmiar przez przebudowy w % zużycia (linia) |
| Kontekst | średni i największy kontekst głównej rozmowy (dwie linie) · średni koszt jednego wywołania głównej rozmowy (linia) |
| Narzędzia | tokeny ważone 5 największych narzędzi + „inne” (słupki skumulowane, „inne” szare) · tokeny wyników narzędzi (linia) |
| Modele i projekty | tokeny ważone wg modelu · wg 5 największych projektów + „inne” (słupki skumulowane) |
| Nawyki | wynik ogólny tydzień po tygodniu (linia 0–100 z pasami < 40 / 40–75 / ≥ 75) z `/api/trends`, ładowany osobno po wyrysowaniu karty (zimne `/api/trends` to kilka sekund), z linkiem do widoku Trend |
| Sesje | liczba rozpoczętych sesji (słupki) · mediana tokenów ważonych na sesję (linia); panel nad listą, nie zmienia się przy wyszukiwaniu ani stronicowaniu |

Kod: `overTime(title, hint, series, [{title, draw(el, axis)}])` tworzy panel, `drawOverTime(root)` rysuje
wykresy po wstawieniu panelu do strony (potrzebna szerokość), `otLine()` / `otStacked()` — gotowe `draw`,
`namedSeries()` — serie API dla `Charts.stacked`; wykres Nawyków — `scoreOverTime(filters)`.

Pomocnicze funkcje `views.js`: `sect(title, {help, hint}, kids)` (panel), `grid(...)` (dwie kolumny),
`split(a, b)` (wykres obok szerszej tabeli), `shortTable(cols, rows, opts, n)` (tabela z przyciskiem
„Pokaż wszystkie”), `donut()` (tekst zamiast pustego pierścienia), `sessionLink()`, `projectLink()`.

**Dodanie widoku:** w `views.js` `Dash.view('<klucz>', {endpoints: ['cache'], render(root, data, ctx),
skeleton?(root), allowEmpty?, params?(endpoint, ctx)})` — `data.cache` to JSON endpointu pobrany z bieżącymi
filtrami, `ctx` ma `route`, `filters`, `meta`, `arg`, `extra`; nazwa jako `v_<klucz>` (w `I18N` albo `Dash.i18n`), a dla widoku w menu
także ikona w `P` i klucz w `NAV` (`dashboard.js`). Odnośnik z zachowaniem filtrów: `Dash.link('session', {arg: id})`, zmiana filtra:
`Dash.go({project: 'x'})`. **Dodanie wykresu:** funkcja w `charts.js` wg wzoru `stacked()` (rysowanie w
`draw()`, `mount(el, draw)` dla przerysowania, `tip` do tooltipu), eksport w `window.Charts`.

## Ograniczenia

Z weryfikacji końcowej na prawdziwych danych (ok. 24 tys. wywołań, 35 dni):

- **Filtr `from`/`to` w adresie działa tylko z `p=custom`** (przy innym okresie wygrywa preset). Przy `p=custom` oś Przeglądu
  jest przycięta do danych i do dziś. Tytuł rozrzutu sesji „Cena tokena a zużycie na prośbę” zostaje (oś x to nadal
  ważone/surowe); zmieniły się nazwa pola i podpowiedź.
- **Pierwsze otwarcie zakładki jest wolniejsze.** Zimne `/api/habits` dla całej historii trwa ok. 7 s,
  `/api/trends` ok. 3 s, `/api/tools` dla 7 dni ok. 3 s, `/api/overview` ok. 2 s; kolejne wywołania z tym samym
  filtrem są z cache (do „Odśwież”). Strona w tym czasie pokazuje szkielet kart i pasek postępu, więc nie wygląda
  na zawieszoną. Każda zmiana filtra liczy się od nowa (osobny cache na zestaw filtrów).
- **Wczytanie transkryptów** przy starcie to kilka sekund (`loading transcripts…`); `--days N` skraca je i pamięć.
- **Koszt wywołania kompaktującego nie jest liczony.** Wywołanie, które streszcza rozmowę przy `/compact`, nie zapisuje
  się w transkrypcie (zwykle poniżej 1% zużycia); podpowiedź wykresu przerw w Cache to mówi.
- **Karta „Twoje prośby”** liczy prośby w okresie filtra (tak samo jak raport tekstowy); prośby sesji spoza okresu
  się nie wliczają, choć sesja trafia do liczby sesji, jeśli ma wywołanie w okresie.
- **Pusty zakres dat** pokazuje komunikat „Brak danych w tym okresie” z przyciskiem „Pokaż całą historię” we
  wszystkich widokach.
- **Wąski ekran (360 px):** bez poziomego przewijania strony; szerokie tabele przewijają się w swoim ramku, długie
  nazwy w legendach się łamią.
- **`--private`:** żadnej ścieżki `/home/…` ani treści próśb w stronie; projekty to `project-N`.
- Dashboard liczy na bieżąco z transkryptów: dane z sesji trwających po starcie serwera widać dopiero po „Odśwież”.

## Układ plików

- `token_report/cli.py` — `main()` przekazuje `dashboard …` do `token_report.dashboard.server.main()`,
  zanim zbuduje parser raportu.
- `token_report/dashboard/server.py` — parser opcji (`build_parser()`), `DashboardServer`
  (`ThreadingHTTPServer` na `127.0.0.1`, trzyma `root`, `days`, `private`, `lang` i `store: DataStore`),
  `Handler` (routing, nagłówki, biała lista, sprawdzenie `Host`, `do_POST`), `main()`.
- `token_report/dashboard/api.py` — `DataStore`, `Filters`, `FilterError`, serializacja `*_json()`,
  `ENDPOINTS`.
- `token_report/tools_usage.py` — statystyki narzędzi (`ToolRow`, `TopResult`); wspólne z `waste.py`
  `iter_tool_results()` i `result_weight()`.
- `token_report/dashboard/trends.py` — trend nawyków (`split_weeks()`, `card_of()`, `WeekCard`,
  `compare_windows()`, `change()`, `trends_json()`).
- `token_report/work.py` — miary pracy (`MEASURES`, `call_work()`, `count_commits()`, `work_units()`,
  `totals()`, `per_unit()`, `per_mtok()`, `change_pct()`, `limits()`); JSON w `api.work_json()`.
- `token_report/habits.py` — karta nawyków (`Habit`, `habits()`, `habit_score()`, `habits_json()`);
  progi „źle” i zdania porad z `tips.py`.
- `token_report/assets/dashboard/` — pliki strony (`index.html`, `dashboard.css`, `charts.js`, `dashboard.js`, `views.js`; sekcje „Strona” i „Widoki”); w `pyproject.toml` objęte
  `package-data` (`assets/dashboard/*`), a pakiet `token_report.dashboard` jest na liście `packages`.
- Testy: `tests/test_dashboard_server.py`, `tests/test_dashboard_api.py`, `tests/test_tools_usage.py`,
  `tests/test_habits.py`, `tests/test_trends.py`, `tests/test_work.py`.


### Procenty nawyków

Mała próbka: obszar poniżej `MIN_SAMPLE` ma `na` z tekstem „Za mało danych: N … (potrzeba ≥ M)” (sekcja „Karta nawyków”). Na karcie sesji, gdy ma mniej niż `FEW_CALLS` wywołań, wnioski „źle” i „do poprawy” (`conclusion_text`) nie mówią „zacznij od tego”, tylko „mała próbka (N wywołań), ocena orientacyjna”. Próg „od …%” w „do poprawy” pochodzi z `COST_GOOD_PCT`. Progi są heurystykami, a koszty obszarów częściowo się pokrywają.

Każdy ekran z procentami albo statusami nawyków (Przegląd, Nawyki, Wnioski dla tej sesji, Trend) ma tę samą krótką notkę (`pctNote` w `views.js`): procent to część całego zużycia (tokenów ważonych) w zakresie / sesji (lub fragmencie) / tygodniu, która poszła na nawyk ponad normę; progi (dobrze / drobne / do poprawy / źle) pochodzą z `thresholds` w API.

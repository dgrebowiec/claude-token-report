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
| `--days N` | wczytaj tylko ostatnie N dni kalendarzowych, licząc dziś (domyślnie cała historia); `N ≤ 0` → błąd |
| `--dir KATALOG` | katalog transkryptów (domyślnie `~/.claude/projects`); brak katalogu → ten sam komunikat co w raporcie |
| `--private` | ukryj nazwy projektów i treść próśb |
| `-l pl\|en` | język interfejsu (domyślnie `en`) |

## Bezpieczeństwo

Transkrypty zawierają treść rozmów, więc serwer słucha **wyłącznie na `127.0.0.1`** i nie ma opcji nasłuchu
na innym adresie. Każda odpowiedź ma nagłówki `Cache-Control: no-store` i `X-Content-Type-Options: nosniff`.
Pliki strony są serwowane tylko z białej listy nazw (`ASSET_TYPES` w `server.py`), więc żadna ścieżka
(np. `/assets/../cli.py`) nie wyjdzie poza katalog strony — wszystko spoza listy to 404. Narzędzie niczego
nie wysyła i nie zużywa tokenów; strona nie ładuje nic z zewnętrznych domen.

Serwer odpowiada tylko na żądania z nagłówkiem `Host` równym `127.0.0.1:<port>` albo `localhost:<port>`;
inny `Host` dostaje 403. Chroni to przed DNS rebinding (obca strona, której domena wskazuje na 127.0.0.1,
nie odczyta danych z API).

## Endpointy

| ścieżka | odpowiedź |
|---|---|
| `GET /` (i `/index.html`) | strona dashboardu; serwer wstawia w szablon język (`{{lang}}`) i tekst ładowania (`{{loading}}`) |
| `GET /assets/<plik>` | pliki strony z białej listy |
| `GET /api/ping` | `{"ok": true, "version": "<wersja>"}` |
| `GET /api/meta` | dane o wczytaniu i wartości filtrów (bez parametrów) |
| `GET /api/overview?…` | przegląd zużycia |
| `GET /api/cache?…` | trafienie cache, przebudowy, TTL, ponowne odczyty, stały narzut |
| `GET /api/context?…` | zużycie wg długości kontekstu, długie rozmowy, wzrost kosztu |
| `GET /api/tools?…` | użycie narzędzi i największe pojedyncze wyniki (sekcja „Narzędzia”) |
| `POST /api/reload` | wczytuje transkrypty od nowa, zwraca to co `/api/meta` |

## API

Kod: `token_report/dashboard/api.py`. Liczby pochodzą z `aggregate()` (`stats.py`) — tej samej funkcji co
w raportach; API niczego nie liczy po swojemu, tylko zamienia `Stats` na typy JSON (`*_json(stats)`).

**Wczytanie i cache.** `DataStore(root, days, private)` przy starcie serwera wczytuje transkrypty raz
(`load()`; przy `--days N` od północy N−1 dni temu) i trzyma w pamięci wywołania, metadane sesji, jeden
`Namer` i czas wczytania. Nazwę projektu każdej sesji ustala raz, w kolejności czasu, więc przy `--private`
`project-1` oznacza ten sam projekt we wszystkich odpowiedziach. Wynik `aggregate()` (z `hotspots=True`)
jest cache'owany w słowniku kluczowanym filtrami (`Filters`) aż do `POST /api/reload`. Dostęp z wątków
serwera chroni `threading.RLock`; liczenie `aggregate()` i statystyk narzędzi (`DataStore.tools(f)`,
osobny cache z tym samym kluczem) też odbywa się pod blokadą (współdzielony `Namer` nie jest bezpieczny
wątkowo). Blokada jest re-entrant, bo builder endpointu działa pod nią i może wołać `tools()`.

**Filtry** (query string endpointów `overview`, `cache`, `context`, `tools`; wszystkie opcjonalne, pusta wartość =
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

- `/api/meta`: `version`, `lang`, `private`, `days`, `loaded_at`, `n_calls`, `range {from, to}`,
  `projects [{key, name, calls}]`, `models [{key, name, calls}]` (malejąco wg liczby wywołań).
- `/api/overview`: `summary` (`calls`, `weighted`, `raw`, `sessions`, `subagents`, `turns`, `cache_hit`,
  `first_day`, `last_day`, `active_days`); `tokens [{key, name, tokens, weighted, share}]` dla
  `TOKEN_TYPES`; `timeline {kind: day|week, periods [{key: data poniedziałku/dnia, label, weighted, raw,
  calls, weighted_by_type}]}` (`kind` wg `timeline_kind()`); `activities`, `models`, `projects`
  `[{key, name, weighted, raw, calls, share}]` malejąco; `sides` (`main`/`sub`, z `avg_context`);
  `agent_types` (z `avg_context`).
- `/api/cache`: `cache_hit`, `tokens` (surowe wg rodzaju), `rebuilds {count, waste, waste_pct,
  by_cause [{key, name, count, waste}], by_gap [{key, count}], top [{waste, time, session, project,
  subagent, context, gap_minutes, cause, cause_name}], sessions}`, `ttl_sessions {5m, 1h, mixed}`,
  `rereads {reads, repeats, pct, files [{name, count}]}` (10 plików), `overhead {tokens, weighted, pct}`.
- `/api/context`: `by_context [{key, calls, weighted, raw, reading, avg_weighted, share}]` dla
  `CTX_BUCKETS`; `long_buckets_weighted`, `long_buckets_pct` (kubełki 200k+); `long_context {threshold,
  calls, weighted, pct, sessions, uncompacted_sessions}`; `ctx_growth` (`null` przy za małej liczbie
  wywołań, inaczej `{bucket, avg_weighted, base_avg_weighted, ratio}`).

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
| `tokens`, `median`, `max` | suma, mediana i maksimum szacowanych tokenów wyników (`znaki wyniku // 4`) |
| `weighted`, `share` | udział narzędzia w tokenach ważonych wywołań, które go użyły — waga wywołania dzielona po równo między jego narzędzia (ten sam podział co czynności, `call_activities()`); `share` w % wszystkich tokenów ważonych w filtrze |
| `result_cost` | koszt wyniku (niżej) |
| `details [{name, uses}]` | `Skill`: który skill; `Agent`/`Task`: typ subagenta (przy `--private` przez `Namer`) |

`totals {uses, results, tokens, result_cost, weighted, share}` sumuje wiersze.

**Koszt wyniku.** Wynik narzędzia zostaje w rozmowie: raz trafia do cache (zapis 5 min), a potem jest czytany
ponownie przy każdym kolejnym wywołaniu tego samego pliku rozmowy (do `/compact` model widzi go dalej).
Szacunek w tokenach ważonych: `tokeny × waga modelu × (W_WRITE_5M + W_CACHE_READ × liczba późniejszych
wywołań w pliku)`. To ta sama funkcja (`waste.result_weight()`, iteracja `waste.iter_tool_results()`), której
używa analiza szumu poleceń Bash (`--bash`); dla Bash różnica jest tylko taka, że `--bash` liczy koszt wyłącznie
długich wyników bez ograniczenia wyjścia, a `/api/tools` — wszystkich. Kompaktowanie nie jest uwzględnione,
więc przy długich rozmowach z `/compact` to górne oszacowanie.

**Największe wyniki** (`top`, 20 pozycji): `{tool, name, session, project, subagent, time, tokens,
result_cost, input, hidden}`. `input` to krótki opis wejścia: ścieżka pliku (z `~` zamiast katalogu
domowego), wzorzec Grep/Glob ze ścieżką, polecenie, URL lub zapytanie — jednolinijkowo, obcięte do 120 znaków.
Przy `--private` z wejścia zostaje tylko zanonimizowana nazwa pliku (`file-N.ext`), nazwa skilla
(`skill-N`) i typ subagenta; polecenia, wzorce, URL-e i opisy zadań są ukryte (`input: ""`, `hidden: true`).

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
- `token_report/assets/dashboard/` — pliki strony (`index.html`); w `pyproject.toml` objęte
  `package-data` (`assets/dashboard/*`), a pakiet `token_report.dashboard` jest na liście `packages`.
- Testy: `tests/test_dashboard_server.py`, `tests/test_dashboard_api.py`, `tests/test_tools_usage.py`.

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
| `GET /api/habits?…` | karta oceny nawyków i wynik ogólny (sekcja „Karta nawyków”) |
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
i karty nawyków (`DataStore.habits(f)`) — osobne cache z tym samym kluczem — też odbywa się pod blokadą (współdzielony `Namer` nie jest bezpieczny
wątkowo). Blokada jest re-entrant, bo builder endpointu działa pod nią i może wołać `tools()`.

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

- `/api/meta`: `version`, `lang`, `private`, `days`, `loaded_at`, `n_calls`, `range {from, to}`,
  `projects [{key, name, calls}]`, `models [{key, name, calls}]` (malejąco wg liczby wywołań),
  `help {klucz: tekst}` (teksty pomocy „?” z `tooltips.py` w języku interfejsu).
- `/api/overview`: `summary` (`calls`, `weighted`, `raw`, `sessions`, `subagents`, `turns`, `cache_hit`,
  `first_day`, `last_day`, `active_days`); `tokens [{key, name, tokens, weighted, share}]` dla
  `TOKEN_TYPES`; `timeline {kind: day|week, periods [{key: data poniedziałku/dnia, label, weighted, raw,
  calls, weighted_by_type}]}` (`kind` wg `timeline_kind()`); `activities`, `models`, `projects`
  `[{key, name, weighted, raw, calls, share}]` malejąco (`models` także z `weight` — waga modelu
  z `pricing.model_weight()`); `unknown_models` (modele spoza cennika liczone z wagą Opus 5); `sides`
  (`main`/`sub`, z `avg_context`); `agent_types` (z `avg_context`).
- `/api/cache`: `cache_hit`, `tokens` (surowe wg rodzaju), `rebuilds {count, waste, waste_pct,
  by_cause [{key, name, count, waste}], by_gap [{key, count}], top [{waste, time, session, project,
  subagent, context, gap_minutes, cause, cause_name}], sessions}`, `ttl_sessions {5m, 1h, mixed}`,
  `rereads {reads, repeats, pct, files [{name, count}]}` (10 plików), `overhead {tokens, weighted, pct}`.
- `/api/context`: `by_context [{key, calls, weighted, raw, reading, avg_weighted, share}]` dla
  `CTX_BUCKETS`; `long_buckets_weighted`, `long_buckets_pct` (kubełki 200k+); `long_context {threshold,
  calls, weighted, pct, sessions, uncompacted_sessions}`; `ctx_growth` (`null` przy za małej liczbie
  wywołań, inaczej `{bucket, avg_weighted, base_avg_weighted, ratio}`); `few_calls` (`FEW_CALLS` — kubełki
  z mniejszą liczbą wywołań strona oznacza „mało danych”); `long_sessions` — do 15 sesji, których główna
  rozmowa doszła do `LONG_CONTEXT`, malejąco wg `long_weighted`: `{session, project, topic, long_calls,
  long_weighted, weighted, max_context, compactions}` (`topic` = pierwsza prośba, 120 znaków; pusty przy
  `--private`).
- `/api/tools` i `/api/habits` — sekcje „Narzędzia” i „Karta nawyków” niżej.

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

## Karta nawyków

Kod: `token_report/habits.py` — `habits(stats, calls, sessions=None, namer=None, hotspots=True)` zwraca
listę `Habit` w kolejności `AREA_KEYS`, `habit_score(habits)` → `HabitScore(score, counts, do_first)`,
`habits_json(habits, total)`; endpoint `GET /api/habits?…` (filtry jak wyżej, wynik cache'owany w
`DataStore.habits(f)`). `stats` to `aggregate()` tych samych wywołań. Ta sama funkcja liczy kartę dla jednej
sesji (wywołania sesji) i dla tygodnia (`aggregate(..., hotspots=False)` i `habits(..., hotspots=False)`:
obszary z `NEEDS_HOTSPOTS` — szum Bash, skille, mapa projektu — mają wtedy `na`).

**Habit** (pola JSON): `key`, `title`, `status` (`good` / `warn` / `bad` / `na`) i `status_name`,
`metric {value, unit}` (`unit`: `%`, `tokens`, `count`; `value: null` przy `na`), `thresholds {good, bad,
unit, higher_is_better}`, `cost_weighted` i `cost_pct` (% tokenów ważonych w filtrze), `why` (dlaczego to
ważne), `verdict` (co widać w danych; przy `na` — dlaczego brak oceny), `actions` (konkretne kroki),
`evidence` (`{"view": "cache"|"context"|"tools"|"overview"}`, przy narzędziach też `"tool"`, albo
`{"view": "session", "session": "<id>"}` — do 3 sesji).

**Statusy.** `bad`, gdy metryka przekracza próg porady z `tips.py` (ten sam próg, przy którym raport pokazuje
poradę; stałe importowane, nie kopiowane); `good` do progu „dobrze”; `warn` pomiędzy. Przy mniej niż
`FEW_CALLS` (30) wywołaniach każdy obszar ma `na` („za mało danych”), tak samo gdy brak danych dla
obszaru — nigdy `good`.

| obszar (`key`) | metryka | dobrze / źle | koszt (`cost_weighted`) | działania |
|---|---|---|---|---|
| wygasły cache (`cache`) | `rebuilds.waste` w % zużycia | ≤ 1 / > 3 (`REBUILD_WASTE_PCT`) | `rebuilds.waste` | dokończ wątek przed przerwą, `/compact`/`/clear`; wg przyczyny o największym koszcie: nie zmieniaj `/model` w środku rozmowy, kompaktuj na końcu etapu, wróć przed 5 min |
| długie rozmowy (`long_context`) | wywołania przy kontekście 200k+ w % | ≤ 10 / > 20 (`LONG_CTX_PCT`) | nadwyżka ponad próg „dobrze” | `/clear` przy nowym zadaniu, `/compact` z wskazówką (gdy są rozmowy 150k+ bez `/compact`) |
| szum Bash (`bash_noise`) | `waste.noisy_weighted` w % | ≤ 0,3 / > 1 (`NOISE_PCT`) | `waste.noisy_weighted` | rada dla najdroższej rodziny poleceń (`waste.advice()`), reguła w CLAUDE.md |
| wybór modelu (`model`) | % tokenów ważonych prostych czynności (`SIMPLE_ACTIVITIES`: czytanie, szukanie, git, operacje na plikach, czekanie, lista zadań) na modelu o wadze ≥ 0,8 | ≤ 50 / > 80 (`TOP_MODEL_PCT`) | o ile mniej ważyłyby te wywołania na `claude-sonnet-5` (część wywołania wg `call_activities`) | `/model` do prostych zadań, tańszy model subagentów (`model:` w definicji agenta) |
| skille (`skills`) | % nieużywanych skilli z listy | ≤ 25 / ≥ 50 przy ≥ 5 skillach (`UNUSED_SKILL_SHARE`, `UNUSED_SKILLS_MIN`); skill wspomniany, a niewywołany → co najmniej `warn` | `overhead_weighted × tokeny opisów nieużywanych / overhead_tokens` | usuń/wyłącz nieużywane, poproś o skill wprost lub popraw jego opis |
| mapa projektu i CLAUDE.md (`project_map`) | liczba rzeczy szukanych w kilku rozmowach, których nie ma w CLAUDE.md (2 główne projekty) | `good` bez takich rzeczy; `warn`, gdy są albo gdy często czytany plik ma ≥ 800 linii; `bad`, gdy plik instrukcji ma > 200 linii (`LONG_INSTRUCTIONS`) | 0 (nie da się policzyć) | mapa projektu (`--project-map`), `.claude/rules/` z `paths:`, podział dużego pliku |
| ponowne odczyty (`rereads`) | % odczytów fragmentów już w rozmowie | ≤ 10 / > 20 (`REREAD_PCT`), ocena od 20 odczytów (`REREAD_MIN_READS`) | koszt wyników Read × udział powtórzeń | reguła w CLAUDE.md, Read z offset/limit |
| szukanie i czytanie (`explore`) | `EXPLORE_KEYS` w % zużycia | ≤ 15 / > 25 (`EXPLORE_PCT`) | nadwyżka ponad próg „dobrze” | wskazuj pliki i funkcje, mapa w CLAUDE.md, subagent do szukania |
| długość odpowiedzi (`output`) | tokeny ważone wyjścia w % | ≤ 20 / > 35 (`OUTPUT_PCT`) | nadwyżka ponad próg „dobrze” | niższy effort, zwięzłe odpowiedzi w CLAUDE.md |
| stały narzut (`overhead`) | `overhead_tokens` (mediana kontekstu pierwszego wywołania) | ≤ 25k / > 50k tokenów | `overhead_weighted ×` część ponad 25k | wyłącz nieużywane MCP (`/mcp`), skróć CLAUDE.md |
| duże wyniki narzędzi (`big_results`) | koszt wyników ≥ 5k tokenów (poza Bash) w % | ≤ 5 / > 15 | ich koszt wyniku (ponowne czytanie liczone do najbliższego `/compact`) | wg narzędzia: Read fragmentami, węższe zapytania MCP, krótkie podsumowanie subagenta, konkretne pytanie w WebFetch; `/compact` po pracy z dużymi wynikami |
| subagenci do szukania (`subagents`) | % szukania i czytania wykonanego w subagentach (wyżej = lepiej) | ≥ 30 / < 10; `good`, gdy szukanie to < 10% zużycia | `(30% szukania − szukanie w subagentach) × 0,5` | „użyj subagenta Explore, żeby znalazł…” |

**Założenia (nowe progi i szacunki).** Progi „dobrze” (`*_GOOD_*` w `habits.py`) i progi obszarów bez porady
w `tips.py` (stały narzut, duże wyniki, subagenci) to założenia: mniej więcej 1/3–1/2 progu porady. Progi
dużych wyników są wysoko, bo mimo liczenia do `/compact` ich koszt to górne oszacowanie (zakłada, że wynik zostaje w rozmowie do końca
pliku albo do kompaktowania).
Przy obszarach, gdzie udział jest tylko częściowo do uniknięcia (długie rozmowy, szukanie, odpowiedzi), koszt
to nadwyżka ponad próg „dobrze” — ile dałoby zejście do niego; szczególnie przy szukaniu to raczej górna
granica. `SUB_SAVING = 0,5` zakłada, że szukanie w subagencie kosztuje około połowy tego samego w głównej
rozmowie.

**Wynik ogólny** (`score`, 0–100): `good` = 100, `warn` = 50, `bad` = 0, średnia ważona kosztem: waga obszaru
to `cost_weighted + max(0,1 × największy koszt, 1)`, więc obszar bez policzalnego kosztu też się liczy, ale
drogi problem obniża wynik najbardziej. Obszary `na` się nie liczą; bez ocenionych obszarów `score: null`.

**Zrób najpierw** (`do_first`, do 3): obszary `bad` i `warn` o największym `cost_weighted` (przy równym koszcie
`bad` przed `warn`): `{key, title, status, cost_weighted, cost_pct, action}` (`action` = pierwsze działanie).

Odpowiedź `/api/habits`: `score`, `statuses [{key, name, count}]` (kolejność `bad`, `warn`, `good`, `na`),
`do_first`, `habits [...]`, `total_weighted`.

**Teksty.** Zdania porad wspólne z raportem są funkcjami w `tips.py` (`action_cache()`, `action_long_context()`,
`action_explore()`, `subagent_note()`, `action_model()`, `action_bash_rule()`, `action_unused_skills()`,
`action_named_skill()`, `action_project_map()`, `action_large_file()`, `action_long_instructions()`,
`action_output()`); `tips()` składa z nich te same teksty co wcześniej. Przy `--private` karta nie pokazuje
nazwy rodziny poleceń Bash, nazwy skilli idą przez `Namer`, nazwy plików ponownych odczytów — przez `Namer`
w `aggregate()`, a mapa projektu ma `na` (jak w raporcie).

## Strona

Pliki w `token_report/assets/dashboard/` (wszystkie na białej liście `ASSET_TYPES`, bez CDN i bibliotek):

| plik | zawartość |
|---|---|
| `index.html` | szkielet: pasek boczny (`#nav`, `#side-foot`), górny pasek (`#title`, `#filters`), treść widoku (`#view`), `#tip`, `#toast`; mały skrypt w `<head>` ustawia zapamiętany motyw przed pierwszym malowaniem |
| `dashboard.css` | motywy, układ, karty, panele, tabele, statusy, wykresy, stany (ładowanie, błąd, brak danych) |
| `charts.js` | `window.Charts` — własne wykresy SVG i wspólny tooltip |
| `dashboard.js` | `window.Dash` — słownik pl/en, routing, filtry, API, tabele, karty, zaślepki widoków |
| `views.js` | widoki eksploracji (Przegląd, Cache, Kontekst, Narzędzia, Modele i projekty) i zaślepka `session`; dopisuje swoje teksty do `Dash.i18n`; ładowany po `dashboard.js` |

**Układ.** Pasek boczny z widokami: Przegląd, Nawyki, Cache, Kontekst, Narzędzia, Modele i projekty, Sesje,
Trend; na dole tryb prywatny (gdy `--private`), czas wczytania, liczba wywołań i zakres (`--days`), wersja.
Górny pasek: tytuł widoku, okres (7 dni / 30 dni / wszystko / własny zakres z dwoma polami daty), projekt,
model (listy z `/api/meta`), „Odśwież” (`POST /api/reload`, potem nowe `meta` i ponowne pobranie widoku)
i przełącznik motywu. Poniżej 900 px pasek boczny chowa się pod przyciskiem menu, poniżej 560 px filtry
zajmują całą szerokość; strona działa od 360 px.

**Routing.** Widok i filtry są w hashu: `#/<widok>[/<argument>]?p=7d|30d|all|custom&from=…&to=…&project=…&model=…`
(wartości domyślne — `p=30d`, brak projektu i modelu — są pomijane), więc link i odświeżenie strony zachowują
stan. Okresy 7 i 30 dni liczone są wstecz od dzisiaj (`from` = dziś − 6 / − 29), „wszystko” nie ma filtra dat,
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
(`assets/report.css`), plus `--s5`, `--s6` dla wykresów z większą liczbą serii. Statusy `good` / `warn` /
`bad` / `na` (`Dash.status()`) mają ikonę o innym kształcie (koło z ✓, trójkąt z !, ośmiokąt z ✕,
przerywany okrąg) i tekst, więc nie zależą od samego koloru. `prefers-reduced-motion` wyłącza animacje.

**Teksty.** Interfejs ma jeden słownik `I18N {pl, en}` w `dashboard.js` (`Dash.t(key, vars)`); język wybiera
`/api/meta` (`lang`, czyli `-l`). Pomoc „?” (`Dash.help(key)`) bierze teksty z `/api/meta` → `help`, czyli
z `token_report/tooltips.py` (`HELP`) — bez kopiowania. Liczby: `Dash.fmt.tok` jak `fmt_tok` (k / M / B),
`int` ze spacją tysięcy, `pct`, `date`, `datetime`.

**Wykresy** (`charts.js`, każdy przerysowuje się przy zmianie szerokości kontenera, `opts.fmt` formatuje
wartości, `opts.empty` to tekst przy braku danych):

| funkcja | wykres |
|---|---|
| `Charts.stacked(el, {labels, series: [{name, values, color?}]}, opts)` | słupki skumulowane w czasie; tooltip z wartościami serii i sumą, legenda z sumami (klik ukrywa serię), `opts.label(i)` / `opts.title(i)` / `opts.onClick(i)` |
| `Charts.line(el, {labels, series}, opts)` | linie (`null` = przerwa), `opts.area`, `opts.yMax`, `opts.bands [{from, to, color}]` (np. pasy progów), prowadnica i tooltip |
| `Charts.bars(el, [{label, value, color?, sub?}], opts)` | poziomy ranking (wiersze HTML), `opts.onClick(item)` — klik / Enter, `opts.limit`, `opts.tip(item)` |
| `Charts.donut(el, [{label, value, color?}], opts)` | donut z legendą i %, `opts.total` (np. 100 — reszta pierścienia pusta), `opts.center {value, label}`, `opts.size` |
| `Charts.spark(el, values, opts)` | sparkline; z `opts.labels` tooltip punktu |

`Charts.tip.show(x, y, treść)` / `hide()` to wspólny tooltip (tekst albo `{title, rows: [{color, label,
value}], foot: [etykieta, wartość]}`; zawartość zawsze przez `textContent`).

**Tabele.** `Dash.table(cols, rows, {sort, dir, onRow, limit})`: klik w nagłówek sortuje (drugi klik odwraca,
`aria-sort`), kolumna `{key, label, num?, fmt(v, row)?, value(row)?, help?, sort: false?, cls?}`; `onRow`
robi wiersze klikalne (także Enter).

## Widoki

Każdy widok pobiera swoje endpointy z bieżącymi filtrami; przy `empty: true` zamiast wykresów jest stan „Brak
danych w tym okresie”. Panele mają krótkie objaśnienie „co to znaczy / co robić” (teksty w `views.js`), a znaki
„?” — teksty z `tooltips.py` (`/api/meta` → `help`). Odnośniki do sesji prowadzą na `#/session/<id>`
(z zachowaniem filtrów; widok sesji powstaje w kroku 8, do tego czasu „w przygotowaniu”) — funkcja
`sessionHref()` w `views.js`. Nazwa projektu w tabelach to link, który ustawia filtr projektu w bieżącym widoku.

| widok | co pokazuje | dane |
|---|---|---|
| Przegląd | karty (tokeny ważone ze sparkline, trafienie cache, wywołania, sesje + subagenci, prośby, tokeny surowe, aktywne dni); „Najważniejsze sygnały” — do 3 obszarów z karty nawyków (`do_first`: status, koszt w % zużycia, pierwsze działanie, wynik ogólny, link do Nawyków); zużycie w czasie (słupki skumulowane wg 5 rodzajów tokenów); ranking czynności (10); donut sesja główna / subagenci ze średnim kontekstem | `/api/overview`, `/api/habits` |
| Cache | karty: trafienie cache, przebudowy (w ilu sesjach), nadmiar przez przebudowy (% i tokeny), ponowne odczyty plików, stały narzut; donut składu kontekstu (odczyt / zapis 5 min / zapis 1 h / wejście); donut TTL sesji (5 min / 1 h / mieszany); przebudowy wg przyczyny (liczba + nadmiar) i wg przerwy; tabela najdroższych przebudów (czas, sesja, projekt, gdzie, kontekst, przerwa, przyczyna, nadmiar); top 10 ponownie czytanych plików; notka o stałym narzucie | `/api/cache` |
| Kontekst | karty: udział kubełków ≥ 200k, udział czytania rozmowy (`Σ reading / Σ weighted`), wzrost kosztu wywołania (`ctx_growth`), długie rozmowy (≥ 150k) i ile bez `/compact`; słupki kubełków z podziałem czytanie / reszta; średni koszt wywołania na kubełek; tabela kubełków (z oznaczeniem „mało danych” poniżej `few_calls`); tabela rozmów z długim kontekstem (sesja, projekt, temat — kolumna znika przy `--private`, maks. kontekst, długie wywołania, ich koszt, `/compact` albo ostrzeżenie „bez /compact”) | `/api/context` |
| Narzędzia | karty: użycia, tokeny wyników, koszt wyników (% zużycia), szum Bash (%), nieużywane skille; donut udziałów narzędzi (6 największych + „pozostałe”); 10 najdroższych wyników wg `result_cost`; sortowalna tabela wszystkich narzędzi (15 wierszy + „Pokaż wszystkie”); największe pojedyncze wyniki (10 + „Pokaż wszystkie”); szum z Bash (rodziny poleceń, porada `advice()`, największe polecenie, notka); skille używane i nieużywane (po 15) z notką | `/api/tools` |
| Modele i projekty | modele (ranking + tabela z wagą, notka o nieznanych modelach), projekty (ranking + tabela), subagenci wg typu, sesja główna / subagenci; klik w słupek lub wiersz modelu / projektu ustawia filtr (`Dash.go`), a pasek „Aktywny filtr … Wyczyść filtr” go zdejmuje | `/api/overview` |

### Widok Nawyki

Dane: `/api/habits` (karta z `habits.py`, patrz „Karta nawyków”). Układ od góry:

- **Wynik ogólny** — wskaźnik kołowy 0–100 (`Charts.donut` z `total: 100`), opis pasma (≥ 75 „dobre nawyki”,
  ≥ 40 „jest co poprawić”, niżej „dużo do zyskania” — tylko podpis na stronie, nie próg z `habits.py`), liczba
  ocenionych obszarów i liczniki statusów (`statuses`; „brak oceny” tylko gdy > 0). Przy `score: null` — „za mało
  danych”.
- **Zrób najpierw** — `do_first` (do 3): tytuł (klik przewija do karty obszaru i ją podświetla), status, pierwsze
  działanie, szacowana oszczędność w tokenach ważonych i jako % zużycia (`cost_pct`).
- **Robisz dobrze** — obszary `good` z wartością metryki i werdyktem; gdy żadnego nie ma, zachęta do „Zrób najpierw”.
- **Karty obszarów** pogrupowane `bad` → `warn` → `good` → `na` (kolejność w grupie jak w `AREA_KEYS`). Karta:
  tytuł i status (ikona + tekst), metryka (`%` / `tokens` jako k/M / `count`) na pasku ze strefami dobrze / do
  poprawy / źle i znacznikami granic (`thresholds`, także `higher_is_better`; bez paska, gdy brak jednej granicy),
  koszt (`cost_weighted` + `cost_pct`, przy 0 „nie do policzenia”), „co widać” (`verdict`), „co zrobić”
  (`actions`), „dlaczego to ważne” (`why`, zwinięte w `<details>`), „pokaż dane” (`evidence`: widok — z dodatkowymi
  kluczami, np. `tool`, w parametrach hasha — albo sesja; zawsze z bieżącymi filtrami, `Dash.link`).
- Polecenia w działaniach (`/compact`, tekst w `` ` ``, `claude-token-report --…`) są wyróżnione jako `code`
  z przyciskiem „kopiuj” (Clipboard API, zapasowo `execCommand('copy')`, potwierdzenie w toaście) — `richText()`
  w `views.js`.

Pomocnicze funkcje `views.js`: `sect(title, {help, hint}, kids)` (panel), `grid(...)` (dwie kolumny),
`split(a, b)` (wykres obok szerszej tabeli), `shortTable(cols, rows, opts, n)` (tabela z przyciskiem
„Pokaż wszystkie”), `donut()` (tekst zamiast pustego pierścienia), `sessionLink()`, `projectLink()`.

**Dodanie widoku:** w `views.js` `Dash.view('<klucz>', {endpoints: ['cache'], render(root, data, ctx),
skeleton?(root), allowEmpty?, params?(endpoint, ctx)})` — `data.cache` to JSON endpointu pobrany z bieżącymi
filtrami, `ctx` ma `route`, `filters`, `meta`, `arg`, `extra`; nazwa jako `v_<klucz>` (w `I18N` albo `Dash.i18n`), a dla widoku w menu
także ikona w `P` i klucz w `NAV` (`dashboard.js`). Odnośnik z zachowaniem filtrów: `Dash.link('session', {arg: id})`, zmiana filtra:
`Dash.go({project: 'x'})`. **Dodanie wykresu:** funkcja w `charts.js` wg wzoru `stacked()` (rysowanie w
`draw()`, `mount(el, draw)` dla przerysowania, `tip` do tooltipu), eksport w `window.Charts`.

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
- `token_report/habits.py` — karta nawyków (`Habit`, `habits()`, `habit_score()`, `habits_json()`);
  progi „źle” i zdania porad z `tips.py`.
- `token_report/assets/dashboard/` — pliki strony (`index.html`, `dashboard.css`, `charts.js`, `dashboard.js`, `views.js`; sekcje „Strona” i „Widoki”); w `pyproject.toml` objęte
  `package-data` (`assets/dashboard/*`), a pakiet `token_report.dashboard` jest na liście `packages`.
- Testy: `tests/test_dashboard_server.py`, `tests/test_dashboard_api.py`, `tests/test_tools_usage.py`,
  `tests/test_habits.py`.

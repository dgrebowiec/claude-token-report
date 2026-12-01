# Postęp: poprawki dashboardu po audycie z 2026-11-27 (liczby, etykiety, subagenci, nawyki)

Plan: [dashboard-review-fixes.md](dashboard-review-fixes.md)

## 2026-11-28 — Krok 1: Liczby z całej rozmowy (prev, later, ttl_before przy wczytaniu) — DONE

- **Zmiany:** `Call` ma pola `prev`, `next`, `later`, `ttl_before` (`repr=False, compare=False`), wypełniane przez
  `transcripts._link_calls()` w `_Loader.result()`; `TTL_MINUTES` i nowe `ttl_after()` przeniesione do `pricing.py`
  (`stats` importuje je dalej). `iter_rebuilds()` bierze `prev`/`ttl_before` z wczytania, `iter_tool_results()` —
  `later`; ręcznie zbudowane `Call` (bez pól) liczone jak dotąd z podzbioru. `api.py` bez zmian.
- **Testy:** `WholeConversationTest` w `tests/test_dashboard_api.py` (5 testów: B1 `/compact` w `tools` sesji, B2
  `calls=2-3` z odbudową i odczytami po końcu wycinka, B3 `model=` → przyczyna `model` + `cache_series` + karta,
  `to=` bez utraty odczytów, sąsiedzi i `repr`). Na kodzie z HEAD (kopia w scratchpadzie): 4 FAIL + 1 ERROR.
  Wskazane moduły 76 OK, całość 287 OK; `test_end_to_end` bez zmian oczekiwań.
- **Pułapka:** w raportach CLI okres liczony z oknem zawierającym poprzedni okres teraz widzi odbudowę na granicy
  okresów (poprzednik spoza okresu); testy end-to-end tego nie dotykają.
- **Dokumentacja:** `docs/references/dashboard.md` — akapit „Fragment a cała rozmowa” w API, poprawione „Koszt
  wyniku” (kompaktowanie jest uwzględnione) i zdanie w „Trend”. Docstring `dashboard/trends.py` (zdanie o tygodniu
  wcześniej) zostaje do kroku 3.
- **Dalej:** krok 2.

## 2026-11-28 — Krok 2: Uczciwa wycena wyniku narzędzia — DONE

- **Zmiany:** `waste.result_weight(tokens, res)` (dawniej `(tokens, model, later)`): zapis wyniku robi następne
  wywołanie (`call.next`) — `W_WRITE_1H`, gdy ono zapisuje cache 1 h, inaczej `W_WRITE_5M`; odczytów
  `later − 1`; ceny `price_for(next.model, next.context)`; `later == 0` albo brak `call.next` → 0. Ręczny `Call`
  (`later is None`): następne wywołanie istnieje, gdy `later > 0`, zapis 5 min, cena modelu wyniku bez progu.
  Przepięte wywołania w `tools_usage.py` (2), `waste.py` (2), `habits.py` (2).
- **Testy:** nowe `tests/test_waste.py::ResultWeightTest` (zapis 1 h → 2,0; ostatnie wywołanie → 0; `later = 3`
  → 2 odczyty; haiku-5-5 > 100k → 0,50/0,05). Poprawione liczby (o jeden odczyt mniej, bo pierwsze następne
  wywołanie zapisuje, a nie czyta): `test_tools_usage` (4 → 3 odczyty), `test_habits` big_results
  (`FEW_CALLS − 2`), szum Bash (`FEW_CALLS − 2`), `/compact` tuż po wyniku → 0 (nikt go nie zapisuje),
  `ResultWeightTest` w test_habits (9 odczytów z 10), `test_dashboard_api` B1 (sam zapis) i B2 (zapis + 2 odczyty).
- **Weryfikacja:** `python3 -m unittest tests.test_waste tests.test_tools_usage tests.test_habits` → 61 OK;
  pełne → 291 OK.
- **Dokumentacja:** `docs/references/dashboard.md` — akapit „Koszt wyniku” (wzór).
- **Dalej:** krok 3.

## 2026-11-28 — Krok 3: DONE

- `partial_weeks(weeks, start, end)` i `week_coverage(stats, periods, span)`: tydzień niepełny wg zakresu okresu
  (`DataStore.period_span()`: `max(from, początek danych)` .. `min(to albo dziś, dziś)`); `Axis` (inne widoki) nadal bez zakresu.
- `work_json`: pierwszy dzień = `from` albo pierwsze wywołanie po filtrze, potem `max(first, data_start)`; dzisiejszy dzień
  ucięty też przy `to` >= dziś; klucz cache `_work` ma dzisiejszą datę. Opis `trends.py` poprawiony (odbudowa na granicy tygodnia widoczna).
- Testy: `tests.test_trends` (a–c, zakres), `tests.test_work` (d, e); istniejący test partial zmieniony (drugi tydzień pełny);
  pełne → 297 OK. (c) przechodziło też przed zmianą (strażnik).
- **Dalej:** krok 4.

## 2026-11-28 — Krok 4: Trend: „teraz” z ostatniego pełnego tygodnia — DONE

- `trends_json`: każdy obszar ma `now: {week, value, status}` (ostatni niepełny-nie tydzień z wartością) i `current`
  (ostatni tydzień, gdy niepełny, inaczej `null`); widok: liczba, status i stopka z `now` (stopka podaje tydzień),
  bieżący tydzień osobnym wierszem „w toku”. `tr_last` usunięty, nowe `tr_of_week`, `tr_current`, `sc_skip`.
- Podpowiedzi wyniku (Trend i Przegląd): `sc_skip` z listą `skipped` dopisywana po wczytaniu `/api/trends`.
- Przyczyna różnicy ±2 pkt (pomiar na 4 pełnych tygodniach właściciela, te same obszary: 36/35, 32/31, 24/26, 31/33):
  jedyny obszar z różnicą to „Stały narzut rozmowy” — w `habits._overhead` koszt pomniejszany o `_skills_cost()`,
  które bez `hotspots` (brak `stats.waste.skills`) daje `None`; w trendzie narzut wychodzi 1,3–2× droższy, raz `warn`
  zamiast `minor`. Przyczyna w `habits.py`/fast path, nie w `trends.py` — opisana w podpowiedzi i w dashboard.md.
  Możliwa poprawka (nie zrobiona): liczyć w `card_of` samo `_skill_usage` (tanie) i pozwolić `_skills_cost` działać bez
  `hotspots`. Bez analizy pominiętych obszarów wynik Nawyków jest wyższy o 5–9 pkt.
- Test: `test_now_is_the_last_full_week` (przed zmianą KeyError `now`); `tests.test_trends` 19 OK; `/api/trends` na
  porcie 8791: W48 niepełny → `now.week` = W47, `current.week` = W48.
- **Dalej:** krok 5.

### Krok 5 (2026-11-28): drobne błędy liczenia — DONE
- `ctx_growth` bierze tylko kubełki powyżej 100k (przy 34/72/0/0/0 wywołań → `None`); wołający (`report_text`, `report_html`,
  `tips`, `api`) już obsługują `None`.
- `skill-data` pomija wartość po `-l` / `--lang`; `count_commits` pomija heredoc i tekst w cudzysłowie, `a || b` = 1 commit.
- Testy: `CtxGrowthTest`, `test_lang_option_value_is_not_a_topic`, `test_heredoc_and_alternatives`; pełne 301 OK.
- **Dalej:** krok 6.

## 2026-11-28 — krok 6 DONE
- `pricing.long_prompt_weight(model)` → `(próg, waga)` albo `None`; `overview_json` dodaje do wierszy modeli `weight_long` i `long_from`.
- Kolumna wagi: „x0,02 (x0,1 > 100k)”; karta próśb przy filtrze modelu: „Prośby w sesjach z tym modelem” bez „wywołań na prośbę” (klucz `c_turns_model`, pl/en).
- Test `test_model_rows_carry_the_long_prompt_weight`; `tests.test_dashboard_api` 30 OK. Widok z filtrem — do sprawdzenia w kroku 28.

## 2026-11-28 — krok 7 DONE
- `fmt_tok` (Python) i `Charts.fmtTok` (JS): zaokrąglenie do dokładności jednostki przed wyborem jednostki (999 600 → „1.0M”, 999 960 000 → „1.00B”, 999,6 → „1k”).
- Po polsku `fmtTok`, `fmt.num`, `fmt.pct` dają przecinek (`dec()` w dashboard.js); sprawdzono grepem — wyniki nie wracają do obliczeń ani do `input`.
- Nowy `tests/test_dashboard_js.py` (node z atrapą `window`/`document`/`addEventListener`, pomijany bez node); `tests.test_units` + `tests.test_dashboard_js` 20 OK.

## 2026-11-28 — krok 8 DONE
- JS: `t()` w `dashboard.js` rozumie formy liczby `{n|jeden|kilka|wiele}` (pl: 1 / 2–4 poza 12–14 / reszta; en: 1 / reszta) przez `plural()`; użyte w kluczach: `h_areas`, `w_range`, `k_rb_sub`, `n_uses_sub`, `sl_count`, `s_req_sub`, `s_prompts_priv` (pl i en). Usunięta spacja przed kropką w `tr_areas_hint` (pl). Pominięte (przymiotnik/zmienna odmiana): `n_res_sub`, `n_skills_sub`, `w_days_active`.
- Python: `formatting.fmt_num(x, digits=1)` z przecinkiem przy `pl`; werdykty w `habits.py` (cache, długi kontekst, szum Bash, duże wyniki) i `conclusion_text` używają jej. Testy conclusion_text w pl oczekują teraz przecinka.
- Test: `test_cache_verdict_decimal_comma_follows_language` w `tests/test_habits.py`; `tests.test_habits` + `test_dashboard_js` + `test_units` OK. Odmiana sprawdzona ad hoc w node (1, 2, 5, 12, 22, „1 234”); krok 28 sprawdzi w UI.

## 2026-11-28 — krok 9 DONE
- API: wiersz sesji ma `active` (min, `active_minutes()`, próg `ACTIVE_GAP` 5 min; sortowalne) i `continued`; `start` = prawdziwy początek (min z `meta.first_calls`, inaczej pierwsze wywołanie w magazynie). `duration` zostaje (rozpiętość w zakresie, od pierwszego wywołania w zakresie). `detail.active` na stronie sesji.
- `sessions_series` pomija `continued` i sesje zaczęte przed osią (wcześniej `axis.index` dałby KeyError dla startu sprzed osi). Punkty wykresu rozrzutu też mają prawdziwy start.
- JS: kolumny „rozpiętość”/„aktywnie” z `title`, znacznik „kontynuacja”, karta „Czas aktywny”; puste `rows` przy `total > 0` → „Strona poza zakresem listy.” + „Ostatnia strona”. `serverTable` rozumie `c.title`.
- Testy: `SessionSpanTest` w `tests/test_dashboard_api.py` (3); `tests.test_dashboard_api` 33 OK. Pager w UI sprawdzi krok 28.

## 2026-11-28 — krok 10 DONE
- API: `/api/tools` ma `sub_share` (udział `sub` jak w `sides` Przeglądu). Test w `test_tools`; `tests.test_dashboard_api` 33 OK.
- JS (pl+en): „Zużycie wywołań z danym narzędziem” (+ tytuł kolumny `%`, `D.table` rozumie teraz `c.title`), podpowiedź z udziałem subagentów, donut z `total` i pozycją „bez narzędzi”, tabela domyślnie po `result_cost`, karta „Koszt wyników” z „≈” i „szacunek”. UI sprawdzi krok 28.

## 2026-11-28 — krok 11 DONE
- `/api/overview` `work.definition` (definicja zadania + uwaga o wszystkich tokenach okresu; test w `test_overview_matches_aggregate`); karta „Tokeny na zadanie” ma „?”. Znacznik `work_per_day` neutralny (`neutralBadge`).
- Teksty pl+en: `weighted` (x2 dla 1 h, „przybliżenie”), `hit` (~90% heurystyka), `k_mix` „(surowe tokeny)” + x0,05, `k_ttl_hint` (Claude Code wybiera TTL, ustawienia), „Stały narzut” z „≈”. `tests.test_dashboard_api` + `test_dashboard_server` 68 OK. UI sprawdzi krok 28.

## 2026-11-28 — krok 12 DONE
- `Namer.mcp(server)` -> `mcp-N`; `tool_key(name, namer)` anonimizuje klucz/nazwę/serwer, przepięte w `tool_usage`, `top_results`, `tools_series`, `_timeline_calls`. Przy `--private` także `activity` wiersza (`mcp:<serwer>` wyciekało przez `classify_tool`) -> `mcp:mcp-N`. Testy `McpNamesTest`/`PrivateMcpNamesTest` (id wiadomości w fixtures muszą być unikalne między sesjami). `habits.py:303` przepina krok 21.

## 2026-11-28 — krok 13 DONE
- `LONG_CONTEXT` = 200k (decyzja właściciela: jeden próg). `ContextBucket.sub_weighted`, `Stats.long_context_sub_weighted()`, `context_json.long_buckets_sub_pct` (% wagi kubełków 200k+ od subagentów); hero „w tym subagenci X%”. `context_series.avg_weighted` z wywołań głównej rozmowy (ta sama pętla co `avg_context`). `x_lc_sub`/`compact_no` „w tym okresie”.
- Skutki progu: habits `long_context` (test przepisany na kontekst 400k → połowa ponad próg), raporty CLI i `session_detail` biorą próg z `LONG_CONTEXT` bez zmian kodu; README (2 linie) poprawione na 200k. Testy kroku 78 OK, pełne 312 OK.

## 2026-11-28 — krok 14 DONE
- `SessionStats.sub_writes_5m/1h` (część zapisów od subagentów); `Stats.ttl_main` / `ttl_sub` (liczniki 5m/1h/mixed); `ttl_kind_main()` / `ttl_kind_sub()` obok `_ttl_kind()` (wspólne `_ttl_of`, próg 90%). `Stats.ttl_sessions` bez zmian (CLI).
- `cache_json.ttl_sessions` = `{main: {...}, sub: {...}}`; `session_rows.ttl` = główna rozmowa, nowe `ttl_sub`. Widok Cache: donut zastąpiony dwiema grupami słupków (`k_ttl_main`/`k_ttl_sub`, `k_ttl_n` z odmianą). `habits.py` rada o 5 min nadal na `ttl_sessions` — przepina krok 17 na `ttl_main`.
- Testy kroku: 48 OK.

## 2026-11-28 — krok 15 DONE
- `iter_rebuilds`: nadmiar skalowany `cache_rewrite_waste × max(0, zapis − max(0, ctx − prev.ctx)) / zapis` (bez zmian w `pricing.py`); wszystkie odbiorcy (`_find_rebuilds`, `api._timeline_calls`) dostają już mniejszą kwotę.
- Nowa przyczyna `CAUSE_SUB_EXPIRED = "expired_sub"` (po `model`/`compact`, przed `expired`, gdy `call.is_subagent`); w `CAUSES` przed `expired`. `cause_name` w `report_text.py`; `habits.py`/`api.py` bez `KeyError` (sprawdzone grepem). `k_cause_hint` pl/en uzupełnione.
- Testy kroku: 43 OK; pełne 315 OK.

## 2026-11-28 — krok 16 DONE
- `Rebuilds.by_ttl_gap` (`TTL_WITHIN`/`TTL_PAST` w `stats.py`): przerwa ≤ / > czas życia cache zdarzenia (`ttl` z `iter_rebuilds`). `cache_json.rebuilds.by_gap` = `[{key, name, count}]` within/past (nazwy pl/en przez `L`); `GAP_BUCKETS`/`by_gap` zostają dla CLI.
- Wykres przerw w `views.js` używa `x.name`; `k_gap_hint` pl/en napisane od nowa (H4: /compact przed przerwą, /clear po powrocie).
- Testy kroku: 51 OK.

## 2026-11-28 — krok 17 DONE
- `tips.avoidable_waste(rb)` / `avoidable_count(rb)` = suma przyczyn `expired` + `model`; karta `cache` (koszt, status, `detail`) i wskazówka terminalowa (próg `REBUILD_WASTE_PCT`, „dało się uniknąć”) liczą z tego samego. `compact`, `expired_sub`, `other` tylko w werdykcie, bez kosztu.
- Rada o 5 min w `habits.py` używa `ttl_main`; `action_cache()` pl/en wg H4 (/compact przed przerwą, /clear z podsumowaniem po powrocie).
- Testy kroku: 70 OK (3 nowe w `tests/test_habits.py`).

## 2026-11-28 — krok 18 DONE
- `Stats.by_activity_sub` (czynności subagentów); wskazówka o szukaniu liczy tylko główną rozmowę i pokazuje się od `EXPLORE_GOOD_PCT + COST_GOOD_PCT` (17%). `EXPLORE_PCT` usunięte.
- `EXPLORE_GOOD_PCT`, `SUB_GOOD_PCT`, `COST_GOOD_PCT` przeniesione do `tips.py` (habits importuje). `action_explore(delegate=False)` bez rady o subagencie, gdy subagenci robią ≥ `SUB_GOOD_PCT` szukania.
- Testy: 323 OK (4 nowe w `ExploreTipTest`).

## 2026-11-28 — krok 19 DONE
- Karta `output`: werdykt osobno dla głównej rozmowy i subagentów względem `OUTPUT_GOOD_TOKENS`; zdanie o widocznym tekście przeniesione z `actions` do werdyktu; rada o effort zaczyna się od „Szacunkowo (myślenia nie ma w transkrypcie)…”. Względny próg karty nie wchodzi do planu (decyzja właściciela).
- `concise_rule_found(paths=None, cwds=())` sprawdza też `CLAUDE.md` i `.claude/CLAUDE.md` katalogów `cwd` sesji (`_Ctx.cwds` z `habits()`); regex tylko frazy o odpowiedziach.
- Opis skilla dashboard (oba SKILL.md) bez „uses no model tokens”.
- Testy: pełny zestaw 324 OK.

## 2026-11-28 — krok 20 DONE
- `conclusion_text(..., few_calls=None)`: przy `stats.n_calls < FEW_CALLS` teksty „źle”/„do poprawy” bez „zacznij od tego”, z „mała próbka (N wywołań), ocena orientacyjna”; „od {COST_GOOD_PCT}%” z stałej. Minimalna próbka per obszar (H2 pełne) poza planem (decyzja właściciela).
- Strona Nawyki: `s_hints_uncertain` gdy `hb.few`; pomoc (`h_first_hint`, `h_score_hint` pl/en): koszty kart się pokrywają, progi to heurystyki.
- Testy: `tests.test_habits tests.test_dashboard_api` 86 OK.

## 2026-11-28 — krok 21 DONE
- `CHEAP_MODEL`, `CHEAP_MODEL_NAME`, `EXPENSIVE_MODEL` i `cheaper_ratio()` (opus-5-5 / sonnet-5-5 = 2×) w `tips.py`; `action_model()` i `why` karty `model`: „ok. 2× słabiej/szybciej, dużo więcej przy Haiku”.
- `cost_rule("subagents")`: założenie „szukanie w subagencie kosztuje ok. połowę”. Werdykt `bash_noise`: „z czego ponad próg 2k: X%”.
- `_collect(calls, sessions, namer)` → `tool_key(res.name, namer)`: `big_results` przy `--private` pokazuje `mcp-N`. Przegląd habits.py: inne przecieki nazwy serwera MCP nie znalezione.
- Testy: `tests.test_habits tests.test_dashboard_api` 87 OK.

## 2026-11-28 — krok 22 DONE
- `Rereads.repeat_ids` (id narzędzi powtórzonych Read) wypełnia `_find_rereads`; `_collect(..., repeat_ids)` sumuje `result_weight` tych wyników w `facts.reread_cost` (zastąpiło `read_cost`); `_rereads` bierze tę sumę jako koszt, `cost_rule("rereads")`: „rzeczywisty koszt powtórzonych odczytów”.
- Testy: `tests.test_rereads tests.test_habits` + pełny zestaw 328 OK; nowy test: jeden duży powtórzony Read wśród małych → koszt = `result_weight` tego wyniku.

## 2026-11-28 — krok 23 DONE
- `Skills.listings` (sesja → skill → tokeny), `unused_tokens_of(key)`, `mean_unused_tokens()`; `main_reads` ma klucz sesji; `_skills_cost` liczy dla każdego wywołania nieużywane skille jego rozmowy (nieużywany = nieużyty nigdzie w okresie). Teksty karty `skills` i wskazówki w `tips.py`: „średnio ok. X tokenów na rozmowę”.
- B7: `trends.card_of` wywołuje `_skill_usage`, `_skills_cost` nie sprawdza już `c.hotspots` (obszar `skills` nadal `na` bez mapy) → „Stały narzut rozmowy” w Trendzie = w Nawykach. Zmieniono 5 plików kodu (waste, habits, tips, trends + testy).
- Testy: pełny zestaw 330 OK; nowe: koszt per rozmowa < suma list, równość Trend/Nawyki.

## 2026-11-28 — krok 24 DONE
- C7: `Charts.stacked`, `Charts.line`, `Charts.spark` przyjmują `opts.partial` (bool na całą oś): słupki `.col.partial` jaśniejsze (`fill-opacity .4`), odcinki do niepełnych tygodni przerywane (`.partial-ln`, wspólny `linePaths()`), punkty puste (`.partial-pt`). Przegląd (spark karty + wykres „w czasie”) i Trend (wynik + sparkline'y obszarów) przekazują flagi i notkę `ot_partial_bars`.
- C10a: `chosenSplit(ctx)` w views.js — wspólne dla Trendu i Efektywności: `split` z hasha ma pierwszeństwo, potem `localStorage['ctr-work-split']`, ale tylko gdy `początek < data ≤ koniec` okresu (`periodBounds`); poza okresem porównanie domyślne i ostrzeżenie `split_stored_out`. Zmiana daty w Trendzie też zapisuje ją w przeglądarce, „Domyślnie” kasuje. Zaktualizowane `w_cmp_hint`, `tr_split_hint` (pl/en).
- Weryfikacja: testy 330 OK (bez zmian w Pythonie); agent-browser na porcie 8792: niepełne tygodnie rysowane inaczej, data z Pracy działa w Trendzie bez `split` (sprawdzone dla 09.11 — 15.10 leżało przed początkiem danych, więc słusznie dało ostrzeżenie), data spoza okresu → porównanie domyślne + komunikat, `split` w adresie wygrywa.
- Do zrobienia później (Python): `week_coverage` oznacza jako `partial` także puste tygodnie przed początkiem danych, gdy okres zaczyna się wcześniej (nic nie rysują, ale flaga nadmiarowa); `Axis` w innych widokach nadal liczy niepełny tydzień od dni z danymi, a nie od `period_span`.

## 2026-11-28 — krok 25 DONE
- C9: `ToolRow.top_activities(n=3)` (udział w użyciach narzędzia, suma ≤ 100%); `_tool_row_json` zwraca `activities: [{key, name, share}]`; tabela Narzędzi dla Bash pokazuje „szukanie 40% · git 30% · …” (nazwy bez prefiksu „Bash:” i nawiasu), inne narzędzia bez zmian.
- H9: `Skills.mean_listing_tokens()`; `skills_json` ma `mean_listing_tokens` i `mean_unused_tokens` (z kroku 23); `n_sk_sum` (pl/en) mówi „średnio ~{t} tokenów opisów na rozmowę”.
- Weryfikacja: testy tools_usage + dashboard_api oraz całość 331 OK; widoku nie sprawdzano w przeglądarce.

## 2026-11-28 — krok 26 DONE
- C13: `pricing.approx_models()` — modele dopasowane tylko do ogólnego wzorca (`opus-4`, `sonnet`, `haiku`; `_GENERIC_PATTERNS`); żeby znane modele (sonnet-4*, 3-5/3-7-sonnet, opus-4-1, opus-4-2025…) nie zgłaszały fałszywych ostrzeżeń, dodano dla nich jawne wpisy z tą samą ceną (ceny bez zmian). `overview_json`, `cache_json`, `context_json` zwracają `unknown_models` i `approx_models` (`_model_warnings`); widoki Modele, Cache, Kontekst pokazują notki (`m_approx` pl/en, helper `modelNotes`).
- Weryfikacja: `tests.test_units tests.test_dashboard_api` 57 OK; widoku nie sprawdzano w przeglądarce.

## 2026-11-28 — krok 27 DONE
- C12b: `find_session` (api.py i transcripts.py) — tylko pełne id albo prefiks >= 6 znaków; bez podciągu w środku; `latest`/`last` bez zmian. Testy: `/api/session/ab` 404, prefiks 8 znaków działa, `transcripts.find_session`; w istniejących testach prefiksy 4-znakowe zamieniono na 8-znakowe.
- Weryfikacja: `tests.test_dashboard_api tests.test_end_to_end tests.test_options tests.test_dashboard_server` 147 OK.

## 2026-11-28 — krok 28 DONE (weryfikacja końcowa)
- Testy: `python3 -m unittest discover -s tests` — 334 OK na starcie, 337 OK po poprawkach (z `test_dashboard_js`, `node` jest).
- Przeglądarka (`agent-browser`, serwery na portach 8791 pl / 8792 en / 8793 en `--private`): wszystkie widoki pl i en,
  okres 30 dni i „all” (oś tygodniowa), filtr modelu, jeden dzień w Nawykach, wycinek sesji (`z=a-b`), pager przy
  `o=99999` („Strona poza zakresem listy.” + „Ostatnia strona”), szerokość 360 px (scrollWidth 345, nic nie wystaje).
  Zrzuty poza repo: `/tmp/claude-1000/-home-darek-projects-claude-token-report/d3d0d959-e5e7-4130-9799-bbc92fd6d2af/scratchpad/shots/`
  (`pl_*`, `en_*`, `m360_*`, `priv_*`, `re_*` — 28 plików).
- `--private` (JSON-y overview, cache, context, tools, habits, sessions, trends, work, 5 sesji): brak nazw serwerów MCP,
  ścieżek `/home/`, nazw projektów i tematów próśb — po poprawce niżej.
- Naprawione w tym kroku:
  - wyciek: aktywności Przeglądu i raportu terminalowego (także `--daily`) pokazywały nazwę serwera MCP przy
    `--private` — nowe `Namer.activity()` (`stats._add_call`, `daily.daily_series`); test w `PrivateMcpNamesTest`, `NamerTest`;
  - krok 24: `Axis` wszystkich widoków (Cache, Kontekst, Narzędzia, Modele, Sesje, Praca) dostaje `DataStore.period_span(f)`
    (`DataStore.series` podaje span budowniczym); `week_coverage` nie oznacza `partial` tygodni w całości poza zakresem;
    wykresy „w czasie” tych widoków rysują niepełne tygodnie i mają notkę `ot_partial_bars`; test
    `test_view_series_weeks_follow_the_period_range`;
  - krok 17: sekcja „WYGASŁY CACHE” w CLI podaje też liczbę i koszt odbudów do uniknięcia (jak karta); dashboard
    („Przebudowy cache”) liczy wszystkie odbudowy i tak je nazywa — bez zmian;
  - odmiana/przecinek: `n_res_sub`, `w_days_active` z formami; werdykty nawyków („Cache wygasł 1×”, „w 1 rozmowie”,
    „Wyniki narzędzi … ponad 5k tokenów: N”, szczegół karty) przez nowe `i18n.plural`; legendy donutów/słupków
    (`charts.js` `pctText`) i waga modelu („x0,8”) z przecinkiem; „(N wywołań)” zaznaczenia z odmianą;
    nagłówek kolumny „≈ koszt wyn.” / „≈ result cost”;
  - krok 27: README (przykład `--session 1a2b3c`, opis min. 6 znaków), pomoc `--session` w CLI i dashboardzie.
- Zostało (drobne, bez poprawki): tokeny w werdyktach nawyków z kropką („1.4M z 1.8M” — decyzja kroku 8, opisana
  w dashboard.md); w Pracy data podziału po końcu zakresu daje „29 lis – 27 lis · 0 dni”; Nawyki dla jednego dnia
  z 390 wywołaniami nie są „małą próbką” (próg `FEW_CALLS` = 30 wywołań — zgodnie z krokiem 20); modeli wycenianych
  tylko po rodzinie w danych nie było (ostrzeżenie sprawdzone tylko testami kroku 26).
- Mapa „prośba → krok” — wszystkie pozycje: B1–B16 ✓, S1–S7 ✓, H1–H11 ✓ (H10(3) poza zakresem), E1–E5 ✓,
  C1–C14 ✓ (C3 wersja audytu, C10b, C12c, C14 poza zakresem; C13 poprawność cen → „Otwarte pytania” 2),
  weryfikacje dopisane (Narzędzia `later`, `result_weight`) ✓, weryfikacja końcowa ✓. Każda pozycja ma krok DONE
  albo powód w „Poza zakresem” / „Otwarte pytania”.

## 2026-11-28 — krok 29 DONE (minimalna próbka per obszar, H2 pełna wersja)

- `habits.MIN_SAMPLE` (obszar → ((jednostka, liczba), …), wszystkie wymagane; `MIN_CONVERSATIONS` = 3,
  `MIN_RESULTS` = 20): rozmowy główne ≥ 3 — cache, long_context, model, explore, output, overhead, subagents,
  project_map; rozmowy z listą skilli ≥ 3 — skills; rozmowy ≥ 3 **i** wyniki Bash ≥ 20 — bash_noise; rozmowy ≥ 3
  i wyniki narzędzi innych niż Bash ≥ 20 — big_results; rozmowy ≥ 3 i odczyty plików ≥ 20 (`REREAD_MIN_READS`) — rereads.
- Uzasadnienia: cache — rozmowy, nie liczba przebudów/przerw (zero przebudów to też informacja, przerw stats nie
  liczą); model — wybierany per rozmowa / definicja agenta; project_map dołączony, bo „szukał w kilku rozmowach”
  z jednej rozmowy dawał „dobrze” z niczego; overhead — rozmowy (koszt to ponowne czytanie we wszystkich wywołaniach).
- Wariant odrzucony: same wyniki narzędzi ≥ 20 dla bash_noise / big_results / rereads. Na danych właściciela
  dzień 2026-11-26 (1 rozmowa, 325 wywołań) dawał wtedy wynik 21/100 z 3 obszarów, z „duże wyniki: źle 6,4%” —
  ten sam błąd co w audycie (koszt wyniku rośnie z tym, jak długo zostaje w jednej rozmowie). Teraz wynik `null`.
- Karta sesji (`habits(..., min_sample=False)`) pomija minimum rozmów (opisuje jedną rozmowę); minima wyników
  i odczytów obowiązują.
- Krok 20 (decyzja): ostrzeżenie `FEW_CALLS` (komunikat `s_hints_uncertain` i „mała próbka (N wywołań)” we
  wnioskach) zostaje **tylko na karcie sesji**, bo tam nie ma minimum rozmów. Z Nawyków (zakres) usunięte — dublowało
  nowy mechanizm, a obszary poniżej próbki same mówią „Za mało danych: N rozmów (potrzeba ≥ 3)”. Trend zachowuje
  `uncertain` tygodnia (< 30 wywołań) jako dopisek w podpowiedzi.
- Widać, z ilu obszarów jest wynik: `/api/habits` ma `rated` / `areas` („ocenione: X z Y obszarów” pod wynikiem),
  `/api/trends` `weeks[].rated` / `weeks[].areas` w podpowiedzi punktu; `skill-data optimize` podaje „(X of 12 areas
  rated)”, a bez ocen „za mało danych, by oceniać nawyki”.
- Pomiar na danych właściciela (2026-10-28..11-28): cały okres 12/12 ocenionych, wynik 41 (bez zmian); tygodnie
  Trendu 9/9; dni 11-20 (2 rozmowy) i 11-26 (1 rozmowa) — wynik `null`, 0/12; tydzień 2026-W47 — statusy Trendu
  i Nawyków identyczne w 9 obszarach.
- Testy: `MinSampleTest` (10 przypadków: każda jednostka poniżej/powyżej progu, przypadek z audytu, karta sesji,
  odmiana PL, Trend = Nawyki dla 1 i 3 rozmów); testy reguł obszarów działają z wyłączonym `MIN_SAMPLE`
  (`_Case.MIN_SAMPLE_OFF`); fixture Trendu ma 3 rozmowy na tydzień. `python3 -m unittest discover -s tests` → 347 OK.
- Przeglądarka (`agent-browser`, porty 8793 EN / 8794 PL, dane właściciela): Nawyki 2026-11-26 i 2026-11-20 —
  „za mało danych”, „ocenione: 0 z 12 obszarów”, karty „Za mało danych: 1 rozmowa / 2 rozmowy (potrzeba ≥ 3)”,
  bez „Mało wywołań” i bez „Co zrobić”; cały okres 41/100, „12 z 12”; Trend — podpowiedź tygodnia „ocenione: 9 z
  9 obszarów”; jeden dzień — „Za mało historii”; konsola bez błędów. Otwarta wcześniej strona wymaga odświeżenia
  (stary `views.js` z cache). Drobiazg poza zakresem: w podpowiedzi Trendu „8 125 wywołania” (stałe `tr_calls`
  bez odmiany).

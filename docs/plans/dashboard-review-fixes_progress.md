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

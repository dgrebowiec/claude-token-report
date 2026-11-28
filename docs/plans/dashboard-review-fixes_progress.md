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

# Postęp: dashboard — tokeny surowe w nawiasie i przełącznik języka PL/EN

Plan: [dashboard-raw-lang.md](dashboard-raw-lang.md)

## 2026-12-01 — Krok 1: przełącznik PL/EN — DONE

- `i18n.py`: język wątku (`threading.local`) nad domyślnym z `set_lang()`; `use_lang(lang)` ustawia i przywraca
  (nieznana wartość/None → domyślny). `get_lang()`, `L()`, `plural()`, `weekday()` czytają najpierw wątek.
- `server.py`: `LANG_COOKIE = "ctr-lang"`, `Handler._request_lang()` (`SimpleCookie`, zepsuty nagłówek/nieznana
  wartość → `server.lang`); `do_GET`/`do_POST` owinięte w `use_lang`, `{{lang}}` z `get_lang()`.
- `api.py`: `DataStore._caches[lang][name]` przez `_cache(name)`; dotychczasowe nazwy `_stats`, `_tools`, … to
  właściwości (zero zmian w metodach); `_weeks_by_lang` przetrwa `reload()`.
- `dashboard.js`/`dashboard.css`: przycisk `.lang-btn` „PL | EN” między „Odśwież” a motywem, klucz `lang_switch`
  (etykieta w języku docelowym), klik → ciasteczko + `location.reload()`.
- Testy: `LanguageTest` (5) w `test_dashboard_api.py`, 2 nowe w `test_dashboard_server.py`.
  `python3 -m unittest tests.test_dashboard_api tests.test_dashboard_server tests.test_dashboard_js` → 93 OK;
  całość `discover -s tests` → 401 OK. Przeglądarka (weryfikator, port 8791, `-l en`): PASS — przełączenie,
  hash zostaje, F5 trzyma język, brak błędów JS.
- Pułapka dla kroku 2: każdy nowy cache w `DataStore` z tekstami musi iść przez `_cache(name)`.

## 2026-12-01 — Krok 2: przełącznik „surowe” — DONE

- Przycisk `.raw-btn` w nagłówku (między „Odśwież” a „PL | EN”), stan w `localStorage 'ctr-raw'`.
  Klik przerysowuje widok z zapamiętanych danych (`S.last` w `dashboard.js`), bez żądań do API.
- Pomocniki: `Dash.wtok(weighted, raw)`, `Dash.rawPart(raw)`, `Dash.raw`; w `views.js` `wcol` i `rawUnit`
  (nawias w kartach jako mały tekst po wartości, `nowrap`). `Charts.stacked` dostał `opts.footExtra(i)`
  (tylko gdy żadna seria nie jest ukryta).
- API: `long_sessions` ma teraz `raw` i `long_raw` (nowe pole `SessionStats.long_raw`).
- Plan kazał dać nawias także w tabelach, które mają już kolumnę „surowe” (modele, projekty, kubełki,
  lista sesji). Zrobione dosłownie, przez co liczba surowych widać tam dwa razy.
- Testy: `tests.test_dashboard_api tests.test_dashboard_js tests.test_dashboard_server` → 95 OK;
  `discover -s tests` → 403 OK. Przeglądarka (weryfikator, port 8793, `--days 30`): PASS dla PL i EN,
  po F5, po zmianie języka i przy 390 px. Bez błędów JS, bez nowych żądań przy kliknięciu.

## 2026-12-01 — Krok 3: weryfikacja końcowa (DONE)
- Poprawka z decyzji koordynatora: tabele z kolumną „surowe” (kontekst-kubełki, rankTable, lista sesji) nie mają już nawiasu w kolumnie ważonych (`views.js`: `tok` zamiast `wcol`); test `test_views_use_raw_only_where_api_gives_it` dopasowany; `docs/references/dashboard.md` zaktualizowany.
- `discover -s tests` → 403 OK. Przeglądarka (weryfikator, port 8794): wszystkie widoki PL/EN, raw wł./wył., 1280 i 390 px, F5 — PASS, bez błędów JS i przewijania poziomego.
- Niesprawdzone: podpowiedzi wykresów w szczegółach sesji przy raw wł. (symulowane najechanie nie otworzyło podpowiedzi).

## 2026-12-01 — Zadanie poza kolejką: usunięcie przełącznika „surowe”
- Na prośbę właściciela: nawias surowych zawsze widoczny, przycisk i `ctr-raw` usunięte (`dashboard.js`, `dashboard.css`), test i `dashboard.md` dostosowane.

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

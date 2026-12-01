# Dziennik koordynatora

## 2026-11-21 — sesja (cele: docs/plans/dashboard.md; urządzenie: przeglądarka przez agent-browser)
- 2026-11-21 dashboard:1 DONE — sesja główna — polecenie dashboard; 127 testów OK; commit 2be663d
- 2026-11-21 dashboard:2 DONE — opus — JSON API (meta/overview/cache/context/reload), Host-check 403; 138 testów OK
- 2026-11-21 dashboard:3 DONE — opus — tools_usage.py + /api/tools, wspólna funkcja z _bash_noise (--bash bez zmian); 147 testów OK
- 2026-11-21 dashboard:4 DONE — opus/high — habits.py + /api/habits, teksty tips wspólne (0 różnic); 169 testów OK; uwaga: koszt szukania zawyżony (subagenci 67%)
- 2026-11-21 dashboard:5 DONE — opus/high — strona, nawigacja, filtry, charts.js, motywy; 172 testy OK; zrzuty /tmp/claude-1000/dashboard-shots/
- 2026-11-21 dashboard:6 DONE — opus — widoki Przegląd/Cache/Kontekst/Narzędzia/Modele i projekty (views.js); 173 testy OK; usterka: „Twoje prośby” 709 vs raport 662
Koniec sesji (limit użycia): następne dashboard:7. Czeka na ocenę: brak. Decyzje: brak.

## 2026-11-21 — sesja 2 (cele: docs/plans/dashboard.md, kroki 7–13; urządzenie: agent-browser)
- 2026-11-21 dashboard:7 DONE — opus — widok Nawyki (views.js), commit acfc5f8; 173 testy OK
- 2026-11-21 dashboard:8 DONE — opus — /api/sessions, /api/session/<id>, lista i oś czasu sesji; commit 44f7237; 181 testów OK
- 2026-11-21 dashboard:9 DONE — opus — /api/trends + widok Trend; commit b2561a6; 191 testów OK; trends 9 s zimny start, 2,6 s ciepły
- 2026-11-21 dashboard:10 DONE — opus — series w każdej zakładce (api.Axis); commit 16a75fb; 193 testy OK
- 2026-11-21 dashboard:11 DONE — opus — work.py + /api/work + zakładka Efektywność; commit 7352cee; 198 testów OK
- 2026-11-21 dashboard:12 DONE — sonnet — README sekcja Dashboard, docs/dashboard.png (--private), wersja 1.4.0; 198 testów OK; uwaga: zimne /api/habits ~25 s
- 2026-11-21 dashboard:13 DONE — sonnet/medium — 199 testów OK, venv install OK, 9 widoków pl/en/360px/private; naprawione prośby 667=667 i overflow 360px; commit a2d5398
Koniec sesji: plan zakończony (13/13). Czeka na ocenę: brak. Decyzje: koszt szukania (subagenci), sekcja ## Koordynacja w CLAUDE.md.

## 2026-11-28 — sesja (cele: docs/plans/dashboard-review-fixes.md, kroki 1–28; urządzenie: agent-browser, port ≠ 8765)
- 2026-11-28 dashboard-review-fixes:1 DONE — opus/high — B1/B2/B3 liczby z całej rozmowy (Call.prev/next/later/ttl_before); 287 testów OK; commit d4a37a5
- 2026-11-28 dashboard-review-fixes:2 DONE — opus/medium — E1 result_weight(tokens, res): zapis 1h/5m, later−1, długi prompt; 291 testów OK; commit cd397a8
- 2026-11-28 dashboard-review-fixes:3 DONE — sonnet/medium — B4/B5/B14 period_span, partial_weeks/week_coverage z zakresem; 297 testów OK; commit e67f64d
- 2026-11-28 dashboard-review-fixes:4 DONE — opus/medium — B6/B7/C10c trend now=ostatni pełny tydzień, current=w toku; 19 testów trends OK; commit 508f808; uwaga: ±2 pkt Trend≠Nawyki z _skills_cost() None w trendzie → dorzucone do kroku 23
- 2026-11-28 dashboard-review-fixes:5 DONE — sonnet/medium — B8/B9/B13 ctx_growth od 100k, skill-data -l, count_commits; 301 testów OK; commit 85c2a81
- 2026-11-28 dashboard-review-fixes:6 DONE — sonnet/medium — B11/B12 c_turns_model przy filtrze, weight_long/long_from; 30 testów api OK; commit a149ea2
- 2026-11-28 dashboard-review-fixes:7 DONE — sonnet/medium — B16/B15 fmt_tok/fmtTok zaokrąglenie przed jednostką, dec() przecinek; 20 testów OK; commit 2ccc4e1
- 2026-11-28 dashboard-review-fixes:8 DONE — sonnet/medium — B15 odmiana {n|…} w t(), fmt_num w werdyktach; 59 testów OK; commit 154ec1c; pominięte n_res_sub/n_skills_sub/w_days_active
- 2026-11-28 dashboard-review-fixes:9 DONE — opus/medium — C1/C2/C12a active/continued, prawdziwy start, pager; 33 testy api OK; commit 27abf79
- 2026-11-28 dashboard-review-fixes:10 DONE — sonnet/medium — E4/E5/S5 sub_share, „bez narzędzi” w donucie, ≈ koszt wyników; 33 testy api OK; commit 225a586
- 2026-11-28 dashboard-review-fixes:11 DONE — sonnet/low — C4/C5/C6/C8a/C8b/E3 teksty, neutralBadge, work.definition; 68 testów OK; commit e967a45
- 2026-11-28 dashboard-review-fixes:12 DONE — sonnet/medium — C11 Namer.mcp, mcp-N w tools/session i activity; 44 testy OK; commit 4ef7666; do sprawdzenia w kroku 21: classify_tool w rozkładzie aktywności
- 2026-11-28 dashboard-review-fixes:13 DONE — opus/medium — S1/S2/C3 LONG_CONTEXT=200k, long_buckets_sub_pct, avg_weighted główna; 312 testów OK; commit 1cc3298
- 2026-11-28 dashboard-review-fixes:14 DONE — opus/medium — S3 ttl_main/ttl_sub, ttl_sessions {main,sub}, słupki zamiast donuta; 48 testów OK; commit 66a0d51
- 2026-11-28 dashboard-review-fixes:15 DONE — opus/medium — E2/S4 waste bez przyrostu kontekstu, CAUSE_SUB_EXPIRED; 315 testów OK; commit bb02c22
- 2026-11-28 dashboard-review-fixes:16 DONE — sonnet/medium — C8c by_ttl_gap within/past, k_gap_hint; 316 testów OK; commit 49b6049
- 2026-11-28 dashboard-review-fixes:17 DONE — sonnet/medium — H3/H4 avoidable_waste/avoidable_count (expired+model), ttl_main w radzie; 319 testów OK; commit 60cadc8; do sprawdzenia w 28: etykiety views.js/report_text z rb.count
- 2026-11-28 dashboard-review-fixes:18 DONE — sonnet/medium — S6 by_activity_sub, progi w tips.py, action_explore(delegate); 323 testy OK; commit 4bbdaab
- 2026-11-28 dashboard-review-fixes:19 DONE — sonnet/medium — S7/H10 werdykt output główna/sub, concise_rule_found z cwds, SKILL.md; 324 testy OK; commit 65d088e
- 2026-11-28 dashboard-review-fixes:20 DONE — sonnet/medium — H2/H1/H11 few_calls w conclusion_text, s_hints_uncertain, teksty o nakładaniu i heurystykach; 86 testów OK; commit 2921513
- 2026-11-28 dashboard-review-fixes:21 DONE — sonnet/low — H5/H6/H7 cheaper_ratio()≈2×, teksty kart, MCP w big_results przy --private; 87 testów OK; commit 813c573
- 2026-11-28 dashboard-review-fixes:22 DONE — sonnet/medium — H8 repeat_ids, koszt = suma result_weight powtórzonych Read; 328 testów OK; commit 7638878
- 2026-11-28 dashboard-review-fixes:23 DONE — sonnet/medium (wznowiony po limicie API) — H9 koszt skilli per rozmowa + B7 card_of liczy _skill_usage (Trend=Nawyki); 330 testów OK; commit b6d3352; 4 pliki kodu (zgłoszone)
- 2026-11-28 dashboard-review-fixes:24 DONE — opus/medium — C7/C10a opts.partial w wykresach, chosenSplit; 330 testów OK; commit beb79f4; zostaje: Axis w innych widokach liczy niepełny tydzień od dni z danymi, week_coverage flaguje puste tygodnie przed danymi → krok 28
- 2026-11-28 dashboard-review-fixes:25 DONE — sonnet/medium — C9 top_activities dla Bash, mean_listing_tokens/mean_unused_tokens; 331 testów OK; commit 961a07a
- 2026-11-28 dashboard-review-fixes:26 DONE — sonnet/medium — C13 approx_models, _model_warnings na Modele/Cache/Kontekst; ceny bez zmian; 57 testów OK; commit 1f726ab
- 2026-11-28 dashboard-review-fixes:27 DONE — sonnet/low — C12b find_session: pełne id lub prefiks ≥ 6 znaków (także CLI --session); 147 testów OK; commit 88b3d47
- 2026-11-28 dashboard-review-fixes:28 DONE — opus — 337 testów OK, UI pl/en/360px/private; naprawione: wyciek MCP w aktywnościach przy --private, Axis od period_span, odmiana, README --session; commit 9d03d47
Koniec sesji: plan zakończony (28/28). Czeka na ocenę: brak. Decyzje: ceny modeli 5.5, minimalna próbka per obszar (H2), względny próg karty output, docs/reviews do repo?
- 2026-11-28 dashboard-review-fixes:29 DONE — opus/high — H2 pełna: MIN_SAMPLE per nawyk (≥3 rozmowy; wyniki/odczyty: ≥3 rozmowy i ≥20), rated/areas w API; 347 testów OK; commit 2d72655; zostaje: odmiana „wywołania” w podpowiedzi Trendu

## 2026-11-28 — sesja (cele: docs/plans/dashboard-critique-fixes.md; urządzenie: agent-browser, tylko krok 16)
- 2026-11-28 dashboard-critique-fixes:1 DONE — sonnet/low — K26/K27/K5 skill-data: action|actions, czas aktywny + rozpiętość, odmiana; 18 testów OK
- 2026-11-28 dashboard-critique-fixes:2 DONE — sonnet/medium — output: próg dla sumy, by_model → na; 124 testy OK; odniesienie: output bad, 127 141 tok/prośbę, sub 69%
- 2026-11-28 dashboard-critique-fixes:3 DONE — sonnet/medium — heredoc: HEREDOC w classify.py, ciało wycięte w _shell_tokens; 354 testy OK
- 2026-11-28 dashboard-critique-fixes:4 DONE — opus/medium — REQUEST_KINDS, _mark_skill_commands (command→skill_command); 355 testów OK
- 2026-11-28 dashboard-critique-fixes:5 DONE — sonnet/medium — skill_command w zadaniach, sesjach i stronie sesji; output bad, 5,02% (tuż nad 5%); 357 testów OK
- 2026-11-28 dashboard-critique-fixes:6 DONE — sonnet/low — skills na przy min_sample=False (karta sesji); 106 testów OK
- 2026-11-28 dashboard-critique-fixes:7 DONE — opus/medium — habit_score(items,total) wykładniczy, SCORE_TAU=25; 133 testy OK; zostaje: „±2 pkt” w dashboard.md przy starej skali; serwer 8765 wymaga restartu
- 2026-11-28 dashboard-critique-fixes:8 DONE — sonnet/medium — przebudowa tylko przy pustym cache, compact tego samego pliku, rebuilds.avoidable_pct; 89 testów OK
- 2026-11-28 dashboard-critique-fixes:9 DONE — sonnet/medium — CAUSE_BG_WAIT (przerwa z samym powiadomieniem); 119 testów OK
- 2026-11-28 dashboard-critique-fixes:10 DONE — sonnet/medium — teksty Cache: k_waste_avoid, bg_wait w podpowiedziach, HELP waste; 108 testów OK
- 2026-11-28 dashboard-critique-fixes:11 DONE — sonnet/medium — porównania: k=1 neutralne, krótkie połówki orientacyjne, compare.today_left_out; 68 testów OK

## 2026-12-01 — sesja (cele: dashboard-critique-fixes 12–16, potem dashboard-raw-lang; urządzenie: przeglądarka przez weryfikatora)
- 2026-12-01 dashboard-critique-fixes:12 DONE — sonnet/low — K16 średnia na rozmowę, k_files_hint bez progu 5%; K5/K15 były już zrobione; 42 testy OK
- 2026-12-01 dashboard-critique-fixes:13 DONE — sonnet/low — fmt_tok_local w tekstach nawyków; K8/K25 były już zrobione; 103 testy OK
- 2026-12-01 dashboard-critique-fixes:14 DONE — sonnet/medium — oś czasu przycięta (clip w day_range/filled_periods); otwarty koniec = ostatni dzień danych; 2 stare testy osi dostosowane; 73 testy OK
- 2026-12-01 dashboard-critique-fixes:15 DONE — sonnet/medium — Rozrzut sesji: neutralne teksty; werdykt modelu z typem agenta; 77 testów OK
- 2026-12-01 dashboard-critique-fixes:16 DONE — sonnet/medium — 394 testy OK; przeglądarka pl/en; 2 FAIL weryfikatora fałszywe; from/to tylko z p=custom → Ograniczenia
- 2026-12-01 dashboard-raw-lang:1 DONE — opus — use_lang per wątek, ciasteczko ctr-lang, pamięć DataStore per język, przycisk PL/EN; 401 testów OK; przeglądarka PASS
- 2026-12-01 dashboard-raw-lang:2 DONE — opus — Dash.wtok, przełącznik surowe (localStorage), long_sessions.raw; 403 testy OK; przeglądarka PASS; dubel w tabelach z kolumną surowe → do kroku 3
- 2026-12-01 dashboard-raw-lang:3 DONE — sonnet/medium — bez dubla surowych w tabelach z kolumną surowe; 403 testy OK; przeglądarka PASS pl/en, 1280/390 px
Koniec sesji: oba plany zakończone. Czeka na ocenę: brak. Decyzje: brak. Zmiany niezacommitowane.

# Postęp: poprawki dashboardu po krytyce metryk z 2026-11-28 (K1–K27)

Plan: [dashboard-critique-fixes.md](dashboard-critique-fixes.md)

## Krok 1 (2026-11-28) — DONE
- `_habit_line`: działanie z `action` albo `actions[0]` (K26); `session_summary`: czas aktywny + rozpiętość, odmiana przez `plural()` (K27, K5).
- Testy: `tests.test_skills` 18 OK (2 nowe); `skill-data optimize` kod 0; `session -l en` OK.

## Krok 2 (2026-11-28) — DONE
- K20: zdanie o progu porównuje sumę na prośbę z `OUTPUT_GOOD_TOKENS` i podaje udział subagentów; koszt bez zmian.
- K21: `habits(..., by_model=)` → `_Ctx.by_model` → `output` = `na` z tekstem o filtrze modelu; przekazane w `DataStore.habits`, `_week_card` i oknach porównania (`card_of(..., by_model=)`).
- Testy: `tests.test_habits tests.test_dashboard_api tests.test_trends` 124 OK (nowe: suma > progu przy częściach < progu; `by_model`; filtr modelu w `store.habits`/`trends`).
- Punkt odniesienia dla kroku 5 (dane właściciela, `/api/habits` bez filtrów): `output` status `bad`, `cost_pct` 5,24, wartość 127 141 tokenów na prośbę, subagenci 69%.

## Krok 3 (2026-11-28) — DONE
- K1: `HEREDOC` przeniesiony do `classify.py` (publiczny), `work.py` go importuje; `_shell_tokens` wycina ciało heredoca przed zamianą `\n` na `;`. `$B` bez zmian.
- Testy: `tests.test_waste tests.test_work tests.test_hotspots` 37 OK; `discover -s tests` 354 OK (nowe: heredoc python3, `cat <<EOF > f`, `$B`).

## Krok 4 (2026-11-28) — DONE
- K2: `transcripts.REQUEST_KINDS = ("prompt", "skill_command")`; `_Loader.result()` przeklasyfikowuje `command` na `skill_command`, gdy pierwsze słowo bez `/` jest w `SessionMeta.skills` (lista skilli bywa w pliku po poleceniu). `waste._skill_usage` bierze oba rodzaje komend jako użycie; `stats.aggregate` liczy `turns` po `REQUEST_KINDS`.
- Test `SlashCommandTest.test_a_skill_called_by_slash_is_a_request` (lista skilli po poleceniach `/koordynator plan.md`, `/model opus`, `/compact`) — pada na kodzie sprzed kroku.
- Testy: `tests.test_waste tests.test_habits tests.test_end_to_end` 111 OK; `discover -s tests` 355 OK.
- Do kroku 5: zadania (`work.py`), lista sesji i strona sesji liczą jeszcze tylko `prompt`; temat sesji celowo tylko z `prompt`.

## Krok 5 (2026-11-28) — DONE
- K2: `work_units`, `session_rows`, `session_detail` liczą `p.kind in REQUEST_KINDS`; `session_json` podaje `skill_command` jako `kind: "prompt"` (JS bez zmian).
- Testy: `test_work.test_skill_called_by_slash_is_a_task`, `test_dashboard_api.SlashSkillTest` (`_ServerCase.make` do podmiany danych); `tests.test_work tests.test_dashboard_api` 51 OK; `discover -s tests` 357 OK.
- Karta `output` (`/api/habits` bez filtrów, serwer na porcie 8791): przed K2 (krok 2) `bad`, cost_pct 5,24, 127 141 tokenów na prośbę; po kroku 5 `bad`, cost_pct 5,02, 125 721 tokenów na prośbę. Status bez zmian, nadal blisko granicy 5% (`COST_BAD_PCT`); progów nie ruszano.

## Krok 6 (2026-11-28) — DONE
- K19: `_skills` przy `min_sample=False` zwraca `na` „Oceniane dla okresu, nie dla jednej rozmowy…” (przed sprawdzeniem `few`).
- Testy: `test_habits.test_skills_session_card_is_not_rated`, `test_dashboard_api.test_session_card_skills_for_period_only`; `tests.test_habits tests.test_dashboard_api` 106 OK.

## Krok 7 (2026-11-28) — DONE
- K22: `habit_score(items, total)` = `round(100 · e^(−S/SCORE_TAU))`, `SCORE_TAU = 25`, S = suma `pct(cost_weighted, total)` obszarów ocenionych; `SCORE_POINTS`/`SCORE_FLOOR` usunięte (nic innego ich nie używało). `habits_json` i `trends.card_of` (`stats.weighted`) wołają tę samą funkcję; `do_first` bez zmian.
- Wynik zaokrąglony daje 0 dopiero przy S > ok. 132% (25 · ln 200); status nie wchodzi do wzoru, więc obszar „ratio” bez kosztu (`project_map`) nie wpływa na wynik.
- Podpowiedzi `h_score_hint`, `ot_score_hint`, `tr_score_hint` (PL/EN) ze wzorem i przykładem 22% → 41; w `h_score_hint` zdanie „nie sumuj kosztów” zastąpione „S to miara do porównań, nie dokładna kwota straty” (wzór sam sumuje koszty). `tooltips.py`, `report_*.py`, `skills.md` nie opisują wyniku.
- Testy: `ScoreTest` w `test_habits` (wzór, przypadki z weryfikacji, losowa monotoniczność 300 prób ze statusem z `_cost_status`), `test_trends.test_week_score_is_the_habit_score_of_its_card`, `test_dashboard_js.ScoreHintTest`; `tests.test_habits tests.test_trends tests.test_dashboard_api tests.test_dashboard_js` → 133 OK. Na danych właściciela nie sprawdzano (serwer 8765 ma stary wynik w pamięci do restartu).

## Krok 8 (2026-11-28) — DONE
- K9: `iter_rebuilds` pomija wywołanie z `cache_read >= 0.5 * prev.context`. K11: `_find_rebuilds` i `_timeline_calls` biorą kompaktowania tylko z `file_key == call.file_key`. K12: `/api/cache` → `rebuilds.avoidable_pct` = `pct(avoidable_waste(rb), total)`.
- Testy w `test_rebuild_causes` (cache hit, kompaktowanie innego pliku, oś czasu, `avoidable_pct`); `tests.test_rebuild_causes tests.test_cache_usage tests.test_dashboard_api tests.test_end_to_end` → 89 OK.

## Krok 9 (2026-11-28) — DONE
- K24: `CAUSE_BG_WAIT = "bg_wait"` w `CAUSES` (przed `other`), nazwa w `cause_name`. `rebuild_cause(..., prompts=())`: główna rozmowa po przerwie > ttl, bez prośby (`REQUEST_KINDS`) i z ≥ 1 `notif` w `(prev.time, call.time]` → `bg_wait`; subagent nadal `expired_sub`. `meta.prompts` przekazane w `_find_rebuilds` i `_timeline_calls`. `avoidable_*` i karta `cache` liczą tylko `expired`/`model`, więc bez zmian kodu (test).
- Testy w `test_rebuild_causes`; `tests.test_rebuild_causes tests.test_habits tests.test_end_to_end` → 119 OK.

## Krok 10 (2026-11-28) — DONE
- K10/K3/K14: `k_gap_hint` (przerwy subagentów razem z główną rozmową; koszt wywołania kompaktującego nie liczony), `k_ttl_hint` (subagenci: zwykle się nie opłaca) — pl i en.
- K12: karta `k_waste` ma drugi wiersz `k_waste_avoid` z `rb.avoidable_pct`; `HELP["waste"]` wyjaśnia różnicę.
- K24: `k_cause_hint` i zdania `_cache` w `habits.py` wymieniają czekanie na zadanie w tle.
- Testy: `test_dashboard_js.CacheTextsTest`, `test_habits.test_cache_verdict_names_background_wait`; `tests.test_dashboard_js tests.test_dashboard_server tests.test_habits` → 108 OK.

## Krok 11 (2026-11-28) — DONE
- K6: `STABLE_ABS["%"] = 1.0` (komentarz: szum 0,3–2 p.p.); przy `k === 1` strzałki Trendu neutralne (`changeRow(..., neutral)`) i dopisek `tr_cmp_indicative` w nagłówku.
- K7: `compare.today_left_out` w `work_json`; panel Przed / po pokazuje `w_today_out` i `w_short` (połówka < 7 dni, odmiana `{n} {n|dzień|dni|dni}`), kolor `per_unit` bez zmian.
- Testy: `trends.change(3, 3.9, "%")` → same; `WorkTodayLeftOutTest`; `ComparisonTextsTest`; `tests.test_trends tests.test_dashboard_api tests.test_dashboard_js` → 68 OK.

## Krok 12 (2026-12-01) — DONE
- K5/K15 (odmiana pl, przecinki, wagi w `tooltips.py`) były już w drzewie z wcześniejszych kroków; wagi zgodne z `pricing.model_weight` (Opus 5.5 x0,8).
- K16: karta „Nieużywane skille” bierze `d.skills.mean_unused_tokens`, `n_skills_sub` mówi „na rozmowę” / „per conversation”.
- K13: `k_files_hint` odsyła do kosztu na karcie „Ponowne odczyty plików” zamiast progu 5%.
- Test `StepTwelveTextsTest`; `tests.test_dashboard_js tests.test_dashboard_server` → 42 OK.

## Krok 13 (2026-12-01) — DONE
- K8 (zapisane linie) i K25 (EN COST_GOOD_PCT, komentarz progu) były już w drzewie; dodano `fmt_tok_local` w `formatting.py` i użyto jej w `habits.py` (K5), test w `tests/test_units.py`, tabela miar w `dashboard.md` („zapisane linie”).

## Krok 14 (2026-12-01) — DONE
- `day_range`/`filled_periods` mają `clip`; `dashboard_kind`, `timeline_json`, `Axis` przekazują `span` (`period_span`). Początek: `max(from lub początek magazynu, początek magazynu)`; koniec: `min(to lub ostatni dzień danych, dziś)` — otwarty koniec zostaje na ostatnim dniu danych (inaczej oś bez filtra sięgałaby dziś).
- Testy: `tests/test_dashboard_api.py` (przycięcie `from`, `to` w przyszłości, projekt później, rodzaj osi); dwa istniejące testy osi dostosowane. `test_dashboard_api test_end_to_end` → 73 OK.

## Krok 15 (2026-12-01) — DONE
- K18: `sc_title`/`sc_q_bl`/`sc_hint` (pl, en) w `views.js`; K23: `_Facts.saving_by_type` w `habits._collect`, werdykt `_model` podaje typ z największą oszczędnością (główna rozmowa = „główna rozmowa”, typ użytkownika przez `Namer`). Test w `tests/test_habits.py`; `tests.test_habits tests.test_dashboard_js` → 77 OK. Docs: `dashboard.md`.

## Krok 16 (2026-12-01) — DONE
- `python3 -m unittest discover -s tests` → 394 OK; `skill-data optimize` i `session` (pl, `-l en`) bez błędu.
- Przeglądarka (weryfikator, serwery 8871 pl / 8872 en, zatrzymane): Nawyki (opis wyniku, Długość odpowiedzi bez sprzeczności, filtr modelu → brak danych), Trend (linia, pasy, „jeden tydzień — orientacyjnie”), Cache (do uniknięcia 5,9%, czekanie na zadanie w tle), Narzędzia (brak „EOF”, średnia na rozmowę), Efektywność (zapisane linie, krótkie połówki, dzisiejsze zadania), Przegląd (oś przycięta przy `p=custom`), przecinki i liczby mnogie w pl — OK.
- Dwa „FAIL” weryfikatora to nieporozumienia: (a) tekst „Oceniane dla okresu” jest w werdykcie obszaru `skills` karty nawyków sesji (sprawdzone w `/api/session/<id>`, pl i en), a nie w liście „Skille” z narzędziami; (b) tytuł rozrzutu zostaje wg kroku 15 („jeśli obiecuje tanie”) — zmieniono `sc_q_bl` i podpowiedź.
- Zrzuty (poza repo): `/tmp/claude-1000/-home-darek-projects-claude-token-report/bf4da86b-e775-4818-bd22-5854ec05e59f/scratchpad/*.png` (habits, trend*, cache, tools, sessions, session, work, overview_*).
- Mapa K# → krok: K1–K16, K18–K27 [x] (kroki 1–15 DONE), K17 poza zakresem, weryfikacja końcowa [x].

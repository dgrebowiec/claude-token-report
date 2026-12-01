# Plan: poprawki dashboardu po krytyce metryk z 2026-11-28 (K1–K27)

## Statusy kroków

| # | Krok | Status |
|---|------|--------|
| 1 | `skill-data`: `optimize` bez awarii, sesja z czasem aktywnym i odmianą | DONE |
| 2 | Długość odpowiedzi: próg dla sumy, brak oceny przy filtrze modelu | DONE |
| 3 | Polecenia powłoki: treść heredoca nie jest poleceniem | DONE |
| 4 | Skille wywołane przez `/nazwa` liczone jako prośby: wczytanie i liczniki | DONE |
| 5 | Skille wywołane przez `/nazwa`: zadania, sesje, strona sesji; ponowna ocena Długości odpowiedzi | DONE |
| 6 | Karta sesji: obszar „Skille” oceniany tylko dla okresu | DONE |
| 7 | Wynik nawyków: wzór wykładniczy, który nigdy nie rośnie przy wzroście kosztu | DONE |
| 8 | Cache: przebudowa tylko przy pustym cache, kompaktowanie tego samego pliku, udział do uniknięcia | DONE |
| 9 | Cache: czekanie na zadanie w tle jako osobna przyczyna | DONE |
| 10 | Cache: teksty kart i podpowiedzi (przerwy subagentów, „do uniknięcia”, czas życia, kompaktowanie) | DONE |
| 11 | Porównania okresów: jeden tydzień i krótkie połówki jako orientacyjne | DONE |
| 12 | Teksty dashboardu: odmiana, przecinki, wagi z cennika, skille na rozmowę, ponowne odczyty | DONE |
| 13 | Teksty w Pythonie: zapisane linie, drobne w nawykach, przecinek w werdyktach | DONE |
| 14 | Oś czasu przycięta do danych i dzisiejszego dnia | DONE |
| 15 | Rozrzut sesji i Wybór modelu: neutralna nazwa pola, typ agenta w werdykcie | DONE |
| 16 | Weryfikacja końcowa | DONE |

Statusy: `TODO` — nie zaczęty, `IN_PROGRESS` — w trakcie (może być tylko jeden), `DONE` — ukończony i zweryfikowany.

## Jak korzystać z tego planu

- **Człowiek:** przeczytaj „Kontekst” i „Cel”; stan prac widać w tabeli wyżej, szczegóły
  w [`dashboard-critique-fixes_progress.md`](dashboard-critique-fixes_progress.md), dokumentację funkcjonalności
  w [`docs/references/dashboard.md`](../references/dashboard.md) i [`docs/references/skills.md`](../references/skills.md).
- **Agent, polecenie „kontynuuj PLAN”:** jeśli jest krok `IN_PROGRESS`, dokończ go
  (najpierw przeczytaj jego ostatni wpis w `dashboard-critique-fixes_progress.md`); jeśli nie ma, weź pierwszy `TODO`,
  którego zależności są `DONE`. Realizuj **jeden krok**, potem zrelacjonuj wynik i zatrzymaj się.
- Przed rozpoczęciem kroku ustaw mu `IN_PROGRESS`; `DONE` ustaw dopiero, gdy spełnione są
  wszystkie kryteria akceptacji i przeszła weryfikacja.
- W trakcie prowadź równolegle: dziennik `dashboard-critique-fixes_progress.md` (co zrobiono, wyniki, problemy)
  oraz dokumentację wskazaną w kroku.
- Nie zmieniaj po cichu treści kroków. Odstępstwo → wpis w dzienniku i w sekcji „Zmiany planu”.
- **Nie twórz issues ani epików na GitHubie.** W tym projekcie cały plan żyje w repo (decyzja właściciela),
  także przy ponad 5 krokach.
- **Wejście kroku** wymienia pliki kodu (najwyżej 3) z zakresami linii. Pliki testów w `tests/` dochodzą ponad ten
  limit: każdy krok może dopisać lub poprawić testy. Numery linii dotyczą commitu `2d72655` (HEAD `dashboard`
  w chwili pisania planu; tego samego commitu dotyczą numery w dokumencie weryfikacji). Po wcześniejszych krokach
  linie się przesuwają: szukaj wtedy po nazwie funkcji lub klucza, które krok podaje.
- **Teksty UI są dwujęzyczne.** Każda zmiana etykiety lub podpowiedzi w `views.js` / `dashboard.js` zmienia klucz
  w słowniku `D.i18n.pl` i ten sam klucz w `D.i18n.en`; teksty w Pythonie mają obie wersje w `L(pl, en)`. Polska
  odmiana w JS: składnia `{n|forma1|forma2-4|forma5+}` (np. `{n|sesja|sesje|sesji}`), w Pythonie `i18n.plural(n, pl, en)`.
- **Serwer do sprawdzeń:** `python3 -m token_report.dashboard --port <wolny port> --no-browser`. **Nigdy port 8765**
  (tam działa serwer właściciela, nie zatrzymuj go). Zrzuty ekranu i pliki próbne trzymaj w katalogu tymczasowym
  poza repo.

## Kontekst (skąd ten plan)

Gałąź `dashboard` dodaje do `claude-token-report` lokalny dashboard (`claude-token-report dashboard`, kod
w `token_report/dashboard/` i `token_report/assets/dashboard/`), który ma uczyć oszczędnego korzystania z Claude Code.
Wcześniejszy audyt (plan [`dashboard-review-fixes.md`](dashboard-review-fixes.md), 29 kroków) jest zakończony.
2026-11-28 powstała krytyka metryk [`docs/reviews/2026-11-28-dashboard-critique.md`](../reviews/2026-11-28-dashboard-critique.md)
z pozycjami K1–K27, a potem niezależna weryfikacja
[`docs/reviews/2026-11-28-dashboard-critique-verification.md`](../reviews/2026-11-28-dashboard-critique-verification.md):
każda pozycja odtworzona na danych właściciela, z werdyktem (19 PRAWDZIWE, 8 CZĘŚCIOWO, 0 FAŁSZYWE), ważnością
i poprawką. **Weryfikacja wiąże:** gdzie koryguje krytyka (K1, K2, K4, K6, K7, K10, K18, K19, K23), plan stosuje
poprawkę z weryfikacji.

Najważniejsze ustalenia, na których plan stoi:
- `skill-data optimize` (skill `/token:optimize`) pada z `KeyError: 'action'`, gdy problemów jest więcej niż 3 (K26).
- Karta „Długość odpowiedzi” porównuje z progiem 100k części (główna rozmowa, subagenci), a koszt liczy z sumy, więc
  pisze „nie przekracza progu” i daje „Źle” (K20); przy filtrze modelu dzieli wyjście jednego modelu przez prośby
  całych sesji (K21).
- Parser Bash bierze treść heredoca za polecenia (rodzina „EOF”, fałszywy skill „run”) (K1); `/skill args` ma
  `kind="command"` i nie liczy się jako prośba (K2).
- Wynik ogólny nawyków to średnia ważona kosztem, więc rośnie, gdy dobry obszar się pogarsza (K22).
- Karta „Skille” na stronie sesji zawsze daje „brak danych” (K19).

**Decyzje użytkownika** (2026-11-28, dosłownie lub wiernie):
- „ok przygotuj poprawki” — naprawiamy wszystkie pozycje z werdyktem PRAWDZIWE lub CZĘŚCIOWO, także oznaczone
  w weryfikacji „później” (K4, K7, K13, K15, K18, K23, K24, K3-opis). Poza zakresem: K17 (weryfikacja: „nie”)
  i szacunek kosztu kompaktowania z K3 (niesprawdzalny z transkryptu).
- K22: wynik = `100 · exp(−Σ cost_pct / 25)` (τ = 25, stała nazwana w kodzie), zaokrąglony; pasy 40/75 na Trendzie
  zostają; test monotoniczności (wzrost kosztu dowolnego obszaru nigdy nie podnosi wyniku); spójność wyniku Trendu
  i Nawyków; zaktualizować podpowiedź opisującą wynik i dokumentację.
- K22, dopisane przez właściciela: podpowiedź „?” przy wyniku ogólnym na Nawykach i przy linii wyniku na Trendzie
  (PL i EN) mówi prostymi słowami, jak liczony jest wynik: `100·e^(−suma kosztów obszarów/25)`, czyli każdy 1 p.p.
  straty odbiera ok. 4% wyniku, wynik nie spada do zera, a gdy koszt któregokolwiek obszaru rośnie, wynik zawsze
  spada (nigdy nie rośnie); z przykładem „suma 22% → ok. 41”. Ta sama treść w `docs/references/dashboard.md`
  w sekcji o wyniku nawyków; jeśli dashboard ma osobną stronę lub sekcję pomocy — także tam.
- Kolejność grup jak w „Proponowanej kolejności napraw” weryfikacji: skill-data → Długość odpowiedzi → parser
  (K1, K2) → karta sesji (K19) → wynik (K22) → cache → porównania okresów → teksty → reszta „później”. Po K2
  sprawdzić status karty „Długość odpowiedzi” (granica 5%).
- Ostatni krok: „Weryfikacja końcowa” — pełne testy, przejście po stronach dashboardu na własnym porcie (zrzuty
  przez agenta `weryfikator` / skill `agent-browser`), naprawa porażek; Model: sonnet, Effort: medium.
- Commit po każdym kroku na gałęzi `dashboard`, bez PR i bez push, komunikaty commitów po angielsku; nigdy
  `git add` zrzutów ani plików tymczasowych (bez `git add -A` / `git add .`).
- Każdy krok: najwyżej 3 pliki kodu, około 40 wywołań narzędzi; pozycje dotykające tych samych plików i funkcji
  zgrupowane, żeby kroki się nie nakładały.

**Odrzucone warianty** (wszystkie za weryfikacją):
- K1: pomijanie słów zaczynających się od `$` — `$B` to prawdziwe polecenie (`B=agent-browser; $B eval …`),
  pominięcie dałoby rodzinę `eval`.
- K2: kryterium „polecenie ma argumenty” — `/model opus`, `/effort high`, `/compact <instrukcja>` mają argumenty,
  a nie są prośbą o pracę. Kryterium: nazwa polecenia jest na liście skilli sesji (`SessionMeta.skills`).
- K6: `MIN_WEEKS = 4` — wyłączyłoby Trend całkiem (dziś są 3 pełne tygodnie).
- K7: zmiana koloru `per_unit` — kolor to świadoma decyzja C6 poprzedniego planu.
- K10: dwa słupki na wykresie przerw — wystarczy zdanie w podpowiedzi.
- K19: pominięcie minimum próbki na karcie sesji — dałoby w każdej sesji „prawie wszystkie skille nieużywane”.
- K23: filtr „myślenie > 40%” — wyzerowałby kartę bez sprawdzenia.
- K18: zmiana osi rozrzutu na trafienie cache — osobna decyzja projektowa.
- K22: `100 − k·Σ cost_pct` z dolnym progiem 0 — właściciel wybrał wariant wykładniczy (nie spada do zera).

**Ograniczenia i założenia:**
- Python ≥ 3.8, bez nowych zależności (`dependencies = []`), bez CDN na stronie.
- Raporty CLI (`text`, `--html`, `--md`) korzystają ze wspólnego kodu (`classify.py`, `transcripts.py`, `stats.py`);
  gdy kroki 3, 4, 8, 9 zmieniają liczby, zmieniają się też tam — to zamierzone.
- Liczby z krytyki i weryfikacji (np. 527 uruchomień „EOF”, Σ kosztów ok. 22%) pochodzą z danych właściciela i służą
  tylko za ilustrację; testy budują własne syntetyczne transkrypty (wzór: `tests/test_dashboard_api.py`,
  `tests/test_end_to_end.py`, `tests/test_habits.py`).
- Dashboard nie ma osobnej strony pomocy (sprawdzone przy pisaniu planu): pomoc to podpowiedzi `hint` paneli
  w `views.js` i teksty „?” z `token_report/tooltips.py` (`HELP`, podawane przez `Dash.help`).

**Mapa: pozycja K# → krok:**

| pozycja (werdykt) | krok |
|---|---|
| K1 — heredoc jako polecenia (PRAWDZIWE) | 3 |
| K2 — `/skill args` nie jest prośbą (PRAWDZIWE) | 4 (wczytanie, prośby), 5 (zadania, sesje, status karty) |
| K3 — koszt kompaktowania niewidoczny (PRAWDZIWE) | 10 (opis w podpowiedzi i „Ograniczeniach”); szacunek poza zakresem |
| K4 — zakres dat poza danymi rysuje lata i przyszłość (PRAWDZIWE) | 14 |
| K5 — resztki bez odmiany i z kropką (PRAWDZIWE) | 1 (`skill-data`), 12 (JS, `tooltips.py`), 13 (werdykty nawyków) |
| K6 — Trend z 1 tygodnia, tolerancja < szum (CZĘŚCIOWO) | 11 |
| K7 — „tokeny na jednostkę” z połówek po 3 dni (CZĘŚCIOWO) | 11 |
| K8 — „zmienione linie” to linie zapisane (PRAWDZIWE) | 13 |
| K9 — duży nowy wynik jako przebudowa (PRAWDZIWE) | 8 |
| K10 — „przerwy w subagentach osobno” — w wykresie nie (PRAWDZIWE) | 10 |
| K11 — kompaktowanie innego pliku jako przyczyna (PRAWDZIWE) | 8 |
| K12 — 11,3% vs 7,0% bez wyjaśnienia (CZĘŚCIOWO) | 8 (liczba), 10 (wiersz karty, podpowiedź) |
| K13 — ponowne odczyty: trzy progi (CZĘŚCIOWO) | 12 |
| K14 — zachęta do `subagentPromptCacheTtl` (PRAWDZIWE) | 10 |
| K15 — wagi w podpowiedziach niezgodne z cennikiem (CZĘŚCIOWO) | 12 |
| K16 — nieużywane skille: suma vs średnia (PRAWDZIWE) | 12 |
| K17 — opisy skilli stawką wyników narzędzi (CZĘŚCIOWO, „nie”) | poza zakresem |
| K18 — oś „cena tokena” mierzy długość sesji (CZĘŚCIOWO) | 15 |
| K19 — karta „Skille” sesji zawsze „brak danych” (PRAWDZIWE) | 6 |
| K20 — „Długość odpowiedzi”: części pod progiem, a „Źle” (PRAWDZIWE) | 2 |
| K21 — „Długość odpowiedzi” przy filtrze modelu (PRAWDZIWE) | 2 |
| K22 — wynik ogólny rośnie, gdy obszar się pogarsza (PRAWDZIWE) | 7 |
| K23 — agent analizujący kod jako „prosty” (CZĘŚCIOWO) | 15 |
| K24 — „do uniknięcia” obejmuje czekanie na zadanie w tle (PRAWDZIWE) | 9 (przyczyna), 10 (teksty) |
| K25 — drobne w nawykach (EN „2%”, komentarz 500 linii) (PRAWDZIWE) | 13 |
| K26 — `skill-data optimize` pada z `KeyError` (PRAWDZIWE) | 1 |
| K27 — `skill-data session`: rozpiętość jako czas (PRAWDZIWE) | 1 |
| status „Długość odpowiedzi” po K2 (granica 5%) | 5 |
| weryfikacja końcowa (testy, przeglądarka pl/en) | 16 |

## Zatwierdzanie zmian

Domyślnie: commit na gałęzi `dashboard` po każdym zakończonym kroku, bez PR i bez `push`, bez merge do `main`.
Komunikaty commitów po angielsku (rozmowa po polsku). Do commitu wchodzą tylko pliki kroku, plan i dziennik; nigdy
zrzuty ekranu, logi, pliki próbne ani wyniki eksperymentów (bez `git add -A` / `git add .`). Nie commitować
`docs/plans/koordynator.md` ani `docs/reviews/` (zob. „Otwarte pytania” 3). Wyjątki (data — ustalenie):
- brak

## Cel i definicja ukończenia całości

Każda pozycja krytyki uznana przez weryfikację za prawdziwą lub częściowo prawdziwą jest naprawiona zgodnie
z poprawką z weryfikacji: `skill-data` działa, karty nawyków nie przeczą same sobie, wynik ogólny zachowuje się
monotonicznie i jest wyjaśniony w pomocy, parser poleceń i próśb liczy to, co użytkownik naprawdę zrobił, a teksty
mówią, co liczba obejmuje.

Plan jest skończony, gdy:
- każda pozycja z mapy „K# → krok” ma krok `DONE` albo jest w „Poza zakresem” z powodem;
- `python3 -m unittest discover -s tests` przechodzi, a każdy błąd liczbowy z kroków 1–9, 11 i 14 ma test, który
  bez poprawki nie przechodzi; krok 7 ma test monotoniczności wyniku;
- dashboard sprawdzony w przeglądarce (pl i en) w kroku 16;
- `docs/references/dashboard.md` i `docs/references/skills.md` opisują stan po zmianach.

## Poza zakresem

- **K17** — weryfikacja: „nie”. Zawyżenie ok. 1,2× (nie 1,5×), karta `skills` 0,49% („drobne”) nie zmieni statusu.
  Jeśli kiedyś: osobna stała ok. 2,5 znaku na token dla list skilli, po pomiarze na samym `skill_listing`.
- **K3 — szacunek kosztu kompaktowania** (osobna pozycja „kompaktowanie (szacunek)”) — niesprawdzalne z transkryptu:
  wywołanie streszczające nie zapisuje się, a założenie o trafieniu w cache przy kompaktowaniu nie ma potwierdzenia.
  Robimy tylko opis (krok 10).
- **K13 — próg terminala `REREAD_PCT = 20`** (`tips.py`) — inne narzędzie z innym zadaniem; zmienia się tylko
  podpowiedź w dashboardzie.
- **K6 — tolerancja z rozrzutu tygodni** — rozważyć, gdy będzie ≥ 6 tygodni historii.
- Warianty odrzucone w „Kontekście” (K1 `$`-słowa, K2 „ma argumenty”, K6 `MIN_WEEKS = 4`, K7 kolor, K10 dwa słupki,
  K18 zmiana osi, K19 opcja 1 krytyka, K23 filtr myślenia, K22 wariant liniowy).

## Mapa kodu

- `token_report/skill_data.py` — `_habit_line()` (21–22), `session_summary()` (25–40), `project_summary()` (43–62).
- `token_report/habits.py` — progi (45–103: `BIG_RESULT_TOKENS` 57, `MIN_SAMPLE` 79–95, `SCORE_POINTS` /
  `SCORE_FLOOR` 100–101), `conclusion_text()` (152–185), `_Facts` (213–247), `_collect()` (281–352), `_Ctx` (353–362),
  `_cache()` (392–465), `_model()` (544–583), `_skills()` (601–651), `_output()` (813–867), `_below_sample()`
  (1111–1129), `habits()` (1131–1153), `HabitScore` / `habit_score()` (1157–1182), `habits_json()` (1184–1206).
- `token_report/classify.py` — `_shell_tokens()` (115–125), `_split_commands()` (128–156), `file_commands()` (163–165),
  `command_family()` (220–246).
- `token_report/work.py` — `_SEGMENT` / `_HEREDOC` / `_QUOTED` (25–27), `measure_name()` (31–38), `count_commits()`
  (108–118), `work_units()` (161–206; prośby 192).
- `token_report/transcripts.py` — `Prompt` (26–30), `SessionMeta.compactions` / `skills` (39, 43), rodzaj wpisu
  użytkownika (366–380), `_Loader.result()` (396–414).
- `token_report/waste.py` — `_skill_usage()` (303–336; wykrywanie `/skill` 320–322, wzmianki 333).
- `token_report/stats.py` — `CAUSE_*` / `CAUSES` (113–118), `day_range()` (222–229), `filled_periods()` (232–252),
  `aggregate()` (300–337; `turns` 315), `iter_rebuilds()` (397–426), `rebuild_cause()` (429–439), `_find_rebuilds()`
  (442–464).
- `token_report/session_detail.py` — `session_detail()` (140–230; prośby 199).
- `token_report/report_text.py` — `cause_name()` (535–541), pętla przyczyn (584).
- `token_report/tips.py` — `avoidable_waste()` / `avoidable_count()` (50–57).
- `token_report/formatting.py` — `fmt_tok()` (10–20), `fmt_num()` (23–26). `token_report/i18n.py` — `plural()` (29).
- `token_report/tooltips.py` — `HELP`: `weighted` (19–24), `weight` / `mweight` (45–51), `waste` (128).
- `token_report/dashboard/api.py` — `Filters` (64–68), `DataStore.habits` (215–228), `session_rows` (238–292; prośby
  286), `session` (karta sesji 366–378), `trends` (386–416), `period_span` (418–426), `_week_card` (428–442),
  `dashboard_kind()` / `timeline_json()` (603–620), `Axis` (628–645), `work_json()` (803–872), `cache_json()` (920–),
  `_timeline_calls()` (1118–1127), `session_json` prośby (1167).
- `token_report/dashboard/trends.py` — `STABLE_*` (28–35), `card_of()` (73–84), `change()` (87–97),
  `compare_windows()` (132–149), `trends_json()` (167–230).
- `token_report/assets/dashboard/views.js` — Cache: klucze 26–36 (pl) / 100–110 (en), widok 418–475; Narzędzia:
  `n_skills_sub` 61 / 133, karta 600–603; Rozrzut: `sc_*` 294–297 / 321–324; wynik: `ot_score_hint` 286 / 313,
  `h_score_hint` 719 / 741, `scoreBand` 763; Sesja: `s_ctx_sub` 1027 / 1067; Trend: `tr_score_hint` 1540 / 1557,
  `tr_cmp*` 1542 / 1559, `changeRow` 1579, wykres i porównanie 1652–1675; Efektywność: `w_cmp*` 1716–1717 /
  1735–1736, `o_work_sub` 1727 / 1746, panel porównania 1827–1860.
- `token_report/assets/dashboard/dashboard.js` — słowniki: `reloaded`, `calls_n`, `last_days` (22–25 / 48–51),
  `subagents` (35 / 61).
- Testy: `python3 -m unittest discover -s tests` (pełne) albo `python3 -m unittest tests.<moduł>`; serwer:
  `python3 -m token_report.dashboard --port <wolny> --no-browser` (nie 8765).

## Kroki

### Krok 1: `skill-data`: `optimize` bez awarii, sesja z czasem aktywnym i odmianą

- **Po co:** `/token:optimize` pada z `KeyError: 'action'`, gdy problemów jest więcej niż 3, a `/token:session`
  podaje rozpiętość sesji jako jej czas i „1 requests” (K26, K27, część K5).
- **Zależy od:** brak
- **Wejście (wiążące):** `token_report/skill_data.py:21–62` (`_habit_line`, `session_summary`, `project_summary`:
  lista `rest` 57–61); `token_report/habits.py:1184–1206` (`habits_json`: `do_first[]` ma `action`, `habits[]` ma
  `actions` — tylko do odczytu); `token_report/i18n.py:29` (`plural`); testy `tests/test_skills.py:170–190`.
- **Model:** sonnet
- **Effort:** low
- **Co zrobić:**
  1. K26: `_habit_line` bierze działanie jako `h.get("action") or (h.get("actions") or [""])[0]`.
  2. K27: `session_summary` podaje czas aktywny z `d["active"]` i rozpiętość z `d["duration"]` (minuty), np.
     „490 min aktywnie (rozpiętość 23 h)” / „490 min active (span 23 h)”; rozpiętość w godzinach od 60 min,
     poniżej w minutach.
  3. K5: liczby w tej linii z odmianą przez `plural()` (wywołania, prośby, kompaktowania; EN „1 request”, nie
     „1 requests”).
- **Kryteria akceptacji:** test z ≥ 4 obszarami `bad`/`warn` (np. podstawiony `habits_json` albo syntetyczne dane)
  — `project_summary` zwraca linie „także:” bez wyjątku i nie przechodzi na kodzie sprzed kroku; test
  `session_summary` sprawdza „aktywnie” i rozpiętość; `python3 -m token_report skill-data optimize` w repo kończy
  się kodem 0.
- **Weryfikacja:** testy: `python3 -m unittest tests.test_skills`, potem `python3 -m token_report skill-data optimize`
  i `python3 -m token_report skill-data session -l en`.
- **Dokumentacja:** `docs/references/skills.md` — opis wyjścia `skill-data session` (czas aktywny + rozpiętość).

### Krok 2: Długość odpowiedzi: próg dla sumy, brak oceny przy filtrze modelu

- **Po co:** karta pisze „główna rozmowa nie przekracza progu, subagenci nie przekraczają”, a ma status „Źle”, bo
  koszt liczy z sumy (K20); przy filtrze modelu dzieli wyjście jednego modelu przez prośby całych sesji (Haiku
  „53 tokenów na prośbę”, Fable 563k) (K21).
- **Zależy od:** brak
- **Wejście (wiążące):** `token_report/habits.py:813–867` (`_output`), `:353–362` (`_Ctx`), `:1131–1153` (`habits()`);
  `token_report/dashboard/api.py:215–228` (`DataStore.habits`), `:386–416` (`trends`: `card_of` dla okien),
  `:428–442` (`_week_card`); `token_report/dashboard/trends.py:73–84` (`card_of`).
- **Model:** sonnet
- **Effort:** medium
- **Co zrobić:**
  1. K20: zdanie o progu porównuje z `OUTPUT_GOOD_TOKENS` sumę na prośbę (`value`), a zamiast „przekracza/nie
     przekracza” dla części podaje udział: „z tego subagenci 69%” / „of it subagents 69%” (`pct(f.out_sub, out)`).
     Koszt bez zmian (`(value − próg) × turns`).
  2. K21: `habits()` dostaje parametr `by_model: bool = False` (przekazany do `_Ctx`); przy `by_model` obszar
     `output` zwraca `_na(...)` z tekstem „Przy filtrze modelu nie da się przypisać próśb: jedna prośba uruchamia
     pracę kilku modeli.” / „With a model filter the requests cannot be attributed: one request starts work of
     several models.”
  3. Przekaż `by_model=f.model is not None` w `DataStore.habits` oraz przez `card_of(..., by_model=...)`
     w `_week_card` i w obu oknach porównania w `DataStore.trends`.
  4. Na prawdziwych danych (serwer na wolnym porcie, `/api/habits` bez filtrów) zapisz w dzienniku status,
     `cost_pct` i wartość na prośbę karty `output` — punkt odniesienia dla kroku 5.
- **Kryteria akceptacji:** testy w `tests/test_habits.py`: (a) suma na prośbę > 100k przy obu częściach < 100k →
  werdykt mówi „przekracza” i podaje udział subagentów, status zgodny z kosztem; (b) `habits(..., by_model=True)` →
  `output` = `na` z podanym tekstem; test w `tests/test_dashboard_api.py` lub `tests/test_trends.py`:
  `/api/habits?model=X` i tydzień `/api/trends?model=X` mają `output` = `na`. Testy (a) i (b) nie przechodzą
  na kodzie sprzed kroku.
- **Weryfikacja:** testy: `python3 -m unittest tests.test_habits tests.test_dashboard_api tests.test_trends`.
- **Dokumentacja:** `docs/references/dashboard.md` — sekcja „Karta nawyków”, wiersz `output`: porównanie sumy
  z progiem, `na` przy filtrze modelu.
- **Uwaga:** status karty na danych właściciela może się nie zmienić (koszt dalej z sumy); zmienia się zdanie.
  Ponowna ocena statusu po K2 — krok 5.

### Krok 3: Polecenia powłoki: treść heredoca nie jest poleceniem

- **Po co:** `python3 - <<'EOF'\nrun(1)\nEOF` daje rodzinę `EOF` i polecenie `run`, więc tabela szumu Bash ma
  rodzinę „EOF” (527 uruchomień), a karta nawyku fałszywy skill „run” (K1).
- **Zależy od:** brak
- **Wejście (wiążące):** `token_report/classify.py:115–165` (`_shell_tokens`, `_split_commands`, `file_commands`),
  `:220–246` (`command_family`); `token_report/work.py:24–27` (`_SEGMENT`, `_HEREDOC`, `_QUOTED`), `:108–118`
  (`count_commits`).
- **Model:** sonnet
- **Effort:** medium
- **Co zrobić:**
  1. Przenieś wzorzec heredoca do `classify.py` jako publiczne `HEREDOC` (ta sama definicja co `work._HEREDOC`);
     `work.py` importuje go z `classify` (brak cyklu: `classify` importuje tylko `i18n`, `Call` pod `TYPE_CHECKING`).
  2. W `_shell_tokens` (przed zamianą `\n` na `;`) wytnij ciało heredoca, zostawiając linię nagłówka:
     `HEREDOC.sub(r"\1", command)`.
  3. `$B` zostaje bez zmian (korekta weryfikacji: to prawdziwe polecenie z `B=agent-browser`).
- **Kryteria akceptacji:** testy (np. `tests/test_waste.py` obok testów `command_family`): heredoc → rodzina
  `python3`, `file_commands` bez `run` ani `EOF`; `B=agent-browser; $B eval x` → rodzina bez zmian (`$B`);
  `cat <<EOF > f\n…\nEOF` → rodzina `cat`; testy `count_commits` w `tests/test_work.py` przechodzą bez zmian
  oczekiwań. Test heredoca nie przechodzi na kodzie sprzed kroku.
- **Weryfikacja:** testy: `python3 -m unittest tests.test_waste tests.test_work tests.test_hotspots`, potem
  `python3 -m unittest discover -s tests`.
- **Dokumentacja:** `docs/references/dashboard.md` — sekcja „Narzędzia” (rodziny poleceń Bash): treść heredoca nie
  jest liczona jako polecenia.
- **Uwaga:** `_split_commands` ma `lru_cache` — zmiana wejścia przed cache jest w porządku. `hotspots.py:198`
  i `waste.py:289` korzystają z `file_commands`, więc poprawiają się same (mapa projektu, wzmianki skilli).

### Krok 4: Skille wywołane przez `/nazwa` liczone jako prośby: wczytanie i liczniki

- **Po co:** wpis z `<command-name>` dostaje zawsze `kind="command"`, więc `/koordynator plan.md` (skill) nie jest
  prośbą; zadań w Efektywności jest o ok. 8% za mało (K2).
- **Zależy od:** brak
- **Wejście (wiążące):** `token_report/transcripts.py:26–30` (`Prompt`), `:366–380` (rodzaj wpisu użytkownika),
  `:396–414` (`_Loader.result()`); `token_report/waste.py:303–336` (`_skill_usage`); `token_report/stats.py:308–318`
  (`aggregate`: `stats.turns`).
- **Model:** opus
- **Effort:** medium
- **Co zrobić:**
  1. W `transcripts.py` nowy rodzaj `kind="skill_command"` i stała `REQUEST_KINDS = ("prompt", "skill_command")`
     (opis w komentarzu `Prompt`). Polecenie jest `skill_command`, gdy jego nazwa (pierwsze słowo bez `/`) jest
     w `SessionMeta.skills` tej sesji — kryterium z weryfikacji, bez „ma argumenty”. Lista skilli może pojawić się
     w pliku po poleceniu, więc przeklasyfikuj w `_Loader.result()` (po wczytaniu), `Prompt._replace(kind=...)`.
  2. `waste._skill_usage`: wykrywanie użytych skilli (320–322) bierze `kind in ("command", "skill_command")`;
     wzmianki (333) dalej tylko `kind == "prompt"`.
  3. `stats.aggregate`: `turns` liczy `p.kind in REQUEST_KINDS`.
- **Kryteria akceptacji:** testy na syntetycznym transkrypcie z listą skilli `koordynator` oraz poleceniami
  `/koordynator plan.md`, `/model opus`, `/compact`: tylko pierwsze ma `skill_command`; `stats.turns` je liczy;
  skill `koordynator` dalej „użyty” w `Skills.used`; `/model opus` nie jest prośbą. Testy nie przechodzą na kodzie
  sprzed kroku; `tests.test_end_to_end` przechodzi.
- **Weryfikacja:** testy: `python3 -m unittest tests.test_waste tests.test_habits tests.test_end_to_end`, potem
  `python3 -m unittest discover -s tests`.
- **Dokumentacja:** `docs/references/dashboard.md` — sekcja „API” (lub „Karta nawyków”): definicja prośby
  (`prompt` + skill wywołany przez `/nazwa`).
- **Uwaga:** `report_text.py:526` pokazuje rodzaj `skill_command` jako „prośba” (wartość domyślna słownika) —
  zamierzone, bez zmiany. Temat sesji (`sess.topic`) dalej tylko z `prompt`. Do kroku 5 zadania, lista sesji
  i strona sesji liczą jeszcze tylko `prompt`.

### Krok 5: Skille wywołane przez `/nazwa`: zadania, sesje, strona sesji; ponowna ocena Długości odpowiedzi

- **Po co:** dokończenie K2 w miejscach, które liczą prośby osobno: zadania w Efektywności, kolumna próśb na liście
  sesji, prośby na stronie sesji; potem sprawdzenie, czy karta „Długość odpowiedzi” nie przeszła granicy 5%.
- **Zależy od:** 2, 4
- **Wejście (wiążące):** `token_report/work.py:161–206` (`work_units`, prośby 192); `token_report/dashboard/api.py:238–292`
  (`session_rows`, `prompts` 286), `:1160–1170` (`session_json`, lista `prompts` 1167);
  `token_report/session_detail.py:195–215` (`session_detail`, `requests` 199).
- **Model:** sonnet
- **Effort:** medium
- **Co zrobić:**
  1. `work_units`, `session_rows`, `session_detail` liczą `p.kind in REQUEST_KINDS` (import z `transcripts`).
  2. `session_json` podaje w `prompts[].kind` dla `skill_command` wartość `"prompt"` (strona sesji, `views.js`
     1329/1522/1528, traktuje go wtedy jak prośbę, bez zmian w JS); komentarz przy mapowaniu.
  3. Na prawdziwych danych (serwer na wolnym porcie, `/api/habits` bez filtrów) zapisz w dzienniku status,
     `cost_pct` i wartość na prośbę karty `output` po kroku 5 i porównaj z wartością zapisaną w kroku 2 (sprzed K2).
     Progów nie zmieniaj.
- **Kryteria akceptacji:** test w `tests/test_work.py`: sesja z `/koordynator plan.md` daje zadanie; test
  w `tests/test_dashboard_api.py`: `/api/sessions` `prompts` i `/api/session/<id>` `detail.requests` liczą skill
  z `/nazwa`, a `prompts[].kind` = `prompt`. Dziennik ma status karty `output` (przed/po) z liczbami.
- **Weryfikacja:** testy: `python3 -m unittest tests.test_work tests.test_dashboard_api`, potem
  `python3 -m unittest discover -s tests`; `curl` na `/api/habits` własnego serwera.
- **Dokumentacja:** `docs/references/dashboard.md` — „Efektywność” (definicja zadania) i „Sesje” (kolumna próśb).
- **Uwaga:** gdy status `output` zmienia się między `bad` a `warn` (granica `COST_BAD_PCT = 5`), to skutek poprawnego
  liczenia — tylko wpis w dzienniku; decyzja o progach należy do właściciela (zob. „Otwarte pytania” 2).

### Krok 6: Karta sesji: obszar „Skille” oceniany tylko dla okresu

- **Po co:** każda sesja ma w karcie nawyków „Za mało danych: 1 rozmowa z listą skilli (potrzeba ≥ 3)”, czyli
  obszar nigdy nie działa na stronie sesji (K19).
- **Zależy od:** brak
- **Wejście (wiążące):** `token_report/habits.py:79–95` (`MIN_SAMPLE`, `SKILL_CONVERSATIONS`), `:601–651` (`_skills`),
  `:1111–1129` (`_below_sample`); `token_report/dashboard/api.py:366–378` (karta sesji, `min_sample=False` — tylko do
  odczytu).
- **Model:** sonnet
- **Effort:** low
- **Co zrobić:** w `_skills` przy `not c.min_sample` zwróć `_na(...)` z tekstem „Oceniane dla okresu, nie dla jednej
  rozmowy: w jednej rozmowie prawie każdy skill jest nieużywany.” / „Rated for a period, not for one conversation:
  in one conversation almost every skill is unused.” (korekta weryfikacji: nie oceniać, nie pomijać minimum).
- **Kryteria akceptacji:** test w `tests/test_habits.py` (obok `test_skill_conversations`, ok. linii 937):
  `habits(..., min_sample=False)` → `skills` = `na` z nowym tekstem, nie z „Za mało danych”; karta okresu bez zmian.
  Test w `tests/test_dashboard_api.py`: `/api/session/<id>` → `habits` obszar `skills` ma nowy tekst.
- **Weryfikacja:** testy: `python3 -m unittest tests.test_habits tests.test_dashboard_api`.
- **Dokumentacja:** `docs/references/dashboard.md` — „Karta nawyków”, akapit o karcie jednej sesji: obszar `skills`
  tylko dla okresu.

### Krok 7: Wynik nawyków: wzór wykładniczy, który nigdy nie rośnie przy wzroście kosztu

- **Po co:** wynik to średnia ocen ważona kosztem, więc obszar „dobrze”, któremu rośnie koszt, podnosi wynik
  (42 → 44; syntetycznie 11 → 24) (K22).
- **Zależy od:** 2, 6
- **Wejście (wiążące):** `token_report/habits.py:96–103` (`SCORE_POINTS`, `SCORE_FLOOR`, `DO_FIRST`), `:1157–1206`
  (`HabitScore`, `habit_score`, `habits_json`); `token_report/dashboard/trends.py:73–84` (`card_of`), `:167–230`
  (`trends_json`, porównanie wyniku); `token_report/assets/dashboard/views.js:286, 313` (`ot_score_hint`), `:719, 741`
  (`h_score_hint`), `:763` (`scoreBand`), `:1540, 1557` (`tr_score_hint`), `:1652–1660` (wykres Trendu z pasami).
- **Model:** opus
- **Effort:** medium
- **Co zrobić:**
  1. W `habits.py` stała `SCORE_TAU = 25` (komentarz: każdy 1 p.p. kosztu odbiera ok. 4% wyniku) zamiast
     `SCORE_POINTS` / `SCORE_FLOOR` (usuń je, jeśli nic innego ich nie używa — sprawdź `grep`).
  2. `habit_score(items, total)`: `score = round(100 * exp(-Σ cost_pct / SCORE_TAU))`, gdzie `cost_pct =
     pct(h.cost_weighted, total)` po obszarach ocenionych (`status != NA`); bez ocenionych obszarów `None`. Kolejność
     i wybór `do_first` bez zmian. Zaktualizuj docstring.
  3. Przepnij wywołania: `habits_json(items, total, …)` i `trends.card_of` (`stats.weighted`). Trend i Nawyki liczą
     wynik tą samą funkcją `habit_score`.
  4. Podpowiedzi „?” przy wyniku: `h_score_hint` (Nawyki), `ot_score_hint` (wykres wyniku na Nawykach)
     i `tr_score_hint` (linia wyniku na Trendzie), PL i EN, z treścią (zachowaj w `tr_score_hint` dotychczasowe
     zdania o pasach i tygodniach z małą liczbą wywołań):
     - PL: „Wynik = 100 · e^(−S/25), gdzie S to suma kosztów ocenionych obszarów w % zużycia. Każdy 1 p.p. straty
       odbiera ok. 4% wyniku; wynik nie spada do zera, a gdy koszt któregokolwiek obszaru rośnie, wynik zawsze
       spada (nigdy nie rośnie). Przykład: suma 22% → ok. 41. Obszary bez danych się nie liczą.”
     - EN: „Score = 100 · e^(−S/25), where S is the sum of the rated areas' costs in % of usage. Each 1 pp of loss
       takes about 4% off the score; the score never reaches zero, and when the cost of any area grows the score
       always drops (never rises). Example: a sum of 22% → about 41. Areas without data do not count.”
  5. Pasy 40/75 (`scoreBand`, linie na wykresie Trendu) i `STABLE_ABS["points"]` bez zmian.
  6. Sprawdź, czy wynik opisuje jeszcze inne miejsce (`grep -rn "score" token_report/tooltips.py token_report/report_*.py`,
     `docs/references/skills.md`); jeśli tak, popraw je tą samą treścią.
- **Kryteria akceptacji:** testy w `tests/test_habits.py` (przepisz istniejące testy wyniku z linii ok. 630–660):
  (a) monotoniczność — dla losowych / wyliczonych kart zwiększenie `cost_weighted` dowolnego ocenionego obszaru (przy
  stałym `total`) nigdy nie podnosi wyniku, także gdy zmienia to jego status; (b) przypadki z weryfikacji: {źle 7%,
  dobrze 0} ≥ {źle 7%, drobne 1,9%} ≥ {źle 7%, do poprawy 4,9%}; (c) Σ = 22% → 41, Σ = 0 → 100, same `na` → `None`;
  test w `tests/test_trends.py`: wynik tygodnia z `/api/trends` równa się `habit_score` tej samej karty (te same
  obszary, ten sam `total`). Podpowiedzi PL i EN zawierają wzór, „4%”, przykład 22% → 41.
- **Weryfikacja:** testy: `python3 -m unittest tests.test_habits tests.test_trends tests.test_dashboard_api tests.test_dashboard_js`.
- **Dokumentacja:** `docs/references/dashboard.md` — akapit „Wynik ogólny” w „Karcie nawyków” (ok. linii 362) i opis
  wykresu w „Trendzie” / „Widok Nawyki”: wzór, τ = 25, „1 p.p. ≈ 4% wyniku”, nie spada do zera, monotoniczny,
  przykład 22% → 41, pasy 40/75 bez zmian.
- **Uwaga:** trudna część: zmienia się skala — na danych właściciela wynik spadnie z ok. 42 do ok. 41 (Σ ok. 22%),
  ale przy małych kosztach rośnie. Obszar oceniany bez kosztu (`project_map`, `thresholds.rating == "ratio"`) przestaje
  wpływać na wynik — zgodnie z wzorem; zob. „Otwarte pytania” 1. Ukończone tygodnie są w pamięci
  `DataStore._weeks`: po zmianie zrestartuj serwer do sprawdzeń.

### Krok 8: Cache: przebudowa tylko przy pustym cache, kompaktowanie tego samego pliku, udział do uniknięcia

- **Po co:** wywołanie, które przeczytało cały poprzedni kontekst z cache, a zapisało duży nowy wynik, liczy się jako
  przebudowa (K9); kompaktowanie innego pliku sesji (np. subagenta) bywa przyczyną (K11); widok Cache nie ma liczby
  „do uniknięcia”, którą pokazuje karta nawyku (K12).
- **Zależy od:** brak
- **Wejście (wiążące):** `token_report/stats.py:397–426` (`iter_rebuilds`), `:442–464` (`_find_rebuilds`);
  `token_report/dashboard/api.py:920–950` (`cache_json`), `:1118–1127` (`_timeline_calls`);
  `token_report/tips.py:50–57` (`avoidable_waste`, `avoidable_count` — tylko do odczytu).
- **Model:** sonnet
- **Effort:** medium
- **Co zrobić:**
  1. K9: w `iter_rebuilds` po wyznaczeniu `prev` pomiń wywołanie, gdy `call.tokens["cache_read"] >= 0.5 * prev.context`
     (cache trafił; nowa treść to nie przebudowa).
  2. K11: `_find_rebuilds` i `_timeline_calls` biorą kompaktowania tylko z `file_key == call.file_key`
     (`meta.compactions` to `(czas, file_key)`).
  3. K12: `cache_json` dodaje `rebuilds.avoidable_pct` = `pct(avoidable_waste(rb), total)` (ta sama definicja co karta
     nawyku: przerwy w głównej rozmowie i zmiany modelu).
- **Kryteria akceptacji:** testy w `tests/test_rebuild_causes.py`: (a) wywołanie z `cache_read ≈ prev.context`
  i dużym zapisem nie jest przebudową; (b) kompaktowanie w pliku subagenta nie daje przyczyny `compact` w głównym
  pliku (i odwrotnie), także w osi czasu `/api/session/<id>`; (c) `/api/cache` ma `avoidable_pct` równe kosztowi
  karty nawyku `cache` w %. Testy (a), (b) nie przechodzą na kodzie sprzed kroku.
- **Weryfikacja:** testy: `python3 -m unittest tests.test_rebuild_causes tests.test_cache_usage tests.test_dashboard_api tests.test_end_to_end`.
- **Dokumentacja:** `docs/references/dashboard.md` — „API” / opis `/api/cache`: warunek przebudowy (zapis ≥ 50%
  kontekstu i odczyt < 50% poprzedniego kontekstu), kompaktowania tego samego pliku, pole `avoidable_pct`.

### Krok 9: Cache: czekanie na zadanie w tle jako osobna przyczyna

- **Po co:** przerwa w głównej rozmowie, w której przyszło tylko powiadomienie o zadaniu w tle, liczy się jako
  „przerwa dłuższa niż cache” i trafia do „do uniknięcia” (ok. 8% tej straty) (K24).
- **Zależy od:** 4, 8
- **Wejście (wiążące):** `token_report/stats.py:113–118` (`CAUSE_*`, `CAUSES`), `:429–464` (`rebuild_cause`,
  `_find_rebuilds`); `token_report/dashboard/api.py:1118–1127` (`_timeline_calls`); `token_report/report_text.py:535–541`
  (`cause_name`), `:584` (pętla przyczyn).
- **Model:** sonnet
- **Effort:** medium
- **Co zrobić:**
  1. Nowa przyczyna `CAUSE_BG_WAIT = "bg_wait"` w `CAUSES` (przed `CAUSE_OTHER`), nazwa w `cause_name`: „czekanie na
     zadanie w tle” / „waiting for a background task”.
  2. `rebuild_cause(prev, call, compactions, ttl, prompts=())`: dla głównej rozmowy po przerwie dłuższej niż `ttl`,
     gdy w `(prev.time, call.time]` nie ma prośby (`kind in REQUEST_KINDS`), a jest ≥ 1 `notif` → `CAUSE_BG_WAIT`;
     inaczej jak dziś. Przekaż `meta.prompts` w `_find_rebuilds` i `_timeline_calls`.
  3. `avoidable_waste` / `avoidable_count` (`tips.py`) i karta `cache` liczą tylko `expired` i `model`, więc nowa
     przyczyna jest automatycznie poza „do uniknięcia” — potwierdź testem.
- **Kryteria akceptacji:** testy w `tests/test_rebuild_causes.py`: przerwa > czas życia z samym powiadomieniem →
  `bg_wait`, z prośbą → `expired`, w subagencie → `expired_sub`; `/api/cache` `by_cause` ma `bg_wait` z nazwą; koszt
  karty nawyku `cache` nie obejmuje `bg_wait`. Pierwszy test nie przechodzi na kodzie sprzed kroku.
- **Weryfikacja:** testy: `python3 -m unittest tests.test_rebuild_causes tests.test_habits tests.test_end_to_end`.
- **Dokumentacja:** `docs/references/dashboard.md` — lista przyczyn przebudowy (sekcja Cache / API) z `bg_wait`.
- **Uwaga:** teksty kart i podpowiedzi o przyczynach poprawia krok 10. Kolejność: weryfikacja sugerowała K24 na
  końcu grupy cache; tu idzie przed tekstami, żeby teksty cache poprawić jednym krokiem.

### Krok 10: Cache: teksty kart i podpowiedzi (przerwy subagentów, „do uniknięcia”, czas życia, kompaktowanie)

- **Po co:** podpowiedź wykresu przerw mówi, że przerwy subagentów są osobno, a w tym wykresie nie są (K10); karta
  „Nadmiar przez przebudowy 11,3%” nie wyjaśnia różnicy z „Wygasłym cache 7,0%” (K12); podpowiedź podaje
  `subagentPromptCacheTtl` bez oceny, choć tu by się nie opłacało (K14); koszt samego kompaktowania nie jest nigdzie
  opisany (K3-opis); teksty o przyczynach nie znają `bg_wait` (K24).
- **Zależy od:** 8, 9
- **Wejście (wiążące):** `token_report/assets/dashboard/views.js:26–32` (pl: `k_waste`, `k_waste_sub`, `k_cause_hint`,
  `k_gap_hint`, `k_ttl_hint`), `:100–106` (en), `:418–445` (karty i sekcje widoku Cache); `token_report/tooltips.py:128–131`
  (`HELP["waste"]`); `token_report/habits.py:409–460` (`_cache`: lista przyczyn bez kosztu, 419–421 i 449).
- **Model:** sonnet
- **Effort:** medium
- **Co zrobić:**
  1. K10: w `k_gap_hint` zdanie o subagentach zamień na „Tu przerwy subagentów są razem z główną rozmową; osobno
     pokazuje je wykres przyczyn.” / „Here subagent pauses are counted together with the main conversation; the cause
     chart shows them separately.”
  2. K3: do `k_gap_hint` dopisz „Samo wywołanie, które streszcza rozmowę przy /compact, nie zapisuje się
     w transkrypcie; jego koszt (zwykle poniżej 1%) nie jest tu liczony.” / „The call that summarises the
     conversation at /compact is not written to the transcript; its cost (usually below 1%) is not counted here.”
  3. K14: do `k_ttl_hint` (przy `subagentPromptCacheTtl`) dopisz „Dla subagentów zwykle się nie opłaca: dopłata do
     każdego zapisu jest większa niż oszczędność na rzadkich długich przerwach.” / „For subagents it usually does not
     pay: the surcharge on every write is larger than the saving on rare long pauses.”
  4. K12: karta `k_waste` dostaje drugi wiersz (nowy klucz, np. `k_waste_avoid`): „do uniknięcia {v}% (przerwy
     w głównej rozmowie i zmiany modelu)” / „avoidable {v}% (pauses in the main conversation and model switches)”
     z `rb.avoidable_pct` (krok 8, `fmt.num`); `HELP["waste"]` wyjaśnia różnicę (reszta: po /compact, w subagentach,
     czekanie na zadanie w tle, nieznana przyczyna).
  5. K24: `k_cause_hint` i zdania w `_cache` (`Pozostałe N× (…)`, „… nie dało się uniknąć (…)”) wymieniają
     „czekanie na zadanie w tle” / „waiting for a background task”.
- **Kryteria akceptacji:** test w `tests/test_dashboard_js.py` lub `tests/test_dashboard_server.py`: klucze
  `k_waste_avoid` są w `pl` i `en`; test w `tests/test_habits.py`: werdykt karty `cache` z przebudową `bg_wait`
  wymienia czekanie na zadanie w tle; nowe zdania obecne w obu językach.
- **Weryfikacja:** testy: `python3 -m unittest tests.test_dashboard_js tests.test_dashboard_server tests.test_habits`.
- **Dokumentacja:** `docs/references/dashboard.md` — widok Cache (drugi wiersz karty „Nadmiar”) i „Ograniczenia”:
  zdanie o niezliczonym koszcie wywołania kompaktującego (zwykle < 1%).

### Krok 11: Porównania okresów: jeden tydzień i krótkie połówki jako orientacyjne

- **Po co:** Trend przy jednym pełnym tygodniu porównuje tydzień z tygodniem, a tolerancja 0,5 p.p. jest poniżej
  szumu (0,3–2,0 p.p.), więc 6 z 9 obszarów dostaje strzałkę (K6); Efektywność ocenia kolorem połówki po 3 dni
  i nie mówi, że dzisiejsze zadania są pominięte (K7).
- **Zależy od:** 7
- **Wejście (wiążące):** `token_report/dashboard/trends.py:28–35` (`STABLE_*` z komentarzem), `:167–230`
  (`trends_json`: `compare.recent.weeks`); `token_report/assets/dashboard/views.js:1542, 1559` (`tr_cmp*`), `:1579–1600`
  (`changeRow`), `:1662–1675` (nagłówek porównania Trendu), `:1716–1717, 1735–1736` (`w_cmp*`), `:1827–1860` (panel
  porównania Efektywności, `w_line_*`); `token_report/dashboard/api.py:821–860` (`work_json`: `compare`, przycięcie
  dzisiejszego dnia 831–836).
- **Model:** sonnet
- **Effort:** medium
- **Co zrobić:**
  1. K6: `STABLE_ABS["%"] = 1.0`; komentarz 30–32 opisuje to jako założenie o szumie tydzień do tygodnia (0,3–2 p.p.
     na danych właściciela).
  2. K6: przy `k === 1` strzałki porównania Trendu w kolorze neutralnym (bez klas dobrze/źle) i dopisek przy
     nagłówku „jeden tydzień — orientacyjnie” / „one week — indicative”.
  3. K7: `work_json` dodaje do `compare` pole `today_left_out` (prawda, gdy dzisiejszy dzień został odcięty);
     nagłówek porównania pokazuje wtedy „dzisiejsze zadania pominięte” / „today's tasks left out”.
  4. K7: gdy któraś połówka ma < 7 dni (z dat `before` / `after` w `_part_json` — sprawdź nazwy pól), dopisek
     „krótkie połówki ({n} dni) — porównanie orientacyjne” / „short halves ({n} days) — an indicative comparison”,
     z odmianą `{n|dzień|dni|dni}`. Kolor `per_unit` zostaje (decyzja C6).
- **Kryteria akceptacji:** test w `tests/test_trends.py`: różnica 0,9 p.p. → `same`; test
  w `tests/test_dashboard_api.py`: `/api/work` z okresem do dziś ma `compare.today_left_out = true`; teksty nowych
  kluczy w `pl` i `en` (`tests/test_dashboard_js.py`).
- **Weryfikacja:** testy: `python3 -m unittest tests.test_trends tests.test_dashboard_api tests.test_dashboard_js`.
- **Dokumentacja:** `docs/references/dashboard.md` — „Trend” (tolerancja 1 p.p., jeden tydzień orientacyjnie)
  i „Efektywność” (krótkie połówki, pominięty dzisiejszy dzień).

### Krok 12: Teksty dashboardu: odmiana, przecinki, wagi z cennika, skille na rozmowę, ponowne odczyty

- **Po co:** zostały teksty bez polskiej odmiany i z kropką dziesiętną (K5), podpowiedzi wag niezgodne z cennikiem
  (K15), karta „Nieużywane skille” pokazuje sumę, a sekcja średnią na rozmowę (K16), podpowiedź ponownych odczytów
  ma własny próg 5% (K13).
- **Zależy od:** 10
- **Wejście (wiążące):** `token_report/assets/dashboard/dashboard.js:22–35` (pl: `reloaded`, `calls_n`, `last_days`,
  `subagents`), `:48–61` (en); `token_report/assets/dashboard/views.js:36, 110` (`k_files_hint`), `:61, 133`
  (`n_skills_sub`), `:600–603` (karta „Nieużywane skille”), `:1027, 1067` (`s_ctx_sub`), `:1727, 1746` (`o_work_sub`);
  `token_report/tooltips.py:19–24` (`weighted`), `:45–51` (`weight`, `mweight`).
- **Model:** sonnet
- **Effort:** low
- **Co zrobić:**
  1. K5: `reloaded`, `calls_n`, `last_days`, `subagents`, `s_ctx_sub`, `o_work_sub` z odmianą `{n|…|…|…}` w pl
     (np. `{n} {n|wywołanie|wywołania|wywołań}`, `{n} {n|zadanie|zadania|zadań}`, `+ {n} {n|subagent|subagentów|subagentów}`
     — sprawdź formy). W `tooltips.py` PL: „x0,1”, „x0,05”, „x1,25”, „2,5 raza” (przecinek), EN bez zmian.
  2. K15: `weighted` i `weight`: odczyt z cache „2,5–10% wejścia zależnie od modelu” (x0,05 Opus/Sonnet 5.5,
     x0,025 Fable/Mythos 5.2, x0,1 Haiku 5.5 — sprawdź w `pricing.py`); przykład wag modeli z Opus 5.5 (x0,8 —
     wartość z `pricing.model_weight`), także w `mweight`.
  3. K16: karta „Nieużywane skille” bierze `d.skills.mean_unused_tokens`, a `n_skills_sub` mówi „na rozmowę” /
     „per conversation”.
  4. K13: w `k_files_hint` zdanie „Poniżej ok. 5% odczytów to nie problem” zamień na odesłanie do kosztu na karcie
     nawyku „Ponowne odczyty” (PL i EN).
- **Kryteria akceptacji:** test w `tests/test_dashboard_js.py` (gdy jest `node`): `t('calls_n', {n: 1|3|5})` w pl daje
  poprawne formy; `HELP["weighted"]` w PL nie zawiera „x0.” ani „2.5”; karta skilli w JSON `/api/tools` ma
  `mean_unused_tokens` (już jest) i widok go używa (sprawdzenie `grep` w kroku).
- **Weryfikacja:** testy: `python3 -m unittest tests.test_dashboard_js tests.test_dashboard_server`.
- **Dokumentacja:** `docs/references/dashboard.md` — „Narzędzia” (karta skilli: średnio na rozmowę); reszta bez zmian
  w dokumentacji (same teksty UI).

### Krok 13: Teksty w Pythonie: zapisane linie, drobne w nawykach, przecinek w werdyktach

- **Po co:** miara „zmienione linie” liczy linie zapisane (K8); EN „from 2%” jest na sztywno, a komentarz progu
  dużych wyników podaje złe przeliczenie (K25); werdykty nawyków po polsku mają „20.0M” z kropką (K5).
- **Zależy od:** 10
- **Wejście (wiążące):** `token_report/work.py:31–38` (`measure_name`), `:52–80` (`measure_definition`, `limits`);
  `token_report/habits.py:55–57` (`BIG_RESULT_TOKENS`), `:152–185` (`conclusion_text`), wywołania `fmt_tok` w tekstach
  (18 miejsc, `grep -n "fmt_tok(" token_report/habits.py`); `token_report/formatting.py:10–26` (`fmt_tok`, `fmt_num`).
- **Model:** sonnet
- **Effort:** low
- **Co zrobić:**
  1. K8: „zapisane linie” / „written lines” w `measure_name`; definicja i `limits()` spójne z nazwą.
  2. K25: EN w `conclusion_text` używa `COST_GOOD_PCT` (jak PL); komentarz `BIG_RESULT_TOKENS`: „≈ 10,5k znaków
     (2,1 znaku na token), ok. 250 linii kodu”.
  3. K5: w `formatting.py` funkcja `fmt_tok_local(n)` = `fmt_tok(n)` z przecinkiem dziesiętnym po polsku (jak
     `fmt_num`); użyj jej w tekstach dla człowieka w `habits.py`. `fmt_tok` bez zmian (raporty CLI, testy).
- **Kryteria akceptacji:** testy: `measure_name("lines")` = „zapisane linie” (pl) / „written lines” (en); EN
  `conclusion_text(WARN, …)` zawiera wartość `COST_GOOD_PCT`; `fmt_tok_local(20_000_000)` = „20,0M” w pl
  i „20.0M” w en; werdykt karty `cache` w pl bez „.0M”.
- **Weryfikacja:** testy: `python3 -m unittest tests.test_work tests.test_habits tests.test_units`.
- **Dokumentacja:** `docs/references/dashboard.md:568` — tabela miar „Efektywności”: `lines` = zapisane linie.

### Krok 14: Oś czasu przycięta do danych i dzisiejszego dnia

- **Po co:** `/api/overview?from=2020-01-01` rysuje 361 pustych tygodni, a `to=2027-01-31` tygodnie z przyszłości
  oznaczone jako pełne (K4).
- **Zależy od:** brak
- **Wejście (wiążące):** `token_report/stats.py:222–252` (`day_range`, `filled_periods`); `token_report/dashboard/api.py:418–426`
  (`period_span`), `:603–620` (`dashboard_kind`, `timeline_json`), `:628–645` (`Axis`).
- **Model:** sonnet
- **Effort:** medium
- **Co zrobić:** `day_range(stats, clip=None)` i `filled_periods(stats, kind, clip=None)` przycinają okres do `clip`
  (`period_span`: początek danych całego magazynu i dziś — korekta weryfikacji, nie `min(days)` bieżących statystyk);
  `dashboard_kind`, `timeline_json` i `Axis` przekazują `span` jako `clip`. Raporty CLI (bez `clip`) bez zmian.
- **Kryteria akceptacji:** testy w `tests/test_dashboard_api.py`: `from` przed danymi → oś zaczyna się od pierwszego
  dnia danych magazynu (rodzaj osi z przyciętego okresu); `to` w przyszłości → oś kończy się dziś; filtr projektu
  zaczynającego się później niż magazyn → puste dni na początku zostają. Testy nie przechodzą na kodzie sprzed kroku.
- **Weryfikacja:** testy: `python3 -m unittest tests.test_dashboard_api tests.test_end_to_end`.
- **Dokumentacja:** `docs/references/dashboard.md` — „Oś czasu (przegląd)”: przycięcie do danych i dziś.

### Krok 15: Rozrzut sesji i Wybór modelu: neutralna nazwa pola, typ agenta w werdykcie

- **Po co:** pole „tanio i zwięźle” na rozrzucie zbiera głównie długie sesje (K18); karta „Wybór modelu” liczy jako
  „prosty” agenta, który ocenia kod, i nie mówi, który typ agenta daje oszczędność (K23).
- **Zależy od:** 7, 12, 13
- **Wejście (wiążące):** `token_report/assets/dashboard/views.js:294–297` (pl: `sc_title`, `sc_hint`, `sc_q_*`),
  `:321–324` (en); `token_report/habits.py:213–247` (`_Facts`), `:281–352` (`_collect`: jednostki modelu 289–330),
  `:544–583` (`_model`).
- **Model:** sonnet
- **Effort:** medium
- **Co zrobić:**
  1. K18: `sc_q_bl` → „tani token, mało na prośbę” / „cheap token, little per request”; do `sc_hint` dopisz „Długie
     sesje są zwykle po lewej.” / „Long sessions are usually on the left.”; `sc_title` neutralnie, jeśli obiecuje
     „tanie” (np. „Cena tokena a zużycie na prośbę”). Oś bez zmian.
  2. K23: `_collect` zbiera oszczędność według typu agenta (`call.agent_type`, główna rozmowa osobno); werdykt
     `_model` podaje typ z największą oszczędnością („najwięcej: analityk”) i dopisek „sprawdź, czy ten agent tylko
     pobiera dane, czy je ocenia” / „check whether this agent only fetches data or judges it”. Koszt i status bez
     zmian; przy `--private` nazwa typu przez `Namer`, jeśli to typ użytkownika (sprawdź, jak nazywa je strona Sesja).
- **Kryteria akceptacji:** test w `tests/test_habits.py`: karta `model` z dwoma typami agentów wymienia typ
  o większej oszczędności, a koszt jest taki sam jak przed krokiem; nowe teksty `sc_*` w `pl` i `en`.
- **Weryfikacja:** testy: `python3 -m unittest tests.test_habits tests.test_dashboard_js`.
- **Dokumentacja:** `docs/references/dashboard.md` — „Sesje” (rozrzut: nazwy pól) i „Karta nawyków”, wiersz `model`.

### Krok 16: Weryfikacja końcowa

- **Po co:** potwierdza, że wszystkie poprawki działają razem, na prawdziwych danych, w obu językach.
- **Zależy od:** 1–15
- **Wejście (wiążące):** ten plan (kryteria kroków 1–15 i mapa „K# → krok”); `docs/plans/dashboard-critique-fixes_progress.md`;
  `docs/references/dashboard.md`.
- **Model:** sonnet
- **Effort:** medium
- **Co zrobić:**
  1. `python3 -m unittest discover -s tests` — wszystko zielone.
  2. `python3 -m token_report skill-data optimize` i `skill-data session` (pl i `-l en`) bez błędu.
  3. Serwer `python3 -m token_report.dashboard --port <wolny> --no-browser` (**nigdy 8765**), `-l pl` i `-l en`;
     zrzuty przez agenta `weryfikator` (skill `agent-browser`): Nawyki (wynik z nową podpowiedzią, Długość odpowiedzi
     bez sprzeczności, filtr modelu → `na`), Trend (linia wyniku, pasy 40/75, podpowiedź, jeden tydzień
     orientacyjnie), Cache (drugi wiersz „do uniknięcia”, przyczyna „czekanie na zadanie w tle”, podpowiedzi),
     Narzędzia (brak rodziny „EOF”, skille na rozmowę), Sesja (karta „Skille” z tekstem „oceniane dla okresu”),
     Sesje (rozrzut z nowymi nazwami), Efektywność („zapisane linie”, krótkie połówki, dzisiejsze zadania),
     Przegląd z `from=2020-01-01` i `to` w przyszłości (oś przycięta), odmiana i przecinki w pl.
  4. Zrzuty w katalogu tymczasowym poza repo; lista w dzienniku. Napraw porażki z jasną przyczyną; nietrywialną
     regresję opisz w dzienniku i w „Otwarte pytania”.
  5. Odhacz w dzienniku każdą pozycję mapy „K# → krok”.
- **Kryteria akceptacji:** wszystkie warunki „Cel i definicja ukończenia całości” spełnione i odhaczone w dzienniku.
- **Weryfikacja:** urządzenie (przeglądarka przez `agent-browser` / agenta `weryfikator`) + pełne testy.
- **Dokumentacja:** `docs/references/dashboard.md` — „Ograniczenia” uzupełnione o to, co wyszło w sprawdzeniu.

## Zmiany planu

<Puste na starcie. Data — co zmieniono w planie i dlaczego.>

## Otwarte pytania

1. **Obszar bez kosztu w wyniku (krok 7):** przy wzorze `100·exp(−Σ cost_pct / 25)` obszar oceniany bez kosztu
   (`project_map`, status z ustaleń) nie wpływa na wynik. Plan robi to zgodnie z decyzją; jeśli właściciel chce, by
   „źle” bez kosztu obniżało wynik, trzeba to ustalić przed krokiem 7.
2. **Status „Długość odpowiedzi” po K2 (krok 5):** weryfikacja szacuje koszt ok. 5,1% przy `COST_BAD_PCT = 5`, czyli
   status na granicy `bad` / `warn`. Krok 5 tylko zapisuje wynik w dzienniku; zmiana progów to decyzja właściciela.
3. **`docs/reviews/`** (krytyka i weryfikacja, dziś nieśledzone): czy dodać je do repo razem z planem? Do decyzji
   właściciela kroki ich nie commitują.

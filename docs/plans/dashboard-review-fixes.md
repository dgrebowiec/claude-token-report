# Plan: poprawki dashboardu po audycie z 2026-11-27 (liczby, etykiety, subagenci, nawyki)

## Statusy kroków

| # | Krok | Status |
|---|------|--------|
| 1 | Liczby z całej rozmowy: poprzednie wywołanie, późniejsze odczyty i czas życia cache zapisane przy wczytaniu | DONE |
| 2 | Uczciwa wycena wyniku narzędzia (zapis 1 h, pierwszy odczyt, długi prompt) | DONE |
| 3 | Niepełne tygodnie i okna Pracy liczone od zakresu okresu | DONE |
| 4 | Trend: „teraz” z ostatniego pełnego tygodnia i podpis wyniku tygodniowego | DONE |
| 5 | Drobne błędy liczenia: wzrost kontekstu, `skill-data -l`, commity | DONE |
| 6 | Przegląd i Modele: prompty przy filtrze modelu, waga modelu powyżej progu | DONE |
| 7 | Liczby na granicy jednostek i przecinek dziesiętny po polsku | DONE |
| 8 | Polska odmiana w dashboardzie i przecinek w werdyktach nawyków | DONE |
| 9 | Sesje: rozpiętość i czas aktywny, prawdziwy start, pager | DONE |
| 10 | Narzędzia: nazwa udziału, reszta „bez narzędzi”, subagenci, sortowanie po koszcie | DONE |
| 11 | Etykiety i podpowiedzi: ważone tokeny, tokeny na zadanie, Praca, Cache | DONE |
| 12 | `--private`: anonimowe nazwy serwerów MCP | DONE |
| 13 | Kontekst: jeden próg długiego kontekstu, udział subagentów, koszt wywołania głównej rozmowy | DONE |
| 14 | Cache: czas życia osobno dla głównej rozmowy i subagentów | DONE |
| 15 | Strata z odbudowy bez nowej treści; przerwa w subagencie jako osobna przyczyna | DONE |
| 16 | Przebudowy według przerwy: „w czasie życia” / „po czasie życia” cache | DONE |
| 17 | Karta „Wygasły cache” i wskazówka: koszt tylko tego, czego dało się uniknąć; rada o /compact | DONE |
| 18 | Szukanie: jedna definicja w terminalu i w dashboardzie | DONE |
| 19 | Długość odpowiedzi: szacunek myślenia, reguła zwięzłości, opis skilla dashboard | DONE |
| 20 | Nawyki: mała próbka, nakładanie się kosztów, progi jako heurystyki | DONE |
| 21 | Teksty kart: założenie subagentów, „ok. 2×” dla modelu, dwie liczby szumu Bash | DONE |
| 22 | Ponowne odczyty: koszt z rzeczywistych powtórzonych wyników | DONE |
| 23 | Nieużywane skille: koszt z listy skilli każdej rozmowy | DONE |
| 24 | Niepełne tygodnie na wykresach i jedna zasada zapamiętania daty podziału | DONE |
| 25 | Narzędzia: aktywność Bash z udziałami, skille „średnio na rozmowę” | DONE |
| 26 | Ceny: ostrzeżenie o modelach rozpoznanych tylko po rodzinie, także na Cache i Kontekście | DONE |
| 27 | Wyszukiwanie sesji po id bez przypadkowych dopasowań | DONE |
| 28 | Weryfikacja końcowa | DONE |
| 29 | Nawyki: minimalna próbka liczona osobno dla każdego nawyku | DONE |

Statusy: `TODO` — nie zaczęty, `IN_PROGRESS` — w trakcie (może być tylko jeden), `DONE` — ukończony i zweryfikowany.

## Jak korzystać z tego planu

- **Człowiek:** przeczytaj „Kontekst” i „Cel”; stan prac widać w tabeli wyżej, szczegóły
  w [`dashboard-review-fixes_progress.md`](dashboard-review-fixes_progress.md), dokumentację funkcjonalności
  w [`docs/references/dashboard.md`](../references/dashboard.md) i [`docs/references/skills.md`](../references/skills.md).
- **Agent, polecenie „kontynuuj PLAN”:** jeśli jest krok `IN_PROGRESS`, dokończ go
  (najpierw przeczytaj jego ostatni wpis w `dashboard-review-fixes_progress.md`); jeśli nie ma, weź pierwszy `TODO`,
  którego zależności są `DONE`. Realizuj **jeden krok**, potem zrelacjonuj wynik i zatrzymaj się.
- Przed rozpoczęciem kroku ustaw mu `IN_PROGRESS`; `DONE` ustaw dopiero, gdy spełnione są
  wszystkie kryteria akceptacji i przeszła weryfikacja.
- W trakcie prowadź równolegle: dziennik `dashboard-review-fixes_progress.md` (co zrobiono, wyniki, problemy)
  oraz dokumentację wskazaną w kroku.
- Nie zmieniaj po cichu treści kroków. Odstępstwo → wpis w dzienniku i w sekcji „Zmiany planu”.
- **Nie twórz issues ani epików na GitHubie.** W tym projekcie cały plan żyje w repo (decyzja właściciela),
  także przy ponad 5 krokach.
- **Wejście kroku** wymienia pliki kodu (najwyżej 3) z zakresami linii. Pliki testów w `tests/` dochodzą ponad ten
  limit: każdy krok może dopisać lub poprawić testy. Numery linii dotyczą commitu `5168371` (HEAD `dashboard`
  w chwili pisania planu). Po wcześniejszych krokach linie się przesuwają: szukaj wtedy po nazwie funkcji lub klucza,
  które krok podaje.
- **Teksty UI są dwujęzyczne.** Każda zmiana etykiety lub podpowiedzi w `views.js` zmienia klucz w słowniku
  `D.i18n.pl` i ten sam klucz w `D.i18n.en`; teksty w Pythonie mają obie wersje w `L(pl, en)`.
- **Serwer do sprawdzeń:** `python3 -m token_report.dashboard --port <wolny port> --no-browser`. **Nigdy port 8765**
  (tam działa serwer właściciela, nie zatrzymuj go). Zrzuty ekranu i pliki próbne trzymaj w katalogu tymczasowym
  poza repo.

## Kontekst (skąd ten plan)

Gałąź `dashboard` dodaje do `claude-token-report` lokalny dashboard (`claude-token-report dashboard`, kod
w `token_report/dashboard/` i `token_report/assets/dashboard/`), który ma uczyć oszczędnego korzystania z Claude Code:
pokazuje cache, kontekst, narzędzia, sesje, trend i kartę nawyków. 2026-11-27 powstał audyt
[`docs/reviews/2026-11-27-dashboard-review.md`](../reviews/2026-11-27-dashboard-review.md): 4 agenty przejrzały każdą
stronę i opisały pozycje B1–B16 (błędy liczb), S1–S7 (subagenci liczeni niespójnie), H1–H11 (nawyki), E1–E5
(szacunki pokazane jak pomiary) i C1–C14 (etykiety, prywatność, drobne). Potem niezależna weryfikacja
[`docs/reviews/2026-11-27-dashboard-review-verification.md`](../reviews/2026-11-27-dashboard-review-verification.md)
dała każdej pozycji werdykt (PRAWDZIWE / CZĘŚCIOWO / FAŁSZYWE / NIE DA SIĘ USTALIĆ) i poprawkę. **Weryfikacja wiąże:**
gdzie koryguje audyt, plan stosuje poprawkę z weryfikacji. Ten plan zamienia oba dokumenty na kroki.

Najważniejsze ustalenia, na których plan stoi:
- Liczby z fragmentu danych (wycinek `calls=a-b` sesji, filtr modelu, filtr dat) liczą „późniejsze odczyty” wyniku
  i „poprzednie wywołanie” odbudowy cache tylko w tym fragmencie, więc gubią odbudowy i zaniżają lub zawyżają koszty
  (B1, B2, B3; to samo na stronie Narzędzia przy filtrze modelu lub `to=`).
- Koszt wyniku narzędzia zawsze wycenia zapis jako cache 5 min, a główna rozmowa na subskrypcji zapisuje cache na 1 h
  (×2 zamiast ×1,25); pierwsze następne wywołanie zapisuje wynik, a nie czyta go (E1).
- Około 70% wywołań to subagenci; strony raz je wliczają, raz nie (S1–S7, H3). Fakty z dokumentacji Claude Code
  (pobrane przez weryfikatora 2026-11-27): na subskrypcji główna rozmowa ma cache 1 h, subagenci i compaction 5 min
  (ustawienia `promptCacheTtl` / `subagentPromptCacheTtl`); odbudowa po compaction jest oczekiwana; `/compact` po
  przerwie dłuższej niż czas życia cache czyta całą rozmowę bez cache.

**Decyzje użytkownika** (dosłownie lub wiernie):
- 2026-11-28: „ok napraw wszystkie” — naprawiamy wszystkie pozycje, które weryfikacja uznała za PRAWDZIWE lub
  CZĘŚCIOWO, także oznaczone „później”, według poprawek z weryfikacji tam, gdzie korygują audyt. Dochodzą problemy
  znalezione przez weryfikatorów: strona Narzędzia liczy `later` na wywołaniach po filtrze modelu / `to=`; B8 dotyczy
  też raportów CLI i wskazówek; B16 dotyczy też `formatting.fmt_tok`; `result_weight` ignoruje cenę długiego promptu;
  ogólne wzorce cen `sonnet` / `haiku` (C13).
- Nie robić: B10, C3 w wersji audytu, C10b, C12c, C14 oraz pozycji z werdyktem FAŁSZYWE lub „nie”. Pozycje NIE DA SIĘ
  USTALIĆ → „Otwarte pytania” albo „Poza zakresem” z powodem.
- Kolejność: (1) błędy liczbowe B, E1 razem z B1/B2; (2) tanie poprawki etykiet i tekstów; (3) jedna zasada dla
  subagentów S1–S7 + H3, C8c, E2; (4) nawyki H; (5) reszta drobnych; (6) weryfikacja końcowa (model opus).
- Każdy krok wykonalny przez agenta bez tej rozmowy: najwyżej 3 pliki kodu, około 40 wywołań narzędzi; pozycje
  dotykające tych samych plików i funkcji zgrupowane, żeby kroki się nie nakładały.
- Commit po każdym kroku na gałęzi `dashboard`, bez PR i bez push; komunikaty commitów po angielsku; zrzuty ekranu
  i pliki tymczasowe nigdy w gicie.

**Odrzucone warianty:**
- Przekazywanie pełnych wywołań jako nowego parametru do każdej funkcji (`aggregate`, `habits`, `tool_usage`,
  `session_detail`, `cache_series`…): wymaga zmian w kilkunastu miejscach. Zamiast tego krok 1 zapisuje przy
  wczytaniu w każdym wywołaniu jego sąsiadów w pliku rozmowy; wtedy każdy podzbiór wywołań liczy się z kontekstem
  całej rozmowy bez zmiany wywołujących (weryfikacja B3 dopuszcza „parametr z pełnymi wywołaniami albo poprzednikami”).
- S1 „kubełki tylko z główną rozmową”: zmieniłoby wskazówkę w terminalu i kartę `long_context`; weryfikacja zaleca
  tańszy wariant (wszystkie wywołania + podpis „w tym subagenci X%” + jeden próg).
- S3 „klasyfikować tylko główną rozmowę”: daje zawsze 100% „1 h”; zamiast tego dwa wiersze (główna / subagenci).
- C10a „Trend i Praca bez pamiętania daty”: właściciel wybrał w planie `dashboard.md` (krok 11) zapamiętanie daty
  w `localStorage`; ujednolicamy w drugą stronę (krok 24).

**Ograniczenia i założenia:**
- Python ≥ 3.8, bez nowych zależności (`dependencies = []`), bez CDN na stronie.
- Raporty CLI (`text`, `--html`, `--md`) liczą dalej z okna, które wczytały; tam, gdzie wspólny kod się zmienia
  (krok 1, 2, 5, 15), ich liczby mogą się zmienić tak samo jak w dashboardzie — to zamierzone.
- Założenie (krok 13, zob. „Otwarte pytania” 1): jeden próg długiego kontekstu = **200k** (`LONG_CONTEXT = 200_000`),
  bo kubełki kontekstu i wskazówka terminalowa już liczą od 200k, a progu 150k nie da się odczytać z kubełków.
- Założenie (krok 24): data podziału Trendu i Pracy jest wspólna i zapamiętana w `localStorage` (`ctr-work-split`),
  adres URL ma pierwszeństwo, a zapamiętana data spoza okresu nie jest stosowana po cichu.
- Liczby z audytu i weryfikacji (np. 239 odbudów, 23,7%) pochodzą z danych właściciela i służą tylko za ilustrację;
  testy budują własne syntetyczne transkrypty (wzór: `tests/test_dashboard_api.py`, `tests/test_end_to_end.py`).

**Mapa: prośba → krok** (każda pozycja audytu i każde ustalenie weryfikatorów):

| pozycja | krok |
|---|---|
| B1 — Sesja pomija /compact w koszcie wyników | 1 |
| B2 — wycinek `calls=a-b` gubi odbudowę i późniejsze odczyty | 1 |
| B3 — filtr modelu/daty zmienia przyczyny odbudowy | 1 |
| Weryfikacja: Narzędzia liczą `later` po filtrze modelu / `to=` | 1 |
| B4 — tydzień niepełny względem danych, nie okresu (oba końce) | 3 |
| B5 — Praca: okna przed/po od początku magazynu | 3 |
| B6 — Trend: „teraz” z niepełnego tygodnia | 4 |
| B7 — wynik Trendu ≠ wynik Nawyków (podpis, różnica ±2) | 4 |
| B8 — wzrost kontekstu z kubełka < 50k (także CLI i wskazówki) | 5 |
| B9 — `skill-data … -l en` | 5 |
| B10 — „200k” w wskazówce | poza zakresem (FAŁSZYWE) |
| B11 — „Twoje prompty” przy filtrze modelu | 6 |
| B12 — waga modelu bez progu długiego promptu | 6 |
| Weryfikacja: `result_weight` bez ceny długiego promptu | 2 |
| B13 — commity w heredoc i `a \|\| b` | 5 (filtr `is_error` poza zakresem) |
| B14 — Praca: dzisiejszy dzień przy `to`=dziś, cache przez północ | 3 |
| B15 — odmiana, przecinek dziesiętny, spacja przed kropką | 7 (separator w UI), 8 (odmiana, werdykty) |
| B16 — granica jednostek (JS i `formatting.fmt_tok`) | 7 |
| S1 — Kontekst: dwie populacje, dwa progi | 13 |
| S2 — średni koszt wywołania z innej populacji | 13 |
| S3 — „mieszany” czas życia cache | 14 |
| S4 — strata „z przerwy” w subagentach | 15 (przyczyna), 16 (podpowiedź) |
| S5 — wiersz „Agent” a koszt subagentów | 10 |
| S6 — szukanie: terminal liczy z subagentami, karta bez | 18 |
| S7 — `output`: rada o effort jak pewnik, ocena główna/subagenci | 19 |
| H1 — koszty kart się nakładają | 20 |
| H2 — werdykt z małej próbki | 20 (wariant tani; próg per obszar → „Otwarte pytania” 3) |
| H3 — „Wygasły cache” wlicza compact i inne | 17 |
| H4 — rada „/compact” po powrocie | 17 (`tips.py`), 16 (`k_gap_hint`) |
| H5 — „połowa szukania” to założenie | 21 |
| H6 — „kilka razy” lżejszy model (jest 2×) | 21 |
| H7 — `bash_noise`: dwie liczby | 21 |
| H8 — `rereads`: koszt ze średniej | 22 |
| H9 — nieużywane skille liczone w każdej rozmowie | 23 (koszt, teksty), 25 (strona Narzędzia) |
| H10(1) — stwierdzenie w „Co zrobić” karty `output` | 19 |
| H10(2) — „od 2%” na sztywno | 20 |
| H10(3) — rada o subagentach w `output` | poza zakresem (nietrafne wg weryfikacji) |
| H10(4) — „uses no model tokens” w opisie skilla dashboard | 19 |
| H10(5) — reguła zwięzłości: tylko globalny CLAUDE.md, za szeroki regex | 19 |
| H11 — progi jako heurystyki | 20 (próg względny `output` → „Otwarte pytania” 4) |
| E1 — koszt wyników (`later`, zapis 1 h, etykieta „≈”) | 2 (liczenie), 10 (etykieta) |
| E2 — strata z odbudowy liczy nową treść | 15 |
| E3 — narzut stały „≈” | 11 |
| E4 — „udział” narzędzia = koszt całego wywołania | 10 |
| E5 — udziały narzędzi do 94% | 10 |
| C1 — „czas trwania” wlicza bezczynność | 9 |
| C2 — Sesje przy filtrze daty: start i „rozpoczęte” | 9 |
| C3 — „bez /compact” w oknie dat | 13 (wariant weryfikacji: „w tym okresie”); wersja audytu poza zakresem |
| C4 — opis ważonych tokenów | 11 |
| C5 — „Tokeny na zadanie” bez objaśnienia | 11 |
| C6 — kolor znacznika w Pracy | 11 |
| C7 — niepełne tygodnie rysowane jak pełne | 24 |
| C8a — `k_mix`: surowe tokeny, x0,05, „> 90%” | 11 |
| C8b — `k_ttl_hint`: kto wybiera czas życia | 11 |
| C8c — kubełki przerw „w czasie życia / po czasie życia” | 16 |
| C9 — „aktywność” dla Bash | 25 |
| C10a — data podziału: Praca pamięta, Trend nie | 24 |
| C10b — „mniej = lepiej” w Trendzie | poza zakresem (FAŁSZYWE) |
| C10c — duża liczba Trendu z innego tygodnia niż stopka | 4 |
| C11 — `--private`: nazwy serwerów MCP | 12 (API i narzędzia), 21 (werdykt karty `big_results`) |
| C12a — `?o=` poza końcem bez pagera | 9 |
| C12b — `find_session` dopasowuje podciąg | 27 |
| C12c — `#N` 1-based / `calls` 0-based | poza zakresem („nie” — zepsułoby linki) |
| C13 — ogólne wzorce cen, ostrzeżenie na Cache/Kontekście | 26; poprawność cen → „Otwarte pytania” 2 |
| C14 — deduplikacja między plikami | poza zakresem („nie”) |
| weryfikacja końcowa (testy, przeglądarka pl/en, `--private`) | 28 |

## Zatwierdzanie zmian

Domyślnie: commit na gałęzi `dashboard` po każdym zakończonym kroku, bez PR i bez `push`, bez merge do `main`.
Komunikaty commitów po angielsku (rozmowa po polsku). Do commitu wchodzą tylko pliki kroku, plan i dziennik; nigdy
zrzuty ekranu, logi, pliki próbne ani wyniki eksperymentów (bez `git add -A` / `git add .`). Wyjątki (data — ustalenie):
- brak

## Cel i definicja ukończenia całości

Każda liczba dashboardu, wskazówki terminalowej i `skill-data` jest policzona poprawnie także dla fragmentu danych
(filtr, wycinek sesji), mówi wprost, czy obejmuje subagentów, a szacunki są oznaczone jako szacunki. Karta nawyków
nie wydaje pewnych werdyktów z małych próbek i nie liczy jako straty tego, czego nie dało się uniknąć.

Plan jest skończony, gdy:
- każda pozycja z mapy „prośba → krok” ma krok `DONE` albo jest w „Poza zakresem” / „Otwarte pytania” z powodem;
- `python3 -m unittest discover -s tests` przechodzi, a każdy błąd liczbowy z kroków 1–8, 13–18, 22, 23 ma test, który
  bez poprawki nie przechodzi;
- dashboard sprawdzony w przeglądarce (pl i en, `--private`, filtr modelu, wycinek sesji) w kroku 28;
- `docs/references/dashboard.md` i `docs/references/skills.md` opisują stan po zmianach.

## Poza zakresem

- **B10** — FAŁSZYWE: wskazówka liczy od 200k (`long_context_weighted`), tekst „200k” jest poprawny; poprawka audytu
  wprowadziłaby błąd. Dwa progi w produkcie rozwiązuje krok 13.
- **C3 w wersji audytu** (kompaktowania całej sesji) — pogorszyłaby wskaźnik; robimy tylko podpis „w tym okresie”.
- **C10b** — FAŁSZYWE: żaden obszar Trendu nie ma `higher_is_better`.
- **C12c** — „nie”: `#N` jest 1-based wszędzie, gdzie widzi go użytkownik; zmiana zepsułaby istniejące linki.
- **C14** — „nie”: 0 duplikatów między plikami w danych; wrócić do tematu, gdy się pojawią.
- **H10(3)** — weryfikacja uznała zarzut za nietrafny (wąskie zadania dla subagentów nie kłócą się z delegowaniem).
- **B13: liczenie tylko udanych edycji i commitów (`is_error`)** — wymaga parsowania `is_error` w `transcripts.py`;
  skala 0,3% edycji i 1,4% commitów; definicja miary już mówi, że nieudany commit się liczy.
- **B11: „prompt, na który pierwsza odpowiedź jest tym modelem”** — trudne do zdefiniowania przy subagentach;
  robimy wariant weryfikacji (podpis, bez współczynnika).
- **S4: rada „włącz `subagentPromptCacheTtl=1h`”** — na danych właściciela dopłata za zapis 1 h (18–36M) przewyższa
  oszczędność (9,8M).
- **S5: osobna karta „udział subagentów” na Narzędziach** — Przegląd już pokazuje podział; wystarczy zdanie (krok 10).
- **H1: odejmowanie części wspólnych kart** — za dużo pracy przy nakładaniu ok. 1,4% + < 0,3% użycia.
- **H6: ocenianie wyboru modelu tylko na subagentach; `CHEAP_MODEL` na sztywno** — główna teza audytu fałszywa na
  danych; stała to drobiazg.
- **H9: zmiana nazwy pola `uses` w JSON skilli** — kolumna w UI ma już etykietę „rozmowy”; pole jest wewnętrzne.
- **C6: usunięcie miar „linie” i „pliki”** — są opisane w definicjach miar (`work.py`).
- **E1: ponowne zapisy wyniku po wygaśnięciu cache w koszcie wyniku** — są już w stracie z odbudowy; liczenie ich
  drugi raz dublowałoby koszt.
- **E3: inne liczenie narzutu** — weryfikacja: tylko „≈”, liczenia nie komplikować.
- **B9: zmiany w skillach `/token:session` i `/token:optimize`** — nie podają `-l`, więc nie są dotknięte.

## Mapa kodu

- `token_report/transcripts.py` — `Call` (50–81), `_Loader.result()` (388–405), `load()` (408–416), `find_session()`
  (121–153); zapis kompaktowań (281–282).
- `token_report/waste.py` — `ToolResult`, `compaction_times()`, `iter_tool_results()`, `result_weight()` (152–203),
  `_bash_noise()` (206–240), `Skills` (104–135), `_skill_usage()` (266–298).
- `token_report/stats.py` — progi (21–31), `ContextBucket` / `SessionStats` / `Rebuilds` (78–142), `Stats` (164–208),
  `ctx_growth()` (265–274), `aggregate()` (287–320), `_add_call()` (323–371), `iter_rebuilds()` / `rebuild_cause()` /
  `_find_rebuilds()` (374–429), `_ttl_kind()` (432–441), `_overhead()` (444–471), `_find_rereads()` (486–531).
- `token_report/tools_usage.py` — `tool_key()` (29–37), `ToolRow` (40–73), `tool_usage()` (98–121), `top_results()` (178–190).
- `token_report/habits.py` — progi (45–77), `conclusion_text()` (126–149), `_collect()` (245–305), karty (346–927),
  `cost_rule()` (930–974), `habits()` (984–995), `habits_json()` (1027–1045).
- `token_report/tips.py` — progi (19–33), wspólne rady (39–115), `tips()` (118–189), `_waste_tips()` (247–281).
- `token_report/pricing.py` — tabele cen (20–56), `price_for()` / `model_weight()` / `unknown_models()` (58–77).
- `token_report/formatting.py` — `fmt_tok()` (10–18). `token_report/tooltips.py` — teksty „?” (`HELP`).
- `token_report/naming.py` — `Namer` (22–76). `token_report/skill_data.py` — `main()` (62–80).
- `token_report/work.py` — `_SEGMENT` (25), `count_commits()` (106–114). `token_report/report_text.py` — `cause_name()`
  (535–539), sekcja przebudów (560–615).
- `token_report/dashboard/api.py` — `DataStore` (85–472: `select` 160, `tools` 191, `session_rows` 238, `sessions_list` 276,
  `find_session` 307, `session` 333, `trends` 369, `_week_card` 400, `work_of` 426), `week_coverage()` / `timeline_json()`
  (557–586), serie (650–728), `work_json()` (758–827), `overview_json()` (830–855), `cache_json()` (858–891),
  `context_json()` (894–935), `tools_json()` (949–970), `skills_json()` (988–999), `_timeline_calls()` (1044–1071),
  `session_json()` (1074–1103).
- `token_report/dashboard/trends.py` — opis modułu (1–8), `card_of()` (71–81), `partial_weeks()` (132–143), `trends_json()` (146–209).
- `token_report/assets/dashboard/views.js` — słowniki pl/en (11–157, 259–305, 685–730, 979–1060, 1485–1519, 1620–1657),
  widoki: Przegląd 337–389, Cache 396–456, Kontekst 463–519, Narzędzia 571–624, Modele 647–680, Nawyki 888–978,
  Sesje 1161–1241, Sesja 1353–1484, Trend 1532–1619, Efektywność 1659–1812.
- `token_report/assets/dashboard/charts.js` — `fmtTok()` (28–35), `stacked()` (343), `donut()` (586), `spark()` (644).
- `token_report/assets/dashboard/dashboard.js` — `fmt` (98–117).
- Skille: `plugins/token/skills/dashboard/SKILL.md`, `token_report/assets/skills/token-dashboard/SKILL.md`.
- Do utworzenia: `tests/test_dashboard_js.py` (krok 7; uruchamia `node`, gdy jest dostępny).
- Testy: `python3 -m unittest discover -s tests` (pełne) albo `python3 -m unittest tests.<moduł>`; serwer:
  `python3 -m token_report.dashboard --port <wolny> --no-browser` (nie 8765).

## Kroki

### Krok 1: Liczby z całej rozmowy: poprzednie wywołanie, późniejsze odczyty i czas życia cache zapisane przy wczytaniu

- **Po co:** wycinek sesji, filtr modelu i filtr dat liczą dziś „późniejsze odczyty” wyniku i „poprzednie
  wywołanie” odbudowy cache tylko wewnątrz fragmentu, więc gubią odbudowy i zmieniają koszty wyników.
- **Zależy od:** brak
- **Wejście (wiążące):** `token_report/transcripts.py:50–81` (`Call`), `:388–416` (`_Loader.result()`, `load()`),
  `:281–282` (kompaktowania); `token_report/waste.py:152–203` (`ToolResult`, `compaction_times`, `iter_tool_results`);
  `token_report/stats.py:374–429` (`iter_rebuilds`, `rebuild_cause`, `_find_rebuilds`).
- **Model:** opus
- **Effort:** high
- **Co zrobić:**
  1. B1, B2, B3: w `Call` dodaj pola wypełniane przy wczytaniu, wszystkie z `field(default=None, repr=False,
     compare=False)`: `prev` (poprzednie wywołanie tego samego `file_key` w całym wczytanym oknie), `next` (następne),
     `later` (ile wywołań tego pliku jest po tym, do najbliższego `/compact` tego pliku — ta sama reguła co dziś
     w `iter_tool_results` z `sessions`) i `ttl_before` (czas życia cache w minutach obowiązujący przy tym wywołaniu,
     liczony jak zmienna `ttl` w `iter_rebuilds`: z ostatniego zapisu przed wywołaniem). Wypełnij je w
     `_Loader.result()` po posortowaniu: grupowanie po `file_key`, kompaktowania z `self.sessions[...].compactions`.
  2. `iter_tool_results()`: gdy `call.later` nie jest `None`, użyj go; w przeciwnym razie zostaw dzisiejsze liczenie
     z podzbioru (zgodność z testami, które budują `Call` ręcznie). Parametr `sessions` zostaje.
  3. `iter_rebuilds()`: dla wywołania z ustawionym `prev` bierz `prev` i `ttl_before` z wczytania (poprzednik może
     nie należeć do podzbioru); zwracaj tylko zdarzenia, których `call` jest w podanym podzbiorze. Bez `prev` —
     dzisiejsze zachowanie.
  4. Weryfikacja ustaliła, że strona Narzędzia (`DataStore.tools`, `api.py:191–204`) przy filtrze modelu lub `to=`
     gubi późniejsze odczyty: po zmianach 1–3 ma to zniknąć bez zmian w `api.py` (sprawdź testem). Tak samo oś czasu
     sesji, `detail.rebuilds`, karta nawyków wycinka i `cache_series` — wszystkie wołają `iter_rebuilds` /
     `iter_tool_results`, więc naprawiają się same; potwierdź to testami, nie zmieniaj ich kodu bez potrzeby.
- **Kryteria akceptacji:** nowe testy (w `tests/test_dashboard_api.py` lub `tests/test_rebuild_causes.py`) na
  syntetycznych transkryptach, każdy nie przechodzi na kodzie sprzed kroku:
  (a) sesja z `/compact`: `tools[].result_cost` w `/api/session/<id>` równa się wartości z `tool_usage(...)` liczonej
  na całej sesji z `sessions` (B1);
  (b) sesja z odbudową w wywołaniu `a`: `/api/session/<id>?calls=a-b` ma `timeline[0].rebuild` różne od `null`,
  `detail` z jedną odbudową i kartę `cache` z tą odbudową; `later` wyniku z wywołania `a` liczy też wywołania po `b` (B2);
  (c) plik ze zmianą modelu X → Y i odbudową: `/api/cache?model=Y` ma w `by_cause` przyczynę `model` = 1 (B3);
  (d) `/api/tools?to=<dzień>` daje `result_cost` wyniku z tego dnia równy wartości bez filtra (wywołania po `to`
  czytały go dalej) — ustalenie weryfikacji;
  `repr(call)` działa bez rekurencji; testy `tests.test_end_to_end` przechodzą bez zmian oczekiwań.
- **Weryfikacja:** testy: `python3 -m unittest tests.test_dashboard_api tests.test_rebuild_causes tests.test_tools_usage tests.test_end_to_end`, potem `python3 -m unittest discover -s tests`.
- **Dokumentacja:** `docs/references/dashboard.md` — w „API” zdanie: liczby fragmentu (filtr, `calls=a-b`) liczą
  odbudowy i późniejsze odczyty z kontekstu całej rozmowy; w „Trend” usuń zastrzeżenie o odbudowie na granicy
  tygodni (opis modułu `trends.py` poprawia krok 3).
- **Uwaga:** trudna część: pola `prev`/`next` tworzą cykle — bez `repr=False, compare=False` dataclass `__repr__`
  i `__eq__` wpadną w rekurencję. Raporty CLI wczytują okno dat: pierwsze wywołanie okna nie ma `prev` (jak dziś).
  `_slice_session` (`api.py:488–505`) już przycina `meta` tak, że kompaktowanie między `a-1` i `a` zostaje.

### Krok 2: Uczciwa wycena wyniku narzędzia (zapis 1 h, pierwszy odczyt, długi prompt)

- **Po co:** koszt wyników (karta „Koszt wyników”, tabele Narzędzi, karty nawyków) wycenia zapis zawsze jako cache
  5 min, liczy o jeden odczyt za dużo i ignoruje cenę długiego promptu.
- **Zależy od:** 1
- **Wejście (wiążące):** `token_report/waste.py:152–240` (`ToolResult`, `iter_tool_results`, `result_weight`,
  `_bash_noise`); `token_report/tools_usage.py:98–121`, `:178–190`; `token_report/habits.py:290–305`.
- **Model:** opus
- **Effort:** medium
- **Co zrobić:**
  1. E1 (z korektą weryfikacji): `result_weight` liczy wynik tak: brak kosztu, gdy po wywołaniu nie ma następnego
     (`later == 0` albo `call.next is None`); zapis wykonuje następne wywołanie — waga `W_WRITE_1H`, gdy ono zapisuje
     cache 1 h (`tokens["cache_write_1h"] > 0`), inaczej `W_WRITE_5M`; odczytów jest `max(later - 1, 0)`.
  2. Ustalenie weryfikacji (B12 / E1): cena z `price_for(model, prompt)`, gdzie model i długość promptu (`context`)
     pochodzą z wywołania zapisującego (`call.next`); dla haiku-5-5 powyżej 100k obowiązuje wyższa cena.
  3. Zmień sygnaturę na `result_weight(tokens, res)` (`res` to `ToolResult`) i przepnij wszystkie wywołania:
     `tools_usage.py:117`, `:188`; `waste.py:223`, `:227`; `habits.py:297`, `:300`. Gdy `call.next` jest nieznane
     (ręcznie zbudowany `Call` bez kroku 1), licz jak dotąd z `later`, 5 min i ceną bez progu.
- **Kryteria akceptacji:** nowe testy w `tests/test_waste.py` (każdy nie przechodzi na kodzie sprzed kroku):
  następne wywołanie zapisuje 1 h → waga zapisu 2,0; wynik w ostatnim wywołaniu pliku → koszt 0; `later = 3` →
  2 odczyty; haiku-5-5 z kontekstem zapisującego > 100k → cena 0,50/0,05. Istniejące testy z liczbami kosztu wyników
  poprawione z uzasadnieniem w dzienniku.
- **Weryfikacja:** testy: `python3 -m unittest tests.test_waste tests.test_tools_usage tests.test_habits`, potem pełne.
- **Dokumentacja:** `docs/references/dashboard.md` — „Narzędzia”: wzór kosztu wyniku (zapis przez następne wywołanie,
  5 min / 1 h, odczyty `later − 1`, cena modelu z długością promptu).
- **Uwaga:** etykietę „≈” na karcie „Koszt wyników” dodaje krok 10.

### Krok 3: Niepełne tygodnie i okna Pracy liczone od zakresu okresu

- **Po co:** tydzień zakończony bywa oznaczony jako niepełny (wypada z porównania Trendu), a porównanie przed/po
  w Pracy przy filtrze zaczyna się od pierwszego wywołania całego magazynu.
- **Zależy od:** 1
- **Wejście (wiążące):** `token_report/dashboard/trends.py:1–8`, `:132–143`; `token_report/dashboard/api.py:369–439`
  (`trends`, `_week_card`, `work`, `work_of`), `:557–586` (`week_coverage`, `timeline_json`), `:758–855`
  (`work_json`, `overview_json`).
- **Model:** sonnet
- **Effort:** medium
- **Co zrobić:**
  1. B4 (z korektą weryfikacji — oba końce): tydzień jest niepełny tylko wtedy, gdy zakres okresu zaczyna się lub
     kończy w jego środku. Początek = `max(f.from_, początek danych magazynu)` (`load_start` albo dzień pierwszego
     wywołania magazynu), koniec = `min(f.to or dziś, dziś)`. Zmień `partial_weeks()` (przyjmij te dwa dni) i
     `week_coverage()` (przekaż zakres z `overview_json` przez `timeline_json`; bez `store` — zachowanie jak dziś).
  2. B5: w `work_of` / `work_json` pierwszy dzień porównania = `f.from_ or local_day(calls[0].time)` z wywołań **po
     filtrze**, potem `max(first, data_start)`.
  3. B14: `work_json` ucina dzisiejszy niepełny dzień także wtedy, gdy `f.to >= dziś` (tak jak przy `f.to is None`);
     klucz cache `_work` zawiera `datetime.date.today()`.
  4. Popraw opis modułu `trends.py:1–8`: po kroku 1 odbudowa z poprzednikiem w poprzednim tygodniu jest widoczna.
- **Kryteria akceptacji:** nowe testy: `tests/test_trends.py` — (a) projekt używany pierwszy raz w piątek, okres od
  poniedziałku wcześniej: tydzień nie jest niepełny; (b) dane po filtrze kończą się w środę zakończonego tygodnia:
  `partial` = false; (c) okres zaczyna się w środę: pierwszy tydzień niepełny. `tests/test_work.py` — (d) filtr modelu
  używanego od dnia D: „przed” zaczyna się w D, nie na początku magazynu; (e) `to` = dziś: dzisiejszy dzień poza
  porównaniem. Każdy nie przechodzi przed zmianą.
- **Weryfikacja:** testy: `python3 -m unittest tests.test_trends tests.test_work tests.test_dashboard_api`.
- **Dokumentacja:** `docs/references/dashboard.md` — „Oś czasu (przegląd)” i „Trend”: definicja tygodnia niepełnego
  (od zakresu okresu); „Efektywność”: skąd okna przed/po i ucięcie dzisiejszego dnia.

### Krok 4: Trend: „teraz” z ostatniego pełnego tygodnia i podpis wyniku tygodniowego

- **Po co:** karta obszaru w Trendzie pokazuje status bieżącego, niepełnego tygodnia i liczbę z innego tygodnia
  niż stopka; wynik tygodniowy różni się od wyniku Nawyków bez wyjaśnienia na wykresie.
- **Zależy od:** 3
- **Wejście (wiążące):** `token_report/dashboard/trends.py:71–81`, `:146–209`; `token_report/assets/dashboard/views.js:1485–1519`
  (słownik Trendu pl/en), `:1532–1619` (widok Trend), `:270–302` (słownik osi czasu Przeglądu z `ot_score_hint`).
- **Model:** opus
- **Effort:** medium
- **Co zrobić:**
  1. B6, C10c: `trends_json` dodaje do każdego obszaru `now: {week, value, status}` z ostatniego tygodnia, który nie jest
     niepełny i ma wartość, oraz `current: {week, value, status}` dla bieżącego niepełnego tygodnia (albo `null`).
     W widoku duża liczba, status i stopka biorą `now` (ten sam tydzień); stopka mówi, z którego to tygodnia;
     bieżący tydzień pokazany osobno z dopiskiem „w toku” / „in progress”.
  2. B7: `tr_score_hint` i `ot_score_hint` (pl/en) mówią, że wynik tygodnia pomija obszary {lista z `skipped`} i nadaje
     się do porównań między tygodniami, nie z kartą Nawyków.
  3. B7 (reszta różnicy ±2 pkt wg weryfikacji): ustal przyczynę (porównaj `card_of` tygodnia z `habits()` na pełnym
     `aggregate` tego tygodnia ograniczonym do tych samych obszarów). Jeśli przyczyna leży w `trends.py` — usuń ją;
     jeśli nie, opisz ją w dzienniku i dopisz do podpowiedzi jednym zdaniem.
- **Kryteria akceptacji:** nowy test w `tests/test_trends.py`: przy ostatnim tygodniu niepełnym `areas[].now.week`
  to poprzedni pełny tydzień, a `value` i `status` pochodzą z tego samego tygodnia (nie przechodzi przed zmianą);
  przyczyna różnicy ±2 zapisana w dzienniku.
- **Weryfikacja:** testy: `python3 -m unittest tests.test_trends`; ręcznie `/api/trends` na serwerze testowym (wolny port).
- **Dokumentacja:** `docs/references/dashboard.md` — „Trend”: skąd „teraz”, oznaczenie tygodnia w toku, co pomija wynik tygodnia.

### Krok 5: Drobne błędy liczenia: wzrost kontekstu, `skill-data -l`, commity

- **Po co:** „Wzrost ×1,47 przy < 50k vs 50–100k” (Kontekst, raporty CLI, wskazówka „~1.4x”), `skill-data … -l en`
  kończy się samą linią usage, a commit w heredoc liczy się dwa razy.
- **Zależy od:** brak
- **Wejście (wiążące):** `token_report/stats.py:265–274` (`ctx_growth`); `token_report/skill_data.py:60–80`;
  `token_report/work.py:20–30`, `:98–114` (`_SEGMENT`, `count_commits`).
- **Model:** sonnet
- **Effort:** medium
- **Co zrobić:**
  1. B8 (także CLI i wskazówki, wg weryfikacji): `ctx_growth` rozważa tylko kubełki powyżej 100k (`100-200k`,
     `200-300k`, `300k+`); żaden nie ma `FEW_CALLS` wywołań → `None`. Sprawdź (tylko czytając), że wołający obsługują
     `None`: `report_text.py:313`, `report_html.py:365`, `tips.py:129`, `api.py:905`.
  2. B9: `main()` pomija wartość po `-l` / `--lang` przy budowie `what` (albo `argparse`).
  3. B13: `count_commits` dzieli po `\n` tylko poza heredoc i cudzysłowem (treść heredoc nie jest poleceniem);
     alternatywy `a || b` liczą się jako jeden commit.
- **Kryteria akceptacji:** nowe testy (nie przechodzą przed zmianą): `tests/test_units.py` — kubełki jak u haiku
  (34 / 72 / 0 / 0 / 0 wywołań) → `ctx_growth` = `None`; `tests/test_skills.py` (albo test w module `skill_data`) —
  `skill-data session -l en` nie kończy się samą linią usage (dane z syntetycznego katalogu); `tests/test_work.py` —
  heredoc z linią `git commit …` = 1, `git commit -m a || git commit -m b` = 1.
- **Weryfikacja:** testy: `python3 -m unittest tests.test_units tests.test_skills tests.test_work`, potem pełne.
- **Dokumentacja:** `docs/references/dashboard.md` — „Kontekst”/„API”: wzrost kontekstu tylko powyżej 100k; „Efektywność”:
  reguła liczenia commitów; `docs/references/skills.md` — `skill-data` przyjmuje `-l en` i `-l=en`.

### Krok 6: Przegląd i Modele: prompty przy filtrze modelu, waga modelu powyżej progu

- **Po co:** przy filtrze modelu karta „Twoje prompty” liczy prompty całych sesji („0,9 wywołania na prompt”),
  a kolumna wagi modelu nie mówi, że haiku-5-5 powyżej 100k waży 5× więcej.
- **Zależy od:** brak
- **Wejście (wiążące):** `token_report/assets/dashboard/views.js:337–360` (karty Przeglądu), `:259–305` (słownik
  Przeglądu), `:647–680` (Modele, kolumna `weight` w 660); `token_report/dashboard/api.py:830–855` (`overview_json`);
  `token_report/pricing.py:47–77`.
- **Model:** sonnet
- **Effort:** medium
- **Co zrobić:**
  1. B11 (wariant weryfikacji): gdy `filters.model` jest ustawiony, karta `c_turns` ma etykietę „Prompty w sesjach
     z tym modelem” / „Prompts in sessions with this model” i nie pokazuje „wywołań na prompt”.
  2. B12: w `pricing.py` funkcja zwracająca próg i wagę powyżej progu długiego promptu (np. `long_prompt_weight(model)
     -> Optional[Tuple[int, float]]`); `overview_json` dodaje do wiersza modelu `weight_long` i `long_from` (albo `null`);
     kolumna wagi pokazuje np. „x0,02 (x0,1 > 100k)”.
- **Kryteria akceptacji:** nowy test w `tests/test_dashboard_api.py`: wiersz modelu haiku-5-5 ma `weight_long` = 0,1
  i `long_from` = 100000, inne modele `null`; widok z filtrem modelu nie ma współczynnika (sprawdzenie w kroku 28).
- **Weryfikacja:** testy: `python3 -m unittest tests.test_dashboard_api`.
- **Dokumentacja:** `docs/references/dashboard.md` — „Widoki” (Przegląd, Modele): znaczenie karty promptów przy filtrze
  modelu i zakres wag.

### Krok 7: Liczby na granicy jednostek i przecinek dziesiętny po polsku

- **Po co:** 999 600 wyświetla się jako „1000k”, 999,96M jako „1000.0M” (w dashboardzie i w CLI), a polski interfejs
  pokazuje liczby z kropką.
- **Zależy od:** brak
- **Wejście (wiążące):** `token_report/assets/dashboard/charts.js:20–35` (`fmtTok`), `:220` (`pl()`);
  `token_report/assets/dashboard/dashboard.js:98–117` (`fmt`); `token_report/formatting.py:1–20` (`fmt_tok`).
- **Model:** sonnet
- **Effort:** medium
- **Co zrobić:**
  1. B16 (JS i Python wg weryfikacji): najpierw zaokrąglij do dokładności jednostki, potem wybierz jednostkę
     (999 600 → „1.0M”, 999 960 000 → „1.00B”, 999,6 → „1k”), w `fmtTok` i `fmt_tok`.
  2. B15 (separator w UI): w języku pl `fmt.num`, `fmt.pct` i `fmtTok` używają przecinka dziesiętnego. Przed zmianą
     sprawdź (grep), czy wynik `fmt.num`/`fmt.pct` nie trafia gdzieś z powrotem do obliczeń lub do pola `input` —
     takie miejsca muszą dostać liczbę, nie tekst. CLI (`fmt_tok` w Pythonie) zostaje z kropką.
  3. Utwórz `tests/test_dashboard_js.py`: test uruchamia `node` (pomijany przez `unittest.skipUnless(shutil.which("node"))`),
     ładuje `charts.js` z atrapą `window`/`document` i sprawdza `fmtTok` na granicach jednostek i z `lang="pl"`.
- **Kryteria akceptacji:** `tests/test_units.py` — `fmt_tok(999_600) == "1.0M"`, `fmt_tok(999_960_000) == "1.00B"`;
  `tests/test_dashboard_js.py` — te same granice w JS oraz „1,0M” przy pl; oba nie przechodzą przed zmianą.
- **Weryfikacja:** testy: `python3 -m unittest tests.test_units tests.test_dashboard_js`.
- **Dokumentacja:** `docs/references/dashboard.md` — „Strona”: formatowanie liczb (jednostki, przecinek w pl).
- **Uwaga:** CI (`.github/workflows/tests.yml`) może nie mieć `node` — test ma się wtedy pomijać, nie padać.

### Krok 8: Polska odmiana w dashboardzie i przecinek w werdyktach nawyków

- **Po co:** „1 obszarów”, „1 dni” / „1 days”, werdykty „12.0%” z kropką w polskim UI, zbędna spacja przed kropką.
- **Zależy od:** 7
- **Wejście (wiążące):** `token_report/assets/dashboard/views.js:685–730` (słownik Nawyków, `h_areas` 691/713),
  `:1620–1657` (słownik Efektywności, `w_range` 1628/1647), `:1485–1519` (`tr_areas_hint` 1493);
  `token_report/habits.py:346–470`, `:838–890` (werdykty z `:.1f`: 368, 415, 454, 858); `token_report/formatting.py`.
- **Model:** sonnet
- **Effort:** medium
- **Co zrobić:**
  1. B15: pomocnik odmiany w `views.js` (pl: 1 / 2–4 bez 12–14 / reszta; en: 1 / reszta) i użycie go w `h_areas`,
     `w_range` oraz w innych kluczach pl/en z liczbą przed rzeczownikiem, które znajdziesz grepem w słownikach
     (lista w dzienniku). Usuń zbędną spację przed kropką w `tr_areas_hint` (pl).
  2. B15: w `formatting.py` funkcja `fmt_num(x, digits)` z przecinkiem przy języku pl (`i18n.get_lang()`); werdykty
     w `habits.py` (miejsca z `:.1f` / `:.2f`) używają jej. `fmt_tok` w werdyktach zostaje (jednostki), chyba że
     krok 7 dał już wariant z przecinkiem — wtedy użyj go konsekwentnie.
- **Kryteria akceptacji:** nowy test w `tests/test_habits.py`: przy `-l pl` werdykt karty `cache` zawiera „12,0%”
  (nie „12.0%”), przy en „12.0%”; odmiana sprawdzona w kroku 28 (1, 2, 5, 12, 22 obszary).
- **Weryfikacja:** testy: `python3 -m unittest tests.test_habits`.
- **Dokumentacja:** bez zmian w dokumentacji — formatowanie opisuje krok 7.

### Krok 9: Sesje: rozpiętość i czas aktywny, prawdziwy start, pager

- **Po co:** „czas trwania” 23 h sesji z kilkoma godzinami pracy, start i wykres „sesje rozpoczęte” z części sesji
  wyciętej filtrem daty, pusta lista bez pagera przy starym linku.
- **Zależy od:** 1
- **Wejście (wiążące):** `token_report/dashboard/api.py:238–305` (`session_rows`, `sessions_list`), `:712–728`
  (`sessions_series`), `:1074–1103` (`session_json`); `token_report/assets/dashboard/views.js:979–1060` (słownik
  Sesji i Sesji), `:1161–1241` (widok Sesje), `:1358–1380` (karty sesji).
- **Model:** opus
- **Effort:** medium
- **Co zrobić:**
  1. C1: kolumna i karta „czas trwania” → „rozpiętość (pierwsze → ostatnie wywołanie)” / „span (first → last call)”;
     nowe pole wiersza `active` = suma przerw krótszych niż 5 min między kolejnymi wywołaniami sesji w zakresie
     (minuty), sortowalne (`SESSION_SORTS`), nowa kolumna „aktywnie” / „active”; na stronie sesji karta czasu aktywnego
     (liczona w `session_json` z jej wywołań).
  2. C2 (korekta weryfikacji): liczby wywołań i tokenów zostają z okna; `start` wiersza = prawdziwy początek sesji
     (najwcześniejsze z `meta.first_calls`, inaczej pierwsze wywołanie sesji w magazynie), pole `continued: true`, gdy
     ten początek jest przed zakresem, i znacznik „kontynuacja” w tabeli. `sessions_series` liczy tylko sesje faktycznie
     rozpoczęte w zakresie (podpis „Ile sesji zaczęło się w danym dniu” zostaje prawdziwy).
  3. C12a: gdy `rows` są puste, a `total > 0`, widok pokazuje pager i zdanie „strona poza zakresem listy” zamiast
     `sl_none`.
- **Kryteria akceptacji:** nowe testy w `tests/test_dashboard_api.py` (nie przechodzą przed zmianą): sesja zaczęta
  dnia D1, `from=to=D2` → wiersz ma `start` z D1 i `continued: true`, seria `sessions` dla D2 = 0; sesja z przerwą 1 h
  → `active` < `duration`; `offset` poza końcem zwraca `total > 0` i puste `rows` (pager sprawdza krok 28).
- **Weryfikacja:** testy: `python3 -m unittest tests.test_dashboard_api`.
- **Dokumentacja:** `docs/references/dashboard.md` — „Sesje”: rozpiętość, czas aktywny (próg 5 min), prawdziwy start,
  kontynuacja, co liczy wykres sesji.

### Krok 10: Narzędzia: nazwa udziału, reszta „bez narzędzi”, subagenci, sortowanie po koszcie

- **Po co:** „Udział narzędzi w zużyciu” wygląda jak koszt spowodowany przez narzędzie, donut nie sumuje się do 100%,
  wiersz „Agent” sugeruje, że subagenci są tani, a koszt wyników nie jest oznaczony jako szacunek.
- **Zależy od:** 2
- **Wejście (wiążące):** `token_report/assets/dashboard/views.js:56–75` (słownik Narzędzi pl), `:125–145` (en),
  `:571–624` (widok Narzędzia); `token_report/dashboard/api.py:949–970` (`tools_json`).
- **Model:** sonnet
- **Effort:** medium
- **Co zrobić:**
  1. E4: tytuł `n_share` → „Zużycie wywołań z danym narzędziem” / „Usage of the calls that used each tool”, kolumna
     `col_share` analogicznie; domyślne sortowanie tabeli `{ sort: 'result_cost' }` zamiast `'weighted'` (views.js:602).
  2. E5 (wariant weryfikacji): `donut(share, items, { total: total, … })` i pozycja legendy „bez narzędzi (odpowiedź
     tekstowa)” / „no tools (text reply)” = `total − suma wierszy`, gdy > 0. Bez nowego wiersza tabeli.
  3. S5: `tools_json` zwraca `sub_share` (udział subagentów w zużyciu, jak `sides` w Przeglądzie); `n_share_hint`
     dopisuje: „praca subagentów jest rozliczona na ich własne narzędzia; ich łączny udział: {X}% (Przegląd)”.
  4. E1 (etykieta): karta „Koszt wyników” pokazuje wartość z „≈” i w podpisie słowo „szacunek” / „estimate”.
- **Kryteria akceptacji:** test w `tests/test_dashboard_api.py`: `/api/tools` ma `sub_share` równy udziałowi `sub`
  z `/api/overview`; reszta (donut, sortowanie, teksty pl/en) sprawdzana w kroku 28.
- **Weryfikacja:** testy: `python3 -m unittest tests.test_dashboard_api`.
- **Dokumentacja:** `docs/references/dashboard.md` — „Narzędzia”: co znaczy udział, reszta „bez narzędzi”, udział subagentów.

### Krok 11: Etykiety i podpowiedzi: ważone tokeny, tokeny na zadanie, Praca, Cache

- **Po co:** kilka podpowiedzi mówi mniej albo coś innego niż liczy kod: brak wagi zapisu 1 h, „Tokeny na zadanie”
  bez objaśnienia, spadek pracy na czerwono, donut składu kontekstu z surowych tokenów opisany wagami, rada o 1 h,
  narzut bez „≈”.
- **Zależy od:** brak
- **Wejście (wiążące):** `token_report/tooltips.py:15–50` (`weighted`, `hit`); `token_report/assets/dashboard/views.js:22–33`
  (słownik Cache pl), `:93–104` (en), `:337–360` (karty Przeglądu), `:396–410` (karty Cache), `:1689–1710` (`chgBadge`,
  `workSide`); `token_report/dashboard/api.py:830–841` (`overview_json`, pole `work`).
- **Model:** sonnet
- **Effort:** low
- **Co zrobić:**
  1. C4: tooltip `weighted` (pl/en): „zapis do cache x1.25 (5 min) lub x2 (1 h)” i słowo „przybliżenie”.
  2. C5: `overview_json` dodaje do `work` pole `definition` = `work.measure_definition("tasks")` + zdanie „wszystkie
     tokeny okresu, także rozmów bez efektu”; karta `o_work` ma znak „?” z tym tekstem.
  3. C6: znacznik `work_per_day` w `workSide` bez koloru dobry/zły (neutralny); `per_unit` zostaje kolorowany.
  4. C8a: tytuł `k_mix` z dopiskiem „(surowe tokeny)” / „(raw tokens)”; w `k_mix_hint` „x0,1 (x0,05 w Opus 5.5
     i Sonnet 5.5)” i „powyżej ~90%” podane jako heurystyka; to samo w tooltipie `hit`.
  5. C8b: `k_ttl_hint` (pl/en) mówi, kto wybiera czas życia: Claude Code, na subskrypcji domyślnie główna rozmowa
     1 h, subagenci i compaction 5 min, ustawienia `promptCacheTtl` / `subagentPromptCacheTtl`; bez rady „1 h się
     opłaca”.
  6. E3: karta „Stały narzut” pokazuje wartość z „≈”.
- **Kryteria akceptacji:** `/api/overview` ma `work.definition` (test w `tests/test_dashboard_api.py`); teksty pl i en
  zmienione parami (sprawdzenie w kroku 28).
- **Weryfikacja:** testy: `python3 -m unittest tests.test_dashboard_api tests.test_dashboard_server`.
- **Dokumentacja:** `docs/references/dashboard.md` — „Widoki” (Cache, Przegląd, Efektywność): nowe etykiety i znaczenie.

### Krok 12: `--private`: anonimowe nazwy serwerów MCP

- **Po co:** w trybie `--private` `/api/tools` i oś czasu sesji pokazują nazwy serwerów MCP (`MCP claude-artifacts: …`).
- **Zależy od:** brak
- **Wejście (wiążące):** `token_report/naming.py:22–76` (`Namer`); `token_report/tools_usage.py:29–37`, `:98–121`,
  `:178–190`; `token_report/dashboard/api.py:680–695` (`tools_series`), `:1044–1071` (`_timeline_calls`).
- **Model:** sonnet
- **Effort:** medium
- **Co zrobić:**
  1. C11: `Namer.mcp(server)` zwraca `mcp-N` przy `private` (stała numeracja w kolejności pojawiania się, jak
     `project-N`). `tool_key(name, namer=None)` przy prywatnym `Namer` zwraca klucz, nazwę i serwer z `mcp-N`
     (np. `MCP mcp-1: publish_files`, klucz `mcp__mcp-1__publish_files`). Przepnij wywołania w `tools_usage.py`
     i `api.py` (serie i oś czasu sesji). Typy wbudowanych subagentów zostają jawne (nie są wrażliwe).
  2. Wywołanie w `habits.py:303` (werdykt karty `big_results`) przepina krok 21.
- **Kryteria akceptacji:** nowy test w `PrivateApiTest` (`tests/test_dashboard_api.py`): syntetyczne narzędzie
  `mcp__secret-server__do` — JSON `/api/tools` (`tools[].name/key/server`, `series`) i `/api/session/<id>` nie
  zawiera `secret-server`; bez `--private` nazwa jest widoczna. Nie przechodzi przed zmianą.
- **Weryfikacja:** testy: `python3 -m unittest tests.test_dashboard_api tests.test_tools_usage`.
- **Dokumentacja:** `docs/references/dashboard.md` — „Bezpieczeństwo”: co ukrywa `--private` (także serwery MCP).

### Krok 13: Kontekst: jeden próg długiego kontekstu, udział subagentów, koszt wywołania głównej rozmowy

- **Po co:** strona Kontekst liczy „długi kontekst” raz od 200k ze wszystkimi wywołaniami, raz od 150k tylko w głównej
  rozmowie, a „średni koszt wywołania” miesza populacje.
- **Zależy od:** 1
- **Wejście (wiążące):** `token_report/stats.py:21–31` (progi), `:78–84` (`ContextBucket`), `:350–371` (`_add_call`);
  `token_report/dashboard/api.py:663–677` (`context_series`), `:894–935` (`context_json`, `_long_sessions_json`);
  `token_report/assets/dashboard/views.js:41–54` (pl), `:111–124` (en), `:463–519` (widok Kontekst).
- **Model:** opus
- **Effort:** medium
- **Co zrobić:**
  1. S1 (wariant weryfikacji): `LONG_CONTEXT = 200_000` (jeden próg, zob. „Otwarte pytania” 1). Kubełki dalej
     ze wszystkimi wywołaniami; `ContextBucket` dostaje `sub_weighted`; `context_json` zwraca `long_buckets_sub_pct`;
     karta hero dopisuje „w tym subagenci {X}%” / „of it subagents {X}%”.
  2. S2: `context_series.avg_weighted` liczone w tej samej pętli co `avg_context`, tylko z wywołań głównej rozmowy.
  3. C3 (wariant weryfikacji): `x_lc_sub` i `compact_no` (pl/en) mówią „bez /compact w tym okresie” / „not compacted
     in this period”.
  4. Sprawdź skutki zmiany progu: karta `long_context` (`habits.py` używa `LONG_CONTEXT` w `_collect` i tekstach),
     raporty CLI (`report_text.py`, `report_html.py` importują `LONG_CONTEXT`) — tylko czytaj, popraw testy
     z oczekiwaniem 150k.
- **Kryteria akceptacji:** nowe testy w `tests/test_dashboard_api.py` (nie przechodzą przed zmianą): `avg_weighted`
  serii = ważone wywołań głównej / ich liczba; `long_buckets_sub_pct` zgodny z wywołaniami subagentów ≥ 200k;
  `long_context.threshold` = 200000.
- **Weryfikacja:** testy: `python3 -m unittest tests.test_dashboard_api tests.test_cache_usage tests.test_habits`, potem pełne.
- **Dokumentacja:** `docs/references/dashboard.md` — „Widoki” (Kontekst) i „Karta nawyków”: próg 200k, populacje
  (kubełki: wszystkie wywołania; długie rozmowy i średni koszt: główna rozmowa).

### Krok 14: Cache: czas życia osobno dla głównej rozmowy i subagentów

- **Po co:** donut „Czas życia cache w sesjach” pokazuje „mieszany” tylko dlatego, że główna rozmowa pisze 1 h,
  a subagenci 5 min.
- **Zależy od:** 13
- **Wejście (wiążące):** `token_report/stats.py:86–97` (`SessionStats`), `:164–208` (`Stats.ttl_sessions`), `:298–305`,
  `:359–371`, `:432–441` (`_ttl_kind`); `token_report/dashboard/api.py:258–272` (`session_rows`, `ttl`), `:885`
  (`cache_json`); `token_report/assets/dashboard/views.js:32–33`, `:103–104`, `:420–446` (sekcja i donut `k_ttl`).
- **Model:** opus
- **Effort:** medium
- **Co zrobić:**
  1. S3 (wariant weryfikacji — dwa wiersze): `SessionStats` zbiera zapisy 5 min / 1 h osobno dla głównej rozmowy
     i subagentów; `Stats` dostaje `ttl_main` i `ttl_sub` (liczniki 5m / 1h / mixed). `Stats.ttl_sessions` zostaje bez
     zmian znaczenia (używa go raport CLI `report_text.py:589–595`).
  2. `cache_json.ttl_sessions` → `{"main": {...}, "sub": {...}}`; `session_rows.ttl` = rodzaj głównej rozmowy,
     nowe `ttl_sub`.
  3. Widok: zamiast jednego donuta dwa wiersze (np. słupki) „główna rozmowa” / „subagenci”; teksty pl/en.
  4. `habits.py:385` (rada o 5 min) przepina krok 17 na `ttl_main`.
- **Kryteria akceptacji:** nowy test w `tests/test_rebuild_causes.py`: sesja, w której główna rozmowa pisze 1 h,
  a subagent 5 min → `ttl_main["1h"] = 1`, `ttl_sub["5m"] = 1`, żadnej „mixed” (nie przechodzi przed zmianą).
- **Weryfikacja:** testy: `python3 -m unittest tests.test_rebuild_causes tests.test_dashboard_api`.
- **Dokumentacja:** `docs/references/dashboard.md` — „Widoki” (Cache): czas życia osobno dla głównej rozmowy i subagentów.

### Krok 15: Strata z odbudowy bez nowej treści; przerwa w subagencie jako osobna przyczyna

- **Po co:** strata z odbudowy liczy też nową treść (np. duży plik przeczytany po przerwie), a ok. 30% straty
  „z przerwy” to przerwy wewnątrz subagentów (długie narzędzie), na które rada „dokończ wątek” nie działa.
- **Zależy od:** 1
- **Wejście (wiążące):** `token_report/stats.py:99–142` (`RebuildEvent`, `CAUSE_*`, `Rebuilds`), `:374–429`
  (`iter_rebuilds`, `rebuild_cause`, `_find_rebuilds`); `token_report/report_text.py:535–615` (`cause_name`, sekcja
  przebudów); `token_report/assets/dashboard/views.js:30`, `:101` (`k_cause_hint` pl/en).
- **Model:** opus
- **Effort:** medium
- **Co zrobić:**
  1. E2 (korekta weryfikacji): strata = `max(0, zapis − max(0, ctx − prev.ctx)) × (write − read)`; licz w
     `iter_rebuilds` (proporcjonalnie przeskaluj wynik `cache_rewrite_waste` albo dodaj parametr), bez zmian w
     `pricing.py`, jeśli się da.
  2. S4: nowa przyczyna `CAUSE_SUB_EXPIRED = "expired_sub"` — wywołanie subagenta z przerwą dłuższą niż czas życia
     cache (sprawdzana po `model` i `compact`, przed `expired`); dopisz do `CAUSES` i `cause_name` („przerwa
     w subagencie (długie narzędzie)” / „pause inside a subagent (long tool)”). Bez rady o `subagentPromptCacheTtl`.
  3. `k_cause_hint` (pl/en): nowa przyczyna to koszt strukturalny; rada „dokończ wątek przed przerwą” dotyczy tylko
     głównej rozmowy. (`k_gap_hint` zmienia krok 16.)
  4. Sprawdź grepem wszystkie użycia `cause_name` i `CAUSES` (`api.py`, `habits.py`, `report_html.py`,
     `session_detail.py`), czy nowa przyczyna nie wywoła `KeyError` — tylko czytaj, popraw w tym kroku tylko
     `report_text.py`.
- **Kryteria akceptacji:** nowe testy w `tests/test_rebuild_causes.py` (nie przechodzą przed zmianą): subagent
  z przerwą 7 min przy cache 5 min → przyczyna `expired_sub`; poprzedni kontekst 100k, kontekst 120k, zapis 110k →
  strata liczona od 90k.
- **Weryfikacja:** testy: `python3 -m unittest tests.test_rebuild_causes tests.test_cache_usage tests.test_end_to_end`, potem pełne.
- **Dokumentacja:** `docs/references/dashboard.md` — „Widoki” (Cache): przyczyny odbudowy (nowa) i wzór straty.

### Krok 16: Przebudowy według przerwy: „w czasie życia” / „po czasie życia” cache

- **Po co:** stałe kubełki „< 5 / 5–60 / > 60 min” nie mówią, czy cache wygasł (przy cache 1 h „5–60” to nie
  wygaśnięcie), a podpowiedź jest długa i trudna.
- **Zależy od:** 15
- **Wejście (wiążące):** `token_report/stats.py:29–30`, `:117–142` (`gap_bucket`, `Rebuilds`), `:408–429`
  (`_find_rebuilds`); `token_report/dashboard/api.py:877–884` (`cache_json.rebuilds`); `token_report/assets/dashboard/views.js:31`,
  `:102` (`k_gap_hint`), `:426`, `:450–452` (wykres przerw).
- **Model:** sonnet
- **Effort:** medium
- **Co zrobić:**
  1. C8c: `Rebuilds` dostaje licznik `by_ttl_gap` (`within` — przerwa ≤ czas życia cache tego zdarzenia, `past` —
     dłuższa); `cache_json.rebuilds.by_gap` → `[{key: "within", name}, {key: "past", name}]` z nazwami pl/en.
     `GAP_BUCKETS` i `by_gap` zostają dla raportów CLI.
  2. `k_gap_hint` (pl/en) napisz od nowa, krótko: co znaczą dwa słupki; przerwy w subagentach liczone osobno (S4);
     H4: „/compact zrób przed przerwą, póki cache jest ciepły. Po powrocie: /clear (z krótkim podsumowaniem w prośbie),
     jeśli ciągłość nie jest potrzebna; /compact po przerwie kosztuje jeden pełny odczyt rozmowy.”
- **Kryteria akceptacji:** test w `tests/test_dashboard_api.py`: `by_gap` ma klucze `within`/`past`, suma = `count`;
  odbudowa po 30 min przy cache 1 h trafia do `within`.
- **Weryfikacja:** testy: `python3 -m unittest tests.test_dashboard_api tests.test_rebuild_causes`.
- **Dokumentacja:** `docs/references/dashboard.md` — „Widoki” (Cache): wykres przerw.

### Krok 17: Karta „Wygasły cache” i wskazówka: koszt tylko tego, czego dało się uniknąć; rada o /compact

- **Po co:** karta i wskazówka terminalowa mówią „cache wygasł N razy… dało się uniknąć”, a liczą też odbudowy po
  `/compact` (oczekiwane) i przerwy subagentów; rada „po powrocie rozważ /compact” pomija koszt /compact po przerwie.
- **Zależy od:** 14, 15
- **Wejście (wiążące):** `token_report/habits.py:346–397` (`_cache`); `token_report/tips.py:39–48` (`action_cache`),
  `:139–147` (wskazówka o cache).
- **Model:** sonnet
- **Effort:** medium
- **Co zrobić:**
  1. H3 (wg weryfikacji): koszt karty `cache` = strata z przyczyn `expired` (po kroku 15 to tylko główna rozmowa)
     i `model`; `compact`, `other` i `expired_sub` opisane w werdykcie osobno, bez kosztu. Werdykt i licznik w
     `detail` mówią o wygaśnięciach w głównej rozmowie. Rada o cache 5 min (`habits.py:385`) używa `ttl_main` (krok 14).
  2. H3: wskazówka w `tips.py` liczy próg `REBUILD_WASTE_PCT` i „dało się uniknąć” z tej samej sumy.
  3. H4: `action_cache()` (pl/en) według tekstu z kroku 16 (przed przerwą /compact, po powrocie /clear z podsumowaniem,
     /compact po przerwie = jeden pełny odczyt).
- **Kryteria akceptacji:** nowe testy w `tests/test_habits.py` (nie przechodzą przed zmianą): same odbudowy po
  `/compact` → koszt karty 0 i status „dobrze”; odbudowa z przerwy w głównej rozmowie → koszt > 0; wskazówka
  terminalowa nie pojawia się, gdy strata to tylko compact.
- **Weryfikacja:** testy: `python3 -m unittest tests.test_habits tests.test_end_to_end`.
- **Dokumentacja:** `docs/references/dashboard.md` — „Karta nawyków”: co liczy karta „Wygasły cache”.

### Krok 18: Szukanie: jedna definicja w terminalu i w dashboardzie

- **Po co:** wskazówka terminalowa liczy szukanie razem z subagentami (44%, „oddaj subagentowi”), karta `explore`
  tylko główną rozmowę (15%, „dobrze”) — terminal radzi, dashboard chwali.
- **Zależy od:** brak
- **Wejście (wiążące):** `token_report/stats.py:164–208` (`Stats`), `:323–336` (`_add_call`, czynności);
  `token_report/tips.py:19–23`, `:51–61`, `:149–155`; `token_report/habits.py:48–60`, `:670–695`, `:892–927`.
- **Model:** sonnet
- **Effort:** medium
- **Co zrobić:**
  1. S6: `Stats` dostaje podział czynności subagentów (np. `by_activity_sub`), żeby `tips()` znało szukanie głównej
     rozmowy i subagentów.
  2. Wskazówka o szukaniu: liczy tylko główną rozmowę i pokazuje się, gdy karta `explore` byłaby co najmniej „do
     poprawy” (udział > `EXPLORE_GOOD_PCT` + `COST_GOOD_PCT`). Stałe `EXPLORE_GOOD_PCT`, `SUB_GOOD_PCT`,
     `COST_GOOD_PCT` przenieś do `tips.py` (habits je importuje; `habits` importuje już z `tips`, odwrotnie nie wolno —
     cykl). `EXPLORE_PCT = 25` znika.
  3. Gdy subagenci robią ≥ `SUB_GOOD_PCT` szukania, wskazówka nie radzi delegowania (wariant `action_explore` bez
     zdania o subagencie).
- **Kryteria akceptacji:** nowe testy (`tests/test_habits.py` albo `tests/test_units.py`, nie przechodzą przed
  zmianą): szukanie główne 10% i subagentów 50% zużycia → brak wskazówki; szukanie główne 30% przy subagentach 70%
  szukania → wskazówka bez rady o subagencie.
- **Weryfikacja:** testy: `python3 -m unittest tests.test_habits tests.test_units tests.test_end_to_end`.
- **Dokumentacja:** `docs/references/dashboard.md` — „Karta nawyków”: jedna definicja szukania (główna rozmowa) w karcie
  i we wskazówce.

### Krok 19: Długość odpowiedzi: szacunek myślenia, reguła zwięzłości, opis skilla dashboard

- **Po co:** rada `/effort medium` stoi na szacunku myślenia, a jest podana jak pewnik; lista „Co zrobić” zawiera
  stwierdzenie; reguła zwięzłości jest szukana tylko w globalnym CLAUDE.md i łapie każde „krótko”; opis skilla
  dashboard twierdzi, że nie zużywa tokenów modelu.
- **Zależy od:** 8
- **Wejście (wiążące):** `token_report/habits.py:698–800` (`_CONCISE_RULE`, `concise_rule_found`, `_output`,
  `_output_actions`), `:984–995` (`habits`); `plugins/token/skills/dashboard/SKILL.md:1–6`;
  `token_report/assets/skills/token-dashboard/SKILL.md:1–6`.
- **Model:** sonnet
- **Effort:** medium
- **Co zrobić:**
  1. S7 (wariant weryfikacji): rada o effort zaczyna się od „Szacunkowo (myślenia nie ma w transkrypcie)…” / „By
     estimate (thinking is not in the transcript)…”; werdykt mówi osobno, czy główna rozmowa i czy subagenci
     przekraczają `OUTPUT_GOOD_TOKENS` na prośbę. Status karty bez zmian (progi są skalibrowane z subagentami).
  2. H10(1): zdanie „Widoczny tekst to tylko X% wyjścia…” przenieś z `actions` do werdyktu.
  3. H10(5): `concise_rule_found` sprawdza też projektowe `CLAUDE.md` i `.claude/CLAUDE.md` katalogów `cwd` sesji
     z zakresu (przekaż ścieżki z `habits()`), a regex łapie tylko frazy o odpowiedziach (np. „zwięzł… odpowiedz…”,
     „krótk… odpowied…”, „concise answers/replies/responses”, „short replies/answers”), nie gołe „krótko” / „concise”.
  4. H10(4): w obu plikach SKILL.md skilla dashboard opis bez „uses no model tokens”: np. „Local only — reads
     ~/.claude/projects transcripts and sends nothing anywhere.” Oba pliki identyczne poza linią `name:`.
- **Kryteria akceptacji:** nowe testy w `tests/test_habits.py`: `concise_rule_found` dla pliku z „krótko opisz
  kroki” = false, z „odpowiadaj zwięźle” = true, z projektowego CLAUDE.md = true; przy myśleniu ≥ 35% pierwsza rada
  zaczyna się od „Szacunkowo” (pl). `tests/test_skills.py` przechodzi.
- **Weryfikacja:** testy: `python3 -m unittest tests.test_habits tests.test_skills`.
- **Dokumentacja:** `docs/references/skills.md` — opis skilla dashboard; `docs/references/dashboard.md` — „Karta nawyków”
  (`output`: szacunek myślenia, gdzie szukana jest reguła zwięzłości).

### Krok 20: Nawyki: mała próbka, nakładanie się kosztów, progi jako heurystyki

- **Po co:** z jednego dnia i kilkunastu wywołań karta mówi „źle… zacznij od tego”, czytelnik sumuje koszty kart,
  które się częściowo pokrywają, a progi wyglądają na pomiar.
- **Zależy od:** 19
- **Wejście (wiążące):** `token_report/habits.py:117–149` (`_cost_status`, `conclusion_text`), `:310–316` (`_Ctx`),
  `:984–995` (`habits`), `:1027–1045` (`habits_json`); `token_report/assets/dashboard/views.js:685–730` (słownik
  Nawyków pl/en), `:888–978` (widok Nawyki), `:1009`, `:1049` (`s_hints_uncertain`).
- **Model:** sonnet
- **Effort:** medium
- **Co zrobić:**
  1. H2 (wariant tani z weryfikacji): `habits()` przekazuje do `conclusion_text` informację o małej próbce
     (`stats.n_calls < FEW_CALLS`); przy niej teksty „źle” i „do poprawy” nie mówią „zacznij od tego” i dodają „mała
     próbka ({n} wywołań) — ocena orientacyjna”. Na stronie Nawyki, gdy `hb.few`, ten sam komunikat
     `s_hints_uncertain` co na stronie sesji.
  2. H10(2): „od 2%” w `conclusion_text` z `COST_GOOD_PCT`.
  3. H1: zdanie przy „Zrób najpierw” i przy wyniku (pl/en): „koszty kart częściowo się pokrywają — nie sumuj ich”.
  4. H11: jedno zdanie w pomocy strony Nawyki: „progi ocen to heurystyki dobrane na danych autora”.
- **Kryteria akceptacji:** nowe testy w `tests/test_habits.py` (nie przechodzą przed zmianą): 13 wywołań i karta
  „źle” → wniosek bez „zacznij od tego” / „start here” i z „mała próbka”; ≥ 30 wywołań — tekst jak dotąd; tekst
  „do poprawy” zawiera wartość `COST_GOOD_PCT`.
- **Weryfikacja:** testy: `python3 -m unittest tests.test_habits tests.test_dashboard_api`.
- **Dokumentacja:** `docs/references/dashboard.md` — „Widok Nawyki” i „Procenty nawyków”: mała próbka, nakładanie
  kosztów, heurystyczne progi.

### Krok 21: Teksty kart: założenie subagentów, „ok. 2×” dla modelu, dwie liczby szumu Bash

- **Po co:** koszt karty `subagents` jest założeniem podanym jak pomiar, „tańszy model obciąża limit kilka razy
  słabiej” przy różnicy 2×, karta `bash_noise` pokazuje 0,3% i 0,2% bez wyjaśnienia, a werdykt `big_results` może
  zdradzić nazwę serwera MCP przy `--private`.
- **Zależy od:** 12, 20
- **Wejście (wiążące):** `token_report/habits.py:62–67` (`CHEAP_MODEL`), `:438–512` (`_bash_noise`, `_model`),
  `:838–889` (`_big_results`, `tool_key` w 303 → `_collect`), `:930–974` (`cost_rule`); `token_report/tips.py:73–77`
  (`action_model`), `:178–184`.
- **Model:** sonnet
- **Effort:** low
- **Co zrobić:**
  1. H5: `cost_rule("subagents")` dopisuje „(założenie: szukanie w subagencie kosztuje ok. połowę)” / „(assumption: …)”.
  2. H6: `action_model()` i `why` karty `model` mówią „ok. {r}× słabiej (Sonnet), dużo więcej przy Haiku”, gdzie `r`
     liczy się z `model_weight` (droższy model / `CHEAP_MODEL`); `CHEAP_MODEL` i `CHEAP_MODEL_NAME` przenieś do
     `tips.py` (habits importuje).
  3. H7: werdykt `bash_noise` dopisuje „z czego ponad próg {NOISY_TOKENS//1000}k: {X}%” (X z `noisy_excess_weighted`).
  4. C11 (dokończenie kroku 12): `_collect` woła `tool_key(res.name, namer)`, żeby werdykt `big_results` przy
     `--private` pokazywał `mcp-N` (przekaż `namer` z `habits()`).
- **Kryteria akceptacji:** testy w `tests/test_habits.py`: tekst karty `model` dla opus-5-5 zawiera „2×”; werdykt
  `bash_noise` ma obie liczby; przy prywatnym `Namer` werdykt `big_results` dla dużego wyniku MCP nie zawiera nazwy
  serwera (nie przechodzi przed zmianą).
- **Weryfikacja:** testy: `python3 -m unittest tests.test_habits`.
- **Dokumentacja:** `docs/references/dashboard.md` — „Karta nawyków”: założenie karty `subagents`, liczby `bash_noise`.

### Krok 22: Ponowne odczyty: koszt z rzeczywistych powtórzonych wyników

- **Po co:** koszt karty `rereads` = średni koszt wszystkich Read × udział powtórek; powtórki są większe od średniej,
  więc szacunek zaniża koszt ok. 2,5×.
- **Zależy od:** 2
- **Wejście (wiążące):** `token_report/stats.py:143–158` (`Rereads`), `:486–531` (`_find_rereads`);
  `token_report/habits.py:245–305` (`_collect`), `:634–667` (`_rereads`), `:952–955` (`cost_rule("rereads")`).
- **Model:** sonnet
- **Effort:** medium
- **Co zrobić:**
  1. H8: `_find_rereads` zapisuje identyfikatory powtórzonych Read (np. `(file_key, call.time, tool_id)`) w `Rereads`;
     `_collect` sumuje `result_weight` dokładnie tych wyników; `_rereads` bierze tę sumę jako koszt; `cost_rule`
     mówi „rzeczywisty koszt powtórzonych odczytów (z ponownym czytaniem do /compact)”.
- **Kryteria akceptacji:** nowy test w `tests/test_rereads.py` lub `tests/test_habits.py`: jeden duży powtórzony Read
  i wiele małych pierwszych → koszt karty = `result_weight` powtórzonego wyniku (nie średnia × udział); nie przechodzi
  przed zmianą.
- **Weryfikacja:** testy: `python3 -m unittest tests.test_rereads tests.test_habits`.
- **Dokumentacja:** `docs/references/dashboard.md` — „Karta nawyków”: jak liczony jest koszt ponownych odczytów.

### Krok 23: Nieużywane skille: koszt z listy skilli każdej rozmowy

- **Po co:** koszt nieużywanych skilli mnoży sumę list skilli ze wszystkich rozmów przez każde wywołanie główne,
  a skille projektowe i z pluginów są tylko w części rozmów (zawyżenie ok. 1,6×); teksty „w każdej rozmowie” są nieprawdziwe.
- **Zależy od:** 2
- **Wejście (wiążące):** `token_report/waste.py:104–135` (`Skills`), `:266–298` (`_skill_usage`);
  `token_report/habits.py:179–199` (`_Facts.main_reads`), `:245–262` (`_collect`), `:513–570` (`_skills_cost`, `_skills`);
  `token_report/tips.py:262–272`.
- **Model:** sonnet
- **Effort:** medium
- **Co zrobić:**
  1. H9: `Skills` pamięta listę skilli każdej rozmowy (z `meta.skills`) i daje tokeny nieużywanych skilli danej
     rozmowy oraz średnią na rozmowę; `main_reads` zapisuje klucz sesji; `_skills_cost` liczy dla każdego wywołania
     głównego tokeny nieużywanych skilli **jego** rozmowy.
  2. Teksty karty `skills` (`why`, werdykt) i wskazówki w `tips.py:266–272`: „średnio ~X tokenów opisów na rozmowę”
     zamiast „w każdej rozmowie” (pl/en). Stronę Narzędzia zmienia krok 25.
  3. (z kroku 4, audyt B7) `card_of` w `dashboard/trends.py` liczy tanio `_skill_usage`, a `_skills_cost` nie wymaga
     mapy projektu — Trend i Nawyki dają ten sam wynik „Stałego narzutu” dla tego samego tygodnia; test równości.
- **Kryteria akceptacji:** nowy test w `tests/test_waste.py` lub `tests/test_habits.py`: dwie rozmowy z różnymi listami
  skilli → koszt liczony per rozmowa, mniejszy niż metodą „suma list × każde wywołanie”; nie przechodzi przed zmianą.
- **Weryfikacja:** testy: `python3 -m unittest tests.test_waste tests.test_habits tests.test_end_to_end`.
- **Dokumentacja:** `docs/references/dashboard.md` — „Karta nawyków”: koszt nieużywanych skilli per rozmowa.

### Krok 24: Niepełne tygodnie na wykresach i jedna zasada zapamiętania daty podziału

- **Po co:** pierwszy i ostatni niepełny tydzień wyglądają na wykresach jak spadek; Praca pamięta datę podziału
  w przeglądarce i stosuje ją po cichu do każdego okresu, a Trend trzyma ją tylko w adresie.
- **Zależy od:** 3, 4
- **Wejście (wiążące):** `token_report/assets/dashboard/views.js:337–389` (Przegląd: `spark`, `stacked`), `:1532–1560`
  (`trendSplit`, wykres tygodni Trendu), `:1620–1672` (słowniki Efektywności, `storedSplit`, `saveSplit`, `workSplit`),
  `:1740–1760` (pole daty Pracy); `token_report/assets/dashboard/charts.js:343–464` (`stacked`), `:644–709` (`spark`).
- **Model:** opus
- **Effort:** medium
- **Co zrobić:**
  1. C7 (po kroku 3, bo flaga `partial` jest już poprawna): `Charts.stacked` i `Charts.spark` przyjmują `opts.partial`
     (tablica bool) i rysują takie słupki/punkty jaśniej lub kreskowane; Przegląd (oś tygodniowa) i Trend przekazują flagi.
  2. C10a (założenie planu): Trend i Praca używają tej samej zapamiętanej daty (`ctr-work-split`); data z adresu ma
     pierwszeństwo. Gdy zapamiętana data leży poza okresem, widok jej nie stosuje (porównanie domyślne) i pokazuje
     zdanie „zapamiętana data {d} jest poza okresem”. Zaktualizuj `w_cmp_hint` i podpowiedź porównania Trendu (pl/en).
- **Kryteria akceptacji:** tygodnie z `partial: true` rysowane inaczej niż pełne; po wybraniu daty w Pracy Trend
  otwarty bez `split` w adresie porównuje względem tej daty; data spoza okresu nie zmienia porównania i daje komunikat
  (sprawdzenie w przeglądarce, zrzut poza repo).
- **Weryfikacja:** testy: `python3 -m unittest discover -s tests` (bez zmian w Pythonie) + ręcznie: serwer na wolnym
  porcie (nie 8765), `agent-browser` — Przegląd z okresem od środy, Trend i Praca z zapamiętaną datą.
- **Dokumentacja:** `docs/references/dashboard.md` — „Oś czasu (przegląd)”, „Trend”, „Efektywność”: rysowanie tygodni
  niepełnych, wspólna data podziału.

### Krok 25: Narzędzia: aktywność Bash z udziałami, skille „średnio na rozmowę”

- **Po co:** kolumna „czynność” dla Bash pokazuje tylko najczęstszy podtyp, jakby opisywał całe narzędzie; podsumowanie
  skilli mówi „~X tokenów opisów w każdej rozmowie”.
- **Zależy od:** 23
- **Wejście (wiążące):** `token_report/tools_usage.py:40–53` (`ToolRow`), `:98–121` (`tool_usage`);
  `token_report/dashboard/api.py:938–946` (`_tool_row_json`), `:988–999` (`skills_json`);
  `token_report/assets/dashboard/views.js:549–560` (`skillsSection`, `n_sk_sum` 73/142), `:571–600` (tabela Narzędzi).
- **Model:** sonnet
- **Effort:** medium
- **Co zrobić:**
  1. C9: `ToolRow` daje 2–3 najczęstsze podtypy Bash z udziałem; `_tool_row_json` zwraca `activities: [{key, name, share}]`;
     w tabeli dla Bash np. „szukanie 40% · git 30% · …”; inne narzędzia bez zmian.
  2. H9 (strona Narzędzia): `skills_json` zwraca średnie tokeny opisów (wszystkich i nieużywanych) na rozmowę
     z kroku 23; `n_sk_sum` (pl/en) mówi „średnio ~{t} tokenów opisów na rozmowę”.
- **Kryteria akceptacji:** testy: `tests/test_tools_usage.py` — wiersz Bash ma `activities` z udziałami sumującymi się
  do ≤ 100%; `tests/test_dashboard_api.py` — `skills` ma średnie na rozmowę.
- **Weryfikacja:** testy: `python3 -m unittest tests.test_tools_usage tests.test_dashboard_api`.
- **Dokumentacja:** `docs/references/dashboard.md` — „Narzędzia”: kolumna czynności Bash, podsumowanie skilli.

### Krok 26: Ceny: ostrzeżenie o modelach rozpoznanych tylko po rodzinie, także na Cache i Kontekście

- **Po co:** przyszły model typu `claude-opus-4-9` czy `claude-haiku-5` dostaje cenę ogólnego wzorca (`opus-4`,
  `sonnet`, `haiku`) bez żadnego ostrzeżenia, a ostrzeżenie o nieznanych modelach jest tylko na stronie Modele.
- **Zależy od:** 6
- **Wejście (wiążące):** `token_report/pricing.py:20–77`; `token_report/dashboard/api.py:830–920` (`overview_json`,
  `cache_json`, `context_json`); `token_report/assets/dashboard/views.js:79`, `:147` (`m_unknown`), `:396–410`
  (karty Cache), `:463–475` (karty Kontekstu), `:660–662` (notka Modeli).
- **Model:** sonnet
- **Effort:** medium
- **Co zrobić:**
  1. C13: oznacz ogólne wzorce (`opus-4`, `sonnet`, `haiku`) i zapisuj model dopasowany tylko do nich w osobnym
     zbiorze (`approx_models()`); `overview_json`, `cache_json` i `context_json` zwracają `unknown_models`
     i `approx_models` dla modeli z danych; widoki Modele, Cache i Kontekst pokazują notkę (nowy klucz `m_approx`
     pl/en: „Model {v} rozpoznany tylko po rodzinie — cena przybliżona”). Ceny w tabeli bez zmian (zob. „Otwarte pytania” 2).
- **Kryteria akceptacji:** nowy test w `tests/test_units.py`: `price_for("claude-haiku-5")` i
  `price_for("claude-opus-4-9")` trafiają do `approx_models()`, `claude-opus-5-5` nie; test API: `/api/cache` ma
  `approx_models` dla takiego modelu w syntetycznych danych.
- **Weryfikacja:** testy: `python3 -m unittest tests.test_units tests.test_dashboard_api`.
- **Dokumentacja:** `docs/references/dashboard.md` — „Ograniczenia”: modele nieznane i przybliżone.

### Krok 27: Wyszukiwanie sesji po id bez przypadkowych dopasowań

- **Po co:** `/api/session/ab` (i CLI `--session ab`) otwiera niepowiązaną sesję, bo id zawiera „ab” w środku.
- **Zależy od:** brak
- **Wejście (wiążące):** `token_report/dashboard/api.py:307–331` (`DataStore.find_session`);
  `token_report/transcripts.py:121–153` (`find_session`).
- **Model:** sonnet
- **Effort:** low
- **Co zrobić:**
  1. C12b: w obu funkcjach dopasowanie tylko po pełnym id albo prefiksie od 6 znaków; bez dopasowania podciągu
     w środku; `latest` / `last` bez zmian.
- **Kryteria akceptacji:** nowe testy: `tests/test_dashboard_api.py` — `/api/session/ab` → 404, prefiks 8 znaków
  działa; test `transcripts.find_session` z tym samym zachowaniem (nie przechodzą przed zmianą).
- **Weryfikacja:** testy: `python3 -m unittest tests.test_dashboard_api tests.test_end_to_end`.
- **Dokumentacja:** `docs/references/dashboard.md` — „Sesje”/„API”: zasada dopasowania id; `docs/references/report-options.md`
  — opcja `--session` (min. 6 znaków prefiksu).

### Krok 28: Weryfikacja końcowa

- **Po co:** potwierdza, że wszystkie poprawki działają razem, na prawdziwych danych, w obu językach i przy `--private`.
- **Zależy od:** 1–27
- **Wejście (wiążące):** ten plan (kryteria kroków 1–27 i mapa „prośba → krok”); `docs/plans/dashboard-review-fixes_progress.md`;
  `docs/references/dashboard.md`.
- **Model:** opus
- **Co zrobić:**
  1. `python3 -m unittest discover -s tests` — wszystko zielone (także `tests/test_dashboard_js.py`, gdy jest `node`).
  2. Serwer `python3 -m token_report.dashboard --port <wolny> --no-browser` (**nigdy 8765**) i przejście przez
     `agent-browser` po wszystkich widokach na prawdziwych danych, `-l pl` i `-l en`: Przegląd (filtr modelu: karta
     promptów; oś tygodniowa z niepełnymi tygodniami), Cache (dwa wiersze czasu życia, przerwy w/po czasie życia, nowa
     przyczyna), Kontekst (próg 200k, „w tym subagenci”), Narzędzia (donut z resztą „bez narzędzi”, sortowanie po
     koszcie, Bash z udziałami), Sesje (rozpiętość, aktywnie, kontynuacja, pager przy `offset` poza końcem), Sesja
     z wycinkiem `calls=a-b` (odbudowa na początku wycinka), Nawyki (mała próbka: jeden dzień), Trend („teraz” z pełnego
     tygodnia), Efektywność (neutralny kolor, wspólna data podziału), odmiana i przecinki w pl.
  3. Drugi serwer z `--private`: w JSON-ach `tools`, `session`, `habits` brak nazw serwerów MCP, ścieżek i treści promptów.
  4. Zrzuty ekranu w katalogu tymczasowym poza repo; lista w dzienniku. Napraw porażki z jasną przyczyną; nietrywialną
     regresję opisz w dzienniku i w „Otwarte pytania”.
  5. Odhacz w dzienniku każdą pozycję mapy „prośba → krok”.
- **Kryteria akceptacji:** wszystkie warunki „Cel i definicja ukończenia całości” spełnione i odhaczone w dzienniku.
- **Weryfikacja:** urządzenie (przeglądarka przez `agent-browser`) + pełne testy.
- **Dokumentacja:** `docs/references/dashboard.md` — „Ograniczenia” uzupełnione o to, co wyszło w sprawdzeniu.

### Krok 29: Nawyki: minimalna próbka liczona osobno dla każdego nawyku

- **Po co:** jedyny próg próbki to `FEW_CALLS = 30` wywołań dla całego zbioru; dzień z 77 wywołaniami może mieć
  „długi kontekst: źle 22%” albo „model: źle 24%” z jednej rozmowy (H2, pełna wersja).
- **Zależy od:** 20, 23, 28
- **Wejście (wiążące):** `token_report/habits.py` (obszary, `_na`, `_few`, `habits`, `habit_score`, `habits_json`),
  `token_report/dashboard/trends.py` (`card_of`), `token_report/skill_data.py` (`card["few"]`),
  `token_report/assets/dashboard/views.js` (widok Nawyki, `s_hints_uncertain`), `tests/test_habits.py`.
- **Model:** opus
- **Effort:** high
- **Co zrobić:**
  1. Dla każdego obszaru ustal jednostkę, z której wynika ocena, i minimalną próbkę (rozmowy główne, przerwy cache,
     wyniki narzędzi); obszary, które już same dają `na`, bez zmian.
  2. Progi w jednym miejscu (`MIN_SAMPLE` w `habits.py`: jednostka + liczba), opisane jako heurystyka.
  3. Poniżej progu: status `na`, bez kosztu w wyniku, bez rady; w karcie „za mało danych: N rozmów (potrzeba ≥ 3)” /
     „not enough data: N conversations (needs ≥ 3)” z polską odmianą.
  4. Wynik i Trend (`card_of`) według tej samej reguły; widać, z ilu obszarów jest ocena.
  5. Globalne ostrzeżenie z kroku 20 zostawić albo uprościć — decyzja w dzienniku.
  6. `skill_data.py` i raporty CLI/HTML poprawnie pokazują `na`.
- **Kryteria akceptacji:** testy: dla każdej jednostki przypadek poniżej i powyżej progu; jedna długa rozmowa w dniu
  z ≥ 30 wywołaniami → `long_context` = `na`; Trend i Nawyki dla tego samego tygodnia dają ten sam wynik.
- **Weryfikacja:** pełne testy `python3 -m unittest discover -s tests` + przeglądarka (`agent-browser`): Nawyki
  i Trend na filtrze jednego dnia i całego okresu, pl i en.
- **Dokumentacja:** `docs/references/dashboard.md` — sekcja nawyków z tabelą progów; `docs/references/skills.md`,
  jeśli dotyczy.

## Zmiany planu

- 2026-11-28 — dodany krok 29 (H2, pełna wersja) na decyzję właściciela: «racja ogarnij te nawyki żeby to miało ręce i nogi»

## Otwarte pytania

1. **Próg długiego kontekstu (krok 13):** plan zakłada jeden próg 200k (zgodny z kubełkami i wskazówką terminalową).
   Jeśli właściciel woli 150k, trzeba to ustalić przed krokiem 13 (wtedy hero liczy osobną sumę od 150k zamiast kubełków).
2. **Ceny opus-5-5 (4/20), sonnet-5-5 (2/10), haiku-5-5 (0,10/0,50) — NIE DA SIĘ USTALIĆ offline (C13):** plan ich nie
   zmienia; właściciel potwierdza je z aktualnym cennikiem Anthropic (dotyczy wszystkich liczb ważonych).
3. **[Rozstrzygnięte → krok 29] H2 — minimalna próbka per obszar** (rozmowy / agenci zamiast liczby wywołań): weryfikacja odkłada ją na później;
   wymaga decyzji o progach dla każdego obszaru. Domyślnie nie w tym planie (krok 20 robi wariant tani).
4. **H11 / S7 — względny próg karty `output`:** wymaga nowej kalibracji progów; domyślnie nie w tym planie.
5. **`docs/reviews/`** (audyt i weryfikacja, dziś nieśledzone): czy dodać je do repo razem z planem? Do decyzji
   właściciela kroki ich nie commitują.

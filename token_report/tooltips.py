"""Texts behind the "?" marks in the HTML report."""
from __future__ import annotations

import html

from .i18n import L

HELP = {  # tooltip texts for the "?" marks in the HTML report: key -> (pl, en)
    "calls": ('Wywołanie to jedno zapytanie do modelu (jedna jego odpowiedź). Jedna twoja wiadomość to zwykle wiele wywołań. Każde użycie narzędzia to kolejne.',
              'A call is one request to the model (one model response). One message from you usually triggers many calls. Every tool use is another one.'),
    "raw": ('Cały tekst, który model przeczytał i napisał, a każdy token liczy się tak samo. Model czyta rozmowę od nowa przy każdym wywołaniu, więc liczba jest ogromna. Sama w sobie niewiele mówi.',
            'All text the model read and wrote, with every token counted the same. The model re-reads the conversation on every call, so the number is huge. On its own it says little.'),
    "weighted": ('Główna miara. Tokeny liczone według tego, jak mocno obciążają limit. Odczyt z cache to 2,5–10% zwykłego wejścia, zależnie od modelu (x0,05 w Opus 5.5 i Sonnet 5.5). Nowy tekst to x1, zapis do cache x1,25 (5 min) lub x2 (1 h), odpowiedź x5. Wynik mnoży się jeszcze przez wagę modelu (Opus 5 x1, Opus 5.5 x0,8, Sonnet 5 x0,4). To przybliżenie, oparte na proporcjach z cennika API Anthropic.',
                 "The main measure. Tokens counted by how heavily they use your limit. A cache read is 2.5-10% of normal input, depending on the model (x0.05 in Opus 5.5 and Sonnet 5.5). New text is x1, a cache write x1.25 (5 min) or x2 (1 h), output x5. The result is multiplied by the model weight (Opus 5 x1, Opus 5.5 x0.8, Sonnet 5 x0.4). An approximation based on the ratios in Anthropic's API pricing."),
    "ratio": ('Tokeny ważone podzielone przez surowe, czyli średnia „cena” jednego przetworzonego tokenu. Spada, gdy działa cache, model jest tańszy albo jest mniej odpowiedzi. Obniżają ją też długie rozmowy, bo mają dużo tanich odczytów z cache. Niski stosunek sam więc nie znaczy oszczędności. Porównuj go z tokenami ważonymi.',
              'Weighted tokens divided by raw tokens, so the average “price” of one processed token. It drops when the cache works, the model is cheaper or there is less output. Long conversations lower it too, because they have lots of cheap cache reads. So a low ratio alone does not mean efficiency. Compare it with weighted tokens.'),
    "hit": ('Jaka część rozmowy była tanim ponownym odczytem z cache. Powyżej ok. 90% to zwykle dobry wynik. Spadki oznaczają przerwy dłuższe niż czas życia cache (5 min lub 1 h) albo zmianę modelu. Wysoki wynik nie znaczy „tanio”. Zapisy do cache są rzadkie, ale ważą 1,25–2 razy więcej niż zwykłe wejście. Mogą stanowić około jednej trzeciej zużycia ważonego (pokazane obok).',
            'How much of the conversation was cheap re-reading from cache. Above about 90% is usually good. Drops mean breaks longer than the cache lifetime (5 minutes or 1 hour) or a model switch. A high rate does not mean cheap. Cache writes are rare, but they weigh 1.25-2x normal input. They can be about a third of the weighted usage (shown next to it).'),
    "avgcall": ("Ile tokenów ważonych zużywa średnio jedno wywołanie modelu.",
                "How many weighted tokens one model call uses on average."),
    "weight": ('Mnożnik rodzaju tokenu z cennika API. Odczyt z cache to 2,5–10% zwykłego wejścia, zależnie od modelu. Zapis kosztuje 125% (5 min) lub 200% (1 h), a odpowiedź 500%.',
               'Token type multiplier from the API pricing. A cache read is 2.5-10% of normal input, depending on the model. A write costs 125% (5 min) or 200% (1 h), and output 500%.'),
    "mweight": ('Jak mocno model obciąża limit w porównaniu z Opus 5 (x1), według proporcji cen API. Na przykład Opus 5.5 ma x0,8, a Sonnet 5 x0,4. Ta sama praca na modelu x0,4 zużywa 2,5 raza mniej.',
                'How heavily the model uses the limit compared with Opus 5 (x1), based on API price ratios. For example, Opus 5.5 is x0.8 and Sonnet 5 is x0.4. The same work on a x0.4 model uses 2.5 times less.'),
    "types": ('Te same tokeny policzone na dwa sposoby. Surowe: prawie wszystko to odczyt z cache. Ważone: widać, że odpowiedzi i zapisy do cache obciążają limit dużo bardziej, niż sugeruje ich liczba.',
              'The same tokens counted two ways. Raw: almost everything is cache reads. Weighted: output and cache writes load the limit far more than their count suggests.'),
    "time": ("Tokeny ważone w kolejnych dniach (lub tygodniach), podzielone na rodzaje. Najedź "
             "na słupek, żeby zobaczyć dokładne wartości.",
             "Weighted tokens per day (or week), split by type. Hover a bar for exact values."),
    "daily": ('Każdy dzień porównany z poprzednim (w tokenach ważonych), razem z czynnością, która zmieniła się najbardziej. ▲ znaczy więcej, ▼ mniej, = bez zmian (±1%). Pierwszy wiersz (baza) to dzień przed okresem.',
              'Each day compared with the previous one (in weighted tokens), together with the activity that changed the most. ▲ means more, ▼ less, = unchanged (±1%). The first row (base) is the day before the period.'),
    "driver": ("Czynność, której zużycie zmieniło się najbardziej względem poprzedniego dnia.",
               "The activity whose usage changed the most compared with the previous day."),
    "activity": ('Każde wywołanie jest przypisane do narzędzia, którego model w nim użył. Gdy użył kilku, wywołanie dzieli się po równo. „Bez narzędzia” to odpowiedź tekstowa do ciebie.',
                 'Each call is assigned to the tool the model used in it. If it used several, the call is split evenly. “No tool” is a text reply to you.'),
    "uses": ("Ile razy model użył tego narzędzia.", "How many times the model used this tool."),
    "avg": ("Ile tokenów ważonych średnio na jedno wywołanie lub użycie.",
            "Average weighted tokens per call or use."),
    "models": ("Zużycie wg modelu. Droższy model obciąża limit mocniej za tę samą pracę.",
               "Usage by model. A pricier model uses more of the limit for the same work."),
    "side": ('Sesja główna to twoja rozmowa. Subagenci to osobne instancje Claude, uruchomione narzędziem Agent. Mają własny kontekst, więc nie wydłużają głównej rozmowy.',
             'Main session is your conversation. Subagents are separate Claude instances started with the Agent tool. They have their own context, so they do not grow the main one.'),
    "agents": ("Zużycie subagentów wg typu (wbudowane albo Twoje własne).",
               "Subagent usage by type (built-in or your own)."),
    "projects": ("Zużycie wg katalogu, w którym uruchomiono sesję.",
                 "Usage by the working directory the session was started in."),
    "length": ('Kontekst to cała rozmowa, którą model czyta przy danym wywołaniu. Rośnie z każdym krokiem, więc im dłuższa rozmowa, tym więcej waży każde wywołanie. Nowe zadanie: /clear. Długa praca: /compact.',
               'Context is the whole conversation the model reads in a call. It grows with every step, so the longer the conversation, the more each call weighs. New task: /clear. Long work: /compact.'),
    "reading": ("Część wywołania, która idzie tylko na ponowne przeczytanie rozmowy. Rośnie "
                "razem z długością rozmowy.",
                "The part of a call spent only on re-reading the conversation. It grows with "
                "the conversation's length."),
    "sessions": ('Najcięższe rozmowy (razem z ich subagentami). Temat to twoja pierwsza prośba. Kliknij wiersz, żeby zobaczyć szczegóły sesji: modele, effort, ultracode, subagentów i pliki.',
                 "The heaviest conversations (including their subagents). Topic is your first request. Click a row to see the session's details: models, effort, ultracode, subagents and files."),
    "effort": ("Poziom effort (ile model myśli i jak dokładnie pracuje), z jakim szły wywołania, "
               "i jaka część zużycia sesji na niego przypadła.",
               "The effort level (how much the model thinks and how thorough it is) the calls "
               "ran with, and the share of the session's usage at each level."),
    "ultracode": ('Ultracode to effort xhigh plus automatyczne uruchamianie wielu agentów narzędziem Workflow. Widać, kiedy go włączono, prośby ze słowem „ultracode” i liczbę uruchomień Workflow.',
                  'Ultracode is xhigh effort plus automatically running many agents with the Workflow tool. It shows when it was switched on, requests with the “ultracode” keyword and the number of Workflow runs.'),
    "files": ('Pliki przeczytane (Read, cat/head/sed) i zmienione (Edit/Write). „Ważone” to część wywołań, w których model sięgnął po plik.',
              'Files read (Read, cat/head/sed) and changed (Edit/Write). “Weighted” is the share of the calls in which the model used the file.'),
    "maxctx": ("Do jakiego rozmiaru (w tokenach) urosła główna rozmowa.",
               "How large (in tokens) the main conversation grew."),
    "subshare": ("Jaka część zużycia tej sesji przypadła na subagentów.",
                 "The share of this session's usage spent by subagents."),
    "rebuild": ('Cache trzyma rozmowę 5 minut albo godzinę, zależnie od zapisu. Po dłuższej przerwie model zapisuje całą rozmowę od nowa (x1,25 lub x2), zamiast ją odczytać (x0,1 lub mniej). Liczy się, gdy rozmowa ma co najmniej 20k tokenów, a zapisano ≥50% z nich.',
                'The cache keeps the conversation for 5 minutes or an hour, depending on the write. After a longer break the model writes it all again (x1.25 or x2) instead of reading it (x0.1 or less). Counted when the conversation is ≥20k tokens and ≥50% of it was written.'),
    "waste": ('O ile więcej zużyły te przebudowy niż zwykły odczyt z cache. Wiersz „do uniknięcia” liczy tylko przerwy w głównej rozmowie i zmiany modelu. Reszta (po /compact, w subagentach, czekanie na zadanie w tle, nieznana przyczyna) jest wliczona w liczbę wyżej, ale twoje nawyki nie mogą jej uniknąć.',
              'How much more those rewrites used than a normal cache read. The “avoidable” row counts only pauses in the main conversation and model switches. The rest (after /compact, in subagents, waiting for a background task, unknown cause) is included in the number above, but your habits cannot avoid it.'),
    "reread": ('Odczyty (narzędzie Read) fragmentu pliku, który już był w rozmowie. Liczą się tylko takie, między którymi nie było edycji, kompakcji ani polecenia Bash z nazwą tego pliku. Obrazy się nie liczą (ta sama nazwa to zwykle nowy zrzut).',
               'Read tool calls for a part of a file already in the conversation. Only those with no edit, compaction or Bash command naming the file in between count. Images do not count (the same name is usually a new screenshot).'),
    "overhead": ('Mediana kontekstu pierwszego wywołania rozmowy: prompt systemowy, CLAUDE.md, opisy narzędzi, serwerów MCP i skilli. Model czyta go przy każdym wywołaniu. Zmniejszysz go, wyłączając nieużywane serwery MCP (/mcp) i skracając CLAUDE.md.',
                 "The median context of a conversation's first call: system prompt, CLAUDE.md, tool, MCP server and skill descriptions. The model reads it on every call. You can cut it by disabling unused MCP servers (/mcp) and shortening CLAUDE.md."),
    "projectmap": ('Pliki i symbole (klasy, funkcje), których Claude szukał w kilku rozmowach. Każda nowa rozmowa odkrywa je od zera. Jedna linia w CLAUDE.md oszczędza to szukanie. „Duży” to plik ponad 800 linii, który Claude czyta kawałkami.',
                   'Files and symbols (classes, functions) Claude looked up in several conversations. Each new conversation finds them from scratch. One line in CLAUDE.md saves that search. “Large” is a file over 800 lines, which Claude reads in pieces.'),
    "bashnoise": ('Polecenia powłoki, których wynik był długi (≥ 2000 tokenów), a samo polecenie nie miało flagi ciszy, filtra w potoku ani przekierowania. Wynik zostaje w rozmowie i jest czytany ponownie przy każdym kolejnym wywołaniu. Dlatego kolumna „ważone” jest dużo większa niż sama długość wyniku.',
                  "Shell commands whose result was long (≥ 2000 tokens) while the command had no quiet flag, pipe filter or redirect. The result stays in the conversation and is re-read on every following call. That is why the “weighted” column is much larger than the result's own length."),
    "skills": ('Skille wpisane na starcie rozmowy. Każdy dokłada swój opis do każdej rozmowy, także gdy go nie używasz. „Nieużywane” to skille ani razu niewywołane w tym okresie. „Wspomniane” to skille, których nazwa pada w prośbie, poleceniu lub jako rozszerzenie pliku, a które nie zostały wywołane.',
               'Skills listed at the start of a conversation. Each adds its description to every conversation, even when you do not use it. “Unused” means never invoked in this period. “Named” means the name appears in a request, a command or as a file extension, but the skill was not invoked.'),
    "tips": ("Wskazówki wyliczone automatycznie z liczb powyżej.",
             "Suggestions computed automatically from the numbers above."),
    "compare": ("Te same miary dla poprzedniego okresu o tej samej długości.",
                "The same metrics for the previous period of the same length."),
}


def help_mark(key: str) -> str:
    """a focusable '?' that shows an explanation tooltip"""
    pl, en = HELP[key]
    return (f"<button type=button class=q aria-label='{html.escape(L('wyjaśnienie', 'explain'))}'"
            f" data-tip='{html.escape(L(pl, en), quote=True)}'>?</button>")

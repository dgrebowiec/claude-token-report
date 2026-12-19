/* claude-token-report dashboard: the exploration views (Overview, Cache, Context, Tools,
 * Models & projects, Habits, Sessions, one session and Trend). Each one is registered with Dash.view() and draws the JSON of its
 * endpoints with the shared helpers of dashboard.js and the charts of charts.js.
 * Texts of the views extend the dictionary of dashboard.js (Dash.i18n); the "?" help comes
 * from /api/meta (tooltips.py).
 */
(function () {
  'use strict';
  var D = window.Dash, h = D.h, t = D.t, fmt = D.fmt;

  Object.assign(D.i18n.pl, {
    // both token counts
    c_usage: 'Zużycie tokenów', raw_by_nature: 'tokeny surowe', col_pair_t: 'tokeny ważone, niżej surowe', col_tokens_t: 'długość wyników w surowych tokenach (szacunek ze znaków)', col_rewr: 'zapisane od nowa (surowe)', col_share_t: '% zużycia (tokenów ważonych) w wybranym okresie', col_share_s: '% zużycia (tokenów ważonych) tej sesji', m_agents_more: 'Subagenci według typu', tab_list: 'Lista', tab_charts: 'Wykresy', col_rb_t: 'liczba przebudów cache i ich nadmiar w tokenach ważonych', s_models_hint: 'Odczyt, zapis cache i wyjście to tokeny surowe.', w_per_w: 'ważonych na {u}', w_tokens: 'tokeny ważone', col_waste_s: 'nadmiar waż.', col_rewr_s: 'zapis surowe', compact_no_s: 'bez /compact',
    v_session: 'Sesja', show_more: 'Pokaż wszystkie ({n})',
    // overview
    o_time: 'Zużycie w czasie', o_time_hint: 'Tokeny ważone w kolejnych dniach (albo tygodniach) według rodzaju. Kliknij pozycję legendy, żeby ukryć serię.',
    o_act: 'Na co idą tokeny', o_act_hint: 'Czynności, do których model użył narzędzi, i ich udział w tokenach ważonych.',
    o_side: 'Sesja główna i subagenci', o_side_hint: 'Twoja rozmowa i osobne instancje Claude uruchomione do zadań pobocznych.',
    o_avgctx: 'średni kontekst {v}',
    o_sig: 'Najważniejsze sygnały', o_sig_hint: 'Obszary z karty nawyków, które w tym okresie kosztują najwięcej.',
    o_sig_none: 'Nic pilnego: żaden obszar nie jest oceniony jako „źle”, „do poprawy” ani „drobne”.',
    o_sig_na: 'Za mało danych, żeby ocenić nawyki w tym okresie.',
    o_sig_cost: '≈ {v} zużycia', o_hit_exp: 'wygasły cache: ≈ {v} zużycia ({s})', o_sig_all: 'Wszystkie nawyki', o_score: 'wynik {v}/100',
    t_input: 'Wejście', t_cache_read: 'Odczyt cache', t_cache_write_5m: 'Zapis cache 5 min',
    t_cache_write_1h: 'Zapis cache 1 h', t_output: 'Wyjście',
    // cache
    k_hit_sub: 'kontekstu z taniego odczytu cache', k_rb: 'Przebudowy cache', k_rb_sub: 'w {n} {n|sesji|sesjach|sesjach}',
    k_waste: 'Nadmiar przez przebudowy', k_waste_sub: '{v} ważonych ponad zwykły odczyt · zapisano od nowa {r} surowych', k_waste_avoid: 'do uniknięcia {v}% (przerwy w głównej rozmowie i zmiany modelu)',
    k_rr: 'Ponowne odczyty plików', k_rr_sub: '{a} z {b} odczytów',
    k_oh: 'Stały narzut', k_oh_sub: '{v} zużycia na jego czytanie w każdym wywołaniu',
    k_mix: 'Skład kontekstu', k_mix_hint: 'Odczyt z cache waży x0,1 zwykłego wejścia (x0,05 w Opus 5.5 i Sonnet 5.5). Zapis waży x1,25 (5 min) albo x2 (1 h). Im większa część z odczytu, tym taniej. Powyżej ~90% to orientacyjnie dobry wynik (heurystyka). Niski udział oznacza częste zapisy od nowa: przerwy, zmiany modelu, nowe rozmowy.',
    k_cause: 'Przebudowy według przyczyny', k_cause_hint: 'Przebudowa to zapisanie całej rozmowy do cache od nowa. Wywołuje ją przerwa dłuższa niż czas życia cache, zmiana modelu w środku rozmowy albo /compact. Gdy w głównej rozmowie czekałeś tylko na zadanie w tle (samo powiadomienie, bez twojej prośby), to osobna przyczyna: „czekanie na zadanie w tle”. Przerwa w subagencie (długie narzędzie w jego trakcie) to koszt strukturalny. Rada „dokończ wątek przed przerwą” dotyczy tylko głównej rozmowy. W długiej rozmowie unikaj zmiany modelu.',
    k_gap: 'Przebudowy według przerwy', k_gap_hint: 'Przerwa przed przebudową, porównana z czasem życia cache w tamtej chwili (5 min albo 1 h). „W czasie życia”: cache jeszcze żył, więc przyczyna była inna (np. zmiana modelu). „Po czasie życia”: cache wygasł. Tu przerwy subagentów są liczone razem z główną rozmową, a osobno pokazuje je wykres przyczyn. Samego streszczania przy /compact nie widać w transkrypcie, więc jego kosztu tu nie liczymy (zwykle poniżej 1%). Najtaniej zrobić /compact przed przerwą. Po przerwie kosztuje tyle, ile i tak zapłaciłbyś za pierwszą wiadomość, ale dalsze wiadomości są tańsze. Jeśli nie musisz wracać do wątku, wybierz /clear.',
    k_ttl: 'Czas życia cache w sesjach', k_ttl_hint: 'Liczba sesji według czasu życia, osobno dla zapisów głównej rozmowy i subagentów („mieszany”: żaden czas życia nie ma 90% zapisów). Czas życia wybiera Claude Code, nie ty: na subskrypcji główna rozmowa domyślnie dostaje 1 h (zapis x2), a subagenci i kompaktowanie 5 min (zapis x1,25). Zmienisz to ustawieniami promptCacheTtl i subagentPromptCacheTtl. Dla subagentów zwykle się nie opłaca: dopłata do każdego zapisu jest większa niż oszczędność na rzadkich długich przerwach.',
    k_ttl_5m: '5 min', k_ttl_1h: '1 h', k_ttl_mixed: 'mieszany',
    k_ttl_main: 'Główna rozmowa', k_ttl_sub: 'Subagenci', k_ttl_none: 'Brak zapisów do cache.', k_ttl_n: '{n} {n|sesja|sesje|sesji}',
    k_top: 'Najdroższe przebudowy', k_top_hint: 'Pojedyncze zapisy rozmowy od nowa z największym nadmiarem. Kliknij sesję, żeby ją otworzyć.',
    k_files: 'Najczęściej czytane ponownie', k_files_hint: 'Pliki, które Claude czytał drugi raz, choć ten sam fragment był już w rozmowie i się nie zmienił. Co możesz zrobić: wskazuj dokładne miejsce (plik:linie). Długie plany i notatki, do których Claude wraca, skracaj albo dziel. Czy to się opłaca, pokazuje koszt na karcie „Ponowne odczyty plików”.',
    k_files_none: 'Brak ponownych odczytów w tym okresie.', k_rb_none: 'Brak przebudów cache w tym okresie.',
    col_time: 'czas', col_session: 'sesja', col_project: 'projekt', col_where: 'gdzie', col_ctx: 'kontekst',
    col_gap: 'przerwa', col_cause: 'przyczyna', col_waste: 'nadmiar (ważone)', col_file: 'plik', col_count: 'razy',
    sub: 'subagent', main: 'główna', min: '{v} min',
    // context
    x_long: 'Na dużym kontekście', x_long_sub: 'przy kontekście ≥ 200k: {v}, w tym subagenci {p}%',
    x_read: 'Czytanie rozmowy', x_read_sub: 'zużycia to ponowne czytanie rozmowy',
    x_growth: 'Wzrost kosztu wywołania', x_growth_sub: 'przy {b} wobec 50-100k', x_growth_na: 'za mało danych',
    x_lc: 'Długie rozmowy', x_lc_sub: '≥ {v}, z nich {n} bez /compact w tym okresie',
    x_split: 'Zużycie według długości rozmowy', x_split_hint: 'Każde wywołanie czyta całą rozmowę od nowa. Część „czytanie rozmowy” rośnie z długością kontekstu.',
    x_reading: 'czytanie rozmowy', x_rest: 'reszta (nowe wejście, wyjście, zapis)',
    x_avg: 'Średni koszt jednego wywołania', x_avg_hint: 'Wywołanie przy długim kontekście waży wielokrotnie więcej niż na początku rozmowy. Nowe, niezwiązane zadanie zaczynaj od /clear, a długą pracę skracaj przez /compact.',
    x_few: 'mało danych', x_table: 'Kubełki kontekstu',
    col_calls: 'wywołania', col_raw: 'surowe', col_weighted: 'ważone', col_share: '%', col_avg: 'na wywołanie',
    col_reading: 'czytanie/wyw.',
    x_sess: 'Rozmowy z długim kontekstem', x_sess_hint: 'Rozmowy, których główny kontekst przekroczył {v}. Na górze te z najdroższymi wywołaniami przy takim kontekście. Bez /compact każde kolejne wywołanie czyta całość.',
    x_sess_none: 'Żadna rozmowa nie urosła do tego rozmiaru.',
    col_topic: 'temat', col_maxctx: 'maks. ctx', col_long: 'długich wyw.', col_long_w: 'koszt długich',
    col_compact: '/compact', compact_no: 'bez /compact w tym okresie', compact_yes: '{n}×',
    // tools
    n_uses: 'Użycia narzędzi', n_uses_sub: '{n} {n|narzędzie|narzędzia|narzędzi}',
    n_res: 'Tokeny wyników', n_res_sub: '{n} {n|wynik|wyniki|wyników} o znanym rozmiarze',
    n_cost: 'Koszt wyników', n_cost_sub: 'zużycia na zapis i ponowne czytanie wyników (szacunek): {v}',
    n_noise: 'Szum z Bash', n_noise_sub: 'zużycia to długie wyniki bez ograniczenia',

    n_share: 'Zużycie wywołań z danym narzędziem', n_share_hint: 'Tokeny wywołań, w których model użył narzędzia. Gdy w wywołaniu było kilka narzędzi, dzielimy je po równo. To nie jest koszt samego narzędzia. Pracę subagentów liczymy przy ich własnych narzędziach. Ich łączny udział to {s}% (zobacz Agenci i skille).',
    n_none: 'bez narzędzi (odpowiedź tekstowa)', col_share_tip: 'Zużycie wywołań z danym narzędziem, % całości',
    n_other: 'pozostałe',
    n_costs: 'Najdroższe wyniki narzędzi', n_costs_hint: 'Wynik zostaje w rozmowie: trafia do cache, a potem jest czytany przy każdym kolejnym wywołaniu (do /compact).',
    n_table: 'Wszystkie narzędzia', n_table_hint: 'Kliknij nagłówek, żeby posortować.',
    col_tool: 'narzędzie', col_activity: 'czynność', col_uses: 'użycia', col_sessions: 'sesje',
    col_tokens: 'wynik (surowe)', col_median: 'mediana', col_max: 'maks.',
    col_cost: '≈ koszt wyn.', col_details: 'szczegóły', col_input: 'wejście',
    n_top: 'Największe pojedyncze wyniki', n_top_hint: 'Wyniki o największym koszcie. Duże pliki czytaj fragmentami (offset/limit), a wyniki poleceń ograniczaj.',
    hidden: 'ukryte (--private)',
    n_bash: 'Szum z poleceń Bash', n_bash_sum: '{r} wyników Bash · ~{t} surowych tokenów w długich wynikach bez ograniczenia · {p} zużycia po uwzględnieniu ponownych odczytów ({w})',
    n_bash_none: 'Brak wyników poleceń Bash w tym okresie.', n_bash_fam_none: 'Żaden rodzaj polecenia nie powtarza się z długim wynikiem.',
    col_cmd: 'polecenie', col_long_n: 'długich', col_of: 'z', col_instead: 'zamiast tego', largest: 'największe',
    n_sk: 'Skille',
    n_sk_none: 'Brak danych o skillach w tym okresie.',
    col_skill: 'skill', col_desc: 'opis (surowe)', col_named: 'wspomniany',
    // models & projects
    m_hint: 'Kliknij wiersz, żeby ustawić filtr dla całego dashboardu.',
    m_models: 'Modele', m_projects: 'Projekty',
    m_unknown: 'Nieznane modele liczone z wagą Opus 5: {v}',
    m_approx: 'Model {v} rozpoznany tylko po rodzinie, więc cena jest przybliżona', m_clear: 'Wyczyść filtr',
    m_active: 'Aktywny filtr: {v}', col_weight: 'waga', col_model: 'model', col_type: 'typ', col_avgctx: 'śr. kontekst',

  });

  Object.assign(D.i18n.en, {
    // both token counts
    c_usage: 'Token usage', raw_by_nature: 'raw tokens', col_pair_t: 'weighted tokens, raw below', col_tokens_t: 'length of the results in raw tokens (estimated from characters)', col_rewr: 'written again (raw)', col_share_t: '% of usage (weighted tokens) in the chosen period', col_share_s: '% of usage (weighted tokens) of this session', m_agents_more: 'Subagents by type', tab_list: 'List', tab_charts: 'Charts', col_rb_t: 'number of cache rewrites and their extra in weighted tokens', s_models_hint: 'Cache read, cache write and output are raw tokens.', w_per_w: 'weighted per {u}', w_tokens: 'weighted tokens', col_waste_s: 'extra weighted', col_rewr_s: 'written raw', compact_no_s: 'no /compact',
    v_session: 'Session', show_more: 'Show all ({n})',
    o_time: 'Usage over time', o_time_hint: 'Weighted tokens per day (or week) by type. Click a legend item to hide a series.',
    o_act: 'Where the tokens go', o_act_hint: 'Activities the model used tools for, and their share of the weighted tokens.',
    o_side: 'Main session and subagents', o_side_hint: 'Your conversation and the separate Claude instances started for side tasks.',
    o_avgctx: 'average context {v}',
    o_sig: 'Top signals', o_sig_hint: 'Areas of the habit card that cost the most in this period.',
    o_sig_none: 'Nothing urgent: no area is rated “bad”, “needs work” or “minor”.',
    o_sig_na: 'Too little data to rate the habits in this period.',
    o_sig_cost: '≈ {v} of usage', o_hit_exp: 'expired cache: ≈ {v} of usage ({s})', o_sig_all: 'All habits', o_score: 'score {v}/100',
    t_input: 'Input', t_cache_read: 'Cache read', t_cache_write_5m: 'Cache write 5 min',
    t_cache_write_1h: 'Cache write 1 h', t_output: 'Output',
    k_hit_sub: 'of the context from cheap cache reads', k_rb: 'Cache rewrites', k_rb_sub: 'in {n} {n|session|sessions}',
    k_waste: 'Extra from rewrites', k_waste_sub: '{v} weighted above a plain read · {r} raw written again', k_waste_avoid: 'avoidable {v}% (pauses in the main conversation and model switches)',
    k_rr: 'Repeated file reads', k_rr_sub: '{a} of {b} reads',
    k_oh: 'Fixed overhead', k_oh_sub: '{v} of usage spent re-reading it on every call',
    k_mix: 'Context make-up', k_mix_hint: 'A cache read weighs x0.1 of plain input (x0.05 in Opus 5.5 and Sonnet 5.5). A write weighs x1.25 (5 min) or x2 (1 h). The bigger the read part, the cheaper. Above ~90% is roughly a good result (a rule of thumb). A low share means frequent rewrites: pauses, model switches, new conversations.',
    k_cause: 'Rewrites by cause', k_cause_hint: 'A rewrite means the whole conversation is written to the cache again. A pause longer than the cache lifetime, a model switch mid-conversation or /compact causes it. If you only waited for a background task in the main conversation (a notification, no request from you), that is a separate cause: “waiting for a background task”. A pause inside a subagent (a long tool during its work) is a structural cost. The advice “finish the thread before a break” applies only to the main conversation. Avoid switching models in a long conversation.',
    k_gap: 'Rewrites by pause', k_gap_hint: 'The pause before the rewrite, against the cache lifetime at that moment (5 min or 1 h). “Within lifetime”: the cache was still alive, so something else caused it (e.g. a model switch). “Past lifetime”: the cache had expired. Here subagent pauses are counted together with the main conversation. The cause chart shows them separately. The summarising step of /compact is not in the transcript, so its cost is not counted here (usually under 1%). /compact is cheapest before a break. After one, it costs what you would pay for the first message anyway, but the messages after it are cheaper. If you do not need to pick up the thread, use /clear.',
    k_ttl: 'Cache lifetime of the sessions', k_ttl_hint: 'Sessions by lifetime, counted separately for main-conversation and subagent writes (“mixed”: neither lifetime has 90% of the writes). Claude Code picks the lifetime, not you: on a subscription the main conversation gets 1 h by default (write x2), subagents and compaction 5 min (write x1.25). Change it with the promptCacheTtl and subagentPromptCacheTtl settings. For subagents it usually does not pay: the surcharge on every write is larger than the saving on rare long pauses.',
    k_ttl_5m: '5 min', k_ttl_1h: '1 h', k_ttl_mixed: 'mixed',
    k_ttl_main: 'Main conversation', k_ttl_sub: 'Subagents', k_ttl_none: 'No cache writes.', k_ttl_n: '{n} {n|session|sessions}',
    k_top: 'Costliest rewrites', k_top_hint: 'Single rewrites of the conversation with the most extra. Click a session to open it.',
    k_files: 'Most re-read files', k_files_hint: 'Files Claude read again although the same part was already in the conversation, unchanged. What you can do: point to the exact place (file:lines). Shorten or split long plans and notes Claude keeps coming back to. Whether it matters is shown by the cost on the “Repeated file reads” card.',
    k_files_none: 'No repeated reads in this period.', k_rb_none: 'No cache rewrites in this period.',
    col_time: 'time', col_session: 'session', col_project: 'project', col_where: 'where', col_ctx: 'context',
    col_gap: 'pause', col_cause: 'cause', col_waste: 'extra (weighted)', col_file: 'file', col_count: 'times',
    sub: 'subagent', main: 'main', min: '{v} min',
    x_long: 'At a large context', x_long_sub: 'at a context ≥ 200k: {v}, of which subagents {p}%',
    x_read: 'Reading the conversation', x_read_sub: 'of usage is re-reading the conversation',
    x_growth: 'Growth of the call cost', x_growth_sub: 'at {b} vs 50-100k', x_growth_na: 'too little data',
    x_lc: 'Long conversations', x_lc_sub: '≥ {v}, {n} of them not compacted in this period',
    x_split: 'Usage by conversation length', x_split_hint: 'Every call reads the whole conversation again. The “reading” part grows with the context.',
    x_reading: 'reading the conversation', x_rest: 'the rest (new input, output, writes)',
    x_avg: 'Average cost of one call', x_avg_hint: 'A call at a long context weighs many times more than at the start of a conversation. Start unrelated tasks with /clear and shorten long work with /compact.',
    x_few: 'few calls', x_table: 'Context buckets',
    col_calls: 'calls', col_raw: 'raw', col_weighted: 'weighted', col_share: '%', col_avg: 'per call',
    col_reading: 'reading/call',
    x_sess: 'Conversations with a long context', x_sess_hint: 'Conversations whose main context passed {v}. Those with the costliest calls at such a context come first. Without /compact every later call reads all of it.',
    x_sess_none: 'No conversation grew to this size.',
    col_topic: 'topic', col_maxctx: 'max ctx', col_long: 'long calls', col_long_w: 'cost of long',
    col_compact: '/compact', compact_no: 'not compacted in this period', compact_yes: '{n}×',
    n_uses: 'Tool uses', n_uses_sub: '{n} {n|tool|tools}',
    n_res: 'Result tokens', n_res_sub: '{n} {n|result|results} of known size',
    n_cost: 'Result cost', n_cost_sub: 'of usage writing and re-reading results (estimate): {v}',
    n_noise: 'Bash noise', n_noise_sub: 'of usage is long results with no limit',

    n_share: 'Usage of the calls that used each tool', n_share_hint: 'Tokens of the calls where the model used the tool. When a call used several tools, the tokens are split evenly. This is not the cost of the tool itself. Subagent work is counted under their own tools. Their total share is {s}% (see Agents & skills).',
    n_none: 'no tools (text reply)', col_share_tip: 'Usage of the calls that used the tool, % of the total',
    n_other: 'other',
    n_costs: 'Costliest tool results', n_costs_hint: 'A result stays in the conversation: it goes to the cache and is then read on every later call (until /compact).',
    n_table: 'All tools', n_table_hint: 'Click a header to sort.',
    col_tool: 'tool', col_activity: 'activity', col_uses: 'uses', col_sessions: 'sessions',
    col_tokens: 'result (raw)', col_median: 'median', col_max: 'max',
    col_cost: '≈ result cost', col_details: 'details', col_input: 'input',
    n_top: 'Largest single results', n_top_hint: 'The results that cost the most. Read large files in parts (offset/limit) and cut command output.',
    hidden: 'hidden (--private)',
    n_bash: 'Bash noise', n_bash_sum: '{r} Bash results · ~{t} raw tokens in long unlimited results · {p} of usage counting the re-reads ({w})',
    n_bash_none: 'No Bash results in this period.', n_bash_fam_none: 'No kind of command repeats with a long result.',
    col_cmd: 'command', col_long_n: 'long', col_of: 'of', col_instead: 'instead', largest: 'largest',
    n_sk: 'Skills',
    n_sk_none: 'No skill data in this period.',
    col_skill: 'skill', col_desc: 'descr. (raw)', col_named: 'named',
    m_hint: 'Click a row to set the filter for the whole dashboard.',
    m_models: 'Models', m_projects: 'Projects',
    m_unknown: 'Unknown models weighted as Opus 5: {v}',
    m_approx: 'Model {v} recognised only by its family, so the price is approximate', m_clear: 'Clear filter',
    m_active: 'Active filter: {v}', col_weight: 'weight', col_model: 'model', col_type: 'type', col_avgctx: 'avg context',

  });

  // ------------------------------------------------------------------ shared pieces

  var TYPE_COLORS = { input: 'var(--s1)', cache_read: 'var(--s2)', cache_write_5m: 'var(--s3)',
    cache_write_1h: 'var(--s5)', output: 'var(--s4)' };

  /* a panel with a chart / table / text; kids may contain null */
  function sect(title, opts, kids) {
    var p = D.panel(title, opts);
    (kids || []).forEach(function (k) { if (k) p.appendChild(k); });
    return p;
  }
  function grid() { return h('div.grid2.gap', Array.prototype.slice.call(arguments)); }
  function box() { return h('div'); }
  var qTip = D.qTip;
  function note(text) { return h('p.note', text); }
  // Price warnings for models in the data: unknown (counted as Opus 5) and matched only by a family pattern.
  function modelNotes(d) {
    var out = [];
    if (d.unknown_models && d.unknown_models.length) out.push(note(t('m_unknown', { v: d.unknown_models.join(', ') })));
    (d.approx_models || []).forEach(function (m) { out.push(note(t('m_approx', { v: m }))); });
    return out;
  }
  function muted(text) { return h('p.muted', text); }
  /* a sortable table showing the first `n` rows, with a button for the rest */
  function shortTable(cols, rows, opts, n) {
    var wrap = h('div'), open = [];
    function draw(all) {
      wrap.textContent = '';
      wrap.appendChild(D.table(cols, rows, Object.assign({ open: open }, opts, { limit: all ? null : n })));
      if (!all && rows.length > n) {
        wrap.appendChild(h('button.btn.more-btn', { type: 'button', onclick: function () { draw(true); } },
          t('show_more', { n: fmt.int(rows.length) })));
      }
    }
    draw(false);
    return wrap;
  }
  function pctOf(a, b) { return b ? 100 * a / b : 0; }
  /* a donut, or a short text when every value is zero */
  function donut(el, items, opts, emptyText) {
    if (!items.some(function (x) { return x.value > 0; })) { el.appendChild(muted(emptyText || t('no_data'))); return; }
    Charts.donut(el, items, opts);
  }

  /* the session view (#/session/<id>) keeps the current filters in its links */
  function sessionHref(id) { return D.link('session', { arg: id }); }
  function sessionLink(id) {
    return h('a.m', { href: sessionHref(id), onclick: function (e) { e.stopPropagation(); } }, String(id).slice(0, 8));
  }
  /* a project name that sets the project filter */
  function projectLink(name) {
    if (!name) return '';
    return h('a', { href: D.link(D.route.view, { project: name }), title: name,
      onclick: function (e) { e.stopPropagation(); } }, D.proj(name));
  }
  function projName(name) { return h('span', { title: name }, D.proj(name)); }

  /* the cards of a view, in as many columns as fill every row (a hero card takes two cells);
     with one cell left over the last card is wider */
  function cardGrid(list) {
    list = list.filter(Boolean);
    var cells = list.length + list.filter(function (c) { return c.classList.contains('hero'); }).length;
    var cols = { 4: 4, 5: 5, 6: 3, 7: 4, 8: 4, 9: 5, 10: 5 }[cells] || 4;
    if (cells % cols === cols - 1) list[list.length - 1].classList.add('w2');
    return h('div.cards.c' + cols, list);
  }
  /* parts of a view: [[key, name]]; the choice is in the address (`tab`), the first part has none */
  function tabs(list, cur) {
    return h('div.seg.tabs', { role: 'group', 'aria-label': t('tab_view') }, list.map(function (x, i) {
      return h('button', { type: 'button', 'aria-pressed': x[0] === cur ? 'true' : 'false',
        onclick: function () { if (x[0] !== cur) setExtra({ tab: i ? x[0] : null }); } }, x[1]);
    }));
  }
  function periodLabels(tl) {
    return tl.periods.map(function (p) { return /^\d{4}-\d{2}-\d{2}$/.test(p.key) ? fmt.date(p.key) : p.label; });
  }
  function partialNote(s, i) { return s.partial && s.partial[i] ? ' · ' + t('ot_partial', { n: s.days[i] }) : ''; }
  function tok(v) { return fmt.tok(v); }
  /* weighted and raw tokens side by side: wrCols are two columns, pair() one cell with the raw number under
     the weighted one (averages), tokenBars a ranking with both numbers and the share of `total` */
  function wrCols(wk, rk, bare) { // bare: no "?" marks, for narrow tables
    return [{ key: wk || 'weighted', label: t('col_weighted'), num: true, fmt: tok, help: bare ? null : 'weighted' },
      { key: rk || 'raw', label: t('col_raw'), num: true, fmt: tok, help: bare ? null : 'raw' }];
  }
  function pair(w, raw) { return h('span.pair', [tok(w), raw == null ? null : h('small', t('raw_n', { v: tok(raw) }))]); }
  function pairFmt(rawKey) { return function (v, row) { return v == null ? '–' : pair(v, row[rawKey]); }; }
  function shareCol(rows, tip) {
    var max = Math.max.apply(null, rows.map(function (r) { return r.share || 0; }).concat(0)) || 1;
    return { key: 'share', label: t('col_share'), title: tip || t('col_share_t'), num: true, fmt: function (v) {
      return h('span.shr', [h('i', { 'aria-hidden': 'true' }, h('b', { style: 'width:' + Math.min(100, 100 * (v || 0) / max).toFixed(1) + '%' })), h('span', sharePct(v))]);
    } };
  }
  function pairHeads() { return [t('col_weighted'), t('col_raw'), '%']; }
  function cellsOf(x, total) { return [tok(x.weighted), tok(x.raw), fmt.pct(pctOf(x.weighted, total))]; }
  function tokenBars(el, items, total, opts) {
    Charts.bars(el, items.map(function (x) {
      return { key: x.key, label: x.label, title: x.title, value: x.weighted, color: x.color, cells: cellsOf(x, total) };
    }), Object.assign({ heads: pairHeads() }, opts || {}));
  }
  function pct2(v) { return fmt.pct(v, 1); }
  function sharePct(v) { return v == null ? '—' : fmt.pct(v, 1); }

  var TOP_SERIES = 5; // api.TOP_SERIES: tools / models / projects drawn one by one

  /* "X over time" panel of a view: `s` is the view's `series` (api.py, the days or weeks of the
     overview timeline), `charts` [{title, draw(el, axis)}] drawn side by side; axis = {labels, title(i)} */
  /* chart options that hand a drag selection to the page: the whole view narrows to those days / weeks
     (keys: the ISO date of each column, kind: 'day' | 'week') */
  function rangeOpts(keys, kind) {
    return { onRange: function (a, b) { D.zoomDates(keys, kind, a, b); }, onReset: D.zoomReset,
      zoomed: function () { return D.zoomed; } };
  }

  function overTime(title, hint, s, charts) {
    var p = D.panel(title, { hint: hint, tip: s && s.keys ? t(s.kind === 'week' ? 'ot_by_week' : 'ot_by_day') : null });
    p.classList.add('ot');
    if (!s || !s.keys || !s.keys.length) { p.appendChild(muted(t('ot_empty'))); return p; }
    var axis = {
      labels: s.keys.map(function (k) { return fmt.date(k); }),
      title: function (i) { return s.kind === 'week' ? t('ot_week', { v: fmt.date(s.keys[i]) }) + partialNote(s, i) : s.labels[i]; },
      range: Object.assign({ partial: s.kind === 'week' ? s.partial : null }, rangeOpts(s.keys, s.kind))
    };
    var boxes = charts.map(function (c) { return h('div.ot-chart', [c.title ? h('h3', c.title) : null, box()]); });
    p.appendChild(boxes.length > 1 ? h('div.grid2.gap', boxes) : boxes[0]);
    if (s.kind === 'week' && s.partial && s.partial.some(Boolean)) p.appendChild(note(t('ot_partial_bars')));
    // drawn after the panel is in the page (the charts need its width): see drawOverTime()
    p._draw = function () { charts.forEach(function (c, i) { c.draw(boxes[i].lastChild, axis); }); };
    return p;
  }
  function drawOverTime(root) {
    Array.prototype.forEach.call(root.querySelectorAll('.ot'), function (p) { if (p._draw) { p._draw(); p._draw = null; } });
  }
  /* named series of the API ([{key, name, values, raw?}]) for Charts.stacked; "other" in grey */
  function namedSeries(list, name) {
    return list.map(function (x, i) {
      return { name: name ? name(x.name) : x.name, values: x.values, raw: x.raw, color: x.key === '' ? 'var(--mut)' : Charts.color(i) };
    });
  }
  function otLine(values, name, opts) {
    return function (el, axis) {
      var series = name == null ? values : [{ name: name, values: values || [], raw: opts && opts.raw, color: opts && opts.color }];
      Charts.line(el, { labels: axis.labels, series: series }, Object.assign({ height: 190, title: axis.title,
        empty: t('ot_empty') }, axis.range, opts || {}));
    };
  }
  function otStacked(series, opts) {
    return function (el, axis) {
      Charts.stacked(el, { labels: axis.labels, series: series }, Object.assign({ height: 190, title: axis.title,
        totalLabel: t('total'), empty: t('ot_empty') }, axis.range, opts || {}));
    };
  }

  Object.assign(D.i18n.pl, {
    ot_empty: 'Brak danych w tym okresie.', ot_week: 'tydzień od {v}', ot_partial: 'tydzień niepełny: dni z danymi {n}/7', ot_partial_bars: 'Jaśniejsze słupki, linia przerywana i puste punkty oznaczają tydzień, który okres obejmuje tylko w części (zaczyna się lub kończy w jego trakcie). Niższa wartość nie oznacza tu spadku.', ot_loading: 'Liczenie wyniku tydzień po tygodniu…',
    ot_by_day: 'Oś pokazuje kolejne dni wybranego okresu, tak jak wykres w Przeglądzie. Filtry projektu i modelu działają też tutaj. Przeciągnij po wykresie, żeby zawęzić cały widok do zaznaczonych dni.',
    ot_by_week: 'Oś pokazuje kolejne tygodnie, bo okres jest dłuższy niż 31 dni (tak jak na wykresie w Przeglądzie). Filtry projektu i modelu działają też tutaj. Przeciągnij po wykresie, żeby zawęzić cały widok do zaznaczonych tygodni.',
    ot_cache: 'Cache w czasie', ot_cache_hint: 'Czy cache działa coraz lepiej? Trafienie powinno trzymać się powyżej ~90%. Skoki nadmiaru przez przebudowy to dni z długimi przerwami albo zmianą modelu w środku rozmowy.',
    ot_hit: 'Trafienie cache (% kontekstu)', ot_waste: 'Nadmiar przez przebudowy (% zużycia)', ot_hit_s: 'trafienie', ot_waste_s: 'nadmiar',
    ot_ctx: 'Kontekst w czasie', ot_ctx_hint: 'Rosnący kontekst główny i rosnący koszt wywołania znaczą coraz dłuższe rozmowy. Spadek po zmianie nawyków (/clear przy nowym zadaniu, /compact w długiej pracy) widać tu wprost.',
    ot_ctx_size: 'Kontekst głównej rozmowy (surowe)', ot_ctx_avg: 'średni', ot_ctx_max: 'największy',
    ot_call: 'Średni koszt jednego wywołania (ważone)', ot_call_s: 'ważone na wywołanie',
    ot_tools: 'Narzędzia w czasie', ot_tools_hint: 'Tokeny ważone wywołań z narzędziami, dla {n} największych narzędzi (reszta jako „inne”). Rosnące tokeny wyników oznaczają większe odczyty i dłuższe wyniki poleceń, które potem są czytane w każdym kolejnym wywołaniu.',
    ot_tools_w: 'Tokeny ważone według narzędzia', ot_res: 'Tokeny wyników narzędzi (surowe)', ot_res_s: 'tokeny wyników',
    ot_models: 'Modele i projekty w czasie', ot_models_hint: 'Tokeny ważone według modelu i {n} największych projektów (reszta jako „inne”). Widać, kiedy praca przeszła na tańszy model albo który projekt pochłania zużycie.',
    ot_by_model: 'Tokeny ważone według modelu', ot_by_project: 'Tokeny ważone według projektu',
    ot_score: 'Wynik nawyków w czasie', ot_score_hint: 'Wynik ogólny karty nawyków liczymy osobno dla każdego tygodnia (pon.–niedz.), niezależnie od długości okresu. Wynik = 100 · e^(−S/25), gdzie S to suma kosztów ocenionych obszarów w % zużycia. Każdy 1 p.p. straty odbiera ok. 4% wyniku. Wynik nie spada do zera. Gdy koszt któregokolwiek obszaru rośnie, wynik zawsze spada, nigdy nie rośnie. Przykład: suma 22% → ok. 41. Obszary bez danych się nie liczą. Rosnąca linia to poprawa nawyków. Przy okresie 7 dni pokazuje całą historię. Szczegóły są w widoku Trend.',
    ot_score_s: 'wynik', ot_more: 'Trend obszarów →',
    ot_sess: 'Sesje w czasie', ot_sess_hint: 'Ile sesji zaczęło się w danym dniu (albo tygodniu) i ile tokenów zużywa typowa (mediana) sesja. Rosnąca mediana to coraz dłuższe sesje — warto częściej zaczynać od nowa.',
    ot_sess_n: 'Liczba sesji', ot_sess_s: 'sesje', ot_med: 'Mediana tokenów ważonych na sesję', ot_med_s: 'mediana',
    ot_med_mode: 'Miara', ot_med_w: 'Ważone', ot_med_r: 'Surowe', ot_med_q: 'Ważone/surowe',
    ot_med_raw: 'Mediana tokenów surowych na sesję', ot_med_ratio: 'Mediana ważone/surowe',
    ot_med_hint: 'Stosunek to tokeny ważone podzielone przez surowe w jednej sesji, czyli średnia „cena” przetworzonego tokenu. Jest niższy, gdy cache działa, model jest tańszy i jest mniej odpowiedzi. Obniżają go też długie rozmowy (dużo tanich odczytów z cache). Dlatego niski stosunek sam nie znaczy oszczędności. Porównuj go z tokenami ważonymi.',
    col_ratio: 'ważone/surowe',
    sc_title: 'Cena tokena a zużycie na prośbę',
    sc_hint: 'Każda kropka to jedna sesja, a jej wielkość to tokeny ważone tej sesji. Poziomo: stosunek ważone/surowe. Im bliżej lewej, tym tańszy przetworzony token (cache działa, tańszy model). Pionowo (skala logarytmiczna): tokeny ważone na jedną Twoją prośbę. Im niżej, tym zwięźlej. Przerywane linie to mediany wszystkich sesji i dzielą wykres na cztery pola. Szukaj kropek w lewym dolnym. Długie sesje są zwykle po lewej. Lewy górny róg to długie rozmowy z drogim kontekstem (tanie tokeny, ale dużo ich na prośbę). Prawy dolny to drogie tokeny (przebudowy cache, restarty, droższy model, dużo wyjścia). Sesje bez próśb (np. same zadania w tle) pomijamy, bo nie ma na co dzielić: {n}. Kliknij kropkę, żeby otworzyć sesję.',
    sc_x: 'ważone / surowe (cena tokena)', sc_y: 'ważone na prośbę', sc_median: 'mediana',
    sc_q_bl: 'tani token, mało na prośbę', sc_q_tl: 'rozdęty kontekst', sc_q_br: 'drogie tokeny', sc_q_tr: 'drogo',
    sc_per: 'ważone na prośbę', sc_prompts: 'prośby', sc_aria: 'Wykres rozrzutu sesji: stosunek ważone/surowe i tokeny na prośbę', sc_none: 'Brak sesji z prośbami w tym okresie.'
  });
  Object.assign(D.i18n.en, {
    ot_empty: 'No data in this period.', ot_week: 'week of {v}', ot_partial: 'partial week: days with data {n}/7', ot_partial_bars: 'Lighter bars, a dashed line and hollow points mark a week that the period covers only in part (it starts or ends inside it). A lower value is not a drop.', ot_loading: 'Computing the score week by week…',
    ot_by_day: 'The axis shows the days of the chosen period, as on the Overview chart. The project and model filters apply here too. Drag across a chart to narrow the whole view to the selected days.',
    ot_by_week: 'The axis shows the weeks, because the period is longer than 31 days (as on the Overview chart). The project and model filters apply here too. Drag across a chart to narrow the whole view to the selected weeks.',
    ot_cache: 'Cache over time', ot_cache_hint: 'Is the cache working better? The hit rate should stay above ~90%. Spikes of rewrite extra are days with long pauses or a model switch mid-conversation.',
    ot_hit: 'Cache hit (% of the context)', ot_waste: 'Extra from rewrites (% of usage)', ot_hit_s: 'hit', ot_waste_s: 'extra',
    ot_ctx: 'Context over time', ot_ctx_hint: 'A growing main context and a growing cost per call mean longer and longer conversations. A drop after a change of habits (/clear for a new task, /compact in long work) shows here directly.',
    ot_ctx_size: 'Context of the main conversation (raw)', ot_ctx_avg: 'average', ot_ctx_max: 'largest',
    ot_call: 'Average cost of one call (weighted)', ot_call_s: 'weighted per call',
    ot_tools: 'Tools over time', ot_tools_hint: 'Weighted tokens of the calls with tools, for the {n} largest tools (the rest as “other”). Growing result tokens mean bigger reads and longer command output, which is then read on every later call.',
    ot_tools_w: 'Weighted tokens by tool', ot_res: 'Tool result tokens (raw)', ot_res_s: 'result tokens',
    ot_models: 'Models and projects over time', ot_models_hint: 'Weighted tokens by model and for the {n} largest projects (the rest as “other”). It shows when work moved to a cheaper model or which project takes the usage.',
    ot_by_model: 'Weighted tokens by model', ot_by_project: 'Weighted tokens by project',
    ot_score: 'Habit score over time', ot_score_hint: 'The overall score of the habit card is computed separately for every week (Mon–Sun), whatever the length of the period. Score = 100 · e^(−S/25), where S is the sum of the rated areas’ costs in % of usage. Each 1 pp of loss takes about 4% off the score. The score never reaches zero. When the cost of any area grows, the score always drops, never rises. Example: a sum of 22% → about 41. Areas without data do not count. A rising line means better habits. On the 7 day period it shows the whole history. Details are in the Trend view.',
    ot_score_s: 'score', ot_more: 'Areas over time →',
    ot_sess: 'Sessions over time', ot_sess_hint: 'How many sessions started on the day (or week) and how many tokens a typical (median) session uses. A growing median means longer and longer sessions — start afresh more often.',
    ot_sess_n: 'Number of sessions', ot_sess_s: 'sessions', ot_med: 'Median weighted tokens per session', ot_med_s: 'median',
    ot_med_mode: 'Measure', ot_med_w: 'Weighted', ot_med_r: 'Raw', ot_med_q: 'Weighted/raw',
    ot_med_raw: 'Median raw tokens per session', ot_med_ratio: 'Median weighted/raw',
    ot_med_hint: 'The ratio is weighted tokens divided by raw tokens in one session, the average “price” of a processed token. It is lower when the cache works, the model is cheaper and there is less output. Long conversations lower it too (lots of cheap cache reads). So a low ratio is not efficiency by itself. Compare it with weighted tokens.',
    col_ratio: 'weighted/raw',
    sc_title: 'Token price and usage per prompt',
    sc_hint: 'Each dot is one session, and its size is the session\'s weighted tokens. Horizontal: weighted/raw ratio. The further left, the cheaper a processed token is (the cache works, a cheaper model). Vertical (log scale): weighted tokens per one of your prompts. The lower, the more concise. The dashed lines are the medians of all the sessions and split the plot into four areas. Look for dots in the bottom left. Long sessions are usually on the left. Top left is long conversations with an expensive context (cheap tokens, but many per prompt). Bottom right is expensive tokens (cache rewrites, restarts, a pricier model, lots of output). Sessions without prompts (e.g. only background tasks) are left out, as there is nothing to divide by: {n}. Click a dot to open the session.',
    sc_x: 'weighted / raw (price of a token)', sc_y: 'weighted per prompt', sc_median: 'median',
    sc_q_bl: 'cheap token, little per request', sc_q_tl: 'bloated context', sc_q_br: 'expensive tokens', sc_q_tr: 'expensive',
    sc_per: 'weighted per prompt', sc_prompts: 'prompts', sc_aria: 'Scatter plot of sessions: weighted/raw ratio and tokens per prompt', sc_none: 'No session with prompts in this period.'
  });

  // ------------------------------------------------------------------ Overview

  function signals(hb) {
    var p = D.panel(t('o_sig'), { hint: t('o_sig_hint') });
    p.appendChild(pctNote(hb.habits, 'pn_scope_range'));
    if (hb.score != null) p.querySelector('h2').appendChild(h('span.pill', t('o_score', { v: hb.score })));
    if (hb.score == null) p.appendChild(muted(t('o_sig_na')));
    else if (!hb.do_first.length) p.appendChild(h('div.sig-ok', [D.status('good'), h('span', t('o_sig_none'))]));
    else {
      var ul = h('ul.sigs');
      hb.do_first.forEach(function (s) {
        ul.appendChild(h('li', [
          h('div.sig-head', [D.status(s.status), h('b', s.title), h('span.sig-cost', t('o_sig_cost', { v: fmt.pct(s.cost_pct) }))]),
          s.action ? h('p', s.action) : null]));
      });
      p.appendChild(ul);
    }
    p.appendChild(h('a.more', { href: D.link('habits') }, t('o_sig_all') + ' →'));
    return p;
  }

  D.view('overview', {
    endpoints: ['overview', 'habits'],
    render: function (root, data, ctx) {
      var o = data.overview, s = o.summary;
      var byModel = !!(ctx && ctx.route && ctx.route.model);
      var per = o.timeline.periods, labels = periodLabels(o.timeline);
      var spark = box();
      var cards = [], perOf = function (n) { return D.wpair(n ? s.weighted / n : 0, n ? s.raw / n : 0); };
      cards.push(D.card({ cls: 'hero', label: t('c_usage'), help: 'weighted', value: tok(s.weighted), raw: s.raw,
        sub: t('per_day', { v: perOf(s.active_days) }), viz: spark }));
      var ring = box();
      // The hit rate alone looks green even when expired caches cost a lot, so the
      // ring takes the colour of the "cache" habit and the sub line names its cost.
      var cacheHabit = data.habits && (data.habits.habits || []).filter(function (x) { return x.key === 'cache'; })[0];
      var cacheSt = cacheHabit && cacheHabit.status !== 'na' ? cacheHabit.status : null;
      var hitSub = cacheSt
        ? [t('hit_good') + ' · ', h('a', { href: D.link('habits') }, t('o_hit_exp', { v: fmt.pct(cacheHabit.cost_pct), s: cacheHabit.status_name }))]
        : t('hit_good') + ' · ' + t('hit_writes', { v: fmt.num(s.cache_write_share, 0) });
      cards.push(D.card({ label: t('c_hit'), help: 'hit', value: s.cache_hit == null ? '—' : fmt.num(s.cache_hit),
        unit: s.cache_hit == null ? null : '%', sub: cacheSt ? h('span', hitSub) : hitSub, corner: ring }));
      cards.push(D.card({ label: t('c_calls'), help: 'calls', value: fmt.int(s.calls),
        sub: t('per_call', { v: perOf(s.calls) }) }));
      cards.push(D.card({ label: t('c_sessions'), help: 'side', value: fmt.int(s.sessions),
        sub: s.subagents ? h('a', { href: D.link('agents') }, t('subagents', { n: fmt.int(s.subagents) })) : null }));
      cards.push(D.card({ label: t(byModel ? 'c_turns_model' : 'c_turns'), value: fmt.int(s.turns),
        sub: s.turns && !byModel ? t('per_turn', { v: fmt.num(s.calls / s.turns, 1) }) : null }));
      if (o.work) {
        cards.push(D.card({ label: h('span', [t('o_work'), o.work.definition ? qTip(o.work.definition) : null]), value: o.work.per_task == null ? '—' : tok(o.work.per_task), raw: o.work.per_task_raw,
          sub: h('a', { href: D.link('work') }, t('o_work_sub', { n: fmt.int(o.work.tasks) })) }));
      }
      cards.push(D.card({ label: t('c_days'), value: fmt.int(s.active_days),
        sub: s.first_day ? t('range_sub', { a: fmt.date(s.first_day), b: fmt.date(s.last_day) }) : null }));
      root.appendChild(cardGrid(cards));
      var perPartial = per.map(function (p) { return !!p.partial; });
      Charts.spark(spark, per.map(function (p) { return p.weighted; }), { labels: labels, height: 46, partial: perPartial,
        fmt: function (v, i) { return D.wpair(v, per[i].raw); } });
      if (s.cache_hit != null) {
        Charts.donut(ring, [{ label: t('hit_good'), value: s.cache_hit, color: cacheSt ? 'var(--' + cacheSt + ')' : 'var(--s3)' }],
          { total: 100, size: 50, thickness: 7, legend: false, center: { value: '' },
            fmt: function (v) { return fmt.pct(v); } });
      }

      var time = box();
      var types = o.tokens.filter(function (x) { return x.weighted > 0; });
      var act = box(), sides = box();
      root.appendChild(h('div.stack', [
        data.habits ? signals(data.habits) : null,
        sect(t('o_time'), { help: 'time', hint: t('o_time_hint') }, [time,
          perPartial.some(Boolean) ? note(t('ot_partial_bars')) : null]),
        grid(sect(t('o_act'), { help: 'activity', hint: t('o_act_hint') }, [act]),
          sect(t('o_side'), { help: 'side', hint: t('o_side_hint') }, [sides,
            note(o.sides.map(function (x) { return x.name + ': ' + t('o_avgctx', { v: tok(x.avg_context) }); }).join(' · ')), h('a.more', { href: D.link('agents') }, t('g_more_agents'))]))
      ]));
      Charts.stacked(time, { labels: labels, series: types.map(function (x) {
        return { name: t('t_' + x.key), color: TYPE_COLORS[x.key],
          values: per.map(function (p) { return p.weighted_by_type[x.key] || 0; }),
          raw: per.map(function (p) { return p.raw_by_type[x.key] || 0; }) };
      }) }, Object.assign({ title: function (i) { return per[i].label + (per[i].partial ? ' · ' + t('ot_partial', { n: per[i].days }) : ''); }, aria: t('o_time'), totalLabel: t('total') },
        { partial: perPartial }, rangeOpts(per.map(function (p) { return p.key; }), o.timeline.kind)));
      tokenBars(act, o.activities.map(function (a) { return { label: a.name, weighted: a.weighted, raw: a.raw }; }), s.weighted, { limit: 10 });
      donut(sides, o.sides.map(function (x, i) {
        return { label: x.name, value: x.weighted, color: i ? 'var(--s4)' : 'var(--s1)', cells: cellsOf(x, s.weighted) };
      }), { aria: t('o_side'), heads: pairHeads() });
    }
  });

  // ------------------------------------------------------------------ Cache

  D.view('cache', {
    endpoints: ['cache'],
    render: function (root, data) {
      var c = data.cache, rb = c.rebuilds, rr = c.rereads, oh = c.overhead;
      var ring = box();
      root.appendChild(cardGrid([
        D.card({ cls: 'hero', label: t('c_hit'), help: 'hit', value: c.cache_hit == null ? '—' : fmt.num(c.cache_hit),
          unit: c.cache_hit == null ? null : '%', sub: t('k_hit_sub') + ' · ' + t('hit_writes', { v: fmt.num(c.cache_write_share, 0) }), corner: ring }),
        D.card({ label: t('k_rb'), help: 'rebuild', value: fmt.int(rb.count), sub: t('k_rb_sub', { n: fmt.int(rb.sessions) }) }),
        D.card({ label: t('k_waste'), help: 'waste', value: fmt.num(rb.waste_pct), unit: '%',
          sub: [t('k_waste_sub', { v: tok(rb.waste), r: tok(rb.rewritten) }), h('div', t('k_waste_avoid', { v: fmt.num(rb.avoidable_pct) }))] }),
        c.compact && (c.compact.warm + c.compact.cold) ? D.card({ label: t('c_cmp'), value: fmt.int(c.compact.cold),
          sub: [t('c_cmp_sub', { w: fmt.int(c.compact.warm), c: fmt.int(c.compact.cold) }),
            c.compact.cold ? h('div', t('c_cmp_extra', { v: tok(c.compact.extra) })) : null] }) : null,
        D.card({ label: t('k_rr'), help: 'reread', value: fmt.num(rr.pct, 0), unit: '%',
          sub: t('k_rr_sub', { a: fmt.int(rr.repeats), b: fmt.int(rr.reads) }) }),
        D.card({ label: t('k_oh'), help: 'overhead', value: '≈ ' + tok(oh.tokens), unit: t('raw_short'), sub: [t('k_oh_sub', { v: fmt.pct(oh.pct) }), h('div', D.wpair(oh.weighted, oh.raw))] })
      ]));
      modelNotes(c).forEach(function (n) { root.appendChild(n); });
      if (c.cache_hit != null) {
        Charts.donut(ring, [{ label: t('hit_good'), value: c.cache_hit, color: 'var(--s3)' }],
          { total: 100, size: 50, thickness: 7, legend: false, center: { value: '' }, fmt: pct2 });
      }
      var mix = box(), cause = box(), gap = box(), ttl = box(), files = box();
      var topRows = rb.top.map(function (e) { return Object.assign({}, e, { when: e.time }); });
      var cs = c.series;
      root.appendChild(h('div.stack', [
        overTime(t('ot_cache'), t('ot_cache_hint'), cs, [
          { title: t('ot_hit'), draw: otLine(cs && cs.hit, t('ot_hit_s'), { yMax: 100, area: true, fmt: pct2,
            bands: [{ from: 90, to: 100, color: 'var(--good)' }] }) },
          { title: t('ot_waste'), draw: otLine(cs && cs.waste_pct, t('ot_waste_s'), { area: true, fmt: pct2, color: 'var(--s4)',
            extraRows: function (i) { return [{ label: t('col_waste'), value: tok(cs.waste[i]) }, { label: t('col_rewr'), value: tok(cs.rewritten[i]) }]; } }) }]),
        grid(
          sect(t('k_mix'), { help: 'types', hint: t('k_mix_hint') }, [mix]),
          sect(t('k_ttl'), { hint: t('k_ttl_hint') }, [ttl])),
        grid(
          sect(t('k_cause'), { help: 'rebuild', hint: t('k_cause_hint') }, [cause]),
          sect(t('k_gap'), { hint: t('k_gap_hint') }, [gap])),
        sect(t('k_top'), { help: 'waste', hint: t('k_top_hint') }, [rb.top.length ? D.table([
          { key: 'when', label: t('col_time'), cls: 'nw', fmt: function (v) { return fmt.datetime(v); } },
          { key: 'session', label: t('col_session'), fmt: function (v) { return sessionLink(v); }, sort: false },
          { key: 'project', label: t('col_project'), fmt: function (v) { return projectLink(v); }, cls: 't' },
          { key: 'subagent', label: t('col_where'), fmt: function (v) { return v ? t('sub') : t('main'); } },
          { key: 'context', label: t('col_ctx'), num: true, fmt: tok },
          { key: 'gap_minutes', label: t('col_gap'), num: true, fmt: fmtDur },
          { key: 'cause_name', label: t('col_cause') },
          { key: 'waste', label: t('col_waste'), num: true, fmt: tok, help: 'waste' },
          { key: 'rewritten', label: t('col_rewr'), num: true, fmt: tok }
        ], topRows, { sort: 'waste' }) : muted(t('k_rb_none'))]),
        sect(t('k_files'), { help: 'reread', hint: t('k_files_hint') }, [files])
      ]));
      drawOverTime(root);
      var ctxTypes = ['cache_read', 'cache_write_5m', 'cache_write_1h', 'input'];
      var mixSum = ctxTypes.reduce(function (a, k) { return a + (c.tokens[k] || 0); }, 0);
      donut(mix, ctxTypes.map(function (k) {
        return { label: t('t_' + k), value: c.tokens[k] || 0, color: TYPE_COLORS[k],
          cells: [tok(c.tokens[k] || 0), fmt.pct(pctOf(c.tokens[k] || 0, mixSum)), tok(c.weighted_by_type[k] || 0)] };
      }), { aria: t('k_mix'), heads: [t('col_raw'), '%', t('col_weighted')] });
      ['main', 'sub'].forEach(function (side) {
        var part = box(), counts = (c.ttl_sessions && c.ttl_sessions[side]) || {};
        ttl.appendChild(h('div', [h('h3', t('k_ttl_' + side)), part]));
        Charts.bars(part, ['5m', '1h', 'mixed'].map(function (k, i) {
          return { label: t('k_ttl_' + k), value: counts[k] || 0, color: ['var(--s2)', 'var(--s3)', 'var(--s5)'][i] };
        }), { fmt: function (v) { return t('k_ttl_n', { n: fmt.int(v) }); }, empty: t('k_ttl_none') });
      });
      Charts.bars(cause, rb.by_cause.map(function (x) {
        return { label: x.name, value: x.count, cells: [fmt.int(x.count), tok(x.waste), tok(x.rewritten)] };
      }), { heads: [t('col_count'), t('col_waste_s'), t('col_rewr_s')], empty: t('k_rb_none') });
      Charts.bars(gap, rb.by_gap.map(function (x) {
        return { label: x.name, value: x.count };
      }), { fmt: fmt.int, color: 'var(--s5)', empty: t('k_rb_none') });
      Charts.bars(files, rr.files.map(function (x) {
        return { label: x.name, value: x.count };
      }), { fmt: function (v) { return fmt.int(v) + '×'; }, color: 'var(--s4)', empty: t('k_files_none') });
    }
  });

  // ------------------------------------------------------------------ Context

  D.view('context', {
    endpoints: ['context'],
    render: function (root, data) {
      var c = data.context, lc = c.long_context, g = c.ctx_growth;
      var tw = 0, tr = 0;
      c.by_context.forEach(function (b) { tw += b.weighted; tr += b.reading; });
      var rr = c.by_context.reduce(function (a, b) { return a + b.reading_raw; }, 0);
      root.appendChild(cardGrid([
        D.card({ cls: 'hero', label: t('x_long'), help: 'length', value: fmt.num(c.long_buckets_pct), unit: '%',
          sub: t('x_long_sub', { v: D.wpair(c.long_buckets_weighted, c.long_buckets_raw), p: fmt.num(c.long_buckets_sub_pct) }) }),
        D.card({ label: t('x_read'), help: 'reading', value: fmt.num(pctOf(tr, tw)), unit: '%', sub: [t('x_read_sub'), h('div', D.wpair(tr, rr))] }),
        D.card({ label: t('x_growth'), help: 'avgcall', value: g && g.ratio != null ? '×' + fmt.num(g.ratio) : '—',
          sub: g ? t('x_growth_sub', { b: g.bucket }) : t('x_growth_na') }),
        D.card({ label: t('x_lc'), help: 'maxctx', value: fmt.int(lc.sessions),
          sub: t('x_lc_sub', { v: tok(lc.threshold), n: fmt.int(lc.uncompacted_sessions) }) })
      ]));
      modelNotes(c).forEach(function (n) { root.appendChild(n); });
      function name(b) { return b.calls && b.calls < c.few_calls ? b.key + ' (' + t('x_few') + ')' : b.key; }
      var used = c.by_context.filter(function (b) { return b.calls; });
      var split = box(), avg = box(), xs = c.series;
      root.appendChild(h('div.stack', [
        overTime(t('ot_ctx'), t('ot_ctx_hint'), xs, [
          { title: t('ot_ctx_size'), draw: otLine(xs && [
            { name: t('ot_ctx_avg'), values: xs.avg_context },
            { name: t('ot_ctx_max'), values: xs.max_context, color: 'var(--s4)' }], null, { area: true }) },
          { title: t('ot_call'), draw: otLine(xs && xs.avg_weighted, t('ot_call_s'), { raw: xs && xs.avg_raw, area: true, color: 'var(--s3)' }) }]),
        grid(
          sect(t('x_split'), { help: 'reading', hint: t('x_split_hint') }, [split]),
          sect(t('x_avg'), { help: 'avgcall', hint: t('x_avg_hint') }, [avg])),
        sect(t('x_table'), { help: 'length' }, [D.table([
          { key: 'key', label: t('col_ctx'), sort: false, fmt: function (v, r) { return name(r); } },
          { key: 'calls', label: t('col_calls'), num: true, fmt: fmt.int },
          { key: 'avg_weighted', label: t('col_avg'), title: t('col_pair_t'), num: true, fmt: pairFmt('avg_raw'), help: 'avgcall' },
          { key: 'reading_call', label: t('col_reading'), title: t('col_pair_t'), num: true, help: 'reading',
            value: function (r) { return r.calls ? r.reading / r.calls : 0; },
            fmt: function (v, r) { return pair(v, r.calls ? r.reading_raw / r.calls : 0); } }
        ].concat(wrCols(), [shareCol(used)]), used)]),
        sect(t('x_sess'), { help: 'maxctx', hint: t('x_sess_hint', { v: tok(lc.threshold) }) }, [c.long_sessions.length ? D.table([
          { key: 'session', label: t('col_session'), fmt: function (v) { return sessionLink(v); }, sort: false },
          { key: 'project', label: t('col_project'), fmt: function (v) { return projectLink(v); }, cls: 't' },
          // --private hides the topics: no empty column then
          c.long_sessions.some(function (x) { return x.topic; }) ? { key: 'topic', label: t('col_topic'), cls: 't tt' } : null,
          { key: 'max_context', label: t('col_maxctx'), num: true, fmt: tok },
          { key: 'long_calls', label: t('col_long'), num: true, fmt: fmt.int },
          { key: 'long_weighted', label: t('col_long_w'), num: true, title: t('col_pair_t'), fmt: function (v, r) { return pair(v, r.long_raw); } },
          { key: 'compactions', label: t('col_compact'), num: true, fmt: function (v) {
            return v ? t('compact_yes', { n: v }) : h('span', { title: t('compact_no') }, D.status('warn', t('compact_no_s'))); } }
        ].filter(Boolean), c.long_sessions, { sort: 'long_weighted', onRow: function (r) { location.hash = sessionHref(r.session); } })
          : muted(t('x_sess_none'))])
      ]));
      drawOverTime(root);
      Charts.stacked(split, { labels: used.map(function (b) { return b.key; }), series: [
        { name: t('x_reading'), color: 'var(--s2)', values: used.map(function (b) { return b.reading; }), raw: used.map(function (b) { return b.reading_raw; }) },
        { name: t('x_rest'), color: 'var(--s4)', values: used.map(function (b) { return Math.max(0, b.weighted - b.reading); }),
          raw: used.map(function (b) { return Math.max(0, b.raw - b.reading_raw); }) }
      ] }, { title: function (i) { return name(used[i]); }, aria: t('x_split'), totalLabel: t('total'), height: 220 });
      Charts.bars(avg, used.map(function (b) {
        return { label: name(b), value: b.avg_weighted, cells: [tok(b.avg_weighted), tok(b.avg_raw), fmt.int(b.calls)] };
      }), { color: 'var(--s3)', heads: [t('col_weighted'), t('col_raw'), t('col_calls')] });
    }
  });

  // ------------------------------------------------------------------ Tools

  function details(list) {
    if (!list || !list.length) return '';
    var s = list.slice(0, 3).map(function (d) { return d.name + ' ×' + d.uses; }).join(', ');
    return list.length > 3 ? s + ', …' : s;
  }

  function bashSection(b) {
    if (!b.results) return sect(t('n_bash'), { help: 'bashnoise' }, [muted(t('n_bash_none'))]);
    var kids = [h('p.sum', t('n_bash_sum', { r: fmt.int(b.results), t: tok(b.noisy_tokens),
      p: fmt.pct(b.noisy_pct), w: D.wpair(b.noisy_weighted, b.noisy_raw) }))];
    if (!b.families.length) kids.push(muted(t('n_bash_fam_none')));
    else kids.push(D.table([
      { key: 'name', label: t('col_cmd'), cls: 'm' },
      { key: 'unlimited', label: t('col_long_n'), num: true, fmt: fmt.int },
      { key: 'runs', label: t('col_of'), num: true, fmt: fmt.int },
      { key: 'tokens', label: t('col_tokens'), title: t('col_tokens_t'), num: true, fmt: tok },
      { key: 'biggest', label: t('col_max'), title: t('col_tokens_t'), num: true, fmt: tok }
    ].concat(wrCols(), [
      { key: 'advice', label: t('col_instead'), sort: false, cls: 'w', fmt: function (v, r) {
        return h('span', [v, r.example ? h('small.ex', t('largest') + ': ' + r.example) : null]); } }
    ]), b.families, { sort: 'weighted' }));
    kids.push(note(b.note));
    return sect(t('n_bash'), { help: 'bashnoise' }, kids);
  }

  /* ×N per detail; the Agent and Skill tools lead to their own view */
  function detailsCell(list, row) {
    var text = details(list), tab = row.key === 'Skill' ? 'skills' : (row.key === 'Agent' || row.key === 'Task') ? 'agents' : null;
    return tab && text ? h('a', { href: D.link('agents', { extra: { tab: tab } }), title: text }, text) : text;
  }

  D.view('tools', {
    endpoints: ['tools'],
    render: function (root, data) {
      var d = data.tools, tt = d.totals, total = d.total_weighted, totalRaw = d.total_raw;
      root.appendChild(cardGrid([
        D.card({ cls: 'hero', label: t('n_uses'), help: 'uses', value: fmt.int(tt.uses), sub: t('n_uses_sub', { n: fmt.int(d.tools.length) }) }),
        D.card({ label: t('n_res'), value: tok(tt.tokens), unit: t('raw_short'), sub: t('n_res_sub', { n: fmt.int(tt.results) }) }),
        D.card({ label: t('n_cost'), value: '≈ ' + fmt.num(pctOf(tt.result_cost, total)), unit: '%', sub: t('n_cost_sub', { v: D.wpair(tt.result_cost, tt.result_raw) }) }),
        D.card({ label: t('n_noise'), help: 'bashnoise', value: fmt.num(d.bash.noisy_pct), unit: '%', sub: [t('n_noise_sub'), h('div', D.wpair(d.bash.noisy_weighted, d.bash.noisy_raw))] })
      ]));
      var share = box(), costs = box(), ns = d.series;
      root.appendChild(h('div.stack', [
        overTime(t('ot_tools'), t('ot_tools_hint', { n: TOP_SERIES }), ns, [
          { title: t('ot_tools_w'), draw: otStacked(ns ? namedSeries(ns.tools) : []) },
          { title: t('ot_res'), draw: otLine(ns && ns.result_tokens, t('ot_res_s'), { area: true }) }]),
        grid(
          sect(t('n_share'), { help: 'activity', hint: t('n_share_hint', { s: fmt.num(d.sub_share) }) }, [share]),
          sect(t('n_costs'), { hint: t('n_costs_hint') }, [costs])),
        sect(t('n_table'), { hint: t('n_table_hint') }, [shortTable([
          { key: 'name', label: t('col_tool'), cls: 'm' },
          { key: 'uses', label: t('col_uses'), num: true, fmt: fmt.int, help: 'uses' }
        ].concat(wrCols(), [shareCol(d.tools, t('col_share_tip')),
          { key: 'result_cost', label: t('col_cost'), title: t('col_pair_t'), num: true, fmt: pairFmt('result_raw') },
          { key: 'tokens', label: t('col_tokens'), title: t('col_tokens_t'), num: true, fmt: tok },
          { key: 'median', label: t('col_median'), title: t('col_tokens_t'), num: true, fmt: tok },
          { key: 'max', label: t('col_max'), title: t('col_tokens_t'), num: true, fmt: tok },
          { key: 'sessions', label: t('col_sessions'), num: true, fmt: fmt.int },
          { key: 'activity_name', label: t('col_activity'), cls: 't', fmt: function (v, row) {
            var a = row.activities || [];
            if (row.key !== 'Bash' || a.length < 2) return v;
            return a.map(function (x) {
              return x.name.replace(/^Bash: /, '').replace(/ \(.*\)$/, '') + ' ' + Math.round(x.share) + '%';
            }).join(' · ');
          } },
          { key: 'details', label: t('col_details'), sort: false, cls: 't', fmt: detailsCell }
        ]), d.tools, { sort: 'result_cost' }, 15)]),
        sect(t('n_top'), { hint: t('n_top_hint') }, [d.top.length ? shortTable([
          { key: 'name', label: t('col_tool'), cls: 'm t tp' },
          { key: 'input', label: t('col_input'), cls: 't', fmt: function (v, r) { return r.hidden ? t('hidden') : h('span', { title: v }, D.tail(v, 44)); } },
          { key: 'tokens', label: t('col_tokens'), title: t('col_tokens_t'), num: true, fmt: tok },
          { key: 'result_cost', label: t('col_cost'), title: t('col_pair_t'), num: true, fmt: pairFmt('result_raw') },
          { key: 'session', label: t('col_session'), sort: false, fmt: function (v) { return sessionLink(v); } },
          { key: 'project', label: t('col_project'), cls: 't', fmt: function (v) { return projectLink(v); } },
          { key: 'time', label: t('col_time'), cls: 'nw', fmt: function (v) { return fmt.datetime(v); } }
        ], d.top, { sort: 'result_cost' }, 10) : muted(t('no_data'))]),
        bashSection(d.bash)
      ]));
      drawOverTime(root);
      var bySh = d.tools.slice().sort(function (a, b) { return b.weighted - a.weighted; });
      var sum = function (rows, k) { return rows.reduce(function (a, r) { return a + r[k]; }, 0); };
      var items = bySh.slice(0, 8).map(function (r) { return { label: r.name, weighted: r.weighted, raw: r.raw }; });
      var rest = bySh.slice(8);
      if (rest.length) items.push({ label: t('n_other'), weighted: sum(rest, 'weighted'), raw: sum(rest, 'raw'), color: 'var(--mut)' });
      var none = total - sum(d.tools, 'weighted');
      if (none > 0.5) items.push({ label: t('n_none'), weighted: none, raw: Math.max(0, totalRaw - sum(d.tools, 'raw')), color: 'var(--faint)' });
      tokenBars(share, items, total);
      tokenBars(costs, d.tools.slice().sort(function (a, b) { return b.result_cost - a.result_cost; }).map(function (r) {
        return { label: r.name, weighted: r.result_cost, raw: r.result_raw };
      }), total, { limit: 10, color: 'var(--s4)' });
    }
  });

  // ------------------------------------------------------------------ Agents & skills

  Object.assign(D.i18n.pl, {
    tab_agents: 'Agenci', tab_skills: 'Skille', tab_view: 'Część widoku',
    g_sub: 'Praca subagentów', g_sub_sub: '{p} całego zużycia · {c}', g_runs: 'Uruchomienia agentów',
    g_runs_sub: '{n} {n|typ|typy|typów} · średnio {c} wywołań na uruchomienie', g_per: 'Średni koszt uruchomienia', g_per_sub: 'najdroższe: {v} ({t})',
    g_uses: 'Użycia skilli',
    g_unused: 'Nieużywane skille', g_unused_na: 'brak listy skilli w transkryptach',
    g_ot: 'Agenci w czasie', g_ot_hint: 'Tokeny ważone {n} największych typów agentów dzień po dniu (reszta jako „inne”). Kliknij pozycję legendy, żeby ukryć typ.',
    g_side: 'Główna rozmowa i subagenci', g_side_hint: 'Subagent ma własny kontekst, więc nie wydłuża głównej rozmowy. Płacisz za to jego startem: od nowa czyta instrukcje i potrzebne pliki.',
    g_types: 'Typy agentów', g_types_hint: 'Kliknij wiersz, żeby rozwinąć pod nim opis i uruchomienia tego typu. Wysoki średni kontekst i dużo wywołań na uruchomienie to znak, że zadanie warto podzielić albo zlecić tańszemu modelowi.',
    g_list: 'Najdroższe uruchomienia', g_list_hint: 'Każdy wiersz to jeden uruchomiony agent. Kliknij go, żeby otworzyć sesję.', g_list_all: 'Wszystkie typy', g_list_top: 'lista zawiera {a} najdroższych z {b}',
    g_type: 'Typ agenta', g_none: 'W tym okresie nie uruchomiono żadnego agenta.', g_ot_sk: 'Użycia skilli w czasie', g_ot_sk_hint: 'Ile razy wczytano skill w danym dniu (albo tygodniu): {n} najczęstszych, reszta jako „inne”.',
    g_more_agents: 'Agenci i skille →',
    col_runs: 'uruchomienia', col_per_run: 'na uruchomienie', col_cpr: 'wyw./uruch.', col_models: 'modele', col_dur1: 'czas',
    col_desc_t: 'długość opisu na liście skilli w surowych tokenach',
    g_tot: 'Koszt skilli', g_tot_sub: '{p} całego zużycia: treść i nagłówki razem',
    g_cost: 'Treść użytych skilli', g_cost_sub: '{p} zużycia: wczytanie i ponowne czytanie instrukcji',
    g_head: 'Nagłówki wszystkich skilli', g_head_sub: '{p} zużycia · lista trafiła do {n} {n|rozmowy|rozmów|rozmów} (także subagentów)',
    g_uses_sub: '{n} {n|różny skill|różne skille|różnych skilli} · {m} w subagentach',
    g_unused_sub: 'z {n} na liście · same nagłówki: {c}, czyli {p} zużycia (średnio ~{v} surowych tokenów na główną rozmowę)',
    g_skills: 'Lista skilli i ich koszt', g_skills_hint: 'Skill kosztuje na dwa sposoby. Nagłówek (nazwa i opis na liście skilli) trafia do każdej rozmowy i do każdego subagenta, który może używać skilli, także gdy nikt skilla nie użyje. Po /compact jest wysyłany ponownie. Treść (instrukcje skilla) dochodzi dopiero przy użyciu. Obie są potem czytane przy każdym kolejnym wywołaniu. Kolumny „ważone” i „surowe” to treść i nagłówek razem. Rozmiary są szacowane z liczby znaków. Karta „Skille” w Nawykach pokazuje mniej, bo liczy tylko ponowne czytanie w głównych rozmowach.',
    g_sk_click: 'Kliknij skill, żeby rozwinąć pod nim opis i udział w poszczególnych sesjach.',
    g_f: 'Które skille', g_f_all: 'Wszystkie ({n})', g_f_used: 'Używane ({n})', g_f_idle: 'Nieużywane ({n})', g_f_none: 'Brak takich skilli w tym okresie.',
    g_full_load: 'Wczytywanie…', g_full_skill: 'Pokaż cały skill', g_full_agent: 'Pokaż całego agenta', g_full_hide: 'Ukryj treść', g_full_tr: 'Treść wczytana przez Claude {d}', g_full_file: 'Z pliku {p}', g_full_size: '~{t} surowych tokenów', g_full_cut: 'pokazany tylko początek',
    g_full_none: 'Nie ma tu treści do pokazania: to wbudowany element Claude Code albo jego plik został usunięty.',
    g_desc: 'Opis', g_desc_none: 'Brak opisu w transkryptach.', g_by_main: 'główna rozmowa', g_in_sess: '{n} {n|sesja|sesje|sesji}', col_text: 'treść', col_head: 'nagłówek', col_by: 'kto wczytał', col_started: 'uruchomieni agenci',
    col_started_t: 'Agenci uruchomieni po wczytaniu skilla, przed następną prośbą użytkownika lub /compact, i tokeny, które zużyli. Ich praca nie jest wliczona w koszt skilla. Gdy wczytane były dwa skille, agent liczy się przy obu, więc nie sumuj tej kolumny.',
    col_by_t: 'W głównej rozmowie: wywołanie przez model albo wpisane /nazwa. W subagencie: wywołanie albo wczytanie z definicji agenta.',
    col_ctxs: 'rozmowy z listą', col_ctxs_t: 'Ile rozmów i subagentów dostało nagłówek tego skilla', col_in_share: '% sesji', col_in_share_t: 'koszt skilla (treść i nagłówek) jako część zużycia sesji', col_skills: 'wczytuje skille',
    g_one_head: 'Nagłówek: ~{t} surowych tokenów, wysłany do {n} {n|rozmowy|rozmów|rozmów}.', g_one_text: 'Treść: ~{t} surowych tokenów, średni koszt jednego wczytania: {v}.', g_one_agents: 'Uruchomieni przy nim agenci ({n}) zużyli {v}.',
    g_one_idle: 'W tym okresie nikt go nie użył, więc kosztował tylko nagłówek: {v}. Jeśli go nie potrzebujesz, wyłącz go albo skróć jego opis.',
    s_sk_hint: 'Koszt skilli użytych w tej sesji: treść instrukcji i nagłówek z listy. Praca wykonana według skilla nie jest tu liczona.', s_sk_heads: 'Nagłówki wszystkich skilli na liście kosztowały tę sesję {v}, czyli {p} jej zużycia. Na skille nieużyte w tej sesji przypada {u}.'
  });
  Object.assign(D.i18n.en, {
    tab_agents: 'Agents', tab_skills: 'Skills', tab_view: 'Part of the view',
    g_sub: 'Work of subagents', g_sub_sub: '{p} of all usage · {c}', g_runs: 'Agent runs',
    g_runs_sub: '{n} {n|type|types} · {c} calls per run on average', g_per: 'Average cost of a run', g_per_sub: 'costliest: {v} ({t})',
    g_uses: 'Skill uses',
    g_unused: 'Unused skills', g_unused_na: 'no skill listing in the transcripts',
    g_ot: 'Agents over time', g_ot_hint: 'Weighted tokens of the {n} largest agent types day by day (the rest as “other”). Click a legend item to hide a type.',
    g_side: 'Main conversation and subagents', g_side_hint: 'A subagent has its own context, so it does not grow the main conversation. The price is its start: it reads the instructions and the files it needs from scratch.',
    g_types: 'Agent types', g_types_hint: 'Click a row to open the description and the runs of this type under it. A high average context and many calls per run suggest splitting the task or giving it to a cheaper model.',
    g_list: 'Costliest runs', g_list_hint: 'Each row is one agent that was started. Click it to open the session.', g_list_all: 'All types', g_list_top: 'the list holds the {a} costliest of {b}',
    g_type: 'Agent type', g_none: 'No agent was started in this period.', g_ot_sk: 'Skill uses over time', g_ot_sk_hint: 'How many times a skill was loaded on the day (or week): the {n} most used, the rest as “other”.',
    g_more_agents: 'Agents & skills →',
    col_runs: 'runs', col_per_run: 'per run', col_cpr: 'calls/run', col_models: 'models', col_dur1: 'time',
    col_desc_t: 'length of the description in the skill listing in raw tokens',
    g_tot: 'Cost of skills', g_tot_sub: '{p} of all usage: texts and headers together',
    g_cost: 'Texts of used skills', g_cost_sub: '{p} of usage: loading and re-reading the instructions',
    g_head: 'Headers of all skills', g_head_sub: '{p} of usage · the list went into {n} {n|conversation|conversations} (subagents too)',
    g_uses_sub: '{n} different {n|skill|skills} · {m} in subagents',
    g_unused_sub: 'of {n} listed · headers alone: {c}, or {p} of usage (on average ~{v} raw tokens per main conversation)',
    g_skills: 'Skills and what they cost', g_skills_hint: 'A skill costs in two ways. Its header (name and description in the skill list) goes into every conversation and every subagent that can use skills, even when nobody uses the skill. It is sent again after /compact. Its text (the instructions) is added only when the skill is used. Both are then read on every later call. The “weighted” and “raw” columns are text and header together. Sizes are estimated from characters. The “Skills” card in Habits shows less, because it counts only the re-reading in main conversations.',
    g_sk_click: 'Click a skill to open its description and its share in each session under it.',
    g_f: 'Which skills', g_f_all: 'All ({n})', g_f_used: 'Used ({n})', g_f_idle: 'Unused ({n})', g_f_none: 'No such skills in this period.',
    g_full_load: 'Loading…', g_full_skill: 'Show the whole skill', g_full_agent: 'Show the whole agent', g_full_hide: 'Hide the text', g_full_tr: 'Text loaded by Claude on {d}', g_full_file: 'From the file {p}', g_full_size: '~{t} raw tokens', g_full_cut: 'only the beginning is shown',
    g_full_none: 'There is no text to show: it is built into Claude Code, or its file was removed.',
    g_desc: 'Description', g_desc_none: 'No description in the transcripts.', g_by_main: 'main conversation', g_in_sess: '{n} {n|session|sessions}', col_text: 'text', col_head: 'header', col_by: 'loaded by', col_started: 'agents started',
    col_started_t: 'Agents started after the skill was loaded, before the next request of the user or /compact, and the tokens they used. Their work is not a part of the cost of the skill. With two skills loaded an agent counts for both, so do not add this column up.',
    col_by_t: 'In the main conversation: called by the model or typed as /name. In a subagent: called, or loaded by the definition of the agent.',
    col_ctxs: 'listed in', col_ctxs_t: 'How many conversations and subagents got the header of this skill', col_in_share: '% of session', col_in_share_t: 'cost of the skill (text and header) as a part of the usage of the session', col_skills: 'loads skills',
    g_one_head: 'Header: ~{t} raw tokens, sent to {n} {n|conversation|conversations}.', g_one_text: 'Text: ~{t} raw tokens, average cost of one load: {v}.', g_one_agents: 'The agents started with it ({n}) used {v}.',
    g_one_idle: 'Nobody used it in this period, so it cost only its header: {v}. If you do not need it, turn it off or shorten its description.',
    s_sk_hint: 'Cost of the skills used in this session: the instructions and the header in the list. The work done by following a skill is not counted here.', s_sk_heads: 'The headers of all listed skills cost this session {v}, or {p} of its usage. Skills not used in this session account for {u}.'
  });

  /* "opus-5-5 86% · sonnet-5-5 14%" */
  function modelMix(list) {
    var l = list.filter(function (m) { return m.share >= 0.5; });
    return l.map(function (m) {
      return m.name.replace(/^claude-/, '') + (l.length > 1 ? ' ' + Math.round(m.share) + '%' : '');
    }).join(' · ');
  }

  function agentsTab(root, d) {
    if (!d.runs.length) { root.appendChild(sect(t('g_types'), { help: 'agents' }, [muted(t('g_none'))])); return; }
    var list = box();
    var types = shortTable([
      { key: 'name', label: t('col_type'), cls: 'm', fmt: nameCell },
      { key: 'runs', label: t('col_runs'), num: true, fmt: fmt.int }
    ].concat(wrCols(), [shareCol(d.types),
      { key: 'per_run', label: t('col_per_run'), title: t('col_pair_t'), num: true, fmt: pairFmt('per_run_raw') },
      { key: 'calls_per_run', label: t('col_cpr'), num: true, fmt: function (v) { return fmt.num(v, v < 10 ? 1 : 0); } },
      { key: 'avg_context', label: t('col_avgctx'), title: t('raw_by_nature'), num: true, fmt: tok },
      { key: 'models', label: t('col_models'), sort: false, cls: 't', fmt: modelMix },
      { key: 'skills', label: t('col_skills'), sort: false, cls: 't', fmt: countsCell },
      { key: 'sessions', label: t('col_sessions'), num: true, fmt: fmt.int }
    ]), d.types, { sort: 'weighted', detail: function (r) { return h('div', [descOf(r, 'agent'), runsTable(r.key, 8)]); } }, 12);
    /* the runs of one type, or of all of them with a column for the type */
    function runsTable(type, n) {
      var rows = type ? d.runs.filter(function (r) { return r.type === type; }) : d.runs;
      return rows.length ? shortTable([
        type ? null : { key: 'type', label: t('col_type'), cls: 'm' },
        d.runs.some(function (r) { return r.task; }) ? { key: 'task', label: t('col_task'), cls: 't tt' } : null
      ].filter(Boolean).concat(wrCols(), [shareCol(rows),
        { key: 'start', label: t('col_start'), cls: 'nw', fmt: function (v) { return fmt.datetime(v); } },
        { key: 'duration', label: t('col_dur1'), num: true, fmt: fmtDur },
        { key: 'calls', label: t('col_calls'), num: true, fmt: fmt.int },
        { key: 'max_context', label: t('col_maxctx'), title: t('raw_by_nature'), num: true, fmt: tok },
        { key: 'project', label: t('col_project'), cls: 't tp', fmt: function (v) { return projectLink(v); } },
        { key: 'models', label: t('col_models'), sort: false, cls: 't tp', fmt: modelMix }
      ]), rows, { sort: 'weighted', onRow: function (r) { location.hash = sessionHref(r.session); } }, n) : muted(t('no_data'));
    }
    var sel = h('select.ctl', { 'aria-label': t('g_type'), onchange: drawRuns },
      [h('option', { value: '' }, t('g_list_all') + ' (' + fmt.int(d.n_runs) + ')')].concat(d.types.map(function (x) {
        return h('option', { value: x.key }, x.name + ' (' + fmt.int(x.runs) + ')');
      })));
    function drawRuns() { list.textContent = ''; list.appendChild(runsTable(sel.value, 15)); }
    var as = d.series, sides = box();
    root.appendChild(h('div.stack', [
      overTime(t('g_ot'), t('g_ot_hint', { n: TOP_SERIES }), as, [{ title: null, draw: otStacked(namedSeries(as.agents), { height: 220 }) }]),
      sect(t('g_types'), { help: 'agents', hint: t('g_types_hint') }, [types]),
      sect(t('g_list'), { hint: t('g_list_hint') }, [h('div.p-ctl', [sel,
        d.n_runs > d.runs.length ? h('span', t('g_list_top', { a: fmt.int(d.runs.length), b: fmt.int(d.n_runs) })) : null]), list]),
      sect(t('g_side'), { help: 'side', hint: t('g_side_hint') }, [sideTable(d.sides)])
    ]));
    drawRuns();
  }

  /* "wykonawca ×139, web-fetch ×2" of [{name, uses}]; "" is the main conversation */
  function countsCell(list) {
    if (!list || !list.length) return '–';
    var named = list.map(function (x) { return { name: x.name || t('g_by_main'), uses: x.uses }; });
    return h('span', { title: named.map(function (x) { return x.name + ' ×' + x.uses; }).join(', ') },
      named.slice(0, 2).map(function (x, i) {
        return h('span.cnt', x.name + ' ×' + x.uses + (i === 1 && named.length > 2 ? ' +' + (named.length - 2) : ''));
      }));
  }
  /* a name with its description on hover, and the description at the top of the opened row */
  function nameCell(v, r) { return r.description ? h('span', { title: r.description }, v) : v; }
  function descOf(r, kind) {
    return h('div.desc', [h('b', t('g_desc')), r.description ? D.hint(r.description) : h('p.hint', t('g_desc_none')),
      r.description || r.body ? fullText(kind, r.name) : null]);
  }
  /* a button that loads the whole text of a skill or an agent on the first click, then shows and hides it */
  function fullText(kind, name) {
    var out = h('div.full', { hidden: true }), loaded = false;
    var btn = h('button.btn', { type: 'button', 'aria-expanded': 'false', onclick: function () {
      if (loaded) { show(out.hidden); return; }
      btn.disabled = true; btn.textContent = t('g_full_load');
      D.api('definition', { kind: kind, name: name }).then(function (d) {
        loaded = true;
        fill(d);
      }).catch(function (e) {
        out.textContent = '';
        out.appendChild(h('p.hint', t('err_title') + ': ' + (e && e.message ? e.message : e)));
      }).then(function () { btn.disabled = false; show(true); if (!loaded) btn.textContent = t('retry'); });
    } }, t('g_full_' + kind));
    function show(on) {
      out.hidden = !on;
      btn.setAttribute('aria-expanded', on ? 'true' : 'false');
      btn.textContent = t(on ? 'g_full_hide' : 'g_full_' + kind);
    }
    function fill(d) {
      out.textContent = '';
      if (d.text == null) { out.appendChild(h('p.hint', t('g_full_none'))); return; }
      out.appendChild(h('div.full-head', [
        h('span', (d.source === 'transcript' ? t('g_full_tr', { d: fmt.datetime(d.time) }) : t('g_full_file', { p: d.path })) +
          ' · ' + t('g_full_size', { t: fmt.int(d.tokens) }) + (d.cut ? ' · ' + t('g_full_cut') : '')),
        h('button.btn', { type: 'button', onclick: function () {
          copyText(d.text).then(function () { D.toast(t('h_copied', { v: name })); }, function () { D.toast(t('h_copy_err')); });
        } }, t('h_copy'))]));
      out.appendChild(h('pre.full-text', { tabindex: '0', 'aria-label': name }, d.text));
    }
    return h('div.full-box', [btn, out]);
  }
  function dash(f) { return function (v) { return v ? f(v) : '–'; }; }
  function costCol(key, label, help) {
    return { key: key + '_weighted', label: label, title: t('col_pair_t'), help: help, num: true,
      fmt: function (v, r) { return r[key + '_raw'] ? pair(v, r[key + '_raw']) : '–'; } };
  }
  /* the agents started with a skill, over what they used */
  function startedCol() {
    return { key: 'agents_weighted', label: t('col_started'), title: t('col_started_t'), cls: 'cw', fmt: function (v, r) {
      return r.agent_runs ? h('span', [countsCell(r.agents), h('small', D.wpair(v, r.agents_raw))]) : '–';
    } };
  }
  function byCol() { return { key: 'loaded_by', label: t('col_by'), title: t('col_by_t'), sort: false, cls: 'cw', fmt: countsCell }; }

  function skillCards(d) {
    var sk = d.skills, inSub = sk.rows.reduce(function (a, r) { return a + r.sub; }, 0);
    return cardGrid([
      D.card({ cls: 'hero', label: t('g_tot'), help: 'skills', value: tok(sk.weighted), raw: sk.raw, sub: t('g_tot_sub', { p: fmt.pct(sk.share) }) }),
      D.card({ label: t('g_cost'), value: tok(sk.text_weighted), raw: sk.text_raw, sub: t('g_cost_sub', { p: fmt.pct(sk.text_share) }) }),
      D.card({ label: t('g_head'), value: tok(sk.head_weighted), raw: sk.head_raw, sub: t('g_head_sub', { p: fmt.pct(sk.head_share), n: fmt.int(sk.contexts) }) }),
      D.card({ label: t('g_uses'), value: fmt.int(sk.uses), sub: sk.uses ? t('g_uses_sub', { n: fmt.int(sk.used_count), m: fmt.int(inSub) }) : null }),
      D.card({ label: t('g_unused'), help: 'skills', value: sk.conversations ? fmt.int(sk.unused_count) : '—',
        sub: sk.conversations ? t('g_unused_sub', { n: fmt.int(d.skills.available), v: tok(d.skills.mean_unused_tokens), c: D.wpair(sk.idle_weighted, sk.idle_raw), p: fmt.pct(sk.idle_share) }) : t('g_unused_na') })
    ]);
  }

  function skillsTab(root, d) {
    var sk = d.skills, ss = d.series;
    if (!sk.conversations && !sk.rows.length) { root.appendChild(sect(t('n_sk'), { help: 'skills' }, [muted(t('n_sk_none'))])); return; }
    var named = {}, show = sk.used_count ? 'used' : 'all', seg = h('div.seg', { role: 'group', 'aria-label': t('g_f') });
    var list = box();
    sk.unused.forEach(function (r) { named[r.name] = r.named_in; });
    var sets = { used: sk.rows.filter(function (r) { return r.uses; }), idle: sk.rows.filter(function (r) { return !r.uses; }), all: sk.rows };
    function drawList() {
      seg.textContent = '';
      ['used', 'idle', 'all'].forEach(function (k) {
        seg.appendChild(h('button', { type: 'button', 'aria-pressed': k === show ? 'true' : 'false',
          onclick: function () { show = k; drawList(); } }, t('g_f_' + k, { n: fmt.int(sets[k].length) })));
      });
      var rows = sets[show], idle = show === 'idle';
      var cols = [{ key: 'name', label: t('col_skill'), cls: 'm t', fmt: nameCell }];
      if (!idle) cols.push({ key: 'uses', label: t('col_uses'), num: true, fmt: function (v, r) {
        return v ? h('span.pair', [fmt.int(v), h('small', t('g_in_sess', { n: fmt.int(r.sessions) }))]) : '–'; } });
      cols = cols.concat(wrCols(), [idle ? shareCol(rows) : { key: 'share', label: t('col_share'), title: t('col_share_t'), num: true, fmt: sharePct }]);
      if (!idle) cols.push(costCol('text', t('col_text')), costCol('head', t('col_head')), startedCol(), byCol());
      if (idle) cols.push({ key: 'listing', label: t('col_desc'), title: t('col_desc_t'), num: true, fmt: dash(fmt.int) },
        { key: 'contexts', label: t('col_ctxs'), title: t('col_ctxs_t'), num: true, fmt: dash(fmt.int) },
        { key: 'named', label: t('col_named'), num: true, value: function (r) { return named[r.name] || 0; }, fmt: dash(fmt.int) });
      list.textContent = '';
      list.appendChild(rows.length ? shortTable(cols, rows, { sort: 'weighted', detail: skillDetail }, 25) : muted(t('g_f_none')));
      if (idle) list.appendChild(note(sk.note));
    }
    function skillDetail(r) {
      var sum = [];
      if (r.listing) sum.push(t('g_one_head', { t: fmt.int(r.listing), n: fmt.int(r.contexts) }));
      if (r.body) sum.push(t('g_one_text', { t: fmt.int(r.body), v: D.wpair(r.per_load, r.per_load_raw) }));
      if (r.agent_runs) sum.push(t('g_one_agents', { n: fmt.int(r.agent_runs), v: D.wpair(r.agents_weighted, r.agents_raw) }));
      if (!r.uses) sum.push(t('g_one_idle', { v: D.wpair(r.head_weighted, r.head_raw) }));
      return h('div', [
        descOf(r, 'skill'),
        h('p.sum', sum.join(' ')),
        r.in_sessions.length ? shortTable([
          { key: 'session', label: t('col_session'), sort: false, fmt: function (v) { return sessionLink(v); } },
          { key: 'project', label: t('col_project'), cls: 't tp', fmt: function (v) { return projectLink(v); } },
          { key: 'start', label: t('col_start'), cls: 'nw', fmt: function (v) { return fmt.datetime(v); } },
          { key: 'uses', label: t('col_uses'), num: true, fmt: fmt.int }
        ].concat(wrCols(), [Object.assign(shareCol(r.in_sessions, t('col_in_share_t')), { label: t('col_in_share') }),
          costCol('text', t('col_text')), costCol('head', t('col_head')), startedCol()
        ]), r.in_sessions, { sort: 'weighted', onRow: function (x) { location.hash = sessionHref(x.session); } }, 8) : null]);
    }
    root.appendChild(h('div.stack', [
      sect(t('g_skills'), { help: 'skills', hint: t('g_skills_hint') }, [h('div.p-ctl', [seg, h('span', t('g_sk_click'))]), list]),
      sk.uses ? overTime(t('g_ot_sk'), t('g_ot_sk_hint', { n: TOP_SERIES }), ss, [{ title: null,
        draw: otStacked(namedSeries(ss.skills), { height: 220, fmt: fmt.int }) }]) : null
    ]));
    drawList();
  }

  function agentCards(d) {
    var calls = d.sub.calls, top = d.runs[0], n = d.n_runs;
    return cardGrid([
      D.card({ cls: 'hero', label: t('g_sub'), help: 'side', value: tok(d.sub.weighted), raw: d.sub.raw,
        sub: t('g_sub_sub', { p: fmt.pct(d.sub.share), c: t('calls_n', { n: fmt.int(calls) }) }) }),
      D.card({ label: t('g_runs'), help: 'agents', value: fmt.int(n),
        sub: n ? t('g_runs_sub', { n: fmt.int(d.types.length), c: fmt.num(calls / n, 0) }) : null }),
      D.card({ label: t('g_per'), value: n ? tok(d.sub.weighted / n) : '—', raw: n ? d.sub.raw / n : null,
        sub: top ? t('g_per_sub', { v: D.wpair(top.weighted, top.raw), t: top.type }) : null })
    ]);
  }

  D.view('agents', {
    endpoints: ['agents'],
    render: function (root, data, ctx) {
      var d = data.agents, skills = ctx.extra.tab === 'skills';
      root.appendChild(tabs([['agents', t('tab_agents')], ['skills', t('tab_skills')]], skills ? 'skills' : 'agents'));
      root.appendChild((skills ? skillCards : agentCards)(d));
      (skills ? skillsTab : agentsTab)(root, d);
      drawOverTime(root);
    }
  });

  // ------------------------------------------------------------------ Models & projects

  function filterBar(kind, value) {
    if (!value) return null;
    var ch = {}; ch[kind] = null;
    return h('div.active-filter', [h('span', t('m_active', { v: value })),
      h('button.btn', { type: 'button', onclick: function () { D.go(ch); } }, t('m_clear'))]);
  }

  function rankTable(rows, firstCol, extra, onRow, sel) {
    return shortTable([firstCol].concat(extra || [], [
      { key: 'calls', label: t('col_calls'), num: true, fmt: fmt.int, help: 'calls' },
      { key: 'per_call', label: t('col_avg'), title: t('col_pair_t'), num: true, help: 'avgcall',
        value: function (r) { return r.calls ? r.weighted / r.calls : 0; },
        fmt: function (v, r) { return pair(v, r.calls ? r.raw / r.calls : 0); } }
    ], wrCols(), [
      { key: 'ratio', label: t('col_ratio'), num: true, help: 'ratio', value: function (r) { return r.raw ? r.weighted / r.raw : 0; },
        fmt: function (v) { return fmt.pct(v * 100, 1); } },
      shareCol(rows)]), rows, { sort: 'weighted', onRow: onRow, sel: sel }, 15);
  }
  function sideTable(sides) {
    return rankTable(sides, { key: 'name', label: t('col_where') },
      [{ key: 'avg_context', label: t('col_avgctx'), title: t('raw_by_nature'), num: true, fmt: tok }]);
  }
  function weightText(v, row) {
    var x = function (n) { return 'x' + String(+(+n).toPrecision(2)).replace('.', D.lang === 'en' ? '.' : ','); };
    return x(v) + (row && row.weight_long != null ? ' (' + x(row.weight_long) + ' > ' + tok(row.long_from) + ')' : '');
  }

  D.view('models', {
    endpoints: ['overview'],
    render: function (root, data, ctx) {
      var o = data.overview, r = ctx.route, ms = o.series;
      root.appendChild(h('div.stack.flat', [
        overTime(t('ot_models'), t('ot_models_hint', { n: TOP_SERIES }), ms, [
          { title: t('ot_by_model'), draw: otStacked(ms ? namedSeries(ms.models) : []) },
          { title: t('ot_by_project'), draw: otStacked(ms ? namedSeries(ms.projects, D.proj) : []) }]),
        sect(t('m_models'), { help: 'models', hint: t('m_hint') }, [filterBar('model', r.model), rankTable(o.models,
            { key: 'name', label: t('col_model'), cls: 'm' },
            [{ key: 'weight', label: t('col_weight'), num: true, help: 'mweight', fmt: weightText }],
            function (x) { D.go({ model: x.key }); }, function (x) { return x.key === r.model; })
          ].concat(modelNotes(o))),
        sect(t('m_projects'), { help: 'projects' }, [filterBar('project', r.project), rankTable(o.projects,
          { key: 'name', label: t('col_project'), cls: 't', fmt: projName }, null,
          function (x) { D.go({ project: x.key }); }, function (x) { return x.key === r.project; })]),
        h('a.more', { href: D.link('agents') }, t('m_agents_more') + ' →')
      ]));
      drawOverTime(root);
    }
  });

  // ------------------------------------------------------------------ Habits

  Object.assign(D.i18n.pl, {
    pn_pct: 'Procent to część całego zużycia (tokenów ważonych) {scope}, która poszła na ten nawyk ponad normę, czyli tyle dało się zaoszczędzić. Poniżej {a}% dobrze, {a}–{b}% drobne, {b}–{c}% do poprawy, powyżej {c}% źle.',
    pn_scope_range: 'w tym zakresie', pn_scope_sess: 'w tej sesji (lub zaznaczonym fragmencie)', pn_scope_week: 'w danym tygodniu',
    h_score: 'Wynik ogólny', h_score_hint: 'Wynik = 100 · e^(−S/25), gdzie S to suma kosztów ocenionych obszarów w % zużycia. Każdy 1 p.p. straty odbiera ok. 4% wyniku. Wynik nie spada do zera. Gdy koszt któregokolwiek obszaru rośnie, wynik zawsze spada, nigdy nie rośnie. Przykład: suma 22% → ok. 41. Obszary bez danych się nie liczą. Nie liczą się też obszary bez minimalnej próbki (np. mniej niż 3 rozmowy w zakresie). Progi podaje karta obszaru. Koszty kart częściowo się pokrywają, więc S to miara do porównań, a nie dokładna kwota straty. Progi ocen to heurystyki dobrane na danych autora, nie pomiar.',
    h_score_na: 'Za mało danych, żeby policzyć wynik w tym okresie.',
    h_band_good: 'dobre nawyki', h_band_warn: 'jest co poprawić', h_band_bad: 'dużo do zyskania',
    h_areas: 'ocenione: {n} z {m} {m|obszaru|obszarów|obszarów}', h_first: 'Zrób najpierw',
    h_first_hint: 'Trzy obszary, w których zmiana nawyku da największą oszczędność. Koszty kart częściowo się pokrywają, więc nie sumuj ich.',
    h_first_none: 'Nic pilnego: żaden obszar nie jest oceniony jako „źle”, „do poprawy” ani „drobne”.',
    h_saving: '≈ {v} ważonych · {p} zużycia', h_goto: 'Pokaż kartę',
    h_good: 'Robisz dobrze', h_good_hint: 'Te nawyki już oszczędzają tokeny. Warto je utrzymać.',
    h_good_none: 'Jeszcze żaden obszar nie jest oceniony jako „dobrze”. Zacznij od sekcji „Zrób najpierw”.',
    h_group_bad: 'Źle', h_group_warn: 'Do poprawy', h_group_minor: 'Drobne', h_group_good: 'Dobrze', h_group_na: 'Bez oceny',
    h_cost: 'Koszt', h_cost_none: 'nie do policzenia', h_cost_v: '{v} ważonych · {p} zużycia',
    h_why: 'Dlaczego to ważne', h_seen: 'Co widać', h_do: 'Co zrobić', h_data: 'Pokaż dane',
    h_copy: 'Kopiuj', h_copied: 'Skopiowano: {v}', h_copy_err: 'Nie udało się skopiować',
    h_lim_good: 'dobrze {op} {v}', h_lim_bad: 'źle {op} {v}', h_value: 'wartość {v}',
    h_lim_cost: 'ocena wg kosztu: dobrze < {m} · drobne < {g} · źle > {b} zużycia',
    h_rule: 'Jak liczony koszt: {v}',
    h_lim_ratio: 'Kosztu tego obszaru nie da się policzyć, więc status wynika z samej wartości (najwyżej „drobne”).',
    h_session: 'sesja {v}', h_view_tool: '{v}: {t}'
  });
  Object.assign(D.i18n.en, {
    pn_pct: 'The percent is the share of all usage (weighted tokens) {scope} that went on this habit above its norm, i.e. how much could be saved. Below {a}% good, {a}–{b}% minor, {b}–{c}% needs work, above {c}% bad.',
    pn_scope_range: 'in this range', pn_scope_sess: 'in this session (or the selected part)', pn_scope_week: 'in that week',
    h_score: 'Overall score', h_score_hint: 'Score = 100 · e^(−S/25), where S is the sum of the rated areas’ costs in % of usage. Each 1 pp of loss takes about 4% off the score. The score never reaches zero. When the cost of any area grows, the score always drops, never rises. Example: a sum of 22% → about 41. Areas without data do not count. Neither do areas below their minimum sample (e.g. fewer than 3 conversations in the range). The card of each area says how much is needed. The costs of the cards partly overlap, so S is a measure for comparisons, not the exact amount lost. The rating thresholds are heuristics tuned on the author’s data, not a measurement.',
    h_score_na: 'Too little data to compute the score in this period.',
    h_band_good: 'good habits', h_band_warn: 'room to improve', h_band_bad: 'a lot to gain',
    h_areas: '{n} of {m} {m|area|areas} rated', h_first: 'Do first',
    h_first_hint: 'The three areas where changing a habit saves the most. The costs of the cards partly overlap, so do not add them up.',
    h_first_none: 'Nothing urgent: no area is rated “bad”, “needs work” or “minor”.',
    h_saving: '≈ {v} weighted · {p} of usage', h_goto: 'Show the card',
    h_good: 'You are doing well', h_good_hint: 'These habits already save tokens. Keep them.',
    h_good_none: 'No area is rated “good” yet. Start with “Do first”.',
    h_group_bad: 'Bad', h_group_warn: 'Needs work', h_group_minor: 'Minor', h_group_good: 'Good', h_group_na: 'Not rated',
    h_cost: 'Cost', h_cost_none: 'cannot be counted', h_cost_v: '{v} weighted · {p} of usage',
    h_why: 'Why it matters', h_seen: 'What the data shows', h_do: 'What to do', h_data: 'Show the data',
    h_copy: 'Copy', h_copied: 'Copied: {v}', h_copy_err: 'Could not copy',
    h_lim_good: 'good {op} {v}', h_lim_bad: 'bad {op} {v}', h_value: 'value {v}',
    h_lim_cost: 'rated by cost: good < {m} · minor < {g} · bad > {b} of usage',
    h_rule: 'How the cost is counted: {v}',
    h_lim_ratio: 'The cost of this area cannot be counted, so the status comes from the value alone (at most “minor”).',
    h_session: 'session {v}', h_view_tool: '{v}: {t}'
  });

  var GROUPS = ['bad', 'warn', 'minor', 'good', 'na'];

  function scoreBand(s) { return s >= 75 ? 'good' : s >= 40 ? 'warn' : 'bad'; }

  function metricText(v, unit) {
    if (v == null) return '—';
    if (unit === '%') return fmt.num(v, 1) + '%';
    if (unit === 'tokens') return tok(v);
    return fmt.int(v);
  }

  /* one muted note explaining the habit percentages; limits come from the API (thresholds), else the defaults */
  function pctNote(list, scopeKey) {
    var th = null;
    (list || []).forEach(function (x) { if (!th && x && x.thresholds && x.thresholds.rating === 'cost') th = x.thresholds; });
    th = th || { minor: 0.1, good: 2, bad: 5 };
    var n = function (v) { return String(+(+v).toFixed(1)).replace('.', D.lang === 'en' ? '.' : ','); };
    return D.hint(t('pn_pct', { scope: t(scopeKey), a: n(th.minor), b: n(th.good), c: n(th.bad) }), 'pct-note');
  }

  function copyText(s) {
    if (navigator.clipboard && window.isSecureContext) return navigator.clipboard.writeText(s);
    return new Promise(function (ok, fail) {
      var ta = h('textarea', { readonly: true, style: 'position:fixed;opacity:0' });
      ta.value = s;
      document.body.appendChild(ta);
      ta.select();
      var done = false;
      try { done = document.execCommand('copy'); } catch (e) { done = false; }
      document.body.removeChild(ta);
      if (done) ok(); else fail();
    });
  }

  function codeChip(s) {
    var btn = h('button.copy', { type: 'button', title: t('h_copy'), 'aria-label': t('h_copy') + ': ' + s,
      html: D.icon('copy'), onclick: function () {
        copyText(s).then(function () {
          btn.innerHTML = D.icon('check'); btn.classList.add('ok');
          setTimeout(function () { btn.innerHTML = D.icon('copy'); btn.classList.remove('ok'); }, 1500);
          D.toast(t('h_copied', { v: s }));
        }, function () { D.toast(t('h_copy_err')); });
      } });
    return h('span.cmd', [h('code', s), btn]);
  }

  /* an action text with its commands (/compact, `head -n`, claude-token-report --x) as copyable code */
  var CMD_RE = /`([^`]+)`|(^|[\s(„“"'])(\/[a-z][a-z-]*)(?=$|[\s),.;:”"'])|(claude-token-report(?: --?[a-z][\w-]*)+)/g;
  function richText(s) {
    var out = [], last = 0, m;
    CMD_RE.lastIndex = 0;
    while ((m = CMD_RE.exec(s))) {
      var start = m.index + (m[2] ? m[2].length : 0), cmd = m[1] || m[3] || m[4];
      if (start > last) out.push(s.slice(last, start));
      out.push(codeChip(cmd));
      last = m.index + m[0].length;
    }
    if (last < s.length) out.push(s.slice(last));
    return out;
  }

  /* the metric on a bar with the good / needs work / bad zones */
  function meter(hb) {
    var th = hb.thresholds || {}, v = hb.metric.value, unit = hb.metric.unit;
    var g = th.good, b = th.bad, up = !!th.higher_is_better;
    var lims = [], shown = metricText(v, unit), note = null;
    if (th.rating === 'cost') {
      // the headline is the cost as % of usage, rated by the same limits
      lims.push(t('h_lim_cost', { m: metricText(th.minor, unit), g: metricText(g, unit), b: metricText(b, unit) }));
    } else {
      // no cost: only the note on how the status is set (a "good ≤ 0" limit reads oddly)
      if (b != null) {
        if (g != null) lims.push(t('h_lim_good', { op: up ? '≥' : '≤', v: metricText(g, unit) }));
        lims.push(t('h_lim_bad', { op: up ? '<' : '>', v: metricText(b, unit) }));
      }
      if (hb.status !== 'na') note = t('h_lim_ratio');
    }
    var head = h('div.hm-head', [h('span.hm-val', shown), h('span.hm-lim', lims.join(' · '))]);
    var foot = note ? h('div.hm-scale-note.muted', { style: 'font-size:.8em' }, note) : null;
    if (g == null || b == null || g === b) return h('div.hmeter', [head, foot]);
    var lo = Math.min(g, b), hi = Math.max(g, b);
    var max = unit === '%' && up ? 100 : Math.max(hi * 1.5, v != null ? v * 1.08 : 0);
    if (unit === '%') max = Math.max(Math.min(max, 100), hi * 1.1);
    function at(x) { return Math.max(0, Math.min(100, 100 * x / max)); }
    var mn = th.rating === 'cost' && th.minor != null && th.minor < lo ? th.minor : null;
    var zones = up ? [['bad', 0, lo], ['warn', lo, hi], ['good', hi, max]]
      : mn != null ? [['good', 0, mn], ['minor', mn, lo], ['warn', lo, hi], ['bad', hi, max]]
      : [['good', 0, lo], ['warn', lo, hi], ['bad', hi, max]];
    var bar = h('div.hm-bar', { role: 'img', 'aria-label': (v == null ? t('st_na') : t('h_value', { v: metricText(v, unit) })) +
      '; ' + lims.join('; ') });
    zones.forEach(function (z, i) {
      bar.appendChild(h('span.hz.hz-' + z[0] + (i === zones.length - 1 ? '.hz-last' : ''), { style: 'left:' + at(z[1]) + '%;width:' + (at(z[2]) - at(z[1])) + '%' }));
    });
    (mn != null ? [mn, lo, hi] : [lo, hi]).forEach(function (x) { bar.appendChild(h('span.hm-tick', { style: 'left:' + at(x) + '%' })); });
    if (v != null) bar.appendChild(h('span.hm-mark.hm-' + hb.status, { style: 'left:' + at(v) + '%' }));
    var scale = h('div.hm-scale', [h('span', { style: 'left:' + at(lo) + '%' }, metricText(lo, unit)),
      h('span', { style: 'left:' + at(hi) + '%' }, metricText(hi, unit))]);
    return h('div.hmeter', [head, bar, scale, foot]);
  }

  function evidenceLinks(list) {
    if (!list || !list.length) return null;
    var links = list.map(function (e) {
      if (e.session) return h('a.ev', { href: sessionHref(e.session) }, t('h_session', { v: String(e.session).slice(0, 8) }));
      var extra = {};
      Object.keys(e).forEach(function (k) { if (k !== 'view') extra[k] = e[k]; });
      var label = t('v_' + e.view);
      if (extra.tool) label = t('h_view_tool', { v: label, t: extra.tool });
      return h('a.ev', { href: D.link(e.view, { extra: extra }) }, label + ' →');
    });
    return h('div.hc-ev', [h('span.hc-lbl', t('h_data'))].concat(links));
  }

  function costText(hb) {
    // "cannot be counted" only where there is no cost rule; a counted cost of 0 is shown as 0
    if (!hb.cost_weighted && (hb.thresholds || {}).rating !== 'cost') return t('h_cost_none');
    return t('h_cost_v', { v: tok(hb.cost_weighted), p: fmt.pct(hb.cost_pct) });
  }

  /* the area's own ratio under the cost headline, e.g. "92% nieużywanych skilli" */
  function detailLine(hb) {
    var d = hb.detail;
    if (!d || d.value == null) return null;
    return h('div.muted.hc-detail', { style: 'font-size:.85em' }, metricText(d.value, d.unit) + ' ' + d.label);
  }

  function habitCard(hb) {
    return h('article.hcard.hc-' + hb.status, { id: 'habit-' + hb.key }, [
      h('div.hc-head', [h('h3', hb.title), D.status(hb.status, hb.status_name)]),
      hb.conclusion ? h('p.hc-concl', hb.conclusion) : null,
      meter(hb),
      detailLine(hb),
      h('div.hc-cost', [h('span.hc-lbl', t('h_cost')), h('span', costText(hb))]),
      hb.cost_rule ? h('div.muted', { style: 'font-size:.85em' }, t('h_rule', { v: hb.cost_rule })) : null,
      h('div.hc-sec', [h('div.hc-lbl', t('h_seen')), h('p', hb.verdict)]),
      hb.actions.length ? h('div.hc-sec', [h('div.hc-lbl', t('h_do')),
        h('ul.hc-do', hb.actions.map(function (a) { return h('li', richText(a)); }))]) : null,
      h('details.hc-why', [h('summary', t('h_why')), h('p', hb.why)]),
      evidenceLinks(hb.evidence)
    ]);
  }

  function goCard(key) {
    var el = document.getElementById('habit-' + key);
    if (!el) return;
    el.scrollIntoView({ behavior: 'smooth', block: 'start' });
    el.classList.remove('flash'); void el.offsetWidth; el.classList.add('flash');
  }

  /* the weekly score needs weeks: on the 7 day period (and without a chart selection) it uses the whole history */
  function weeklyFilters(ctx) {
    if (ctx.route.p !== '7d' || ctx.zoom) return ctx.filters;
    var f = Object.assign({}, ctx.filters);
    delete f.from; delete f.to;
    return f;
  }

  /* what the weekly score leaves out (the areas skipped by /api/trends), appended to a hint */
  function skipHint(tr) {
    var sk = (tr && tr.skipped) || [];
    return sk.length ? ' ' + t('sc_skip', { v: sk.map(function (x) { return x.title; }).join(', ') }) : '';
  }

  /* the weekly overall score of /api/trends, loaded after the card: a cold trend takes seconds */
  function scoreOverTime(filters) {
    var p = D.panel(t('ot_score'), { hint: t('ot_score_hint') });
    p.classList.add('ot');
    var el = h('div.ot-chart', muted(t('ot_loading')));
    p.appendChild(el);
    D.api('trends', filters).then(function (tr) {
      if (!p.isConnected) return; // the view changed meanwhile
      el.textContent = '';
      var ph = p.querySelector('p.hint');
      if (ph) p.replaceChild(D.hint(t('ot_score_hint') + skipHint(tr)), ph);
      var weeks = tr.weeks || [];
      if (!weeks.some(function (w) { return w.score != null; })) { el.appendChild(muted(t('ot_empty'))); return; }
      var chart = box();
      el.appendChild(chart);
      Charts.line(chart, { labels: weeks.map(function (w) { return fmt.date(w.start); }),
        series: [{ name: t('ot_score_s'), values: weeks.map(function (w) { return w.score; }) }] },
        Object.assign({ yMax: 100, height: 190, area: true, fmt: function (v) { return Math.round(v) + ''; }, aria: t('ot_score'),
          title: function (i) { return t('tr_week', { v: weeks[i].key }) + ' · ' + fmt.date(weeks[i].start) + ' – ' + fmt.date(weeks[i].end); },
          refLine: { value: 75, label: t('tr_good_from', { v: 75 }) },
          bands: [{ from: 0, to: 40, color: 'var(--bad)' }, { from: 40, to: 75, color: 'var(--warn)' },
            { from: 75, to: 100, color: 'var(--good)' }] }, rangeOpts(weeks.map(function (w) { return w.start; }), 'week')));
      el.appendChild(h('a.more', { href: D.link('trend') }, t('ot_more')));
    }).catch(function (e) {
      if (p.isConnected) { el.textContent = ''; el.appendChild(muted(e && e.message ? e.message : String(e))); }
    });
    return p;
  }

  D.view('habits', {
    endpoints: ['habits'],
    render: function (root, data, ctx) {
      var hb = data.habits, list = hb.habits;
      var counts = {};
      hb.statuses.forEach(function (s) { counts[s.key] = s.count; });
      var rated = list.filter(function (x) { return x.status !== 'na'; }).length;

      // header: score gauge, status counts, do first
      var gauge = box();
      var scorePanel = D.panel(t('h_score'), { hint: t('h_score_hint') });
      scorePanel.classList.add('h-score');
      scorePanel.appendChild(pctNote(list, 'pn_scope_range'));
      // a small sample: the areas below their minimum (MIN_SAMPLE) are "na" and say so on their card
      var chips = h('div.h-counts', GROUPS.filter(function (s) { return s !== 'na' || counts.na; }).map(function (s) {
        return h('span.h-count', [D.status(s), h('b', fmt.int(counts[s] || 0))]);
      }));
      scorePanel.appendChild(h('div.h-gauge', [gauge, h('div', [
        hb.score == null ? muted(t('h_score_na'))
          : h('div.h-band.st-' + scoreBand(hb.score), t('h_band_' + scoreBand(hb.score))),
        h('div.muted', t('h_areas', { n: fmt.int(rated), m: fmt.int(list.length) })), chips])]));

      var first = D.panel(t('h_first'), { hint: t('h_first_hint') });
      first.classList.add('h-first');
      if (!hb.do_first.length) first.appendChild(h('div.sig-ok', [D.status(hb.score == null ? 'na' : 'good'),
        h('span', hb.score == null ? t('o_sig_na') : t('h_first_none'))]));
      else first.appendChild(h('ol.h-steps', hb.do_first.map(function (s, i) {
        return h('li', [h('span.h-no', String(i + 1)), h('div', [
          h('div.sig-head', [h('button.linkish', { type: 'button', title: t('h_goto'),
            onclick: function () { goCard(s.key); } }, s.title), D.status(s.status)]),
          s.action ? h('p', richText(s.action)) : null,
          h('div.h-save', t('h_saving', { v: tok(s.cost_weighted), p: fmt.pct(s.cost_pct) }))])]);
      })));
      root.appendChild(h('div.h-top', [scorePanel, first]));
      if (hb.score != null) {
        Charts.donut(gauge, [{ label: t('h_score'), value: Math.max(hb.score, 0.5), color: 'var(--' + scoreBand(hb.score) + ')' }],
          { total: 100, size: 128, thickness: 13, legend: false, aria: t('h_score') + ': ' + hb.score + '/100',
            center: { value: String(hb.score), label: '/ 100' }, fmt: function () { return hb.score + '/100'; } });
      }

      // what goes well
      var goods = list.filter(function (x) { return x.status === 'good'; });
      var good = D.panel(t('h_good'), { hint: goods.length ? t('h_good_hint') : null });
      good.classList.add('h-good');
      if (!goods.length) good.appendChild(muted(t('h_good_none')));
      else good.appendChild(h('ul.h-goods', goods.map(function (x) {
        return h('li', [h('span.h-gicon', { html: D.icon('good') }), h('div', [
          h('button.linkish', { type: 'button', title: t('h_goto'), onclick: function () { goCard(x.key); } }, x.title),
          h('span.h-gval', metricText(x.metric.value, x.metric.unit)), h('p', x.verdict)])]);
      })));

      var stack = h('div.stack', [scoreOverTime(weeklyFilters(ctx)), good]);
      GROUPS.forEach(function (st) {
        var items = list.filter(function (x) { return x.status === st; })
          .sort(function (a, b) { return b.cost_weighted - a.cost_weighted; });
        if (!items.length) return;
        stack.appendChild(h('section.h-group', [
          h('h2.h-gtitle', [D.status(st, t('h_group_' + st)), h('span.muted', '(' + items.length + ')')]),
          h('div.hcards', items.map(habitCard))]));
      });
      root.appendChild(stack);
    }
  });

  // ------------------------------------------------------------------ Sessions and one session

  Object.assign(D.i18n.pl, {
    sl_count: '{n} {n|sesja|sesje|sesji} w tym okresie', sl_found: 'Pasujące do „{q}”: {n}',
    sl_search: 'Szukaj po temacie albo id sesji', sl_search_priv: 'Szukaj po id sesji (tematy są ukryte)',
    sl_none: 'Żadna sesja nie pasuje do wyszukiwania.', sl_out: 'Strona poza zakresem listy.', sl_last: 'Ostatnia strona', sl_prev: 'Poprzednie', sl_next: 'Następne',
    sl_page: '{a}–{b} z {n}', sl_hint: 'Kliknij sesję, żeby zobaczyć jej oś czasu: każde wywołanie, kontekst, przebudowy cache i narzędzia.',
    col_start: 'start', col_dur: 'rozpiętość', col_dur_t: 'rozpiętość: od pierwszego do ostatniego wywołania w zakresie, razem z przerwami', col_active: 'aktywnie', col_active_t: 'czas aktywny: suma przerw krótszych niż 5 min między kolejnymi wywołaniami', sl_cont: 'kontynuacja', sl_cont_t: 'sesja zaczęła się przed początkiem zakresu, a liczby w wierszu dotyczą tylko zakresu', col_sub: 'subag.', col_maxctx: 'maks. kontekst', col_cmp: 'kompakt.',
    col_rb: 'przebudowy', col_prompts: 'prośby', col_weighted2: 'ważone',
    s_back: 'Wszystkie sesje', s_untitled: 'Sesja bez tematu', s_branch: 'gałąź {v}',
    s_w_sub: '{v} na wywołanie', s_ctx: 'Maks. kontekst', s_ctx_sub: '{n} {n|wywołanie|wywołania|wywołań} ≥ {v}',
    s_req: 'Prośby', s_req_sub: '{n} {n|powiadomienie|powiadomienia|powiadomień}', s_cmp: 'Kompaktowania', s_rb: 'Przebudowy cache',
    s_rb_sub: 'nadmiar {v} ważonych · {p} · zapisano od nowa {r} surowych', s_rb_none: 'cache nie wygasł', s_sub: 'Subagenci',
    s_sub_sub: '{p} zużycia', s_dur: 'Rozpiętość', s_dur_sub: 'pierwsze → ostatnie wywołanie', s_active: 'Czas aktywny', s_active_sub: 'bez przerw od 5 min',
    s_tl: 'Oś czasu sesji', s_tl_hint: 'Oś pozioma to kolejne wywołania modelu, a nie równy czas. Przerwy są ściśnięte do pionowej kreski z podpisem długości. Górny wykres pokazuje, ile tekstu model czyta przy każdym wywołaniu, a dolny, ile to wywołanie kosztowało. Znaczniki opisuje legenda pod wykresem. Przeciągnij myszą po wykresie, żeby zawęzić do tego fragmentu cały ekran sesji (karty, najdroższe wywołania, narzędzia, pliki, prośby). Dwuklik albo „Pokaż całą sesję” wraca do całej sesji.',
    s_t_top: 'Kontekst: ile model czyta w wywołaniu', s_t_bot: 'Koszt wywołania (tokeny ważone)', s_thr: 'długa rozmowa',
    s_l_ctx: 'Twoja rozmowa', s_n_ctx: 'niebieska linia u góry: ile model czyta w głównej rozmowie. Rośnie z każdą wymianą, spada po kompaktowaniu.',
    s_l_sub: 'subagent', s_n_sub: 'pomarańczowe kropki u góry: każdy „ząbek” to osobny subagent, który startuje z małym kontekstem i rośnie, aż skończy pracę.',
    s_l_thr: 'długa rozmowa', s_n_thr: 'żółta kreska przerywana: powyżej niej każde wywołanie czyta dużo, więc to dobry moment na /compact albo nową sesję.',
    s_l_w: 'koszt wywołania', s_n_w: 'słupek na dolnym wykresie. Kolory to rodzaje tokenów (szczegóły po najechaniu):',
    s_n_w1: 'słupek na dolnym wykresie. Przy tak wielu wywołaniach jeden kolor: niebieski to Twoja rozmowa, pomarańczowy to subagent. Powiększ fragment, żeby zobaczyć rodzaje tokenów.',
    s_l_rb: 'przebudowa cache', s_n_rb: 'czerwona kropka u góry i czerwony słupek ze strzałką na dole: cache wygasł (zwykle po przerwie dłuższej niż czas życia cache) i cały kontekst został zapisany od nowa. To drogie wywołanie.',
    s_l_pr: 'prośba (pełny trójkąt)', s_n_pr: 'wiadomość wpisana przez Ciebie. Od niej zaczyna się kolejna porcja pracy modelu.',
    s_l_nt: 'powiadomienie (pusty trójkąt)', s_n_nt: 'bez Twojej wiadomości: zadanie w tle (subagent albo polecenie w tle) skończyło się i samo uruchomiło model.',
    s_l_cmpc: 'kompaktowanie po przerwie', s_n_cmpc: 'pomarańczowa kreska z kwadratem: /compact po wygaśnięciu cache, więc zapłaciłeś za całą rozmowę od nowa.',
    s_cmp_h: 'Kompaktowania a cache', s_cmp_hint: 'Czy /compact był zrobiony w dobrym momencie. Przed przerwą cache jeszcze żył, więc kosztował co najmniej 10 razy mniej. Po przerwie cache już wygasł i za całą rozmowę trzeba było zapłacić od nowa. „Drożej” to szacunek, ile więcej to kosztowało niż przed przerwą, w tokenach ważonych. Tego wywołania nie ma w transkrypcie, więc nie wliczamy go do sum ani do oceny nawyków.',
    s_cmp_warm: 'w dobrym momencie (cache żył)', s_cmp_cold: 'po przerwie, cache wygasł: ok. {v} drożej', s_cmp_unk: 'nie da się ocenić (brak wcześniejszego wywołania)',
    s_cmp_gap: 'przerwa {v}', s_cmp_auto: 'automatyczne', s_cmp_manual: 'ręczne', s_cmp_sub: 'subagent',
    c_cmp: 'Kompaktowania a cache', c_cmp_sub: 'przed przerwą: {w} · po przerwie: {c}', c_cmp_extra: '/compact po przerwie kosztował ok. {v} tokenów ważonych więcej. Najlepiej robić go przed przerwą.',
    s_l_cmp: 'kompaktowanie', s_n_cmp: 'fioletowa kreska z kwadratem: rozmowa została streszczona (/compact albo automatycznie), więc kontekst spada.',
    s_l_gap: 'przerwa', s_n_gap: 'szara kreska przerywana: co najmniej 5 min bez wywołań. Podpis to długość przerwy. Jest pogrubiony, gdy przerwa trwała ponad godzinę.',
    s_tt_ctx: 'kontekst', s_tt_sub: 'subagent', s_tt_rb: 'przebudowa cache', s_tt_rb_v: '{c}, przerwa {g} min',
    s_tt_tool: 'narzędzie', s_tt_effort: 'effort',
    s_top: 'Najdroższe wywołania', s_top_hint: 'Dziesięć wywołań, które kosztowały najwięcej (wg tokenów ważonych).',
    col_no: '#', col_where2: 'gdzie', col_tools: 'narzędzia', col_rb1: 'przebudowa', main: 'główna',
    s_tools: 'Narzędzia w tej sesji', s_tools_hint: 'Koszt wyników to zapis wyniku do kontekstu i jego ponowne czytanie w kolejnych wywołaniach.',
    s_big: 'Największe wyniki narzędzi', s_hints: 'Wnioski dla tej sesji',
    s_hints_hint: 'Karta nawyków policzona tylko dla tej sesji.', s_hints_few: 'Brak danych do oceny w tym zakresie.', s_hints_uncertain: 'Mało wywołań ({n}, pewna ocena od {m}): oceny są orientacyjne, bo jedno zdarzenie (np. przebudowa cache) waży tu dużo.',
    s_hints_ok: 'Każdy oceniony obszar tej sesji jest „dobrze”.',
    s_models: 'Modele', s_agents: 'Subagenci', s_files: 'Pliki', s_files_more: 'pokazano {a} z {b}',
    s_search: 'Najczęstsze wyszukiwania (Grep/Glob)', s_skills: 'Skille', s_prompts: 'Prośby',
    s_prompts_priv: '{n} {n|prośba|prośby|próśb}: treść ukryta w trybie prywatnym.', s_notif: 'powiadomienie', s_command: 'polecenie',
    s_effort: 'Effort', s_ultra: 'Ultracode', s_fast: 'Tryb fast', s_info: 'O sesji',
    col_subcalls: 'w tym subag.', col_input: 'wejście', col_cread: 'odczyt cache', col_cwrite: 'zapis cache',
    col_output: 'wyjście', col_task: 'zadanie', col_reads: 'odczyty', col_edits: 'zmiany', col_file: 'plik',
    col_id: 'id', s_none: 'brak', s_nf: 'Nie znaleziono sesji'
  });
  Object.assign(D.i18n.en, {
    sl_count: '{n} {n|session|sessions} in this period', sl_found: 'Matching “{q}”: {n}',
    sl_search: 'Search by topic or session id', sl_search_priv: 'Search by session id (topics are hidden)',
    sl_none: 'No session matches the search.', sl_out: 'The page is past the end of the list.', sl_last: 'Last page', sl_prev: 'Previous', sl_next: 'Next',
    sl_page: '{a}–{b} of {n}', sl_hint: 'Click a session to see its timeline: every call, the context, cache rewrites and tools.',
    col_start: 'start', col_dur: 'span', col_dur_t: 'span: from the first to the last call in the range, pauses included', col_active: 'active', col_active_t: 'active time: the sum of the gaps shorter than 5 min between consecutive calls', sl_cont: 'continued', sl_cont_t: 'the session began before the start of the range, and the numbers in the row cover the range only', col_sub: 'sub', col_maxctx: 'max context', col_cmp: 'compact.',
    col_rb: 'rewrites', col_prompts: 'prompts', col_weighted2: 'weighted',
    s_back: 'All sessions', s_untitled: 'Session without a topic', s_branch: 'branch {v}',
    s_w_sub: '{v} per call', s_ctx: 'Max context', s_ctx_sub: '{n} {n|call|calls} ≥ {v}',
    s_req: 'Prompts', s_req_sub: '{n} {n|notification|notifications}', s_cmp: 'Compactions', s_rb: 'Cache rewrites',
    s_rb_sub: 'extra {v} weighted · {p} · {r} raw written again', s_rb_none: 'the cache never expired', s_sub: 'Subagents',
    s_sub_sub: '{p} of usage', s_dur: 'Span', s_dur_sub: 'first → last call', s_active: 'Active time', s_active_sub: 'pauses of 5 min or more left out',
    s_tl: 'Session timeline', s_tl_hint: 'The horizontal axis is the model calls in order, not even time. Pauses are squeezed into a vertical line labelled with their length. The top chart shows how much text the model reads on each call, and the bottom one shows what that call cost. The legend under the chart explains every mark. Drag across the chart with the mouse to narrow the whole session screen (cards, costliest calls, tools, files, prompts) to that part. A double-click or “Show the whole session” goes back to the whole session.',
    s_t_top: 'Context: what the model reads per call', s_t_bot: 'Call cost (weighted tokens)', s_thr: 'long conversation',
    s_l_ctx: 'your conversation', s_n_ctx: 'blue line at the top: how much the model reads in the main conversation. It grows with every exchange and drops after a compaction.',
    s_l_sub: 'subagent', s_n_sub: 'orange dots at the top: each “tooth” is a separate subagent, which starts with a small context and grows until it finishes.',
    s_l_thr: 'long conversation', s_n_thr: 'yellow dashed line: above it every call reads a lot, so it is a good moment for /compact or a new session.',
    s_l_w: 'call cost', s_n_w: 'a bar on the bottom chart. The colours are the token types (hover for details):',
    s_n_w1: 'a bar on the bottom chart. With this many calls it has one colour: blue is your conversation, orange a subagent. Zoom into a part to see the token types.',
    s_l_rb: 'cache rewrite', s_n_rb: 'red dot at the top and red bar with an arrow at the bottom: the cache expired (usually after a pause longer than the cache lifetime) and the whole context was written again. An expensive call.',
    s_l_pr: 'prompt (filled triangle)', s_n_pr: 'a message you typed. The next stretch of the model’s work starts from it.',
    s_l_nt: 'notification (hollow triangle)', s_n_nt: 'no message from you: a background job (a subagent or a background command) finished and woke the model by itself.',
    s_l_cmpc: 'compaction after a break', s_n_cmpc: 'orange line with a square: /compact after the cache expired, so you paid for the whole conversation again.',
    s_cmp_h: 'Compactions and the cache', s_cmp_hint: 'Whether /compact ran at a good moment. Before a break the cache was still alive, so it cost at least ten times less. After a break the cache had expired and the whole conversation had to be paid for again. “More” estimates how much extra that cost compared with compacting before the break, in weighted tokens. This call is not in the transcript, so it is left out of the totals and the habit rating.',
    s_cmp_warm: 'good timing (cache alive)', s_cmp_cold: 'after a break, cache expired: about {v} more', s_cmp_unk: 'cannot be rated (no earlier call)',
    s_cmp_gap: 'pause {v}', s_cmp_auto: 'automatic', s_cmp_manual: 'manual', s_cmp_sub: 'subagent',
    c_cmp: 'Compactions and the cache', c_cmp_sub: 'before a break: {w} · after a break: {c}', c_cmp_extra: '/compact after a break cost about {v} weighted tokens more. It is best done before the break.',
    s_l_cmp: 'compaction', s_n_cmp: 'purple line with a square: the conversation was summarised (/compact or automatically), so the context drops.',
    s_l_gap: 'pause', s_n_gap: 'grey dashed line: at least 5 min without calls. The label is the pause length. It is bold when the pause lasted over an hour.',
    s_tt_ctx: 'context', s_tt_sub: 'subagent', s_tt_rb: 'cache rewrite', s_tt_rb_v: '{c}, pause {g} min',
    s_tt_tool: 'tool', s_tt_effort: 'effort',
    s_top: 'Costliest calls', s_top_hint: 'The ten calls that cost the most (by weighted tokens).',
    col_no: '#', col_where2: 'where', col_tools: 'tools', col_rb1: 'rewrite', main: 'main',
    s_tools: 'Tools in this session', s_tools_hint: 'Result cost is writing the result into the context and re-reading it in the later calls.',
    s_big: 'Largest tool results', s_hints: 'Takeaways for this session',
    s_hints_hint: 'The habit card computed for this session only.', s_hints_few: 'No data to rate in this range.', s_hints_uncertain: 'Few calls ({n}, reliable from {m}): the ratings are indicative, because a single event (e.g. a cache rewrite) weighs a lot here.',
    s_hints_ok: 'Every rated area of this session is “good”.',
    s_models: 'Models', s_agents: 'Subagents', s_files: 'Files', s_files_more: 'showing {a} of {b}',
    s_search: 'Most frequent searches (Grep/Glob)', s_skills: 'Skills', s_prompts: 'Prompts',
    s_prompts_priv: '{n} {n|prompt|prompts}: text hidden in private mode.', s_notif: 'notification', s_command: 'command',
    s_effort: 'Effort', s_ultra: 'Ultracode', s_fast: 'Fast mode', s_info: 'About the session',
    col_subcalls: 'of it sub', col_input: 'input', col_cread: 'cache read', col_cwrite: 'cache write',
    col_output: 'output', col_task: 'task', col_reads: 'reads', col_edits: 'edits', col_file: 'file',
    col_id: 'id', s_none: 'none', s_nf: 'Session not found'
  });

  var GAP_MIN = 5; // a pause marked on the timeline, in minutes
  var PAGE = 50;

  function fmtDur(min) {
    min = Math.round(+min || 0);
    if (min < 60) return min + ' min';
    return Math.floor(min / 60) + ' h ' + String(min % 60).padStart(2, '0') + ' min';
  }
  function fmtSec(iso) {
    var d = new Date(iso);
    return isNaN(d) ? '—' : d.toLocaleString(D.lang, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', second: '2-digit' });
  }

  /* a table sorted and paged by the server: clicking a header changes the route */
  function serverTable(cols, rows, sort, dir, onSort, onRow) {
    var tbl = h('table.tbl'), hr = h('tr'), tbody = h('tbody');
    cols.forEach(function (c) {
      var th = D.headCell(c, function () {
        onSort(c.key, sort === c.key ? (dir === 'desc' ? 'asc' : 'desc') : (c.num || c.key === 'start' ? 'desc' : 'asc'));
      });
      if (sort === c.key) th.setAttribute('aria-sort', dir === 'desc' ? 'descending' : 'ascending');
      hr.appendChild(th);
    });
    rows.forEach(function (row) {
      var tr = h('tr.click', { tabindex: '0' });
      cols.forEach(function (c) {
        var out = c.fmt ? c.fmt(row[c.key], row) : row[c.key];
        var td = h('td' + (c.num ? '.n' : '') + (c.cls ? '.' + c.cls : ''), out == null ? '' : out);
        if (c.cls && c.cls.indexOf('t') >= 0 && typeof out === 'string') td.title = out;
        tr.appendChild(td);
      });
      tr.addEventListener('click', function () { onRow(row); });
      tr.addEventListener('keydown', function (e) { if (e.key === 'Enter') onRow(row); });
      tbody.appendChild(tr);
    });
    tbl.appendChild(h('thead', hr)); tbl.appendChild(tbody);
    return D.tableBox(tbl, 'sl-tbl');
  }

  /* one dot per session: weighted/raw ratio (x) against weighted tokens per prompt (y). A session
     without prompts has nothing to divide by and is left out (counted in the hint). */
  function sessionScatter(points) {
    var all = points || [];
    var pts = all.filter(function (r) { return r[4] > 0 && r[3] > 0 && r[2] > 0; }).map(function (r) {
      var perPrompt = r[2] / r[4], title = r[5] ? (r[5].length > 70 ? r[5].slice(0, 69) + '…' : r[5]) : ('#' + String(r[0]).slice(0, 8));
      return { id: r[0], x: r[3], y: perPrompt, size: r[2], tip: { title: title, rows: [
        { label: t('col_start'), value: fmt.date(r[1], { day: 'numeric', month: 'short', year: 'numeric' }) },
        { label: t('col_weighted2'), value: tok(r[2]) },
        { label: t('col_raw'), value: tok(r[2] / r[3]) },
        { label: t('col_ratio'), value: fmt.pct(r[3] * 100, 1) },
        { label: t('sc_per'), value: tok(perPrompt) },
        { label: t('sc_prompts'), value: fmt.int(r[4]) }] } };
    });
    var p = D.panel(t('sc_title'), { hint: t('sc_hint', { n: fmt.int(all.length - pts.length) }) });
    p.classList.add('sc-panel');
    if (!pts.length) { p.appendChild(muted(t('sc_none'))); return p; }
    var el = box();
    p.appendChild(el);
    p._draw = function () {
      Charts.scatter(el, pts, { log: true, xFmt: function (v) { return fmt.pct(v * 100, 0); }, yFmt: tok,
        xTitle: t('sc_x'), yTitle: t('sc_y'), medianLabel: t('sc_median'), aria: t('sc_aria'),
        quadrants: { bl: t('sc_q_bl'), tl: t('sc_q_tl'), br: t('sc_q_br'), tr: t('sc_q_tr') },
        onClick: function (pt) { location.hash = sessionHref(pt.id); } });
    };
    return p;
  }

  var search = { pending: false, value: '', timer: null };
  var medMode = 'w'; // the chosen measure of the median chart; kept while the filters change

  /* median per session: a switch (weighted / raw / ratio) above the chart; it only redraws */
  function medianChart(ss) {
    var modes = [
      { key: 'w', label: 'ot_med_w', title: 'ot_med', field: 'median_weighted', opts: { raw: ss && ss.median_raw } },
      { key: 'r', label: 'ot_med_r', title: 'ot_med_raw', field: 'median_raw', opts: {} },
      { key: 'q', label: 'ot_med_q', title: 'ot_med_ratio', field: 'median_ratio', opts: { fmt: function (v) { return fmt.pct(v, 1); } } }
    ];
    return function (el, axis) {
      var head = el.parentNode.firstChild, name = h('span'), chart = h('div'), seg = h('div.seg', { role: 'group', 'aria-label': t('ot_med_mode') });
      function draw() {
        var m = modes.filter(function (x) { return x.key === medMode; })[0];
        Array.prototype.forEach.call(seg.children, function (b) { b.setAttribute('aria-pressed', b.getAttribute('data-m') === medMode ? 'true' : 'false'); });
        var v = ss && ss[m.field];
        if (m.key === 'q' && v) v = v.map(function (x) { return x == null ? null : x * 100; });
        chart.textContent = '';
        otLine(v, t('ot_med_s'), Object.assign({ area: true, color: 'var(--s3)' }, m.opts))(chart, axis);
        name.textContent = t(m.title);
      }
      modes.forEach(function (m) {
        seg.appendChild(h('button', { type: 'button', 'data-m': m.key, onclick: function () { medMode = m.key; draw(); } }, t(m.label)));
      });
      head.textContent = '';
      [name, qTip(t('ot_med_hint')), seg].forEach(function (x) { head.appendChild(x); });
      el.appendChild(chart);
      draw();
    };
  }

  function setExtra(changes) {
    var extra = Object.assign({}, D.route.extra, changes);
    Object.keys(extra).forEach(function (k) { if (extra[k] == null || extra[k] === '') delete extra[k]; });
    D.go({ extra: extra });
  }

  D.view('sessions', {
    endpoints: ['sessions'],
    allowEmpty: false,
    params: function (ep, ctx) {
      var x = ctx.extra || {};
      return { sort: x.sort, dir: x.dir, offset: x.o, limit: PAGE, q: x.q };
    },
    render: function (root, data, ctx) {
      var s = data.sessions, x = ctx.extra || {};
      var input = h('input.ctl.sess-q', { type: 'search', value: x.q || '',
        placeholder: s.searchable ? t('sl_search') : t('sl_search_priv'), 'aria-label': s.searchable ? t('sl_search') : t('sl_search_priv') });
      input.addEventListener('input', function () {
        search.pending = true; search.value = input.value;
        clearTimeout(search.timer);
        search.timer = setTimeout(function () { setExtra({ q: input.value.trim() || null, o: null }); }, 300);
      });
      var head = h('div.sl-head', [h('div.sl-count', s.q ? t('sl_found', { n: fmt.int(s.total), q: s.q }) : t('sl_count', { n: fmt.int(s.total) })), input]);
      var ss = s.series, charts = x.tab === 'charts';
      root.appendChild(tabs([['list', t('tab_list')], ['charts', t('tab_charts')]], charts ? 'charts' : 'list'));
      if (charts) {
        var sc = sessionScatter(s.points);
        root.appendChild(h('div.stack', [overTime(t('ot_sess'), t('ot_sess_hint'), ss, [
          { title: t('ot_sess_n'), draw: otStacked([{ name: t('ot_sess_s'), values: ss ? ss.sessions : [], color: 'var(--s2)' }],
            { fmt: fmt.int, legend: false }) },
          { title: t('ot_med'), draw: medianChart(ss) }]), sc]));
        drawOverTime(root);
        if (sc._draw) sc._draw();
        return;
      }
      var p = D.panel(t('v_sessions'), { help: 'sessions', hint: t('sl_hint') });
      p.appendChild(head);
      root.appendChild(h('div.stack', [p]));
      if (search.pending) {
        search.pending = false;
        input.value = search.value;
        input.focus();
        input.setSelectionRange(input.value.length, input.value.length);
      }
      if (!s.rows.length && !s.total) { p.appendChild(muted(t('sl_none'))); return; }
      var total = s.total_weighted || 0;
      var cols = [
        { key: 'session', label: t('col_session'), sort: false, cls: 'm', fmt: function (v) { return sessionLink(v); } },
        { key: 'start', label: t('col_start'), cls: 'nw', fmt: function (v, r) {
          return r.continued ? h('span', [fmt.datetime(v), h('small.muted-s', { title: t('sl_cont_t') }, ' ' + t('sl_cont'))]) : fmt.datetime(v);
        } },
        { key: 'project', label: t('col_project'), cls: 't tp', fmt: function (v) { return projectLink(v); } },
        s.searchable ? { key: 'topic', label: t('col_topic'), cls: 't tt' } : null,
        { key: 'weighted', label: t('col_weighted2'), num: true, help: 'weighted', fmt: function (v, r) {
          return h('span', { title: t('col_share_t') + ': ' + fmt.pct(pctOf(v, total)) }, tok(v));
        } },
        { key: 'raw', label: t('col_raw'), num: true, help: 'raw', fmt: tok },
        { key: 'ratio', label: t('col_ratio'), num: true, help: 'ratio', fmt: function (v) { return fmt.pct(v * 100, 1); } },
        { key: 'calls', label: t('col_calls'), num: true, fmt: fmt.int },
        { key: 'prompts', label: t('col_prompts'), num: true, fmt: fmt.int },
        { key: 'active', label: t('col_active'), title: t('col_active_t'), num: true, fmt: fmtDur },
        { key: 'rebuilds', label: t('col_rb'), title: t('col_rb_t'), num: true, help: 'rebuild', fmt: function (v, r) {
          return v ? h('span', [fmt.int(v), h('small.muted-s', ' ' + tok(r.rebuild_waste))]) : '0';
        } },
        { key: 'sub_pct', label: t('col_sub'), num: true, help: 'subshare', fmt: function (v) { return fmt.pct(v, 0); } },
        { key: 'max_context', label: t('col_maxctx'), num: true, help: 'maxctx', fmt: tok },
        { key: 'compactions', label: t('col_cmp'), num: true, fmt: fmt.int },
        { key: 'duration', label: t('col_dur'), title: t('col_dur_t'), num: true, fmt: fmtDur }
      ].filter(Boolean);
      if (s.rows.length) {
        p.appendChild(serverTable(cols, s.rows, s.sort, s.dir, function (key, dir) {
          setExtra({ sort: key === 'weighted' ? null : key, dir: dir, o: null });
        }, function (r) { location.hash = sessionHref(r.session); }));
      } else {
        // an old link with an offset past the end of the list: say so and offer the last page
        var last = Math.floor((s.total - 1) / s.limit) * s.limit;
        p.appendChild(h('div.pager', [h('span.muted', t('sl_out')),
          h('button.btn', { type: 'button', onclick: function () { setExtra({ o: last || null }); } }, t('sl_last'))]));
        return;
      }
      if (s.total > s.limit) {
        var a = s.offset + 1, b = Math.min(s.offset + s.rows.length, s.total);
        p.appendChild(h('div.pager', [
          h('button.btn', { type: 'button', disabled: s.offset <= 0 ? true : null, onclick: function () {
            setExtra({ o: Math.max(0, s.offset - s.limit) || null });
          } }, '← ' + t('sl_prev')),
          h('span.muted', t('sl_page', { a: fmt.int(a), b: fmt.int(b), n: fmt.int(s.total) })),
          h('button.btn', { type: 'button', disabled: b >= s.total ? true : null, onclick: function () {
            setExtra({ o: s.offset + s.limit });
          } }, t('sl_next') + ' →')]));
      }
    }
  });

  /* index of the first call at or after an ISO time (calls in time order), -1 past the end */
  function callAt(times, iso) {
    var x = Date.parse(iso), lo = 0, hi = times.length;
    while (lo < hi) { var mid = (lo + hi) >> 1; if (times[mid] < x) lo = mid + 1; else hi = mid; }
    return lo < times.length ? lo : -1;
  }

  function callTip(c, i) {
    var rows = [
      { label: c.sub ? (t('s_tt_sub') + (c.agent_type ? ': ' + c.agent_type : '')) : t('main'), value: c.model },
      { label: t('s_tt_ctx'), value: '', value2: tok(c.context) },
      { label: t('total'), value: tok(c.weighted), value2: tok(c.raw) }
    ], rawOf = c.raw_by_type || {};
    ['input', 'cache_read', 'cache_write_5m', 'cache_write_1h', 'output'].forEach(function (k) {
      if (c.by_type[k]) rows.push({ color: TYPE_COLORS[k], label: t('t_' + k), value: tok(c.by_type[k]), value2: tok(rawOf[k]) });
    });
    c.tools.slice(0, 6).forEach(function (x) {
      rows.push({ label: x.name + (x.input ? ' · ' + x.input : ''), value: '', value2: x.tokens == null ? '—' : tok(x.tokens) });
    });
    if (c.tools.length > 6) rows.push({ label: '…', value: '+' + (c.tools.length - 6) });
    var out = { title: '#' + (c.i + 1) + ' · ' + fmtSec(c.time), head: Charts.heads, rows: rows };
    if (c.rebuild) out.foot = [t('s_tt_rb') + ': ' + t('s_tt_rb_v', { c: c.rebuild.cause_name, g: fmt.num(c.rebuild.gap, 0) }), '+' + tok(c.rebuild.waste), ''];
    return out;
  }

  function timelinePanel(s) {
    var tl = s.timeline, n = tl.length;
    var times = tl.map(function (c) { return Date.parse(c.time); });
    var gaps = [];
    for (var i = 1; i < n; i++) {
      var g = (times[i] - times[i - 1]) / 60000;
      if (g >= GAP_MIN) gaps.push({ i: i, min: g, long: g > 60, label: g >= 60 ? fmtDur(g) : Math.round(g) + ' min' });
    }
    var marks = [];
    s.prompts.forEach(function (p) {
      var at = callAt(times, p.time);
      if (at >= 0) marks.push({ i: at, kind: 'prompt', notif: p.kind !== 'prompt' });
    });
    s.compactions.forEach(function (c) {
      var at = callAt(times, c.time);
      if (at >= 0 && !c.sub) marks.push({ i: at, kind: 'compact', cold: c.status === 'cold' });
    });
    var d = {
      n: n,
      context: tl.map(function (c) { return c.sub ? null : c.context; }),
      subContext: tl.map(function (c) { return c.sub ? c.context : null; }),
      weighted: tl.map(function (c) { return c.weighted; }),
      parts: tl.map(function (c) {
        return ['cache_read', 'input', 'cache_write_5m', 'cache_write_1h', 'output'].map(function (k) {
          return { v: c.by_type[k] || 0, color: TYPE_COLORS[k] };
        });
      }),
      barColor: tl.map(function (c) { return c.sub ? 'var(--s4)' : 'var(--s1)'; }),
      rebuild: tl.map(function (c) { return !!c.rebuild; }),
      gaps: gaps, marks: marks
    };
    var el = box();
    var keys = ['cache_read', 'input', 'cache_write_5m', 'cache_write_1h', 'output'].map(function (k) {
      return { color: TYPE_COLORS[k], label: t('t_' + k) };
    });
    var legend = function (shown) { return [  // shown: calls on screen (fewer when zoomed in)
      { shape: 'line', color: 'var(--s1)', label: t('s_l_ctx'), note: t('s_n_ctx') },
      { shape: 'dots', color: 'var(--s4)', label: t('s_l_sub'), note: t('s_n_sub') },
      { shape: 'thr', color: 'var(--warn)', label: t('s_l_thr'), note: t('s_n_thr') },
      shown <= 600 ? { shape: 'bar', color: 'var(--s2)', label: t('s_l_w'), note: t('s_n_w'), keys: keys }
        : { shape: 'bar', color: 'var(--s1)', label: t('s_l_w'), note: t('s_n_w1') },
      { shape: 'rb', color: 'var(--bad)', label: t('s_l_rb'), note: t('s_n_rb') },
      { shape: 'tri', color: 'var(--acc)', label: t('s_l_pr'), note: t('s_n_pr') },
      { shape: 'tri-o', color: 'var(--acc)', label: t('s_l_nt'), note: t('s_n_nt') },
      { shape: 'compact', color: 'var(--s5)', label: t('s_l_cmp'), note: t('s_n_cmp') },
      { shape: 'compact', color: 'var(--warn)', label: t('s_l_cmpc'), note: t('s_n_cmpc') },
      { shape: 'gap', color: 'var(--faint)', label: t('s_l_gap'), note: t('s_n_gap') }
    ]; };
    var p = sect(t('s_tl'), { hint: t('s_tl_hint') }, [el]);
    p.classList.add('tl-panel');
    Charts.timeline(el, d, {
      threshold: s.detail.long_context.threshold, aria: t('s_tl'), legend: legend,
      thresholdLabel: t('s_thr') + ' ' + tok(s.detail.long_context.threshold),
      titles: [t('s_t_top'), t('s_t_bot')],
      label: function (i) { return fmt.time(tl[i].time); },
      tip: function (i) { return callTip(tl[i], i); },
      onRange: function (a, b) { D.zoomCalls(tl[a].i, tl[b].i); }, onReset: D.zoomReset,
      zoomed: function () { return D.zoomed; }
    });
    return p;
  }

  function compactionsPanel(s) {
    var p = D.panel(t('s_cmp_h'), { hint: t('s_cmp_hint') });
    p.appendChild(h('ul.sigs', s.compactions.map(function (c) {
      var verdict = c.status === 'warm' ? t('s_cmp_warm') : c.status === 'cold' ? t('s_cmp_cold', { v: tok(c.extra) }) : t('s_cmp_unk');
      var bits = [c.sub ? t('s_cmp_sub') : null, c.trigger ? t(c.trigger === 'auto' ? 's_cmp_auto' : 's_cmp_manual') : null,
        c.gap_min != null ? t('s_cmp_gap', { v: fmtDur(c.gap_min) }) : null,
        c.pre != null ? tok(c.pre) + ' → ' + (c.post != null ? tok(c.post) : '?') : null].filter(Boolean);
      return h('li.hc-' + (c.status === 'cold' ? 'warn' : c.status === 'warm' ? 'good' : 'minor'), [
        h('div.sig-head', [D.status(c.status === 'cold' ? 'warn' : c.status === 'warm' ? 'good' : 'minor'),
          h('b', fmt.datetime(c.time)), h('span', verdict)]),
        h('p.muted', bits.join(' · '))]);
    })));
    return p;
  }

  function sessionHints(hb) {
    var p = D.panel(t('s_hints'), { hint: t('s_hints_hint') });
    var rated = hb.habits.filter(function (x) { return x.status !== 'na'; });
    if (!rated.length) { p.appendChild(muted(t('s_hints_few') + ' ' + (hb.habits[0] ? hb.habits[0].verdict : ''))); return p; }
    p.appendChild(pctNote(hb.habits, 'pn_scope_sess'));
    if (hb.few) p.appendChild(muted(t('s_hints_uncertain', { n: hb.calls, m: hb.few_calls })));
    var order = { bad: 0, warn: 1, minor: 2, good: 3 };
    rated.sort(function (a, b) { return order[a.status] - order[b.status] || b.cost_weighted - a.cost_weighted; });
    var probs = rated.filter(function (x) { return x.status === 'bad' || x.status === 'warn' || x.status === 'minor'; });
    if (!probs.length) p.appendChild(h('div.sig-ok', [D.status('good'), h('span', t('s_hints_ok'))]));
    // a short row per rated area; the full card (why, all actions) is on the Habits view
    p.appendChild(h('ul.sigs.s-hints', rated.map(function (x) {
      return h('li.hc-' + x.status, [
        h('div.sig-head', [D.status(x.status, x.status_name), h('b', x.title),
          h('span.s-hval', metricText(x.metric.value, x.metric.unit)),
          h('span.sig-cost', x.cost_weighted ? costText(x) : '')]),
        x.conclusion ? h('p.hc-concl', x.conclusion) : null,
        h('p', x.verdict),
        x.cost_rule ? h('p.muted', { style: 'font-size:.85em' }, t('h_rule', { v: x.cost_rule })) : null,
        x.status !== 'good' && x.status !== 'na' && x.actions.length ? h('p.s-do', richText(x.actions[0])) : null]);
    })));
    p.appendChild(h('a.more', { href: D.link('habits') }, t('o_sig_all') + ' →'));
    return p;
  }

  function kv(label, value) { return [h('dt', label), h('dd', value)]; }

  D.view('session', {
    endpoints: function (ctx) { return ctx.arg ? ['session/' + encodeURIComponent(ctx.arg)] : []; },
    params: function (ep, ctx) { return ctx.zoom && ctx.zoom.calls ? { calls: ctx.zoom.calls[0] + '-' + ctx.zoom.calls[1] } : {}; },
    allowEmpty: true,
    render: function (root, data, ctx) {
      if (!ctx.arg) { location.hash = D.link('sessions'); return; }
      var s = data[Object.keys(data)[0]], d = s.detail, tl = s.timeline;
      document.getElementById('title').textContent = t('v_session') + ' ' + d.id.slice(0, 8);
      var back = h('a.back', { href: D.link('sessions') }, '← ' + t('s_back'));
      var sub = [d.project, d.branch ? t('s_branch', { v: d.branch }) : null,
        fmt.datetime(d.start) + ' → ' + fmt.datetime(d.end), d.version ? 'Claude Code ' + d.version : null].filter(Boolean);
      root.appendChild(h('div.s-head', [back,
        h('h2.s-title', { title: d.topic || '' }, d.topic || t('s_untitled')),
        h('div.s-meta', [h('code', d.id)].concat(sub.map(function (x) { return h('span', x); })))]));

      var subW = d.agents.reduce(function (a, x) { return a + x.weighted; }, 0);
      var subRaw = d.agents.reduce(function (a, x) { return a + x.raw; }, 0), cards = [];
      cards.push(D.card({ cls: 'hero', label: t('c_usage'), help: 'weighted', value: tok(d.weighted), raw: d.raw,
        sub: t('s_w_sub', { v: D.wpair(d.calls ? d.weighted / d.calls : 0, d.calls ? d.raw / d.calls : 0) }) + ' · ' + t('calls_n', { n: fmt.int(d.calls) }) }));
      cards.push(D.card({ label: t('s_dur'), value: fmtDur(d.duration), sub: t('s_dur_sub') }));
      cards.push(D.card({ label: t('s_active'), value: fmtDur(d.active), sub: t('s_active_sub') }));
      cards.push(D.card({ label: t('s_ctx'), help: 'maxctx', value: tok(d.max_context),
        sub: t('s_ctx_sub', { n: fmt.int(d.long_context.calls), v: tok(d.long_context.threshold) }) }));
      cards.push(D.card({ label: t('s_rb'), help: 'rebuild', value: fmt.int(d.rebuilds.count),
        sub: d.rebuilds.count ? t('s_rb_sub', { v: tok(d.rebuilds.waste), r: tok(d.rebuilds.rewritten), p: fmt.pct(d.rebuilds.waste_pct) }) : t('s_rb_none') }));
      cards.push(D.card({ label: t('s_req'), value: fmt.int(d.requests),
        sub: d.notifications ? t('s_req_sub', { n: fmt.int(d.notifications) }) : null }));
      cards.push(D.card({ label: t('s_cmp'), value: fmt.int(d.compactions) }));
      cards.push(D.card({ label: t('s_sub'), help: 'subshare', value: fmt.int(d.agents.length),
        sub: [t('s_sub_sub', { p: fmt.pct(pctOf(subW, d.weighted)) }), d.agents.length ? h('div', D.wpair(subW, subRaw)) : null] }));
      root.appendChild(cardGrid(cards));

      var stack = h('div.stack');
      root.appendChild(stack);
      stack.appendChild(timelinePanel(s));
      if (s.compactions.length) stack.appendChild(compactionsPanel(s));
      stack.appendChild(sessionHints(s.habits));

      // the costliest calls
      var top = tl.slice().sort(function (a, b) { return b.weighted - a.weighted; }).slice(0, 10);
      var topTbl = D.table([
        { key: 'i', label: t('col_no'), num: true, fmt: function (v) { return '#' + (v + 1); } },
        { key: 'time', label: t('col_time'), cls: 'nw', fmt: function (v) { return fmt.time(v); } },
        { key: 'sub', label: t('col_where2'), value: function (r) { return r.sub ? (r.agent_type || t('s_tt_sub')) : t('main'); } },
        { key: 'model', label: t('col_model'), cls: 'm' },
        { key: 'context', label: t('col_ctx'), num: true, fmt: tok }
      ].concat(wrCols(), [
        { key: 'tools', label: t('col_tools'), sort: false, cls: 't', fmt: function (v) {
          return v.map(function (x) { return x.name; }).join(', ');
        } },
        { key: 'rebuild', label: t('col_rb1'), sort: false, fmt: function (v) {
          return v ? h('span.st.st-bad', v.cause_name + ' · ' + fmt.num(v.gap, 0) + ' min') : '';
        } }
      ]), top, { sort: 'weighted' });
      stack.appendChild(sect(t('s_top'), { hint: t('s_top_hint') }, [topTbl]));

      // tools
      var toolBars = box();
      var big = s.top_results.length ? D.table([
        { key: 'i', label: t('col_no'), num: true, fmt: function (v) { return '#' + (v + 1); } },
        { key: 'name', label: t('col_tool') },
        { key: 'input', label: t('col_input'), cls: 't', sort: false, fmt: function (v) { return h('span', { title: v }, D.tail(v, 30)); } },
        { key: 'tokens', label: t('col_tokens'), title: t('col_tokens_t'), num: true, fmt: tok },
        { key: 'result_cost', label: t('col_cost'), title: t('col_pair_t'), num: true, fmt: pairFmt('result_raw') }
      ], s.top_results, { sort: 'tokens' }) : muted(t('s_none'));
      stack.appendChild(grid(
        sect(t('s_tools'), { help: 'uses', hint: t('s_tools_hint') }, [toolBars]),
        sect(t('s_big'), {}, [big])));
      Charts.bars(toolBars, s.tools.map(function (r) {
        return { label: r.name, value: r.weighted, cells: [tok(r.weighted), tok(r.raw), fmt.int(r.uses)] };
      }), { limit: 12, heads: [t('col_weighted'), t('col_raw'), t('col_uses')] });

      // models, subagents, files
      var models = D.table([
        { key: 'model', label: t('col_model'), cls: 'm' },
        { key: 'calls', label: t('col_calls'), num: true, fmt: fmt.int },
        { key: 'sub_calls', label: t('col_subcalls'), num: true, fmt: fmt.int },
        { key: 'cr', label: t('col_cread'), title: t('raw_by_nature'), num: true, value: function (r) { return r.tokens.cache_read; }, fmt: tok },
        { key: 'cw', label: t('col_cwrite'), title: t('raw_by_nature'), num: true, value: function (r) { return r.tokens.cache_write_5m + r.tokens.cache_write_1h; }, fmt: tok },
        { key: 'out', label: t('col_output'), title: t('raw_by_nature'), num: true, value: function (r) { return r.tokens.output; }, fmt: tok }
      ].concat(wrCols(), [shareCol(d.models, t('col_share_s'))]), d.models, { sort: 'weighted' });
      var info = h('dl.s-kv', [].concat(
        kv(t('s_effort'), d.efforts.map(function (e) { return e.name + ' ' + fmt.pct(e.share, 0); }).join(' · ') || '—'),
        kv(t('s_ultra'), d.ultracode),
        kv(t('s_fast'), d.fast.calls ? t('calls_n', { n: fmt.int(d.fast.calls) }) : t('s_none'))));
      stack.appendChild(sect(t('s_models'), { hint: t('s_models_hint') }, [models]));
      stack.appendChild(sect(t('s_info'), {}, [info]));
      if (d.agents.length) {
        stack.appendChild(sect(t('s_agents') + ' (' + d.agents.length + ')', { help: 'agents' }, [shortTable([
          { key: 'id', label: t('col_id'), cls: 'm' },
          { key: 'type', label: t('col_type') },
          { key: 'models', label: t('col_model'), cls: 'm', sort: false, fmt: function (v) { return v.join(', '); } },
          { key: 'calls', label: t('col_calls'), num: true, fmt: fmt.int },
          d.agents.some(function (a) { return a.task; }) ? { key: 'task', label: t('col_task'), cls: 't tt' } : null
        ].filter(Boolean).concat(wrCols(), [shareCol(d.agents, t('col_share_s'))]), d.agents, { sort: 'weighted' }, 10)]));
      }
      var sk = s.skills, usedSk = sk.rows.filter(function (r) { return r.uses; });
      if (sk.rows.length) {
        stack.appendChild(sect(t('s_skills') + ' (' + usedSk.length + ')', { help: 'skills', hint: t('s_sk_hint') }, [
          sk.contexts ? h('p.sum', t('s_sk_heads', { v: D.wpair(sk.head_weighted, sk.head_raw), p: fmt.pct(sk.head_share), u: D.wpair(sk.idle_weighted, sk.idle_raw) })) : null,
          usedSk.length ? shortTable([
            { key: 'name', label: t('col_skill'), cls: 'm t' },
            { key: 'uses', label: t('col_uses'), num: true, fmt: fmt.int }
          ].concat(wrCols(), [shareCol(usedSk, t('col_in_share_t')), costCol('text', t('col_text')), costCol('head', t('col_head')), byCol(), startedCol()
          ]), usedSk, { sort: 'weighted' }, 10) : null]));
      }
      var filesKids = [];
      if (d.files.length) {
        filesKids.push(D.table([
          { key: 'name', label: t('col_file'), cls: 't', fmt: function (v) { return h('span', { title: v }, D.tail(v, 30)); } },
          { key: 'reads', label: t('col_reads'), num: true, fmt: fmt.int },
          { key: 'edits', label: t('col_edits'), num: true, fmt: fmt.int }
        ].concat(wrCols(null, null, true)), d.files, { sort: 'weighted' }));
        if (d.n_files > d.files.length) filesKids.push(note(t('s_files_more', { a: d.files.length, b: fmt.int(d.n_files) })));
      }
      var right = [];
      if (d.searches.length) {
        right.push(sect(t('s_search'), {}, [h('ul.s-srch', d.searches.map(function (x) {
          return h('li', [h('code', x.pattern), h('span.muted-s', ' ×' + x.count)]);
        }))]));
      }
      var reqs = s.prompts.filter(function (p) { return p.kind === 'prompt'; });
      var pr;
      if (!reqs.length) pr = muted(t('s_none'));
      else if (!reqs.some(function (p) { return p.text; })) pr = muted(t('s_prompts_priv', { n: fmt.int(reqs.length) }));
      else pr = h('ol.s-prompts', s.prompts.map(function (p) {
        return h('li' + (p.kind !== 'prompt' ? '.notif' : ''), [h('time', fmt.time(p.time)),
          h('span', p.kind !== 'prompt' ? '(' + t(p.kind === 'command' ? 's_command' : 's_notif') + ') ' + p.text : p.text)]);
      }));
      right.push(sect(t('s_prompts') + ' (' + reqs.length + ')', {}, [pr]));
      stack.appendChild(grid(d.files.length ? sect(t('s_files'), { help: 'files' }, filesKids) : null,
        h('div.stack.flat', right)));
    }
  });

  // ------------------------------------------------------------------ Trend

  Object.assign(D.i18n.pl, {
    tr_score: 'Wynik ogólny tydzień po tygodniu',
    tr_score_hint: 'Karta nawyków policzona osobno dla każdego tygodnia (pon.–niedz.). Wynik = 100 · e^(−S/25), gdzie S to suma kosztów ocenionych obszarów w % zużycia. Każdy 1 p.p. straty odbiera ok. 4% wyniku. Wynik nie spada do zera. Gdy koszt któregokolwiek obszaru rośnie, wynik zawsze spada, nigdy nie rośnie. Przykład: suma 22% → ok. 41. Obszary bez danych się nie liczą. Przerywana kreska: wynik od 75 jest „dobry”. Tygodnie z mniej niż {n} wywołaniami są niepewne (zaznaczone w podpowiedzi).',
    tr_series: 'wynik', tr_week: 'tydzień {v}', tr_calls: 'wywołania', tr_uncertain: 'niepewne: mało wywołań',
    tr_cmp: 'Ostatnie {k} tyg. a {k} wcześniejsze', tr_cmp1: 'Ostatni tydzień a poprzedni', tr_cmp_indicative: 'jeden tydzień — orientacyjnie', tr_cmp_hint: 'Porównanie {a} z {b}. Karta liczona na wszystkich wywołaniach każdego z tych okresów.',
    tr_from_to: 'z {a} do {b}', tr_better: 'poprawa', tr_worse: 'pogorszenie', tr_same: 'bez zmian',
    tr_trend: 'trend: {v}', tr_now: 'teraz: {v}', tr_trend_ft: 'trend: {a} → {b}', tr_trend_tip: 'Ostatnie tygodnie ({b}) wobec wcześniejszych ({a}).', tr_now_tip: 'Ocena ostatniego pełnego tygodnia według progów karty nawyków.',
    tr_score_row: 'Wynik ogólny', tr_none: 'Brak obszarów do porównania w obu okresach.',
    tr_areas: 'Obszary w czasie', tr_areas_hint: 'Koszt obszaru (% zużycia tygodnia) w kolejnych tygodniach. Niżej znaczy lepiej. Każda karta ma dwie osobne oceny. Liczba i „teraz” mówią, jak wypadł ostatni pełny tydzień według progów karty nawyków (stopka podaje który). Bieżący, niepełny tydzień pokazujemy osobno jako „w toku”. „Trend” w rogu mówi, w którą stronę to idzie: ostatnie tygodnie wobec wcześniejszych (liczby w stopce). Te dwie oceny mogą się różnić: „teraz: źle” i „trend: poprawa” znaczy, że jest lepiej, ale jeszcze nie dobrze. Kolor linii to trend: zielony to poprawa, czerwony pogorszenie, niebieski brak zmian. Zielona przerywana kreska to próg, od którego metryka jest „dobra”.',
    tr_good_from: 'dobrze od {v}', tr_good_thr: 'próg: {v}', tr_of_week: 'tydzień {v}', tr_current: 'bieżący tydzień (w toku): {v}', tr_card: 'Karta →',
    sc_skip: 'Wynik tygodnia pomija obszary: {v}, bo wymagają pełnej analizy. „Stały narzut rozmowy” liczy w nim też opisy nieużywanych skilli (karta Nawyków odejmuje je osobno). Dlatego wynik różni się od wyniku karty Nawyków. Porównuj go z innymi tygodniami, nie z kartą Nawyków.',
    tr_skipped: 'Pominięte w trendzie (wymagają pełnej analizy całego okresu): {v}. Zobacz je w widoku Nawyki.',
    tr_split: 'Data zmiany', tr_split_default: 'Domyślnie', tr_split_hint: 'Własna data podziału porównania „przed / po”: pełne tygodnie przed nią kontra pełne tygodnie od niej. Tydzień z tą datą i niepełne tygodnie się nie liczą. Przeglądarka zapamiętuje datę i używa jej też w widoku Efektywność. Data w adresie strony ma pierwszeństwo. Zapamiętana data spoza okresu nie jest stosowana, wtedy działa porównanie domyślne.',
    tr_cmp_split: 'Przed {s} ({a} tyg.) a od {s} ({b} tyg.)',
    tr_scope: 'Trend obejmuje całą wczytaną historię ({r}). Wybierz okres u góry, żeby go zawęzić.',
    tr_few: 'Za mało historii', tr_one: 'Na razie jest jeden tydzień danych. Trend pojawi się, gdy będą co najmniej dwa — wróć za tydzień albo wybierz dłuższy okres.'
  });
  Object.assign(D.i18n.en, {
    tr_score: 'Overall score week by week',
    tr_score_hint: 'The habit card computed separately for every week (Mon–Sun). Score = 100 · e^(−S/25), where S is the sum of the rated areas’ costs in % of usage. Each 1 pp of loss takes about 4% off the score. The score never reaches zero. When the cost of any area grows, the score always drops, never rises. Example: a sum of 22% → about 41. Areas without data do not count. The dashed line: a score from 75 is “good”. Weeks with fewer than {n} calls are uncertain (see the tooltip).',
    tr_series: 'score', tr_week: 'week {v}', tr_calls: 'calls', tr_uncertain: 'uncertain: few calls',
    tr_cmp: 'Last {k} weeks vs the {k} before', tr_cmp1: 'Last week vs the week before', tr_cmp_indicative: 'one week — indicative', tr_cmp_hint: 'Comparing {a} with {b}. The card is computed on all calls of each period.',
    tr_from_to: 'from {a} to {b}', tr_better: 'better', tr_worse: 'worse', tr_same: 'no change',
    tr_trend: 'trend: {v}', tr_now: 'now: {v}', tr_trend_ft: 'trend: {a} → {b}', tr_trend_tip: 'The last weeks ({b}) against the ones before ({a}).', tr_now_tip: 'The last full week rated by the habit card thresholds.',
    tr_score_row: 'Overall score', tr_none: 'No area can be compared in both periods.',
    tr_areas: 'Areas over time', tr_areas_hint: 'The area\'s cost (% of the week\'s usage) in consecutive weeks. Lower is better. Every card has two separate ratings. The number and “now” say how the last full week stands against the habit card thresholds (the footer says which one). The current, partial week is shown separately as “in progress”. In the corner, “trend” says which way it is going: the last weeks against the ones before (numbers in the footer). The two ratings can differ: “now: bad” with “trend: better” means it is improving but not good yet. The line colour is the trend: green is better, red is worse, blue is no change. The green dashed line is the threshold from which the metric counts as “good”.',
    tr_good_from: 'good from {v}', tr_good_thr: 'good: {v}', tr_of_week: 'week {v}', tr_current: 'this week (in progress): {v}', tr_card: 'Card →',
    sc_skip: 'The weekly score leaves out the areas {v}, because they need the full analysis. “Fixed conversation overhead” also counts the descriptions of unused skills in it (the Habits card subtracts them separately). So the score differs from the Habits card score. Compare it with other weeks, not with the Habits card.',
    tr_skipped: 'Left out of the trend (they need the full analysis of the whole period): {v}. See them in the Habits view.',
    tr_split: 'Change date', tr_split_default: 'Default', tr_split_hint: 'Your own split date for the before / after comparison: full weeks entirely before it against full weeks from it on. The week containing the date and partial weeks do not count. This browser remembers the date, and the Efficiency view uses it too. A date in the page address wins. A remembered date outside the period is not applied, and the default comparison is used.',
    tr_cmp_split: 'Before {s} ({a} wk) vs from {s} ({b} wk)',
    tr_scope: 'The trend covers the whole loaded history ({r}). Pick a period above to narrow it.',
    tr_few: 'Too little history', tr_one: 'There is one week of data so far. The trend appears with at least two — come back next week or pick a longer period.'
  });

  var CHANGE_COLOR = { better: 'var(--good)', worse: 'var(--bad)', same: 'var(--acc)' };
  var CHANGE_ICON = { better: 'good', worse: 'bad', same: 'na' };
  var CHANGE_ORDER = { worse: 0, better: 1, same: 2 };

  function rangeText(r) { return fmt.date(r.from) + ' – ' + fmt.date(r.to); }

  function changeRow(title, a, b, unit, ch, neutral) {
    return h('li.tr-row.tr-' + (neutral ? 'same' : ch), [
      h('span.tr-ic', { html: D.icon(neutral ? 'na' : CHANGE_ICON[ch]) }),
      h('span.tr-t', [h('b', title + ': '), t('tr_from_to', { a: metricText(a, unit), b: metricText(b, unit) }) + ', ',
        h('span.tr-ch', t('tr_' + ch))])
    ]);
  }

  /* the before / after split date, one rule for Trend and Efficiency: the date in the page address
     wins; otherwise the date this browser remembers (ctr-work-split), but only when it lies inside
     the period (a date outside it would leave one part empty: the view keeps its default
     comparison and says so). -> {value, stored (remembered date, not applied)} */
  var SPLIT_KEY = 'ctr-work-split';
  function isDay(v) { return /^\d{4}-\d{2}-\d{2}$/.test(v || ''); }
  function storedSplit() { try { var v = localStorage.getItem(SPLIT_KEY); return isDay(v) ? v : null; } catch (e) { return null; } }
  function saveSplit(v) {
    try { if (v) localStorage.setItem(SPLIT_KEY, v); else localStorage.removeItem(SPLIT_KEY); } catch (e) { /* private browsing */ }
  }
  /* the chosen period's first and last day (from: where the data starts, at the earliest; to: today at the latest) */
  function periodBounds(ctx) {
    var f = ctx.filters || {}, data = ctx.meta.range && ctx.meta.range.from, today = fmtIso(new Date());
    var from = f.from && (!data || f.from > data) ? f.from : data;
    return { from: from || null, to: f.to && f.to < today ? f.to : today };
  }
  function chosenSplit(ctx) {
    if (ctx.extra.split != null) return { value: isDay(ctx.extra.split) ? ctx.extra.split : null, stored: null };
    var v = storedSplit();
    if (!v) return { value: null, stored: null };
    var b = periodBounds(ctx);
    var inside = (!b.from || b.from < v) && v <= b.to; // something before the date and something from it on
    return inside ? { value: v, stored: null } : { value: null, stored: v };
  }
  function splitOutsideNote(sp) { return sp.stored ? h('p.w-warn', t('split_stored_out', { d: fmt.date(sp.stored) })) : null; }
  function trendSplit(ctx) { return chosenSplit(ctx).value; }

  D.view('trend', {
    endpoints: ['trends'],
    params: function (ep, ctx) { var s = trendSplit(ctx); return s ? { split: s } : {}; },
    render: function (root, data, ctx) {
      var tr = data.trends, weeks = tr.weeks;
      var labels = weeks.map(function (w) { return fmt.date(w.start); });
      var titles = weeks.map(function (w) {
        return t('tr_week', { v: w.key }) + ' · ' + fmt.date(w.start) + ' – ' + fmt.date(w.end) +
          ' · ' + fmt.int(w.calls) + ' ' + t('tr_calls') + (w.partial ? ' · ' + t('ot_partial', { n: w.days }) : '') + (w.uncertain ? ' · ' + t('tr_uncertain') : '') +
          (w.areas ? ' · ' + t('h_areas', { n: w.rated, m: w.areas }) : '');
      });
      var weekPartial = weeks.map(function (w) { return !!w.partial; });
      var stack = h('div.stack.flat');
      if (!ctx.route.pset && weeks.length) {
        root.appendChild(h('p.muted', t('tr_scope', { r: fmt.date(weeks[0].start) + ' – ' + fmt.date(weeks[weeks.length - 1].end) })));
      }

      // own split date of the before / after comparison (address, else the one Efficiency remembers)
      var chosen = chosenSplit(ctx), sp = chosen.value;
      var sdate = h('input.ctl', { type: 'date', 'aria-label': t('tr_split'), value: sp || '',
        min: ctx.meta.range && ctx.meta.range.from, max: fmtIso(new Date()) });
      sdate.addEventListener('change', function () {
        if (!isDay(sdate.value)) return;
        saveSplit(sdate.value);
        D.go({ extra: Object.assign({}, ctx.extra, { split: sdate.value }) });
      });
      root.appendChild(h('div.w-ctl', [h('label.muted', [t('tr_split') + ' ', sdate]),
        h('button.btn', { type: 'button', disabled: !sp && !chosen.stored, onclick: function () {
          saveSplit(null);
          D.go({ extra: Object.assign({}, ctx.extra, { split: null }) });
        } }, t('tr_split_default')), qTip(t('tr_split_hint'))]));
      var outNote = splitOutsideNote(chosen);
      if (outNote) root.appendChild(outNote);

      if (!tr.enough_history) {
        stack.appendChild(sp ? D.stateBox('soon', t('tr_few'), tr.message) : D.stateBox('soon', t('tr_few'), t('tr_one')));
      }

      // overall score
      var chart = box();
      stack.appendChild(sect(t('tr_score'), { hint: t('tr_score_hint', { n: tr.few_calls }) + skipHint(tr) }, [chart,
        weekPartial.some(Boolean) ? note(t('ot_partial_bars')) : null]));
      Charts.line(chart, { labels: labels, series: [{ name: t('tr_series'), values: weeks.map(function (w) { return w.score; }) }] },
        Object.assign({ yMax: 100, height: 220, area: true, fmt: function (v) { return Math.round(v) + ''; },
          title: function (i) { return titles[i]; }, aria: t('tr_score'), partial: weekPartial,
          refLine: { value: 75, label: t('tr_good_from', { v: 75 }) },
          bands: [{ from: 0, to: 40, color: 'var(--bad)' }, { from: 40, to: 75, color: 'var(--warn)' },
            { from: 75, to: 100, color: 'var(--good)' }] }, rangeOpts(weeks.map(function (w) { return w.start; }), 'week')));

      // last weeks vs the ones before
      if (tr.compare) {
        var c = tr.compare, k = c.recent.weeks;
        var rows = tr.areas.filter(function (a) { return a.change; })
          .sort(function (x, y) { return CHANGE_ORDER[x.change] - CHANGE_ORDER[y.change]; })
          .map(function (a) { return changeRow(a.title, a.earlier.value, a.recent.value, a.unit, a.change, k === 1); });
        if (c.score && c.score.change) rows.unshift(changeRow(t('tr_score_row'), c.score.earlier, c.score.recent, 'points', c.score.change, k === 1));
        var cmpTitle = c.split ? t('tr_cmp_split', { s: fmt.date(c.split), a: c.earlier.weeks, b: k })
          : k === 1 ? t('tr_cmp1') : t('tr_cmp', { k: k });
        if (k === 1) cmpTitle += ' — ' + t('tr_cmp_indicative');
        stack.appendChild(sect(cmpTitle, { hint: t('tr_cmp_hint', { a: rangeText(c.recent), b: rangeText(c.earlier) }) },
          [rows.length ? h('ul.tr-list', rows) : muted(t('tr_none'))]));
      }

      // one small chart per area
      var cards = h('div.tr-areas');
      tr.areas.forEach(function (a) {
        var spk = h('div.tr-spark'), now = a.now || { week: null, value: null, status: 'na' }, cur = a.current;
        var nowWeek = weeks.filter(function (w) { return w.key === now.week; })[0];
        var weekText = nowWeek ? t('tr_of_week', { v: fmt.date(nowWeek.start) + ' – ' + fmt.date(nowWeek.end) }) : null;
        cards.appendChild(h('article.tr-card', [
          h('div.tr-head', [h('h3', a.title), a.change ? h('span.tr-badge.tr-' + a.change,
            { title: tr.compare ? t('tr_trend_tip', { a: rangeText(tr.compare.earlier), b: rangeText(tr.compare.recent) }) : null },
            t('tr_trend', { v: t('tr_' + a.change) })) : null]),
          h('div.tr-val', [h('b', metricText(now.value, a.unit)), now.status && now.status !== 'na'
            ? h('span', { title: t('tr_now_tip') }, [D.status(now.status, t('tr_now', { v: t('st_' + now.status) }))]) : null]),
          cur ? h('div.muted.tr-cur', t('tr_current', { v: metricText(cur.value, a.unit) +
            (cur.status && cur.status !== 'na' ? ' · ' + t('st_' + cur.status) : '') })) : null,
          spk,
          h('div.tr-foot', [h('span.muted', [weekText, a.change
            ? t('tr_trend_ft', { a: metricText(a.earlier.value, a.unit), b: metricText(a.recent.value, a.unit) }) : null]
            .filter(Boolean).join(' · ')),
            h('a.ev', { href: D.link('habits') }, t('tr_card'))])
        ]));
        var n = a.values.filter(function (v) { return v != null; }).length;
        var gd = a.thresholds && a.thresholds.good, up = a.thresholds && a.thresholds.higher_is_better;
        var ref = gd == null ? null : { value: gd, label: t('tr_good_thr', { v: (up ? '≥ ' : '≤ ') + metricText(gd, a.unit) }) };
        if (n >= 2) Charts.spark(spk, a.values, { refLine: ref, color: CHANGE_COLOR[a.change] || 'var(--acc)', height: 44,
          labels: titles, fmt: function (v) { return metricText(v, a.unit); }, aria: a.title, partial: weekPartial });
      });
      stack.appendChild(sect(t('tr_areas'), { hint: t('tr_areas_hint') }, [pctNote(tr.areas, 'pn_scope_week'), cards,
        tr.skipped.length ? note(t('tr_skipped', { v: tr.skipped.map(function (x) { return x.title; }).join(', ') })) : null]));
      root.appendChild(stack);
    }
  });

  // ------------------------------------------------------------------ Efficiency

  Object.assign(D.i18n.pl, {
    w_measure: 'Miara pracy', w_per: 'Tokeny na {u}', w_per_sub: 'całe zużycie podzielone przez wykonaną pracę ({n})',
    w_total: 'Wykonana praca', w_total_sub: '{name} w wybranym okresie', w_mtok: 'Praca na 1M tokenów', w_mtok_sub: '{name} na milion tokenów ważonych (więcej = lepiej)',
    w_tok_sub: 'całe zużycie okresu, także bez efektu',
    w_time: 'Praca i tokeny w czasie', w_time_hint: 'Słupki: wykonana praca ({name}), linia: tokeny ważone (prawa oś). Gdy słupki rosną szybciej niż linia, za te same tokeny robisz więcej.',
    w_cost: 'Tokeny na {u} w czasie', w_cost_hint: 'Ile tokenów przypadło na jedną jednostkę pracy w danym dniu (tygodniu): linia pokazuje ważone, podpowiedź także surowe. Niżej = lepiej. Dni bez pracy nie mają punktu.',
    w_split: 'podział', w_cmp: 'Przed / po', w_cmp_hint: 'Porównanie dziennych średnich przed wybraną datą i od niej. Ustaw datę zmiany (np. optymalizacji CLAUDE.md albo nowego nawyku). Przeglądarka ją zapamięta i użyje też w Trendzie. Data w adresie strony ma pierwszeństwo. Zapamiętana data spoza wybranego okresu nie jest stosowana, wtedy porównujemy połowy okresu.', split_stored_out: 'Zapamiętana data {d} jest poza okresem, więc użyto porównania domyślnego.',
    w_today_out: 'dzisiejsze zadania pominięte', w_short: 'krótkie połówki ({n} {n|dzień|dni|dni}): porównanie orientacyjne',
    w_cmp_auto: 'Bez wybranej daty porównuję pierwszą i drugą połowę okresu.', w_date: 'Data zmiany', w_half: 'Połowa okresu',
    w_before: 'Przed', w_after: 'Po', w_range: '{a} – {b} · {d} {d|dzień|dni|dni}', w_days_active: '{n} {n|aktywny|aktywne|aktywnych}',
    w_per_day: '{v} dziennie', w_tok_day: 'tokeny: {v} dziennie',
    w_line_better: 'Na jedną jednostkę pracy ({u}) zużywasz teraz o {v} mniej tokenów. To dobra zmiana.',
    w_line_worse: 'Na jedną jednostkę pracy ({u}) zużywasz teraz o {v} więcej tokenów.',
    w_line_same: 'Tokeny na jednostkę pracy ({u}) prawie się nie zmieniły ({v}).',
    w_line_na: 'Za mało pracy w jednej z części, żeby policzyć tokeny na jednostkę.',
    w_uncertain: 'niepewne: mniej niż {n} jednostek w części', w_outside: 'Data podziału jest poza wybranym okresem, więc jedna część jest pusta. Wybierz datę w okresie albo dłuższy okres.',
    w_all: 'Wszystkie miary', w_all_hint: 'Ta sama data podziału dla każdej miary. Zmiana tokenów na jednostkę: ujemna = taniej.',
    col_measure: 'miara', col_before: 'przed', col_after: 'po', col_day_ch: 'zmiana dziennie', col_pu_b: 'tok./jedn. przed', col_pu_a: 'tok./jedn. po', col_pu_ch: 'zmiana tok./jedn.',
    w_limits: 'Ograniczenia', o_work: 'Tokeny na zadanie', o_work_sub: '{n} {n|zadanie|zadania|zadań} · Efektywność →'
  });
  Object.assign(D.i18n.en, {
    w_measure: 'Measure of work', w_per: 'Tokens per {u}', w_per_sub: 'all usage divided by the work done ({n})',
    w_total: 'Work done', w_total_sub: '{name} in the chosen period', w_mtok: 'Work per 1M tokens', w_mtok_sub: '{name} per million weighted tokens (more = better)',
    w_tok_sub: 'all usage of the period, including what had no effect',
    w_time: 'Work and tokens over time', w_time_hint: 'Bars: work done ({name}), line: weighted tokens (right axis). When the bars grow faster than the line, you get more done for the same tokens.',
    w_cost: 'Tokens per {u} over time', w_cost_hint: 'Tokens per unit of work on the day (week): the line shows weighted tokens, the tooltip raw ones too. Lower = better. Days without work have no point.',
    w_split: 'split', w_cmp: 'Before / after', w_cmp_hint: 'Daily averages before the chosen date and from it on. Set the date of a change (e.g. a CLAUDE.md optimisation or a new habit). This browser remembers it and Trend uses it too. A date in the page address wins. A remembered date outside the chosen period is not applied, and the halves of the period are compared.', split_stored_out: 'The remembered date {d} is outside the period, so the default comparison is used.',
    w_today_out: "today's tasks left out", w_short: 'short halves ({n} {n|day|days}): an indicative comparison',
    w_cmp_auto: 'With no date chosen, the first and second half of the period are compared.', w_date: 'Date of the change', w_half: 'Half of the period',
    w_before: 'Before', w_after: 'After', w_range: '{a} – {b} · {d} {d|day|days}', w_days_active: '{n} active',
    w_per_day: '{v} a day', w_tok_day: 'tokens: {v} a day',
    w_line_better: 'One unit of work ({u}) now takes {v} fewer tokens. That is a good change.',
    w_line_worse: 'One unit of work ({u}) now takes {v} more tokens.',
    w_line_same: 'Tokens per unit of work ({u}) hardly changed ({v}).',
    w_line_na: 'Too little work in one of the parts to compute tokens per unit.',
    w_uncertain: 'uncertain: fewer than {n} units in a part', w_outside: 'The split date is outside the chosen period, so one part is empty. Pick a date inside the period or a longer period.',
    w_all: 'All measures', w_all_hint: 'The same split date for every measure. Change of tokens per unit: negative = cheaper.',
    col_measure: 'measure', col_before: 'before', col_after: 'after', col_day_ch: 'change a day', col_pu_b: 'tok./unit before', col_pu_a: 'tok./unit after', col_pu_ch: 'change tok./unit',
    w_limits: 'Limitations', o_work: 'Tokens per task', o_work_sub: '{n} {n|task|tasks} · Efficiency →'
  });

  var WORK_MEASURES = ['tasks', 'commits', 'lines', 'files', 'sessions'];
  var SAME_PCT = 5; // a change of tokens per unit within ±5% is "no change"

  function workSplit(ctx) { return chosenSplit(ctx).value; }
  function workMeasure(ctx) { return WORK_MEASURES.indexOf(ctx.extra.m) >= 0 ? ctx.extra.m : 'tasks'; }
  function chgText(v) { return v == null ? '—' : (v > 0 ? '+' : v < 0 ? '−' : '±') + fmt.num(Math.abs(v), Math.abs(v) < 10 ? 1 : 0) + '%'; }
  function perDay(v) { return v == null ? '—' : fmt.num(v, v < 10 ? 1 : 0); }
  function axisNum(v) { return v === Math.round(v) ? fmt.tok(v) : fmt.num(v, 1); }
  /* the column the split date starts (by week: the week it falls in); -1 = no marker */
  function splitIndex(keys, kind, split) {
    for (var i = 0; i < keys.length; i++) {
      if (kind === 'week' ? split < addDays(keys[i], 7) : keys[i] >= split) return i;
    }
    return keys.length;
  }
  function addDays(iso, n) {
    var p = iso.split('-');
    return fmtIso(new Date(+p[0], +p[1] - 1, +p[2] + n));
  }
  function fmtIso(d) {
    return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
  }
  function chgBadge(v, lowerIsBetter) {
    if (v == null) return null;
    var good = lowerIsBetter ? v < -SAME_PCT : v > SAME_PCT, bad = lowerIsBetter ? v > SAME_PCT : v < -SAME_PCT;
    return h('span.w-chg' + (good ? '.good' : bad ? '.bad' : ''), chgText(v));
  }
  function neutralBadge(v) {
    return v == null ? null : h('span.w-chg', chgText(v));
  }
  function puText(v) { return v == null ? '—' : v < 10000 ? fmt.int(v) : tok(v); }
  function puPair(v, raw) { return v == null ? '—' : h('span.pair', [puText(v), raw == null ? null : h('small', t('raw_n', { v: puText(raw) }))]); }

  function workSide(label, part, m, me, few, change) {
    var unc = part.uncertain[m];
    return h('div.w-side', [
      h('div.w-side-h', [h('b', label), h('span.muted-s', t('w_range', { a: fmt.date(part.from), b: fmt.date(part.to), d: part.days }) +
        ' · ' + t('w_days_active', { n: part.active_days }))]),
      h('div.w-big', [h('span.w-n', fmt.int(part.work[m])), h('span.w-l', me.name),
        change ? neutralBadge(change.work_per_day) : null]),
      h('div.w-row', t('w_per_day', { v: perDay(part.work_per_day[m]) })),
      h('div.w-big.w-pu', [h('span.w-n', puText(part.per_unit[m])),
        h('span.w-l', t('w_per_w', { u: me.unit })), change ? chgBadge(change.per_unit, true) : null]),
      part.per_unit_raw[m] == null ? null : h('div.w-row', t('raw_n', { v: puText(part.per_unit_raw[m]) })),
      h('div.w-row.muted-s', t('w_tok_day', { v: part.weighted_per_day == null ? '—' : D.wpair(part.weighted_per_day, part.raw_per_day) })),
      unc ? h('div.w-unc', t('w_uncertain', { n: few })) : null
    ]);
  }

  D.view('work', {
    endpoints: ['work'],
    params: function (ep, ctx) { var s = workSplit(ctx); return s ? { split: s } : {}; },
    render: function (root, data, ctx) {
      var w = data.work, m = workMeasure(ctx), s = w.series, c = w.compare;
      var ms = {}; w.measures.forEach(function (x) { ms[x.key] = x; });
      var me = ms[m], unit = me.unit;
      function setExtra(ch) { D.go({ extra: Object.assign({}, ctx.extra, ch) }); }

      // measure switch
      var seg = h('div.seg', { role: 'group', 'aria-label': t('w_measure') });
      w.measures.forEach(function (x) {
        seg.appendChild(h('button', { type: 'button', 'aria-pressed': x.key === m ? 'true' : 'false',
          onclick: function () { setExtra({ m: x.key === 'tasks' ? null : x.key }); } }, x.name));
      });
      root.appendChild(h('div.w-bar', [h('span.muted', t('w_measure') + ':'), seg, qTip(me.definition)]));

      root.appendChild(cardGrid([
        D.card({ cls: 'hero', label: t('w_per', { u: unit }), value: puText(w.per_unit[m]), raw: w.per_unit_raw[m],
          sub: t('w_per_sub', { n: fmt.int(w.totals[m]), name: me.name }) }),
        D.card({ label: t('w_total'), value: fmt.int(w.totals[m]), sub: t('w_total_sub', { name: me.name }) }),
        D.card({ label: t('w_mtok'), value: w.per_mtok[m] == null ? '—' : fmt.num(w.per_mtok[m], w.per_mtok[m] < 10 ? 1 : 0),
          sub: t('w_mtok_sub', { name: me.name }) }),
        D.card({ label: t('c_usage'), help: 'weighted', value: tok(w.weighted), raw: w.raw, sub: t('w_tok_sub') })
      ]));

      var stack = h('div.stack');
      root.appendChild(stack);

      // before / after first: the comparison is what the view is for
      var cmp = D.panel(t('w_cmp'), { hint: t('w_cmp_hint') });
      var chosen = chosenSplit(ctx), stored = chosen.value || chosen.stored;
      var date = h('input.ctl', { type: 'date', 'aria-label': t('w_date'), value: c ? c.split : (chosen.value || ''),
        min: ctx.meta.range && ctx.meta.range.from, max: addDays(fmtIso(new Date()), 0) });
      date.addEventListener('change', function () {
        if (!/^\d{4}-\d{2}-\d{2}$/.test(date.value)) return;
        saveSplit(date.value);
        setExtra({ split: date.value });
      });
      var half = h('button.btn', { type: 'button', disabled: !stored, onclick: function () {
        saveSplit(null);
        setExtra({ split: null });
      } }, t('w_half'));
      cmp.appendChild(h('div.w-ctl', [h('label.muted', [t('w_date') + ' ', date]), half,
        c && c.auto ? h('span.muted-s', t('w_cmp_auto')) : null]));
      var outNote = splitOutsideNote(chosen);
      if (outNote) cmp.appendChild(outNote);
      if (c) {
        var ch = c.change[m];
        if (c.outside) cmp.appendChild(h('p.w-warn', t('w_outside')));
        var shortDays = Math.min(c.before.days, c.after.days), notes = [];
        if (c.today_left_out) notes.push(t('w_today_out'));
        if (shortDays > 0 && shortDays < 7) notes.push(t('w_short', { n: shortDays }));
        if (notes.length) cmp.appendChild(h('p.muted-s', notes.join(' · ')));
        if (m === 'commits') {
          var cw = c.before.commit_warning || c.after.commit_warning || w.commit_warning;
          if (cw) cmp.appendChild(h('p.w-warn', cw));
        }
        cmp.appendChild(h('div.w-cmp', [workSide(t('w_before'), c.before, m, me, w.few_units),
          h('div.w-arrow', { 'aria-hidden': 'true' }, '→'),
          workSide(t('w_after'), c.after, m, me, w.few_units, ch)]));
        var pu = ch.per_unit, key = pu == null ? 'w_line_na' : pu < -SAME_PCT ? 'w_line_better' : pu > SAME_PCT ? 'w_line_worse' : 'w_line_same';
        cmp.appendChild(h('p.w-verdict.' + (key === 'w_line_better' ? 'good' : key === 'w_line_worse' ? 'bad' : 'na'),
          t(key, { u: unit, v: pu == null ? '' : fmt.num(Math.abs(pu), 0) + '%' }) +
          (c.before.uncertain[m] || c.after.uncertain[m] ? ' (' + t('w_uncertain', { n: w.few_units }) + ')' : '')));
      } else cmp.appendChild(muted(t('ot_empty')));
      stack.appendChild(cmp);

      // over time
      var labels = s.keys.map(function (k) { return fmt.date(k); });
      var title = function (i) { return s.kind === 'week' ? t('ot_week', { v: fmt.date(s.keys[i]) }) + partialNote(s, i) : s.labels[i]; };
      var wPartial = { partial: s.kind === 'week' ? s.partial : null };
      var mark = c && !c.outside ? { index: splitIndex(s.keys, s.kind, c.split), label: t('w_split') + ' ' + fmt.date(c.split) } : null;
      var timeBox = box(), costBox = box();
      stack.appendChild(sect(t('w_time'), { tip: t(s.kind === 'week' ? 'ot_by_week' : 'ot_by_day'), hint: t('w_time_hint', { name: me.name }) }, [timeBox,
        wPartial.partial && wPartial.partial.some(Boolean) ? note(t('ot_partial_bars')) : null]));
      stack.appendChild(sect(t('w_cost', { u: unit }), { hint: t('w_cost_hint') }, [costBox]));

      // every measure with the same split
      if (c) {
        var rows = w.measures.map(function (x) {
          return { key: x.key, name: x.name, before: c.before.work[x.key], after: c.after.work[x.key],
            day_ch: c.change[x.key].work_per_day, pu_b: c.before.per_unit[x.key], pu_a: c.after.per_unit[x.key],
            pu_br: c.before.per_unit_raw[x.key], pu_ar: c.after.per_unit_raw[x.key],
            pu_ch: c.change[x.key].per_unit, unc: c.before.uncertain[x.key] || c.after.uncertain[x.key] };
        });
        stack.appendChild(sect(t('w_all'), { hint: t('w_all_hint') }, [D.table([
          { key: 'name', label: t('col_measure'), fmt: function (v, r) { return r.unc ? v + ' *' : v; } },
          { key: 'before', label: t('col_before'), num: true, fmt: fmt.int },
          { key: 'after', label: t('col_after'), num: true, fmt: fmt.int },
          { key: 'day_ch', label: t('col_day_ch'), num: true, fmt: chgText },
          { key: 'pu_b', label: t('col_pu_b'), title: t('col_pair_t'), num: true, fmt: function (v, r) { return puPair(v, r.pu_br); } },
          { key: 'pu_a', label: t('col_pu_a'), title: t('col_pair_t'), num: true, fmt: function (v, r) { return puPair(v, r.pu_ar); } },
          { key: 'pu_ch', label: t('col_pu_ch'), num: true, fmt: chgText }
        ], rows, { onRow: function (r) { setExtra({ m: r.key === 'tasks' ? null : r.key }); } }),
        rows.some(function (r) { return r.unc; }) ? note('* ' + t('w_uncertain', { n: w.few_units })) : null,
        h('p.note', [h('b', t('w_limits') + ': '), w.limits])]));
      }

      Charts.stacked(timeBox, { labels: labels, series: [{ name: me.name, values: s.work[m], color: 'var(--s3)' }] },
        Object.assign({ height: 240, title: title, fmt: axisNum, totalLabel: false, marker: mark, aria: t('w_time'), empty: t('ot_empty'),
          line: { name: t('w_tokens'), values: s.weighted, raw: s.raw, color: 'var(--s2)' } }, wPartial, rangeOpts(s.keys, s.kind)));
      Charts.line(costBox, { labels: labels, series: [{ name: t('w_per', { u: unit }), values: s.per_unit[m], raw: s.per_unit_raw[m], color: 'var(--s1)' }] },
        Object.assign({ height: 200, title: title, marker: mark, aria: t('w_cost', { u: unit }), empty: t('ot_empty') },
          wPartial, rangeOpts(s.keys, s.kind)));
    }
  });

})();

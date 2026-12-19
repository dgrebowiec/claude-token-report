/* claude-token-report dashboard: routing, filters, API access, shared UI helpers and the views.
 *
 * The route lives in the hash: #/<view>?p=7d|30d|all|custom&from=YYYY-MM-DD&to=…&project=…&model=…
 * so a link or a page refresh keeps the view and the filters. A view is registered with
 *   Dash.view(key, {endpoints: ['overview'], render(root, data, ctx), skeleton(root)?, allowEmpty?})
 * and gets the JSON of its endpoints (fetched with the current filters) in `data`.
 * Shared helpers: Dash.h, Dash.t, Dash.fmt, Dash.table, Dash.help, Dash.status, Dash.link, Dash.go.
 * The views are registered by views.js, loaded after this file.
 */
(function () {
  'use strict';

  // ------------------------------------------------------------------ texts

  var I18N = {
    pl: {
      v_overview: 'Przegląd', v_habits: 'Nawyki', v_cache: 'Cache', v_context: 'Kontekst',
      v_tools: 'Narzędzia', v_agents: 'Agenci i skille', v_models: 'Modele i projekty', v_sessions: 'Sesje', v_trend: 'Trend', v_work: 'Efektywność',
      p_7d: '7 dni', p_30d: '30 dni', p_all: 'Wszystko', p_custom: 'Zakres',
      period: 'Okres', from: 'od', to: 'do', all_projects: 'Wszystkie projekty', all_models: 'Wszystkie modele',
      project: 'Projekt', model: 'Model',
      reload: 'Odśwież', reloading: 'Wczytuję…', reloaded: 'Wczytano ponownie: {n} {n|wywołanie|wywołania|wywołań}',
      theme_dark: 'Włącz ciemny motyw', theme_light: 'Włącz jasny motyw', menu: 'Menu',
      lang_switch: 'Switch to English (język: polski)',
      raw_short: 'surowe', w_short_n: 'ważone', raw_n: 'surowe {v}', w_pair: '{w} ważone · {r} surowe', w_only: '{w} ważone', more: 'więcej', less: 'mniej',
      private: 'Tryb prywatny', private_tip: 'Nazwy projektów i plików są zastąpione, treść próśb ukryta.',
      loaded: 'Wczytano {t}', calls_n: '{n} {n|wywołanie|wywołania|wywołań}', last_days: 'ostatnie {n} {n|dzień|dni|dni}', whole: 'cała historia',
      computing: 'Liczę dane dla tego filtra… {s} s',
      computing_hint: 'Pierwsze zapytanie z nowym filtrem liczy wszystko od zera, kolejne są natychmiastowe.',
      err_title: 'Nie udało się pobrać danych', err_conn: 'Brak połączenia z serwerem. Czy polecenie „claude-token-report dashboard” nadal działa?',
      retry: 'Spróbuj ponownie', empty_title: 'Brak danych w tym okresie',
      empty_text: 'Filtry nie objęły żadnego wywołania. Wybierz dłuższy okres albo inny projekt lub model.',
      show_all: 'Pokaż całą historię',
      soon_title: 'Ten widok jest w przygotowaniu', soon_text: 'Pojawi się w kolejnej wersji dashboardu.',
      c_calls: 'Wywołania', c_sessions: 'Sesje', c_hit: 'Trafienie cache',
      c_days: 'Aktywne dni', c_turns: 'Twoje prośby', c_turns_model: 'Prośby w sesjach z tym modelem',
      per_day: '{v} na aktywny dzień', per_call: '{v} na wywołanie', subagents: '+ {n} {n|subagent|subagenty|subagentów}',
      hit_good: 'z odczytu cache', hit_writes: 'zapisy do cache: {v}% zużycia ważonego', per_turn: '{v} wywołań na prośbę',
      range_sub: '{a} – {b}', explain: 'wyjaśnienie', total: 'Razem', no_data: 'brak danych',
      st_good: 'dobrze', st_minor: 'drobne', st_warn: 'do poprawy', st_bad: 'źle', st_na: 'brak oceny',
      zoom_dates: 'Zawężono do {r} (zaznaczenie na wykresie)', zoom_calls: 'Zawężono do wywołań {a}–{b} (zaznaczenie na wykresie)',
      zoom_back: '↺ Wróć do wybranego zakresu', zoom_back_s: '↺ Pokaż całą sesję'
    },
    en: {
      v_overview: 'Overview', v_habits: 'Habits', v_cache: 'Cache', v_context: 'Context',
      v_tools: 'Tools', v_agents: 'Agents & skills', v_models: 'Models & projects', v_sessions: 'Sessions', v_trend: 'Trend', v_work: 'Efficiency',
      p_7d: '7 days', p_30d: '30 days', p_all: 'All', p_custom: 'Range',
      period: 'Period', from: 'from', to: 'to', all_projects: 'All projects', all_models: 'All models',
      project: 'Project', model: 'Model',
      reload: 'Reload', reloading: 'Loading…', reloaded: 'Reloaded: {n} {n|call|calls}',
      theme_dark: 'Switch to dark theme', theme_light: 'Switch to light theme', menu: 'Menu',
      lang_switch: 'Przełącz na polski (language: English)',
      raw_short: 'raw', w_short_n: 'weighted', raw_n: 'raw {v}', w_pair: '{w} weighted · {r} raw', w_only: '{w} weighted', more: 'more', less: 'less',
      private: 'Private mode', private_tip: 'Project and file names are replaced, prompt text is hidden.',
      loaded: 'Loaded {t}', calls_n: '{n} {n|call|calls}', last_days: 'last {n} {n|day|days}', whole: 'whole history',
      computing: 'Computing this filter… {s} s',
      computing_hint: 'The first request with a new filter computes everything from scratch. Later ones are instant.',
      err_title: 'Could not load the data', err_conn: 'No connection to the server. Is "claude-token-report dashboard" still running?',
      retry: 'Try again', empty_title: 'No data in this period',
      empty_text: 'The filters matched no calls. Pick a longer period or another project or model.',
      show_all: 'Show the whole history',
      soon_title: 'This view is coming', soon_text: 'It arrives in a later version of the dashboard.',
      c_calls: 'Calls', c_sessions: 'Sessions', c_hit: 'Cache hit',
      c_days: 'Active days', c_turns: 'Your prompts', c_turns_model: 'Prompts in sessions with this model',
      per_day: '{v} per active day', per_call: '{v} per call', subagents: '+ {n} {n|subagent|subagents}',
      hit_good: 'read from cache', hit_writes: 'cache writes: {v}% of weighted usage', per_turn: '{v} calls per prompt',
      range_sub: '{a} – {b}', explain: 'explain', total: 'Total', no_data: 'no data',
      st_good: 'good', st_minor: 'minor', st_warn: 'needs work', st_bad: 'bad', st_na: 'not rated',
      zoom_dates: 'Narrowed to {r} (selected on a chart)', zoom_calls: 'Narrowed to calls {a}–{b} (selected on a chart)',
      zoom_back: '↺ Back to the chosen range', zoom_back_s: '↺ Show the whole session'
    }
  };
  var lang = document.documentElement.lang === 'pl' ? 'pl' : 'en';

  function t(key, vars) {
    var s = (I18N[lang] && I18N[lang][key]) || I18N.en[key] || key;
    if (vars) {
      // plural forms: {n|one|few|many} in Polish (1 / 2-4 except 12-14 / the rest), {n|one|other} in English
      s = s.replace(/\{(\w+)\|([^}]+)\}/g, function (m, k, forms) {
        return vars[k] != null ? plural(vars[k], forms.split('|')) : m;
      });
      s = s.replace(/\{(\w+)\}/g, function (m, k) { return vars[k] != null ? vars[k] : m; });
    }
    return s;
  }

  function plural(n, f) {
    n = Math.abs(parseFloat(String(n).replace(/\s/g, '').replace(',', '.')));
    if (lang !== 'pl') return n === 1 ? f[0] : f[f.length > 1 ? 1 : 0];
    if (n === 1) return f[0];
    var i = n % 10, j = n % 100;
    if (n === Math.floor(n) && i >= 2 && i <= 4 && !(j >= 12 && j <= 14)) return f[1];
    return f[2] || f[1];
  }

  // ------------------------------------------------------------------ DOM and formatting

  /* h('div.card', {title: 'x', onclick: fn}, [children | text]) */
  function h(sel, attrs, kids) {
    var m = sel.split('.'), e = document.createElement(m[0] || 'div');
    if (m.length > 1) e.className = m.slice(1).join(' ');
    if (attrs && (typeof attrs !== 'object' || Array.isArray(attrs) || attrs.nodeType)) { kids = attrs; attrs = null; }
    for (var k in attrs || {}) {
      var v = attrs[k];
      if (v == null || v === false) continue;
      if (k.slice(0, 2) === 'on') e.addEventListener(k.slice(2), v);
      else if (k === 'html') e.innerHTML = v; // only for trusted, static markup (icons)
      else e.setAttribute(k, v === true ? '' : v);
    }
    (Array.isArray(kids) ? kids : kids == null ? [] : [kids]).forEach(function (c) {
      if (c == null || c === false) return;
      e.appendChild(c.nodeType ? c : document.createTextNode(String(c)));
    });
    return e;
  }

  function dec(s) { return lang === 'pl' ? s.replace('.', ',') : s; } // decimal comma in Polish

  var fmt = {
    tok: function (n) { return Charts.fmtTok(n); },
    int: function (n) { return String(Math.round(+n || 0)).replace(/\B(?=(\d{3})+(?!\d))/g, ' '); },
    pct: function (n, d) { return n == null ? '—' : dec((+n).toFixed(d == null ? 1 : d)) + '%'; },
    num: function (n, d) { return dec((+n || 0).toFixed(d == null ? 1 : d)); },
    date: function (iso, opt) {
      if (!iso) return '—';
      var p = String(iso).slice(0, 10).split('-');
      var d = new Date(+p[0], +p[1] - 1, +p[2]);
      return d.toLocaleDateString(lang, opt || { day: 'numeric', month: 'short' });
    },
    datetime: function (iso) {
      var d = new Date(iso);
      return isNaN(d) ? '—' : d.toLocaleString(lang, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
    },
    time: function (iso) {
      var d = new Date(iso);
      return isNaN(d) ? '—' : d.toLocaleTimeString(lang, { hour: '2-digit', minute: '2-digit' });
    }
  };

  function isoDay(d) {
    return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
  }
  function daysAgo(n) { var d = new Date(); d.setDate(d.getDate() - n); return isoDay(d); }
  var DAY_RE = /^\d{4}-\d{2}-\d{2}$/;

  // ------------------------------------------------------------------ icons (static markup)

  var P = {
    overview: '<rect x="3" y="3" width="7" height="9" rx="1.5"/><rect x="14" y="3" width="7" height="5" rx="1.5"/><rect x="14" y="12" width="7" height="9" rx="1.5"/><rect x="3" y="16" width="7" height="5" rx="1.5"/>',
    habits: '<path d="M9 11l3 3 8-8"/><path d="M20 12v6a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h9"/>',
    cache: '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v6c0 1.7 3.6 3 8 3s8-1.3 8-3V5"/><path d="M4 11v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6"/>',
    context: '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/><path d="M8 8h8M8 12h5"/>',
    tools: '<path d="M14.7 6.3a4 4 0 0 0-5.4 5.4L3 18l3 3 6.3-6.3a4 4 0 0 0 5.4-5.4l-2.5 2.5-2.5-.5-.5-2.5z"/>',
    agents: '<circle cx="12" cy="5" r="2.6"/><circle cx="5" cy="18.5" r="2.6"/><circle cx="19" cy="18.5" r="2.6"/><path d="M12 7.6v4.4M5 15.9V14a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v1.9"/>',
    models: '<path d="M12 2l9 5-9 5-9-5z"/><path d="M3 12l9 5 9-5"/><path d="M3 17l9 5 9-5"/>',
    sessions: '<path d="M8 6h13M8 12h13M8 18h13"/><circle cx="3.5" cy="6" r="1"/><circle cx="3.5" cy="12" r="1"/><circle cx="3.5" cy="18" r="1"/>',
    trend: '<path d="M3 17l6-6 4 4 8-8"/><path d="M15 7h6v6"/>',
    work: '<path d="M4 20h16"/><rect x="5" y="11" width="3" height="6" rx="1"/><rect x="10.5" y="7" width="3" height="10" rx="1"/><path d="M16 15l2.5-8 2.5 3"/>',
    reload: '<path d="M21 12a9 9 0 1 1-2.6-6.4"/><path d="M21 3v6h-6"/>',
    sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
    moon: '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>',
    lock: '<rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    data: '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
    alert: '<circle cx="12" cy="12" r="9"/><path d="M12 7v6M12 16.5v.5"/>',
    empty: '<path d="M3 7l9-4 9 4v10l-9 4-9-4z"/><path d="M3 7l9 4 9-4M12 11v10"/>',
    soon: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    copy: '<rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V6a2 2 0 0 1 2-2h8"/>',
    check: '<path d="M5 12.5l4.5 4.5L19 7"/>',
    spark: '<path d="M12 3l2.2 5.6L20 11l-5.8 2.4L12 19l-2.2-5.6L4 11l5.8-2.4z"/>',
    good: '<circle cx="12" cy="12" r="10" fill="currentColor" stroke="none"/><path d="M7.5 12.5l3 3 6-6.5" stroke="var(--card)" stroke-width="2.4"/>',
    minor: '<circle cx="12" cy="12" r="10" fill="currentColor" stroke="none"/><path d="M12 7.5v5.5M12 16.4v.4" stroke="var(--card)" stroke-width="2.4"/>',
    warn: '<path d="M12 2.5l10 18H2z" fill="currentColor" stroke="none"/><path d="M12 9v5M12 17v.4" stroke="var(--card)" stroke-width="2.4"/>',
    bad: '<path d="M8 2h8l6 6v8l-6 6H8l-6-6V8z" fill="currentColor" stroke="none"/><path d="M8.5 8.5l7 7M15.5 8.5l-7 7" stroke="var(--card)" stroke-width="2.4"/>',
    na: '<circle cx="12" cy="12" r="9.5" fill="none" stroke-dasharray="3 2.6"/><path d="M8 12h8"/>'
  };
  function icon(name, cls) {
    return '<svg ' + (cls ? 'class="' + cls + '" ' : '') + 'viewBox="0 0 24 24" fill="none" stroke="currentColor" ' +
      'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + P[name] + '</svg>';
  }
  function iconEl(name, cls) { return h('span', { html: icon(name, cls) }).firstChild; }

  // ------------------------------------------------------------------ state and routing

  var NAV = ['overview', 'habits', 'work', 'cache', 'context', 'tools', 'agents', 'models', 'sessions', 'trend'];
  var PERIODS = ['7d', '30d', 'all', 'custom'];
  var DEFAULT_PERIOD = '7d';
  /* Trend needs weeks of history: without an explicit `p` in the hash it covers the whole loaded history
     (route.p = 'all', route.pset = false); an explicit period in the hash applies as everywhere else */
  var VIEWS = {};
  var S = { meta: null, route: null, seq: 0, ctrl: null, view: null, lastKey: null };

  function parseHash() {
    var raw = location.hash.replace(/^#\/?/, ''), qi = raw.indexOf('?');
    var path = qi < 0 ? raw : raw.slice(0, qi), q = new URLSearchParams(qi < 0 ? '' : raw.slice(qi + 1));
    var parts = path.split('/').filter(Boolean);
    var r = { view: parts[0] || 'overview', arg: parts.slice(1).map(decodeURIComponent).join('/') || null,
      p: q.get('p') || (parts[0] === 'trend' ? 'all' : DEFAULT_PERIOD), pset: q.has('p'), from: q.get('from'), to: q.get('to'),
      project: q.get('project'), model: q.get('model'), z: q.get('z'), extra: {} };
    q.forEach(function (v, k) { if (['p', 'from', 'to', 'project', 'model', 'z'].indexOf(k) < 0) r.extra[k] = v; });
    return r;
  }

  /* drop values the data does not know, so a stale link still opens */
  function cleanRoute(r) {
    if (!VIEWS[r.view]) { r.view = 'overview'; r.arg = null; }
    if (PERIODS.indexOf(r.p) < 0) { r.pset = false; r.p = r.view === 'trend' ? 'all' : DEFAULT_PERIOD; }
    if (r.from && !DAY_RE.test(r.from)) r.from = null;
    if (r.to && !DAY_RE.test(r.to)) r.to = null;
    if (r.from && r.to && r.from > r.to) { var x = r.from; r.from = r.to; r.to = x; }
    if (r.p !== 'custom') { r.from = r.to = null; }
    if (r.z && !zoomOf(r)) r.z = null;
    var m = S.meta;
    if (m) {
      if (r.project && !m.projects.some(function (p) { return p.key === r.project; })) r.project = null;
      if (r.model && !m.models.some(function (p) { return p.key === r.model; })) r.model = null;
    }
    return r;
  }

  /* the temporary narrowing of a view, set by dragging across a chart (`z` in the hash):
     {dates: [from, to]} on the views over dates ("2026-11-12_2026-11-18"),
     {calls: [a, b]} on the session view ("12-40": calls of its timeline); null when absent or invalid */
  function zoomOf(r) {
    var z = r && r.z, m;
    if (!z) return null;
    if (r.view === 'session') {
      m = /^(\d{1,9})-(\d{1,9})$/.exec(z);
      return m && +m[1] <= +m[2] ? { calls: [+m[1], +m[2]] } : null;
    }
    m = /^(\d{4}-\d{2}-\d{2})_(\d{4}-\d{2}-\d{2})$/.exec(z);
    return m && m[1] <= m[2] ? { dates: [m[1], m[2]] } : null;
  }

  function buildHash(r) {
    var q = new URLSearchParams();
    if (r.p && (r.view === 'trend' ? r.pset : r.p !== DEFAULT_PERIOD)) q.set('p', r.p);
    if (r.p === 'custom') { if (r.from) q.set('from', r.from); if (r.to) q.set('to', r.to); }
    if (r.project) q.set('project', r.project);
    if (r.model) q.set('model', r.model);
    if (r.z) q.set('z', r.z);
    for (var k in r.extra || {}) if (r.extra[k] != null && r.extra[k] !== '') q.set(k, r.extra[k]);
    var s = q.toString();
    return '#/' + r.view + (r.arg ? '/' + encodeURIComponent(r.arg) : '') + (s ? '?' + s : '');
  }

  /* the period when the view changes: Trend without an explicit period shows everything, the others 7 days */
  function switchView(r, from) {
    if (r.view === from.view) return r;
    if (from.view === 'trend' && !from.pset && r.p === from.p) r.p = DEFAULT_PERIOD;
    if (r.view === 'trend') { r.pset = r.p !== DEFAULT_PERIOD; if (!r.pset) r.p = 'all'; }
    return r;
  }

  /* a link to a view that keeps the current filters; changes overrides them */
  function link(view, changes) {
    var cur = S.route || parseHash();
    // the temporary narrowing stays on links that only change a filter of the same view
    var r = Object.assign({}, cur, { view: view, arg: null, extra: {}, z: view === cur.view ? cur.z : null }, changes || {});
    if (changes && 'p' in changes) r.pset = true;
    return buildHash(changes && 'p' in changes ? r : switchView(r, cur));
  }

  function go(changes) {
    var r = Object.assign({}, S.route, changes || {});
    if (changes && 'p' in changes) r.pset = true;
    else if (changes && changes.view) switchView(r, S.route);
    if (changes && !('extra' in changes) && changes.view && changes.view !== S.route.view) r.extra = {};
    // another view or another period: the selection made on a chart no longer applies
    if (changes && !('z' in changes) && (changes.view || 'p' in changes || 'from' in changes || 'to' in changes)) r.z = null;
    var hash = buildHash(cleanRoute(r));
    if (hash === location.hash) render(); else location.hash = hash;
  }

  /* the API filters of a route: presets are counted back from today */
  function apiFilters(r, ignoreZoom) {
    var f = {};
    if (r.p === '7d') f.from = daysAgo(6);
    else if (r.p === '30d') f.from = daysAgo(29);
    else if (r.p === 'custom') { if (r.from) f.from = r.from; if (r.to) f.to = r.to; }
    if (r.project) f.project = r.project;
    if (r.model) f.model = r.model;
    var z = ignoreZoom ? null : zoomOf(r);
    if (z && z.dates) { // the selected days, never wider than the period the filter bar chose
      var from = f.from && f.from > z.dates[0] ? f.from : z.dates[0];
      var to = f.to && f.to < z.dates[1] ? f.to : z.dates[1];
      if (from <= to) { f.from = from; f.to = to; }
    }
    return f;
  }

  // ------------------------------------------------------------------ narrowing a view from a chart

  function addDays(iso, n) {
    var p = iso.split('-'), d = new Date(+p[0], +p[1] - 1, +p[2] + n);
    return isoDay(d);
  }

  function setZoom(z) {
    var extra = Object.assign({}, S.route.extra);
    delete extra.o; // a page of a list makes no sense in another range
    go({ z: z, extra: extra });
  }

  /* chart columns a..b (inclusive; keys = ISO date of each column, kind day|week) become the range of the
     whole view: a day column is that day, a week column its Monday..Sunday */
  function zoomDates(keys, kind, a, b) {
    var from = keys[a], to = kind === 'week' ? addDays(keys[b], 6) : keys[b];
    if (!from || !to) return;
    var base = apiFilters(S.route, true), today = isoDay(new Date());
    if (base.from && from < base.from) from = base.from;
    if (base.to && to > base.to) to = base.to;
    if (to > today) to = today;
    if (from > to) return;
    setZoom(from + '_' + to);
  }

  /* the session view: calls a..b of its timeline (indexes in the whole session) */
  function zoomCalls(a, b) { setZoom(Math.min(a, b) + '-' + Math.max(a, b)); }

  function zoomReset() { if (S.route && S.route.z) setZoom(null); }

  /* the bar above the view while a chart selection narrows it */
  function updateZoomBar(r) {
    var z = zoomOf(r), bar = document.getElementById('zoombar');
    if (!z) { if (bar) bar.remove(); return; }
    if (!bar) {
      bar = h('div.view-zoom', { id: 'zoombar', role: 'status' });
      var root = document.getElementById('view');
      root.parentNode.insertBefore(bar, root);
    }
    var text = z.dates ? t('zoom_dates', { r: rangeLabel(z.dates[0], z.dates[1]) })
      : t('zoom_calls', { a: z.calls[0] + 1, b: z.calls[1] + 1 });
    bar.textContent = '';
    bar.appendChild(h('span', text));
    bar.appendChild(h('button', { type: 'button', onclick: zoomReset }, t(z.dates ? 'zoom_back' : 'zoom_back_s')));
  }

  /* "12–18 lis", "28 paź – 3 lis", "12 lis" (the year only when it is not this one) */
  function rangeLabel(a, b) {
    var yr = a.slice(0, 4) !== String(new Date().getFullYear()) || b.slice(0, 4) !== a.slice(0, 4);
    var o = yr ? { day: 'numeric', month: 'short', year: 'numeric' } : null;
    if (a === b) return fmt.date(a, o);
    if (a.slice(0, 7) === b.slice(0, 7)) return String(+a.slice(8)) + '–' + fmt.date(b, o);
    return fmt.date(a, o) + ' – ' + fmt.date(b, o);
  }

  // ------------------------------------------------------------------ API

  function ApiError(message, status) { this.message = message; this.status = status; }

  function api(path, params, opts) {
    var q = new URLSearchParams();
    for (var k in params || {}) if (params[k] != null && params[k] !== '') q.set(k, params[k]);
    var url = '/api/' + path + (q.toString() ? '?' + q : '');
    return fetch(url, Object.assign({ headers: { Accept: 'application/json' } }, opts || {}))
      .catch(function (e) {
        if (e && e.name === 'AbortError') throw e;
        throw new ApiError(t('err_conn'), 0);
      })
      .then(function (res) {
        return res.json().catch(function () { return {}; }).then(function (body) {
          if (!res.ok) throw new ApiError(body.error || ('HTTP ' + res.status), res.status);
          return body;
        });
      });
  }

  // ------------------------------------------------------------------ tooltip for "?" marks

  function help(key) {
    var text = S.meta && S.meta.help && S.meta.help[key];
    if (!text) return null;
    return h('button.q', { type: 'button', 'aria-label': t('explain'), 'data-tip': text }, '?');
  }
  function showQ(q) {
    var r = q.getBoundingClientRect();
    Charts.tip.show(r.left + r.width / 2, r.bottom, q.getAttribute('data-tip'), true);
  }
  document.addEventListener('mouseover', function (e) { var q = e.target.closest && e.target.closest('.q'); if (q) showQ(q); });
  document.addEventListener('mouseout', function (e) { if (e.target.closest && e.target.closest('.q')) Charts.tip.hide(); });
  document.addEventListener('focusin', function (e) {
    var q = e.target.closest && e.target.closest('.q');
    if (q && q.matches(':focus-visible')) showQ(q);
  });
  document.addEventListener('focusout', function () { Charts.tip.hide(); });
  document.addEventListener('click', function (e) {
    var q = e.target.closest && e.target.closest('.q');
    if (q) showQ(q);
  });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') { Charts.tip.hide(); closeNav(); } });

  // ------------------------------------------------------------------ shared UI pieces

  function status(st, name) {
    return h('span.st.st-' + st, [iconEl(st), name || t('st_' + st)]);
  }

  function card(o) {
    var c = h('div.card' + (o.cls ? '.' + o.cls : ''));
    var lbl = h('div.lbl', [o.label, o.help ? help(o.help) : null]);
    var val = h('div.val', o.value == null ? '—' : o.value);
    if (o.unit) val.appendChild(h('small' + (o.unit.length > 2 ? '.word' : ''), o.unit));
    c.appendChild(lbl);
    if (o.raw != null) { // both token counts, side by side
      val.appendChild(h('small', t('w_short_n')));
      c.appendChild(h('div.vals', [val, h('div.val2', [fmt.tok(o.raw), h('small', t('raw_short'))])]));
    } else c.appendChild(val);
    if (o.sub) c.appendChild(h('div.sub', o.sub));
    if (o.corner) { c.classList.add('has-corner'); o.corner.classList.add('corner'); c.appendChild(o.corner); }
    if (o.viz) c.appendChild(h('div.viz', o.viz));
    return c;
  }

  function qTip(text) { return h('button.q', { type: 'button', 'aria-label': t('explain'), 'data-tip': text }, '?'); }

  /* an explanation under a title: the first sentences, the rest behind "more" when the text is long */
  var HINT_MAX = 190, openHints = {};
  function hint(text, cls) {
    var p = h('p.hint' + (cls ? '.' + cls : '')), head = '', rest = '';
    if (text.length > HINT_MAX + 40) {
      (text.match(/[^]+?[.!?][”)]?(?=\s+[A-ZĄĆĘŁŃÓŚŹŻ„“]|$)/g) || [text]).forEach(function (s) {
        if (!head || (!rest && head.length + s.length <= HINT_MAX)) head += s; else rest += s;
      });
    }
    if (rest.trim().length < 40) { p.textContent = text; return p; }
    var tail = h('span', rest + ' '), btn = h('button.hint-more', { type: 'button', onclick: function () {
      openHints[text] = !openHints[text]; sync();
    } });
    function sync() {
      tail.hidden = !openHints[text];
      btn.textContent = t(openHints[text] ? 'less' : 'more');
      btn.setAttribute('aria-expanded', openHints[text] ? 'true' : 'false');
    }
    sync();
    [head, tail, ' ', btn].forEach(function (x) { p.appendChild(x.nodeType ? x : document.createTextNode(x)); });
    return p;
  }

  /* opts: hint (text under the title), help (key of a "?" text), tip (text of a "?") */
  function panel(title, opts) {
    opts = opts || {};
    var p = h('section.panel');
    p.appendChild(h('h2', [title, opts.help ? help(opts.help) : null, opts.tip ? qTip(opts.tip) : null]));
    if (opts.hint) p.appendChild(hint(opts.hint));
    return p;
  }

  /* a table in a box that scrolls sideways; the box shows a shadow on the side with hidden columns */
  var tblRo = typeof ResizeObserver === 'function' ? new ResizeObserver(function (list) {
    list.forEach(function (x) { edges(x.target.closest('.tbl-wrap')); });
  }) : null;
  function edges(wrap) {
    if (!wrap) return;
    var max = wrap.scrollWidth - wrap.clientWidth;
    wrap.parentNode.classList.toggle('cut-l', wrap.scrollLeft > 2);
    wrap.parentNode.classList.toggle('cut-r', wrap.scrollLeft < max - 2);
  }
  function tableBox(tbl, cls) {
    var wrap = h('div.tbl-wrap', tbl);
    wrap.addEventListener('scroll', function () { edges(wrap); }, { passive: true });
    if (tblRo) { tblRo.observe(wrap); tblRo.observe(tbl); }
    return h('div.tbl-box' + (cls ? '.' + cls : ''), wrap);
  }
  /* a header cell; on number columns the "?" stands before the name, so the name ends above the numbers */
  function headCell(c, onSort) {
    var th = h('th' + (c.num ? '.n' : ''), { scope: 'col', title: c.title });
    var q = c.help ? help(c.help) : null;
    var name = c.sort === false ? h('span', c.label) : h('button', { type: 'button', onclick: onSort }, c.label);
    th.appendChild(h('span.hd', c.num ? [q, name] : [name, q])); // a number column ends with its name
    return th;
  }

  /* sortable table: cols [{key, label, num?, fmt(v, row)?, help?, sort?: false, cls?, value(row)?}]
     opts {sort: key, dir: 'desc'|'asc', onRow(row), limit, sel(row) -> marked,
     detail(row) -> node: a click opens it in a row of its own under the clicked one, the next click closes it;
     open: [[row, node]] already opened (shared by the redraws of one table)} */
  function table(cols, rows, opts) {
    opts = opts || {};
    var sortKey = opts.sort || null, dir = opts.dir || 'desc', open = opts.open || [];
    var tbl = h('table.tbl' + (opts.detail ? '.has-detail' : '')), thead = h('thead'), tbody = h('tbody');
    var hr = h('tr');
    function val(c, r) { return c.value ? c.value(r) : r[c.key]; }
    cols.forEach(function (c) {
      var th = headCell(c, function () {
        if (sortKey === c.key) dir = dir === 'desc' ? 'asc' : 'desc';
        else { sortKey = c.key; dir = c.num ? 'desc' : 'asc'; }
        fill();
      });
      th._col = c;
      hr.appendChild(th);
    });
    thead.appendChild(hr);
    function opened(row) { return open.filter(function (x) { return x[0] === row; })[0]; }
    function mark(tr, on) { tr.classList.toggle('sel', on); tr.setAttribute('aria-expanded', on ? 'true' : 'false'); }
    function detailRow(node) { return h('tr.detail', h('td', { colspan: cols.length }, h('div.detail-in', node))); }
    function toggle(row, tr) {
      var x = opened(row);
      if (x) { open.splice(open.indexOf(x), 1); tr.nextSibling.remove(); }
      else { x = [row, opts.detail(row)]; open.push(x); tr.after(detailRow(x[1])); }
      mark(tr, !!opened(row));
    }
    var onRow = opts.detail ? toggle : opts.onRow;
    function fill() {
      var col = cols.filter(function (c) { return c.key === sortKey; })[0];
      var list = rows.slice();
      if (col) list.sort(function (a, b) {
        var x = val(col, a), y = val(col, b);
        if (x == null) return 1; if (y == null) return -1;
        var r = typeof x === 'number' && typeof y === 'number' ? x - y : String(x).localeCompare(String(y), lang);
        return dir === 'desc' ? -r : r;
      });
      if (opts.limit) list = list.slice(0, opts.limit);
      Array.prototype.forEach.call(hr.children, function (th) {
        if (th._col.key === sortKey) th.setAttribute('aria-sort', dir === 'desc' ? 'descending' : 'ascending');
        else th.removeAttribute('aria-sort');
      });
      tbody.textContent = '';
      list.forEach(function (row) {
        var tr = h('tr' + (onRow ? '.click' : '') + (opts.sel && opts.sel(row) ? '.sel' : ''));
        cols.forEach(function (c) {
          var v = val(c, row), out = c.fmt ? c.fmt(v, row) : v;
          var td = h('td' + (c.num ? '.n' : '') + (c.cls ? '.' + c.cls : ''), out == null ? '' : out);
          if (c.cls && c.cls.indexOf('t') >= 0 && typeof out === 'string') td.title = out;
          tr.appendChild(td);
        });
        if (onRow) {
          tr.tabIndex = 0;
          tr.addEventListener('click', function () { onRow(row, tr); });
          tr.addEventListener('keydown', function (e) { if (e.key === 'Enter' && e.target === tr) onRow(row, tr); });
        }
        tbody.appendChild(tr);
        if (opts.detail) {
          mark(tr, !!opened(row));
          if (opened(row)) tbody.appendChild(detailRow(opened(row)[1]));
        }
      });
    }
    fill();
    tbl.appendChild(thead); tbl.appendChild(tbody);
    return tableBox(tbl);
  }

  function stateBox(kind, title, text, action) {
    return h('div.state' + (kind === 'err' ? '.err' : ''), { role: kind === 'err' ? 'alert' : null }, [
      iconEl(kind === 'err' ? 'alert' : kind), h('h2', title), text ? h('p', text) : null, action || null]);
  }

  function toast(msg) {
    var el = document.getElementById('toast');
    el.textContent = msg;
    el.classList.add('show');
    clearTimeout(toast._t);
    toast._t = setTimeout(function () { el.classList.remove('show'); }, 3200);
  }

  // ------------------------------------------------------------------ chrome: nav, filters, footer

  function buildNav() {
    var ul = document.getElementById('nav');
    ul.textContent = '';
    NAV.forEach(function (key) {
      var a = h('a', { href: link(key, { z: null }), 'data-view': key, html: icon(key) });
      a.appendChild(h('span', t('v_' + key)));
      a.addEventListener('click', closeNav);
      ul.appendChild(h('li', a));
    });
  }

  function updateNav() {
    Array.prototype.forEach.call(document.querySelectorAll('#nav a'), function (a) {
      var key = a.getAttribute('data-view');
      a.href = link(key, { z: null });
      if (key === S.route.view || (key === 'sessions' && S.route.view === 'session')) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
    });
  }

  var F = {};
  function buildFilters() {
    var box = document.getElementById('filters');
    box.textContent = '';
    F.seg = h('div.seg', { role: 'group', 'aria-label': t('period') });
    PERIODS.forEach(function (p) {
      F.seg.appendChild(h('button', { type: 'button', 'data-p': p, 'aria-pressed': 'false', onclick: function () {
        if (p === 'custom') {
          var m = S.meta.range || {};
          var from = apiFilters(S.route).from || m.from;
          if (m.from && from < m.from) from = m.from; // start where the data starts
          go({ p: 'custom', from: from, to: m.to });
        } else go({ p: p });
      } }, t('p_' + p)));
    });
    F.from = h('input.ctl', { type: 'date', 'aria-label': t('from') });
    F.to = h('input.ctl', { type: 'date', 'aria-label': t('to') });
    function onRange() {
      if (F.from.value && F.to.value && F.from.value <= F.to.value) go({ p: 'custom', from: F.from.value, to: F.to.value });
    }
    F.from.addEventListener('change', onRange);
    F.to.addEventListener('change', onRange);
    F.range = h('div.range', [F.from, h('span', '–'), F.to]);
    F.project = h('select.ctl', { 'aria-label': t('project'), onchange: function () { go({ project: F.project.value || null }); } });
    F.model = h('select.ctl', { 'aria-label': t('model'), onchange: function () { go({ model: F.model.value || null }); } });
    F.reload = h('button.btn', { type: 'button', title: t('reload'), onclick: reload, html: icon('reload') });
    F.reload.appendChild(h('span', t('reload')));
    F.theme = h('button.btn.icon.theme-btn', { type: 'button', onclick: toggleTheme,
      html: icon('sun', 'sun') + icon('moon', 'moon') });
    F.lang = h('button.btn.lang-btn', { type: 'button', onclick: toggleLang,
      title: t('lang_switch'), 'aria-label': t('lang_switch') },
      ['pl', 'en'].map(function (l) { return h('span' + (l === lang ? '.on' : ''), l.toUpperCase()); }));
    [F.seg, F.range, F.project, F.model, h('div.acts', [F.reload, F.lang, F.theme])].forEach(function (e) { box.appendChild(e); });
    fillSelects();
  }

  function fillSelects() {
    function fill(sel, items, allLabel) {
      sel.textContent = '';
      sel.appendChild(h('option', { value: '' }, allLabel));
      items.forEach(function (it) {
        sel.appendChild(h('option', { value: it.key, title: it.name + ' · ' + t('calls_n', { n: fmt.int(it.calls) }) }, proj(it.name)));
      });
    }
    fill(F.project, S.meta.projects, t('all_projects'));
    fill(F.model, S.meta.models, t('all_models'));
    var r = S.meta.range || {};
    [F.from, F.to].forEach(function (i) { if (r.from) i.min = r.from; else i.removeAttribute('min'); });
    // the range can reach today even when the data ends earlier
    [F.from, F.to].forEach(function (i) { i.max = isoDay(new Date()); });
  }

  function updateFilters() {
    var r = S.route;
    Array.prototype.forEach.call(F.seg.children, function (b) {
      b.setAttribute('aria-pressed', b.getAttribute('data-p') === r.p ? 'true' : 'false');
    });
    F.range.hidden = r.p !== 'custom';
    if (r.p === 'custom') { F.from.value = r.from || ''; F.to.value = r.to || ''; }
    F.project.value = r.project || '';
    F.model.value = r.model || '';
    F.project.classList.toggle('on', !!r.project);
    F.model.classList.toggle('on', !!r.model);
  }

  function buildFooter() {
    var m = S.meta, foot = document.getElementById('side-foot');
    foot.textContent = '';
    if (m.private) {
      var b = h('span.badge', { title: t('private_tip'), html: icon('lock') });
      b.appendChild(h('span', t('private')));
      foot.appendChild(b);
    }
    var when = h('div.row', { title: m.loaded_at, html: icon('clock') });
    when.appendChild(h('span', t('loaded', { t: fmt.datetime(m.loaded_at) })));
    foot.appendChild(when);
    var data = h('div.row', { html: icon('data') });
    data.appendChild(h('span', t('calls_n', { n: fmt.int(m.n_calls) }) + ' · ' +
      (m.days ? t('last_days', { n: m.days }) : t('whole'))));
    foot.appendChild(data);
    foot.appendChild(h('div', 'claude-token-report ' + m.version));
  }

  // ------------------------------------------------------------------ theme and narrow-screen menu

  var dark = window.matchMedia ? matchMedia('(prefers-color-scheme: dark)') : null;
  function effTheme() {
    var set = document.documentElement.getAttribute('data-theme');
    return set || (dark && dark.matches ? 'dark' : 'light');
  }
  function syncTheme() {
    var eff = effTheme();
    document.documentElement.setAttribute('data-eff', eff);
    if (F.theme) {
      var label = eff === 'dark' ? t('theme_light') : t('theme_dark');
      F.theme.title = label; F.theme.setAttribute('aria-label', label);
    }
  }
  function toggleTheme() {
    var next = effTheme() === 'dark' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', next);
    try { localStorage.setItem('ctr-theme', next); } catch (e) { /* private browsing */ }
    syncTheme();
    if (S.view) redrawCharts();
  }
  if (dark && dark.addEventListener) dark.addEventListener('change', syncTheme);

  /* a project path by its last folder (with the parent when two projects share the folder name): a long
     path cut at the end would look the same for every project; the full path is in the title */
  function proj(name) {
    var m = /^(.*?)( \[worktree.*\])?$/.exec(name || ''), parts = m[1].split(/[\\/]/).filter(Boolean);
    if (parts.length < 2) return name || '';
    var last = parts[parts.length - 1];
    var twin = ((S.meta && S.meta.projects) || []).some(function (p) {
      var o = p.name.replace(/ \[worktree.*\]$/, '');
      return o !== m[1] && o.split(/[\\/]/).filter(Boolean).pop() === last;
    });
    return (twin ? parts[parts.length - 2] + '/' : '') + last + (m[2] || '');
  }

  /* a long path by its end: the start is the same for most files */
  function tail(path, max) {
    path = String(path || ''); max = max || 40;
    if (path.length <= max || !/^[~.\/\w-]*\/[^\s]*$/.test(path)) return path;
    var parts = path.split('/'), out = parts.pop();
    while (parts.length && out.length + parts[parts.length - 1].length + 3 <= max) out = parts.pop() + '/' + out;
    return '…/' + out;
  }

  /* Weighted and raw tokens always stand together (there is no switch): wpair "1,2M ważone · 15M surowe" in a
     sentence, card({raw}) and two table columns elsewhere. */
  function wpair(weighted, raw) {
    return raw == null ? t('w_only', { w: fmt.tok(weighted) }) : t('w_pair', { w: fmt.tok(weighted), r: fmt.tok(raw) });
  }

  /* the language lives in a cookie: the server answers the page and the API in it (texts of the
     API too), so a reload is enough; the hash keeps the view and the filters */
  function toggleLang() {
    var next = lang === 'pl' ? 'en' : 'pl';
    document.cookie = 'ctr-lang=' + next + '; path=/; max-age=31536000; SameSite=Lax';
    location.reload();
  }

  function redrawCharts() { // colours come from CSS variables, nothing to redraw; kept for views that cache SVG
    Array.prototype.forEach.call(document.querySelectorAll('.chart'), function (c) { if (c._draw) c._draw(); });
  }

  function closeNav() {
    document.body.classList.remove('nav-open');
    var b = document.getElementById('menu-btn');
    if (b) b.setAttribute('aria-expanded', 'false');
  }

  // ------------------------------------------------------------------ rendering a view

  function render() {
    if (!S.meta) return;
    var r = cleanRoute(parseHash());
    var canonical = buildHash(r);
    if (canonical !== location.hash && location.hash) { history.replaceState(null, '', canonical); }
    S.route = r;
    updateNav();
    updateFilters();
    var view = VIEWS[r.view];
    document.getElementById('title').textContent = t('v_' + r.view);
    document.title = t('v_' + r.view) + ' · claude-token-report';
    var root = document.getElementById('view');
    var filters = apiFilters(r);
    updateZoomBar(r);
    var key = r.view + '|' + (r.arg || '') + '|' + JSON.stringify(filters) + '|' + JSON.stringify(r.extra) + '|' + (r.z || '');
    if (key === S.lastKey && !render.force) return;
    render.force = false;
    S.lastKey = key;
    if (S.ctrl) S.ctrl.abort();
    if (S.cleanup) S.cleanup();
    var seq = ++S.seq, ctrl = typeof AbortController === 'function' ? new AbortController() : null;
    S.ctrl = ctrl;
    Charts.tip.hide();
    var ctx = { route: r, filters: filters, meta: S.meta, arg: r.arg, extra: r.extra, zoom: zoomOf(r) };
    var eps = typeof view.endpoints === 'function' ? view.endpoints(ctx) : (view.endpoints || []);
    S.last = null;
    if (!eps.length) { root.textContent = ''; S.view = r.view; S.last = { key: key, view: r.view, def: view, data: {}, ctx: ctx }; view.render(root, {}, ctx); return; }

    // keep the old content dimmed when only the filters changed, else show the view's skeleton
    var sameView = S.view === r.view && root.firstChild;
    if (sameView) root.classList.add('stale');
    else { root.textContent = ''; (view.skeleton || skeletonCards)(root); }
    document.body.classList.add('loading');
    var started = Date.now(), waitEl = null;
    var timer = setInterval(function () {
      var s = Math.round((Date.now() - started) / 1000);
      if (s < 2) return;
      if (!waitEl) {
        waitEl = h('div.wait', { role: 'status' }, [h('i'), h('span'), h('span.sr')]);
        waitEl.title = t('computing_hint');
        root.parentNode.insertBefore(waitEl, root);
      }
      waitEl.children[1].textContent = t('computing', { s: s }) + ' ';
    }, 500);
    S.cleanup = done;
    function done() {
      S.cleanup = null;
      clearInterval(timer);
      if (waitEl && waitEl.parentNode) waitEl.parentNode.removeChild(waitEl);
      document.body.classList.remove('loading');
      root.classList.remove('stale');
    }
    Promise.all(eps.map(function (ep) {
      var params = Object.assign({}, filters, (view.params && view.params(ep, ctx)) || {});
      return api(ep, params, ctrl ? { signal: ctrl.signal } : null);
    })).then(function (results) {
      if (seq !== S.seq) return;
      done();
      var data = {};
      eps.forEach(function (ep, i) { data[ep] = results[i]; });
      root.textContent = '';
      S.view = r.view;
      var isEmpty = results.some(function (x) { return x && x.empty; });
      if (isEmpty && !view.allowEmpty) {
        root.appendChild(stateBox('empty', t('empty_title'), t('empty_text'), r.p !== 'all' || r.project || r.model
          ? h('button.btn', { type: 'button', onclick: function () { go({ p: 'all', project: null, model: null }); } }, t('show_all'))
          : null));
        return;
      }
      S.last = { key: key, view: r.view, def: view, data: data, ctx: ctx };
      view.render(root, data, ctx);
    }).catch(function (e) {
      if (e && e.name === 'AbortError') return;
      if (seq !== S.seq) return;
      done();
      S.view = null;
      S.lastKey = null;
      root.textContent = '';
      root.appendChild(stateBox('err', t('err_title'), e && e.message ? e.message : String(e),
        h('button.btn', { type: 'button', onclick: function () { render.force = true; render(); } }, t('retry'))));
    });
  }

  function skeletonCards(root) {
    var box = h('div.cards');
    for (var i = 0; i < 6; i++) {
      box.appendChild(h('div.card' + (i === 0 ? '.hero' : ''), { 'aria-hidden': 'true' },
        [h('div.skel.l', '.'), h('div.skel.v', '.'), h('div.skel.s', '.')]));
    }
    root.appendChild(box);
  }

  function reload() {
    var b = F.reload;
    b.disabled = true; b.classList.add('busy');
    b.lastChild.textContent = t('reloading');
    fetch('/api/reload', { method: 'POST' }).then(function (res) {
      if (!res.ok) throw new ApiError('HTTP ' + res.status, res.status);
      return res.json();
    }).then(function (meta) {
      setMeta(meta);
      fillSelects();
      buildFooter();
      render.force = true;
      render();
      toast(t('reloaded', { n: fmt.int(meta.n_calls) }));
    }).catch(function (e) {
      toast(e instanceof ApiError ? e.message : t('err_conn'));
    }).then(function () {
      b.disabled = false; b.classList.remove('busy'); b.lastChild.textContent = t('reload');
    });
  }

  function setMeta(meta) {
    S.meta = meta;
    if (meta.lang && I18N[meta.lang]) lang = meta.lang;
    Charts.heads = [t('w_short_n'), t('raw_short')];
  }

  // ------------------------------------------------------------------ views

  function view(key, def) { VIEWS[key] = def; }

  /* placeholders for the views that views.js does not fill in (yet) */
  NAV.forEach(function (key) {
    view(key, { endpoints: [], render: function (root) {
      root.appendChild(stateBox('soon', t('soon_title'), t('soon_text')));
    } });
  });

  /* the views themselves are in views.js */

  // ------------------------------------------------------------------ start

  function start() {
    var mb = document.getElementById('menu-btn');
    mb.setAttribute('aria-label', t('menu'));
    mb.addEventListener('click', function () {
      var open = document.body.classList.toggle('nav-open');
      mb.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
    document.getElementById('backdrop').addEventListener('click', closeNav);
    api('meta').then(function (meta) {
      setMeta(meta);
      document.documentElement.lang = lang;
      buildNav();
      buildFilters();
      buildFooter();
      syncTheme();
      addEventListener('hashchange', render);
      render();
    }).catch(function (e) {
      var root = document.getElementById('view');
      root.textContent = '';
      root.appendChild(stateBox('err', t('err_title'), e && e.message ? e.message : String(e),
        h('button.btn', { type: 'button', onclick: function () { location.reload(); } }, t('retry'))));
    });
    syncTheme();
  }

  window.Dash = { view: view, h: h, t: t, fmt: fmt, table: table, help: help, status: status, card: card,
    panel: panel, stateBox: stateBox, link: link, go: go, zoomDates: zoomDates, zoomCalls: zoomCalls,
    zoomReset: zoomReset, get zoomed() { return !!(S.route && zoomOf(S.route)); }, api: api, icon: icon, toast: toast,
    wpair: wpair, proj: proj, tail: tail, hint: hint, qTip: qTip, tableBox: tableBox, headCell: headCell,
    i18n: I18N, get lang() { return lang; }, get meta() { return S.meta; }, get route() { return S.route; } };
  // views.js registers the views after this file: drawing earlier would show the placeholder
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
  else start();
})();

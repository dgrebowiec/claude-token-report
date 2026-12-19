/* claude-token-report dashboard: small SVG charts without libraries.
 *
 *   Charts.stacked(el, {labels, series: [{name, values, color?}]}, opts)  stacked bars over time
 *   Charts.line(el, {labels, series: [{name, values, color?}]}, opts)     lines (null = gap)
 *   Charts.bars(el, [{label, value, color?, sub?, key?}], opts)           horizontal ranking
 *   Charts.donut(el, [{label, value, color?}], opts)                      donut with legend
 *   Charts.spark(el, values, opts)                                        sparkline
 *   Charts.timeline(el, d, opts)                                          one session, call by call
 *   Charts.scatter(el, [{x, y, size?, tip, ...}], opts)                   one dot per item, dashed median lines
 *     (opts.titles: [top pane, bottom pane])
 *
 * Common opts: fmt(v) for values (default Charts.fmtTok), height, empty (text shown when there is
 * nothing to draw), label(i) (axis text of column i), title(i) (tooltip title of column i),
 * onClick(i | item). Every chart redraws itself when its container changes width.
 * line also takes refLine: {value, label} (a dashed horizontal line, e.g. the "good" threshold); spark too
 * (and then scales to include it).
 * stacked and line also take marker: {index, label} (a dashed vertical line before column index);
 * stacked takes line: {name, values, color?, fmt?} drawn over the bars on its own right axis.
 * A series of stacked / line may carry `raw` (raw tokens of the same points): the tooltip then has two
 * columns, named by Charts.heads, and the legend of stacked shows both totals.
 * bars / donut: opts.heads [names] + item.cells [texts] draw aligned number columns after the bar / name.
 *   (e.g. the raw token count, which belongs to the whole column).
 * Charts.tip.show(x, y, content) / hide() is the shared tooltip, also used for the "?" marks.
 */
(function () {
  'use strict';
  var NS = 'http://www.w3.org/2000/svg';
  var COLORS = ['var(--s1)', 'var(--s2)', 'var(--s3)', 'var(--s4)', 'var(--s5)', 'var(--s6)'];

  function color(i) { return COLORS[i % COLORS.length]; }


  // rounds to the precision of the unit first, then picks the unit (999 600 -> 1.0M, not 1000k);
  // the Polish interface uses a decimal comma
  function fmtTok(n) {
    n = +n || 0;
    var a = Math.abs(n), s;
    if (a >= 1e9 || +(a / 1e6).toFixed(1) >= 1000) s = (n / 1e9).toFixed(2) + 'B';
    else if (a >= 1e6 || +(a / 1e3).toFixed(0) >= 1000) s = (n / 1e6).toFixed(1) + 'M';
    else if (+a.toFixed(0) >= 1000) s = (n / 1e3).toFixed(0) + 'k';
    else s = n.toFixed(0);
    return pl() ? s.replace('.', ',') : s;
  }

  function svg(tag, attrs, parent) {
    var e = document.createElementNS(NS, tag);
    for (var k in attrs) if (attrs[k] != null) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  }

  function div(cls, parent, text) {
    var e = document.createElement('div');
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    if (parent) parent.appendChild(e);
    return e;
  }

  /* round numbers for an axis from 0 to about max */
  function ticks(max, count) {
    if (!(max > 0)) return [0, 1];
    var raw = max / (count || 4), mag = Math.pow(10, Math.floor(Math.log10(raw)));
    var step = [1, 2, 2.5, 5, 10].map(function (m) { return m * mag; })
      .filter(function (s) { return s >= raw; })[0];
    var out = [];
    for (var v = 0; v < max + step * 0.999; v += step) out.push(+v.toPrecision(12));
    return out;
  }

  // ------------------------------------------------------------------ tooltip

  var tip = {
    el: function () {
      var t = document.getElementById('tip');
      if (!t) { t = div(null, document.body); t.id = 'tip'; t.hidden = true; t.setAttribute('role', 'tooltip'); }
      return t;
    },
    /* content: a string, or {title, head: [name, name], rows: [{color, label, value, value2}],
       foot: [label, value, value2]}; `head` makes two aligned number columns */
    show: function (x, y, content, below) {
      var t = tip.el();
      t.textContent = '';
      if (typeof content === 'string') t.textContent = content;
      else {
        if (content.title) div('tt', t, content.title);
        var into = t, cell = function (row, tag, text) { var c = document.createElement(tag); c.textContent = text == null ? '' : text; row.appendChild(c); };
        if (content.head) {
          into = div('two', t);
          var hd = div('th', into);
          ['', ''].concat(content.head).forEach(function (x) { cell(hd, 'span', x); });
        }
        (content.rows || []).forEach(function (r) {
          var row = div('tr', into);
          if (content.head) {
            var sw = document.createElement('i'); if (r.color) sw.style.background = r.color; row.appendChild(sw);
            cell(row, 'span', r.label); cell(row, 'b', r.value); cell(row, 'b', r.value2);
            return;
          }
          if (r.color) { var i = document.createElement('i'); i.style.background = r.color; row.appendChild(i); }
          var s = document.createElement('span'); s.textContent = r.label; row.appendChild(s);
          var b = document.createElement('b'); b.textContent = r.value; row.appendChild(b);
        });
        if (content.foot && content.head) {
          var ft = div('tf', into);
          ['', content.foot[0]].forEach(function (x) { cell(ft, 'span', x); });
          cell(ft, 'b', content.foot[1]); cell(ft, 'b', content.foot[2]);
        } else if (content.foot) {
          var f = div('tf', t);
          var a = document.createElement('span'); a.textContent = content.foot[0]; f.appendChild(a);
          var c = document.createElement('span'); c.textContent = content.foot[1]; f.appendChild(c);
        }
      }
      t.hidden = false;
      var w = t.offsetWidth, h = t.offsetHeight;
      var left = Math.max(8, Math.min(x - w / 2, innerWidth - w - 8));
      var top = below ? y + 10 : y - h - 12;
      if (top < 8) top = y + 14;
      if (top + h > innerHeight - 8) top = Math.max(8, y - h - 12);
      t.style.left = left + 'px';
      t.style.top = top + 'px';
    },
    hide: function () { var t = document.getElementById('tip'); if (t) t.hidden = true; }
  };
  addEventListener('scroll', tip.hide, { passive: true });

  // ------------------------------------------------------------------ redraw on resize

  var ro = typeof ResizeObserver === 'function' ? new ResizeObserver(function (entries) {
    entries.forEach(function (en) {
      var el = en.target, w = Math.round(en.contentRect.width);
      if (el._draw && w && Math.abs(w - (el._w || 0)) > 1) el._draw();
    });
  }) : null;

  function mount(el, draw) {
    el._draw = function () { el._w = Math.round(el.clientWidth); draw(); };
    el._draw();
    if (ro) ro.observe(el);
  }

  function empty(el, opts) {
    el.textContent = '';
    div('chart-empty', el, opts.empty || '—');
  }

  /* a legend swatch drawn like the mark on the chart: line, dots, dot, tri, tri-o, compact, gap, thr, rb */
  function swatch(shape, c) {
    var s = svg('svg', { viewBox: '0 0 22 14', width: 22, height: 14, 'class': 'sw', 'aria-hidden': 'true' });
    var st = function (w, dash) { return 'fill:none;stroke:' + c + ';stroke-width:' + w + (dash ? ';stroke-dasharray:' + dash : ''); };
    if (shape === 'line') svg('path', { d: 'M1,11L8,8L14,7L21,3', style: st(2.2) }, s);
    else if (shape === 'dots') [[3, 12], [8, 9], [13, 6], [18, 3]].forEach(function (p) {
      svg('circle', { cx: p[0], cy: p[1], r: 1.8, style: 'fill:' + c }, s);
    });
    else if (shape === 'dot') svg('circle', { cx: 11, cy: 7, r: 4, style: 'fill:' + c }, s);
    else if (shape === 'tri' || shape === 'tri-o') svg('path', { d: 'M6,3L16,3L11,12Z',
      style: shape === 'tri' ? 'fill:' + c : st(1.3) }, s);
    else if (shape === 'compact') {
      svg('line', { x1: 11, x2: 11, y1: 0, y2: 14, style: st(1.5) }, s);
      svg('rect', { x: 7, y: 3, width: 8, height: 8, rx: 1.5, style: 'fill:' + c }, s);
    }
    else if (shape === 'gap') svg('line', { x1: 11, x2: 11, y1: 0, y2: 14, style: st(1.5, '2 2') }, s);
    else if (shape === 'thr') svg('line', { x1: 0, x2: 22, y1: 7, y2: 7, style: st(1.5, '4 3') }, s);
    else if (shape === 'rb') {
      svg('rect', { x: 9, y: 6, width: 4, height: 8, style: 'fill:' + c }, s);
      svg('path', { d: 'M7,0L15,0L11,4.5Z', style: 'fill:' + c }, s);
    }
    else svg('rect', { x: 6, y: 2, width: 10, height: 10, rx: 3, style: 'fill:' + c }, s);
    return s;
  }

  var LEGEND_KEY = 'ctr-legend-full';
  function legendFull() { try { return localStorage.getItem(LEGEND_KEY) === '1'; } catch (e) { return false; } }

  function legend(parent, items, hidden, redraw) {
    var rich = items.some(function (it) { return it.note; });
    var lg = div('legend', parent), full = rich && legendFull(), toggle = null;
    function fill() {
      lg.textContent = '';
      lg.className = 'legend' + (rich ? (full ? ' rich' : ' compact') : '');
      items.forEach(function (it, i) {
        var b = document.createElement('button');
        b.type = 'button';
        b.setAttribute('aria-pressed', hidden && hidden[i] ? 'false' : 'true');
        if (it.shape) b.appendChild(swatch(it.shape, it.color));
        else { var sw = document.createElement('i'); sw.style.background = it.color; b.appendChild(sw); }
        if (it.note) {
          var tx = document.createElement('span');
          var strong = document.createElement('b'); strong.textContent = it.label; tx.appendChild(strong);
          if (full) tx.appendChild(document.createTextNode(' — ' + it.note));
          else b.title = it.label + ' — ' + it.note;
          (it.keys || []).forEach(function (kk) { // inline colour keys, e.g. the token types of a bar
            var ks = document.createElement('span'); ks.className = 'lg-key';
            var ki = document.createElement('i'); ki.style.background = kk.color; ks.appendChild(ki);
            ks.appendChild(document.createTextNode(kk.label));
            tx.appendChild(document.createTextNode(' ')); tx.appendChild(ks);
          });
          b.appendChild(tx);
        } else b.appendChild(document.createTextNode(it.label));
        if (it.value != null) { var v = document.createElement('b'); v.textContent = it.value; b.appendChild(v); }
        if (it.raw != null) { var rv = document.createElement('small'); rv.textContent = heads()[1] + ' ' + it.raw; b.appendChild(rv); }
        if (redraw) b.addEventListener('click', function () {
          hidden[i] = !hidden[i];
          if (hidden.every(Boolean)) hidden[i] = false; // keep at least one series
          redraw();
        });
        else b.tabIndex = -1;
        lg.appendChild(b);
      });
      if (toggle) toggle.textContent = full ? (pl() ? 'Zwiń opisy' : 'Hide descriptions') : (pl() ? 'Pokaż opisy' : 'Show descriptions');
    }
    if (rich) {
      toggle = document.createElement('button');
      toggle.type = 'button'; toggle.className = 'lg-toggle';
      toggle.addEventListener('click', function () {
        full = !full;
        try { localStorage.setItem(LEGEND_KEY, full ? '1' : '0'); } catch (e) { /* private browsing */ }
        fill();
      });
      parent.appendChild(toggle);
    }
    fill();
    return lg;
  }

  function heads() { return window.Charts.heads || ['weighted', 'raw']; }
  function sumOf(a) { return a.reduce(function (x, v) { return x + (+v || 0); }, 0); }

  function columns(chart, hit, n, onIndex, onLeave, onClick) {
    function idx(ev) { // the hit area spans exactly the n columns
      var r = hit.getBoundingClientRect();
      return Math.max(0, Math.min(n - 1, Math.floor((ev.clientX - r.left) / r.width * n)));
    }
    hit.addEventListener('pointermove', function (ev) { onIndex(idx(ev), ev); });
    hit.addEventListener('pointerdown', function (ev) { onIndex(idx(ev), ev); });
    hit.addEventListener('pointerleave', function () { chart.classList.remove('hovering'); onLeave(); tip.hide(); });
    if (onClick) {
      hit.style.cursor = 'pointer';
      hit.addEventListener('click', function (ev) {
        if (Date.now() - (chart._dragAt || 0) < 400) return; // the end of a zoom drag, not a click
        onClick(idx(ev));
      });
    }
  }

  // ------------------------------------------------------------------ zoom by dragging

  function pl() { return document.documentElement.lang === 'pl'; }
  function pctText(v) { var s = v.toFixed(1); return (pl() ? s.replace('.', ',') : s) + '%'; }
  function callsWord(n) { // 1 wywołanie, 2–4 wywołania (bez 12–14), 5 wywołań
    if (!pl()) return n === 1 ? 'call' : 'calls';
    var i = n % 10, j = n % 100;
    return n === 1 ? 'wywołanie' : i >= 2 && i <= 4 && !(j >= 12 && j <= 14) ? 'wywołania' : 'wywołań';
  }

  /* el._zoom = [from, to) column range shown, null = everything. A new chart call starts unzoomed,
     so a change of the filters (date range) always shows the whole range again */
  function zoomRange(el, N) {
    var z = el._zoom;
    if (!z || z[0] < 0 || z[1] > N || z[1] - z[0] < 2) { el._zoom = null; return [0, N]; }
    return z;
  }

  function shiftMarker(m, off, n) {
    if (!m || m.index == null || m.index - off < 0 || m.index - off > n) return null;
    return { index: m.index - off, label: m.label };
  }

  function span(title, a, b) {
    var ta = String(title(a)), tb = String(title(b));
    return ta === tb ? ta : ta + ' – ' + tb;
  }

  /* drag across the plot to zoom into those columns; double-click or the button shows all again.
     rangeText(a, b): words for the shown range (absolute indexes).
     With opts.onRange(a, b) (absolute column indexes, both included) the selection is handed over instead of
     zooming this chart alone: the page narrows its whole view and draws the chart again; opts.onReset() then
     answers a double-click while opts.zoomed() says the view is narrowed. */
  function brush(el, root, hit, N, off, n, x0, x1, yTop, yb, rangeText, opts) {
    var outer = opts && opts.onRange;
    if (el._zoom && !outer) {
      var bar = document.createElement('div'); bar.className = 'zoom-bar';
      var lbl = document.createElement('span');
      lbl.textContent = (pl() ? 'Powiększenie: ' : 'Zoomed: ') + rangeText(off, off + n - 1);
      var btn = document.createElement('button'); btn.type = 'button';
      btn.textContent = pl() ? '↺ Pokaż cały zakres' : '↺ Show the whole range';
      btn.addEventListener('click', function () { el._zoom = null; el._draw(); });
      bar.appendChild(lbl); bar.appendChild(btn);
      el.insertBefore(bar, el.firstChild);
    }
    if (n < (outer ? 2 : 3)) { // too few columns to select from; a double-click still goes back
      if (outer) hit.addEventListener('dblclick', function () {
        if (opts.onReset && opts.zoomed && opts.zoomed()) { tip.hide(); opts.onReset(); }
      });
      return;
    }
    if (!hit.style.cursor) hit.style.cursor = 'crosshair';
    var sel = null, start = -1, sx = 0;
    function pos(ev) {
      var r = hit.getBoundingClientRect();
      return Math.max(0, Math.min(1, (ev.clientX - r.left) / r.width));
    }
    function stop() { start = -1; if (sel) { sel.remove(); sel = null; } }
    hit.addEventListener('pointerdown', function (ev) {
      if (ev.button !== 0 || ev.pointerType === 'touch') return; // a finger scrolls the page
      start = pos(ev); sx = ev.clientX;
      try { hit.setPointerCapture(ev.pointerId); } catch (e) { /* not supported: drag within the plot */ }
    });
    hit.addEventListener('pointermove', function (ev) {
      if (start < 0 || (!sel && Math.abs(ev.clientX - sx) < 5)) return;
      var p = pos(ev), a = Math.min(start, p), b = Math.max(start, p);
      if (!sel) sel = svg('rect', { y: yTop, height: yb - yTop, 'class': 'brush' }, root);
      sel.setAttribute('x', x0 + a * (x1 - x0));
      sel.setAttribute('width', Math.max(1, (b - a) * (x1 - x0)));
      tip.hide();
    });
    hit.addEventListener('pointerup', function (ev) {
      if (start < 0) return;
      var p = pos(ev), a = Math.min(start, p), b = Math.max(start, p), dragged = !!sel;
      stop();
      if (!dragged) return;
      el._dragAt = Date.now();
      var ia = Math.max(0, Math.floor(a * n)), ib = Math.min(n, Math.ceil(b * n));
      if (outer) { tip.hide(); if (ib > ia) outer(off + ia, off + ib - 1); return; }
      if (ib - ia < 2) return;
      el._zoom = [off + ia, off + ib];
      tip.hide();
      el._draw();
    });
    hit.addEventListener('pointercancel', stop);
    hit.addEventListener('dblclick', function () {
      if (outer) { if (opts.onReset && opts.zoomed && opts.zoomed()) { tip.hide(); opts.onReset(); } return; }
      if (el._zoom) { el._zoom = null; tip.hide(); el._draw(); } });
  }

  function axisY(g, yt, y, x0, x1, fmt) {
    yt.forEach(function (v, i) {
      svg('line', { x1: x0, x2: x1, y1: y(v), y2: y(v), 'class': i ? 'gl' : 'gl gl0' }, g);
      var t = svg('text', { x: x0 - 8, y: y(v) + 4, 'text-anchor': 'end', 'class': 'ax' }, g);
      t.textContent = fmt(v);
    });
  }

  function axisX(g, n, x, band, yb, label, width) {
    var every = Math.max(1, Math.ceil(n / Math.max(1, Math.floor(width / 74))));
    for (var i = 0; i < n; i += every) {
      var t = svg('text', { x: x(i) + band / 2, y: yb + 16, 'text-anchor': 'middle', 'class': 'ax' }, g);
      t.textContent = label(i);
    }
  }

  function padLeft(maxLabel) { return Math.max(34, 8 + 6.4 * String(maxLabel).length); }

  /* a dashed vertical line at x with a short label at the top (e.g. a "before / after" date) */
  function marker(g, m, x, yTop, yb) {
    if (!m || m.index == null || m.index < 0) return;
    svg('line', { x1: x, x2: x, y1: yTop - 4, y2: yb, 'class': 'mark' }, g);
    if (m.label) {
      var t = svg('text', { x: x + 4, y: yTop + 6, 'class': 'mark-t' }, g);
      t.textContent = m.label;
    }
  }

  /* a dashed horizontal line at the value r.value (e.g. "good from 75") with a short label at the right end */
  function refLine(g, r, y, x0, x1) {
    if (!r || r.value == null) return;
    var yy = y(r.value);
    svg('line', { x1: x0, x2: x1, y1: yy, y2: yy, 'class': 'ref' }, g);
    if (r.label) {
      var t = svg('text', { x: x1 - 4, y: yy - 4, 'text-anchor': 'end', 'class': 'ref-t' }, g);
      t.textContent = r.label;
    }
  }

  // ------------------------------------------------------------------ stacked bars over time

  /* opts.partial [bool] (whole series, before zooming): periods the chosen period only partly
     covers (a first / last partial week), drawn lighter or dashed so a short week does not read
     as a drop */
  function partialOf(opts, off) {
    var p = opts.partial;
    return function (i) { return !!(p && p[i + off]); };
  }
  /* the line through the points, in two paths: `solid`, and `dashed` for the segments that touch
     a partial period */
  function linePaths(values, px, py, isPartial) {
    var solid = '', dashed = '', prev = -1, solidEnd = -1;
    values.forEach(function (v, i) {
      if (v == null) { prev = -1; return; }
      var pt = px(i).toFixed(1) + ',' + py(v).toFixed(1);
      if (prev >= 0 && (isPartial(i) || isPartial(prev))) {
        dashed += 'M' + px(prev).toFixed(1) + ',' + py(values[prev]).toFixed(1) + 'L' + pt;
      } else {
        solid += (prev >= 0 && solidEnd === prev ? 'L' : 'M') + pt;
        solidEnd = i;
      }
      prev = i;
    });
    return { solid: solid, dashed: dashed };
  }

  function stacked(el, data, opts) {
    opts = opts || {};
    var fmt = opts.fmt || fmtTok, labels = data.labels || [], series = data.series || [];
    var N = labels.length;
    var hidden = series.map(function () { return false; });
    var colors = series.map(function (s, i) { return s.color || color(i); });
    var labelAll = opts.label || function (i) { return labels[i]; };
    var titleAll = opts.title || function (i) { return labels[i]; };
    el.classList.add('chart');
    el._zoom = null;
    var totalAll = 0;
    series.forEach(function (s) { (s.values || []).forEach(function (v) { totalAll += +v || 0; }); });
    if (!N || !totalAll) return empty(el, opts);

    function draw() {
      el.textContent = '';
      var zr = zoomRange(el, N), off = zr[0], n = zr[1] - zr[0];
      var vals = series.map(function (s) { return s.values.slice(off, off + n); });
      var label = function (i) { return labelAll(i + off); }, title = function (i) { return titleAll(i + off); };
      var W = Math.max(280, el.clientWidth || 600), H = opts.height || 240;
      var sums = vals[0].map(function (_, i) {
        return vals.reduce(function (a, vs, k) { return a + (hidden[k] ? 0 : (+vs[i] || 0)); }, 0);
      });
      var yt = ticks(Math.max.apply(null, sums) || 1, H < 180 ? 3 : 4);
      var ln = opts.line && !lineHidden ? { name: opts.line.name, values: opts.line.values.slice(off, off + n) } : null;
      var lfmt = (opts.line && opts.line.fmt) || fmtTok;
      var lmax = 0;
      if (ln) ln.values.forEach(function (v) { if (v != null && v > lmax) lmax = v; });
      var lt = ln ? ticks(lmax || 1, yt.length - 1) : null;
      var x0 = padLeft(fmt(yt[yt.length - 1])), yTop = 10, yb = H - 24;
      var x1 = ln ? W - padLeft(lfmt(lt[lt.length - 1])) : W - 6;
      var band = (x1 - x0) / n, bw = Math.max(1, Math.min(48, band * (n > 40 ? 0.86 : 0.7)));
      var top = yt[yt.length - 1];
      var y = function (v) { return yb - (v / top) * (yb - yTop); };
      var x = function (i) { return x0 + i * band; };
      var root = svg('svg', { viewBox: '0 0 ' + W + ' ' + H, role: 'img',
        'aria-label': opts.aria || '' }, el);
      var g = svg('g', {}, root);
      axisY(g, yt, y, x0, x1, fmt);
      axisX(g, n, x, band, yb, label, x1 - x0);
      var ly = null;
      if (ln) { // the right axis: its own ticks, no grid lines
        var ltop = lt[lt.length - 1];
        ly = function (v) { return yb - (v / ltop) * (yb - yTop); };
        lt.forEach(function (v) {
          var tx = svg('text', { x: x1 + 8, y: ly(v) + 4, 'text-anchor': 'start', 'class': 'ax ax-r' }, g);
          tx.textContent = lfmt(v);
        });
      }
      var cols = [], isPartial = partialOf(opts, off);
      for (var i = 0; i < n; i++) {
        var col = svg('g', { 'class': isPartial(i) ? 'col partial' : 'col' }, g), acc = 0, lastK = -1;
        series.forEach(function (s, k) { if (!hidden[k] && +vals[k][i] > 0) lastK = k; });
        series.forEach(function (s, k) {
          var v = hidden[k] ? 0 : (+vals[k][i] || 0);
          if (v <= 0) return;
          var yA = y(acc + v), h = y(acc) - yA, bx = x(i) + (band - bw) / 2;
          if (k === lastK && h > 2) {
            var r = Math.min(3, bw / 2, h);
            svg('path', { d: 'M' + bx + ',' + (yA + h) + 'V' + (yA + r) + 'Q' + bx + ',' + yA + ' ' + (bx + r) + ',' + yA +
              'H' + (bx + bw - r) + 'Q' + (bx + bw) + ',' + yA + ' ' + (bx + bw) + ',' + (yA + r) + 'V' + (yA + h) + 'Z',
              style: 'fill:' + colors[k] }, col);
          } else {
            svg('rect', { x: bx, y: yA, width: bw, height: Math.max(0, h - (h > 3 ? 0.6 : 0)),
              style: 'fill:' + colors[k] }, col);
          }
          acc += v;
        });
        cols.push(col);
      }
      var lcolor = (opts.line && opts.line.color) || 'var(--fg)';
      if (ln) {
        var lp = linePaths(ln.values, function (i) { return x(i) + band / 2; }, ly, isPartial);
        svg('path', { d: lp.solid, style: 'fill:none;stroke:' + lcolor + ';stroke-width:2.2;stroke-linejoin:round;stroke-linecap:round' }, g);
        if (lp.dashed) svg('path', { d: lp.dashed, 'class': 'partial-ln', style: 'fill:none;stroke:' + lcolor + ';stroke-width:2.2' }, g);
        if (n <= 40) ln.values.forEach(function (v, i) {
          if (v != null) svg('circle', { cx: x(i) + band / 2, cy: ly(v), r: 2.6, 'class': isPartial(i) ? 'partial-pt' : null,
            style: (isPartial(i) ? 'stroke:' : 'fill:') + lcolor }, g);
        });
      }
      var mk = shiftMarker(opts.marker, off, n);
      marker(g, mk, mk ? x(mk.index) : 0, yTop, yb);
      var hit = svg('rect', { x: x0, y: yTop, width: x1 - x0, height: yb - yTop, 'class': 'hit' }, root);
      var hot = -1;
      columns(el, hit, n, function (i, ev) {
        var rawSum = 0, two = series.some(function (s) { return s.raw; });
        if (hot !== i) { if (hot >= 0) cols[hot].classList.remove('hot'); cols[i].classList.add('hot'); hot = i; }
        el.classList.add('hovering');
        var rows = [];
        series.forEach(function (s, k) {
          if (hidden[k]) return;
          rows.push({ color: colors[k], label: s.name, value: fmt(+vals[k][i] || 0), value2: s.raw ? fmtTok(+s.raw[i + off] || 0) : null });
          if (s.raw) rawSum += +s.raw[i + off] || 0;
        });
        rows.reverse();
        if (ln) rows.push({ color: lcolor, label: ln.name, value: ln.values[i] == null ? '—' : lfmt(ln.values[i]) +
          (opts.line.raw ? ' (' + heads()[1] + ': ' + fmtTok(opts.line.raw[i + off]) + ')' : '') });
        tip.show(ev.clientX, hit.getBoundingClientRect().top, { title: title(i), head: two ? heads() : null, rows: rows,
          foot: opts.totalLabel === false ? null : [opts.totalLabel || 'Σ', fmt(sums[i]), two ? fmtTok(rawSum) : null] });
      }, function () { if (hot >= 0) cols[hot].classList.remove('hot'); hot = -1; },
      opts.onClick ? function (i) { opts.onClick(i + off); } : null);
      brush(el, root, hit, N, off, n, x0, x1, yTop, yb, function (a, b) { return span(labelAll, a, b); }, opts);
      if (opts.legend !== false && (series.length > 1 || opts.line)) {
        var items = series.map(function (s, k) {
          var t = vals[k].reduce(function (a, v) { return a + (+v || 0); }, 0);
          return { label: s.name, color: colors[k], value: opts.legendTotals === false ? null : fmt(t),
            raw: s.raw && opts.legendTotals !== false ? fmtTok(sumOf(s.raw.slice(off, off + n))) : null };
        });
        var flags = hidden.slice();
        if (opts.line) { items.push({ label: opts.line.name, color: lcolor }); flags.push(lineHidden); }
        legend(el, items, flags, function () {
          for (var k = 0; k < hidden.length; k++) hidden[k] = flags[k];
          if (opts.line) lineHidden = flags[hidden.length];
          if (hidden.every(Boolean)) hidden[0] = false; // keep the bars
          draw();
        });
      }
    }
    var lineHidden = false;
    mount(el, draw);
  }

  // ------------------------------------------------------------------ lines

  function line(el, data, opts) {
    opts = opts || {};
    var fmt = opts.fmt || fmtTok, labels = data.labels || [], seriesAll = data.series || [];
    var N = labels.length;
    var hidden = seriesAll.map(function () { return false; });
    var colors = seriesAll.map(function (s, i) { return s.color || color(i); });
    var labelAll = opts.label || function (i) { return labels[i]; };
    var titleAll = opts.title || function (i) { return labels[i]; };
    el.classList.add('chart');
    el._zoom = null;
    var any = seriesAll.some(function (s) { return s.values.some(function (v) { return v != null; }); });
    if (!N || !any) return empty(el, opts);

    function draw() {
      el.textContent = '';
      var zr = zoomRange(el, N), off = zr[0], n = zr[1] - zr[0];
      var series = seriesAll.map(function (s) { return { name: s.name, values: s.values.slice(off, off + n), raw: s.raw && s.raw.slice(off, off + n) }; });
      var label = function (i) { return labelAll(i + off); }, title = function (i) { return titleAll(i + off); };
      var W = Math.max(280, el.clientWidth || 600), H = opts.height || 220;
      var max = 0;
      series.forEach(function (s, k) {
        if (!hidden[k]) s.values.forEach(function (v) { if (v != null && v > max) max = v; });
      });
      var yt = ticks(opts.yMax != null ? opts.yMax : (max || 1), H < 180 ? 3 : 4);
      var x0 = padLeft(fmt(yt[yt.length - 1])), x1 = W - 8, yTop = 10, yb = H - 24;
      var band = (x1 - x0) / n, top = yt[yt.length - 1];
      var y = function (v) { return yb - (v / top) * (yb - yTop); };
      var cx = function (i) { return x0 + (i + 0.5) * band; };
      var root = svg('svg', { viewBox: '0 0 ' + W + ' ' + H, role: 'img', 'aria-label': opts.aria || '' }, el);
      var g = svg('g', {}, root);
      axisY(g, yt, y, x0, x1, fmt);
      axisX(g, n, function (i) { return x0 + i * band; }, band, yb, label, x1 - x0);
      (opts.bands || []).forEach(function (b) { // shaded value ranges, e.g. thresholds
        svg('rect', { x: x0, width: x1 - x0, y: y(Math.min(b.to, top)), height: Math.max(0, y(b.from) - y(Math.min(b.to, top))),
          style: 'fill:' + b.color + ';opacity:' + (b.opacity || 0.08) }, g);
      });
      var isPartial = partialOf(opts, off);
      series.forEach(function (s, k) {
        if (hidden[k]) return;
        var area = '', start = null;
        s.values.forEach(function (v, i) {
          if (v == null) {
            if (start != null && opts.area && k === 0) area += 'L' + cx(i - 1) + ',' + yb + 'L' + cx(start) + ',' + yb + 'Z';
            start = null; return;
          }
          var cmd = start == null ? 'M' : 'L';
          if (start == null) start = i;
          area += cmd + cx(i).toFixed(1) + ',' + y(v).toFixed(1);
        });
        if (start != null && opts.area && k === 0) area += 'L' + cx(n - 1) + ',' + yb + 'L' + cx(start) + ',' + yb + 'Z';
        if (opts.area && k === 0) svg('path', { d: area, style: 'fill:' + colors[k] + ';opacity:.12' }, g);
        var lp = linePaths(s.values, cx, y, isPartial);
        svg('path', { d: lp.solid, style: 'fill:none;stroke:' + colors[k] + ';stroke-width:2.2;stroke-linejoin:round;stroke-linecap:round' }, g);
        if (lp.dashed) svg('path', { d: lp.dashed, 'class': 'partial-ln', style: 'fill:none;stroke:' + colors[k] + ';stroke-width:2.2' }, g);
        if (n <= 40) s.values.forEach(function (v, i) {
          if (v != null) svg('circle', { cx: cx(i), cy: y(v), r: 2.6, 'class': isPartial(i) ? 'partial-pt' : null,
            style: (isPartial(i) ? 'stroke:' : 'fill:') + colors[k] }, g);
        });
      });
      var mk = shiftMarker(opts.marker, off, n);
      marker(g, mk, mk ? x0 + mk.index * band : 0, yTop, yb);
      refLine(g, opts.refLine, y, x0, x1);
      var guide = svg('line', { y1: yTop, y2: yb, 'class': 'guide', visibility: 'hidden' }, g);
      var dots = svg('g', {}, g);
      var hit = svg('rect', { x: x0, y: yTop, width: x1 - x0, height: yb - yTop, 'class': 'hit' }, root);
      columns(el, hit, n, function (i, ev) {
        guide.setAttribute('x1', cx(i)); guide.setAttribute('x2', cx(i)); guide.setAttribute('visibility', 'visible');
        dots.textContent = '';
        var rows = [];
        series.forEach(function (s, k) {
          if (hidden[k]) return;
          var v = s.values[i];
          if (v != null) svg('circle', { cx: cx(i), cy: y(v), r: 4.5, 'class': 'dot', style: 'fill:' + colors[k] }, dots);
          rows.push({ color: colors[k], label: s.name, value: v == null ? '—' : fmt(v), value2: s.raw ? (s.raw[i] == null ? '—' : fmtTok(s.raw[i])) : null });
        });
        if (opts.extraRows) rows = rows.concat(opts.extraRows(i + off) || []);
        tip.show(ev.clientX, hit.getBoundingClientRect().top, { title: title(i), rows: rows,
          head: series.some(function (s) { return s.raw; }) ? heads() : null });
      }, function () { guide.setAttribute('visibility', 'hidden'); dots.textContent = ''; },
      opts.onClick ? function (i) { opts.onClick(i + off); } : null);
      brush(el, root, hit, N, off, n, x0, x1, yTop, yb, function (a, b) { return span(labelAll, a, b); }, opts);
      if (opts.legend !== false && series.length > 1) {
        legend(el, series.map(function (s, k) { return { label: s.name, color: colors[k] }; }), hidden, draw);
      }
    }
    mount(el, draw);
  }

  // ------------------------------------------------------------------ horizontal ranking

  function bars(el, items, opts) {
    opts = opts || {};
    var fmt = opts.fmt || fmtTok;
    el.classList.add('chart');
    el.textContent = '';
    items = (items || []).slice(0, opts.limit || items.length);
    if (!items.length || !items.some(function (it) { return it.value > 0; })) return empty(el, opts);
    var max = opts.max || Math.max.apply(null, items.map(function (it) { return it.value; })) || 1;
    var box = div('hbars' + (opts.heads ? ' cells' : ''), el);
    if (opts.heads) { // the number columns line up over all rows, under their names
      box.style.gridTemplateColumns = 'fit-content(40%) minmax(60px,1fr) repeat(' + opts.heads.length + ',auto)';
      var hh = div('hb hb-h', box);
      ['', ''].concat(opts.heads).forEach(function (x) { div('hv', hh, x); });
    }
    items.forEach(function (it, i) {
      var row = div('hb' + (opts.onClick ? ' click' : ''), box);
      var l = div('hl', row, it.label);
      l.title = it.title || it.label;
      var tr = div('ht', row), b = document.createElement('span');
      b.style.width = (it.value > 0 ? Math.max(0.5, 100 * it.value / max) : 0) + '%';
      b.style.background = it.color || opts.color || color(0);
      tr.appendChild(b);
      if (opts.heads) (it.cells || []).forEach(function (x, j) { div(j ? 'hv sec' : 'hv', row, x); });
      else {
      var v = div('hv', row, fmt(it.value));
      if (it.sub != null) { var s = document.createElement('small'); s.textContent = it.sub; v.appendChild(s); }
      }
      if (opts.onClick) {
        row.tabIndex = 0;
        row.setAttribute('role', 'button');
        row.addEventListener('click', function () { opts.onClick(it, i); });
        row.addEventListener('keydown', function (e) {
          if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); opts.onClick(it, i); }
        });
      }
      if (opts.tip) {
        row.addEventListener('pointermove', function (ev) { tip.show(ev.clientX, row.getBoundingClientRect().top, opts.tip(it, i)); });
        row.addEventListener('pointerleave', tip.hide);
      }
    });
  }

  // ------------------------------------------------------------------ donut

  function donut(el, items, opts) {
    opts = opts || {};
    var fmt = opts.fmt || fmtTok, size = opts.size || 150, thick = opts.thickness || Math.round(size * 0.16);
    items = (items || []).filter(function (it) { return it.value > 0; });
    var sum = items.reduce(function (a, it) { return a + it.value; }, 0);
    var total = Math.max(sum, opts.total || 0); // opts.total: a full ring (e.g. 100 for %), the rest stays empty
    el.textContent = '';
    el.classList.add('donut');
    if (opts.legend === false) el.style.display = 'block';
    var box = div('chart', el);
    var R = size / 2, r = R - thick / 2;
    var root = svg('svg', { viewBox: '0 0 ' + size + ' ' + size, width: size, height: size, role: 'img',
      'aria-label': opts.aria || '' }, box);
    root.style.width = size + 'px';
    svg('circle', { cx: R, cy: R, r: r, style: 'fill:none;stroke:var(--line);stroke-width:' + thick }, root);
    var gap = items.length > 1 || total > sum ? Math.min(0.025, 0.4 / items.length) : 0, a = -Math.PI / 2, arcs = [];
    items.forEach(function (it, i) {
      var frac = it.value / total, a2 = a + frac * 2 * Math.PI, c = it.color || color(i);
      var s = a + gap / 2, e = Math.max(s + 0.001, a2 - gap / 2);
      var p;
      if (frac >= 0.9999 && items.length === 1) {
        p = svg('circle', { cx: R, cy: R, r: r, 'class': 'seg-arc', style: 'fill:none;stroke:' + c + ';stroke-width:' + thick }, root);
      } else {
        var large = e - s > Math.PI ? 1 : 0;
        p = svg('path', { 'class': 'seg-arc', d: 'M' + (R + r * Math.cos(s)) + ',' + (R + r * Math.sin(s)) +
          'A' + r + ',' + r + ' 0 ' + large + ' 1 ' + (R + r * Math.cos(e)) + ',' + (R + r * Math.sin(e)),
          style: 'fill:none;stroke:' + c + ';stroke-width:' + thick }, root);
      }
      p.addEventListener('pointermove', function (ev) {
        arcs.forEach(function (x) { x.classList.remove('hot'); }); p.classList.add('hot'); box.classList.add('hovering');
        tip.show(ev.clientX, ev.clientY - 6, opts.heads ? { title: it.label, rows: opts.heads.map(function (x, j) { return { label: x, value: it.cells[j] }; }) }
          : { rows: [{ color: c, label: it.label, value: fmt(it.value) + ' · ' + pctText(100 * frac) }] });
      });
      p.addEventListener('pointerleave', function () { p.classList.remove('hot'); box.classList.remove('hovering'); tip.hide(); });
      if (opts.onClick) p.addEventListener('click', function () { opts.onClick(it, i); });
      arcs.push(p);
      a = a2;
    });
    var center = opts.center || (sum ? { value: fmt(sum), label: opts.centerLabel || '' } : null);
    if (center) {
      var tv = svg('text', { x: R, y: R + (center.label ? 2 : 6), 'text-anchor': 'middle', 'class': 'cval',
        style: 'font-size:' + Math.round(size * 0.15) + 'px' }, root);
      tv.textContent = center.value;
      if (center.label) {
        var tl = svg('text', { x: R, y: R + Math.round(size * 0.13), 'text-anchor': 'middle', 'class': 'clbl' }, root);
        tl.textContent = center.label;
      }
    }
    if (opts.heads && items.length) {
      var lt = div('dl', el);
      lt.style.gridTemplateColumns = 'auto minmax(0,1fr) repeat(' + opts.heads.length + ',auto)';
      ['', ''].concat(opts.heads).forEach(function (x) { div('dl-h', lt, x); });
      items.forEach(function (it, i) {
        var sw = document.createElement('i'); sw.style.background = it.color || color(i); lt.appendChild(sw);
        div('dl-n', lt, it.label);
        it.cells.forEach(function (x, j) { div(j ? 'dl-v sec' : 'dl-v', lt, x); });
      });
    } else if (opts.legend !== false && items.length) {
      legend(el, items.map(function (it, i) {
        return { label: it.label, color: it.color || color(i),
          value: (opts.legendValue || function (x) { return pctText(100 * x.value / total); })(it) };
      }), null, null);
    }
  }

  // ------------------------------------------------------------------ sparkline

  function spark(el, values, opts) {
    opts = opts || {};
    var fmt = opts.fmt || fmtTok, c = opts.color || 'var(--acc)';
    el.classList.add('chart');
    values = values || [];
    if (values.length < 2) { el.textContent = ''; return; }
    function draw() {
      el.textContent = '';
      var W = Math.max(60, el.clientWidth || 160), H = opts.height || 38, pad = 3;
      var nums = values.filter(function (v) { return v != null; });
      var max = Math.max.apply(null, nums), min = opts.zero === false ? Math.min.apply(null, nums) : 0;
      var ref = opts.refLine && opts.refLine.value != null ? opts.refLine : null;
      if (ref) { max = Math.max(max, ref.value); min = Math.min(min, ref.value); } // the line stays on the scale
      if (max === min) max = min + 1;
      var x = function (i) { return pad + i * (W - 2 * pad) / (values.length - 1); };
      var y = function (v) { return H - pad - (v - min) / (max - min) * (H - 2 * pad); };
      var root = svg('svg', { viewBox: '0 0 ' + W + ' ' + H, preserveAspectRatio: 'none', role: 'img',
        'aria-label': opts.aria || '' }, el);
      var last = -1, isPartial = partialOf(opts, 0);
      if (ref) {
        svg('line', { x1: 0, x2: W, y1: y(ref.value), y2: y(ref.value), 'class': 'ref', 'vector-effect': 'non-scaling-stroke' }, root);
        if (ref.label) { // HTML, not SVG text: the svg is stretched (preserveAspectRatio none)
          var rl = document.createElement('span');
          rl.className = 'ref-s';
          rl.textContent = ref.label;
          var ry = y(ref.value);
          rl.style.top = (ry >= 13 ? ry - 13 : ry + 1) + 'px';
          el.appendChild(rl);
        }
      }
      var d = '';
      values.forEach(function (v, i) {
        if (v == null) return;
        d += (last < 0 || values[i - 1] == null ? 'M' : 'L') + x(i).toFixed(1) + ',' + y(v).toFixed(1);
        last = i;
      });
      var first = values.findIndex(function (v) { return v != null; });
      svg('path', { d: d + 'L' + x(last) + ',' + (H - pad) + 'L' + x(first) + ',' + (H - pad) + 'Z',
        style: 'fill:' + c + ';opacity:.13;stroke:none' }, root);
      var lp = linePaths(values, x, y, isPartial);
      svg('path', { d: lp.solid, style: 'fill:none;stroke:' + c + ';stroke-width:1.8;stroke-linejoin:round;stroke-linecap:round',
        'vector-effect': 'non-scaling-stroke' }, root);
      if (lp.dashed) svg('path', { d: lp.dashed, 'class': 'partial-ln', style: 'fill:none;stroke:' + c + ';stroke-width:1.8',
        'vector-effect': 'non-scaling-stroke' }, root);
      values.forEach(function (v, i) { // partial periods: hollow points (the last one is the dot below)
        if (v != null && i !== last && isPartial(i)) svg('circle', { cx: x(i), cy: y(v), r: 2.4, 'class': 'partial-pt', style: 'stroke:' + c }, root);
      });
      var dot = svg('circle', { cx: x(last), cy: y(values[last]), r: 2.8, 'class': isPartial(last) ? 'partial-pt' : null,
        style: (isPartial(last) ? 'stroke:' : 'fill:') + c }, root);
      var moveDot = function (i) {
        dot.setAttribute('cx', x(i)); dot.setAttribute('cy', y(values[i]));
        if (isPartial(i)) { dot.setAttribute('class', 'partial-pt'); dot.setAttribute('style', 'stroke:' + c); }
        else { dot.removeAttribute('class'); dot.setAttribute('style', 'fill:' + c); }
      };
      if (opts.labels) {
        var hit = svg('rect', { x: 0, y: 0, width: W, height: H, 'class': 'hit' }, root);
        hit.addEventListener('pointermove', function (ev) {
          var rect = hit.getBoundingClientRect();
          var i = Math.round((ev.clientX - rect.left) / rect.width * (values.length - 1));
          i = Math.max(0, Math.min(values.length - 1, i));
          if (values[i] == null) return;
          moveDot(i);
          tip.show(ev.clientX, rect.top, { rows: [{ color: c, label: opts.labels[i], value: fmt(values[i], i) }] });
        });
        hit.addEventListener('pointerleave', function () {
          moveDot(last); tip.hide();
        });
      }
    }
    mount(el, draw);
  }

  // ------------------------------------------------------------------ one session's timeline

  /* d: {n, context: [main context | null], subContext: [subagent context | null],
         weighted: [per call], parts: [[{v, color}]] | null (stacked bars), barColor: [color],
         rebuild: [bool], gaps: [{i, min, long}], marks: [{i, kind: 'prompt'|'compact'}]}
     opts: tip(i) -> tooltip content, label(i) (axis text), threshold (context line), aria,
           onClick(i), fmt */
  function timeline(el, dAll, opts) {
    opts = opts || {};
    var fmt = opts.fmt || fmtTok, N = dAll.n;
    el.classList.add('chart', 'tl-chart');
    el._zoom = null;
    if (!N) return empty(el, opts);
    function cut(arr, off, n) { return arr ? arr.slice(off, off + n) : arr; }
    function draw() {
      el.textContent = '';
      var zr = zoomRange(el, N), off = zr[0], n = zr[1] - zr[0];
      var d = { n: n, context: cut(dAll.context, off, n), subContext: cut(dAll.subContext, off, n),
        weighted: cut(dAll.weighted, off, n), parts: cut(dAll.parts, off, n), barColor: cut(dAll.barColor, off, n),
        rebuild: cut(dAll.rebuild, off, n),
        gaps: (dAll.gaps || []).filter(function (x) { return x.i > off && x.i < off + n; })
          .map(function (x) { return { i: x.i - off, min: x.min, long: x.long, label: x.label }; }),
        marks: (dAll.marks || []).filter(function (x) { return x.i >= off && x.i < off + n; })
          .map(function (x) { return { i: x.i - off, kind: x.kind, notif: x.notif }; }) };
      if (n > (opts.stackMax || 600)) d.parts = null; // too thin to tell the colours apart: one colour per bar
      var W = Math.max(300, el.clientWidth || 700);
      var H1 = opts.height || 210, MR = 16, H2 = Math.round(H1 * 0.55), AX = 22;
      var ctxMax = 0, wMax = 0;
      for (var i = 0; i < n; i++) {
        ctxMax = Math.max(ctxMax, d.context[i] || 0, d.subContext[i] || 0);
        wMax = Math.max(wMax, d.weighted[i] || 0);
      }
      if (opts.threshold && ctxMax > opts.threshold * 0.6) ctxMax = Math.max(ctxMax, opts.threshold);
      var yt1 = ticks(ctxMax || 1, 4), yt2 = ticks(wMax || 1, 2);
      var x0 = padLeft(fmt(Math.max(yt1[yt1.length - 1], yt2[yt2.length - 1]))), x1 = W - 8;
      var top1 = opts.titles ? 26 : 10, b1 = top1 + H1 - 10, mTop = b1 + 4, top2 = mTop + MR + 4, b2 = top2 + H2;
      var Htot = b2 + AX;
      var band = (x1 - x0) / n;
      var cx = function (i) { return x0 + (i + 0.5) * band; };
      var c1 = yt1[yt1.length - 1], c2 = yt2[yt2.length - 1];
      var y1 = function (v) { return b1 - (v / c1) * (b1 - top1); };
      var y2 = function (v) { return b2 - (v / c2) * (b2 - top2); };
      var root = svg('svg', { viewBox: '0 0 ' + W + ' ' + Htot, role: 'img', 'aria-label': opts.aria || '' }, el);
      var g = svg('g', {}, root);
      axisY(g, yt1, y1, x0, x1, fmt);
      axisY(g, yt2, y2, x0, x1, fmt);
      if (opts.titles) {  // names of the two panes, so the shared colours are not mixed up
        [[opts.titles[0], top1 - 12], [opts.titles[1], top2 + 2]].forEach(function (tt) {
          var te = svg('text', { x: x0 + 4, y: tt[1], 'class': 'tl-title' }, g);
          te.textContent = tt[0];
        });
      }
      // x axis: the label of every ~90 px
      var every = Math.max(1, Math.ceil(n / Math.max(1, Math.floor((x1 - x0) / 90))));
      for (var k = 0; k < n; k += every) {
        var tx = svg('text', { x: cx(k), y: b2 + 16, 'text-anchor': k === 0 && band < 30 ? 'start' : 'middle', 'class': 'ax' }, g);
        tx.textContent = opts.label ? opts.label(k + off) : String(k + off + 1);
      }
      // pauses between calls
      var lastLbl = -1e9;
      (d.gaps || []).forEach(function (gp) {
        var gx = x0 + gp.i * band;
        svg('line', { x1: gx, x2: gx, y1: top1, y2: b2, 'class': 'tl-gap' + (gp.long ? ' long' : '') }, g);
        if (gp.label && gx - lastLbl > 46 && gx < x1 - 30) {
          lastLbl = gx;
          var t = svg('text', { x: gx + 3, y: top1 + 9, 'class': 'tl-gapt' + (gp.long ? ' long' : '') }, g);
          t.textContent = gp.label;
        }
      });
      if (opts.threshold && opts.threshold <= c1) {
        svg('line', { x1: x0, x2: x1, y1: y1(opts.threshold), y2: y1(opts.threshold), 'class': 'tl-thr' }, g);
        var tt = svg('text', { x: x1 - 2, y: y1(opts.threshold) - 4, 'text-anchor': 'end', 'class': 'tl-thrt' }, g);
        tt.textContent = opts.thresholdLabel || fmt(opts.threshold);
      }
      // context of the main conversation: an area and a line through its calls
      var dl = '', first = -1, last = -1;
      for (var m = 0; m < n; m++) {
        var v = d.context[m];
        if (v == null) continue;
        dl += (first < 0 ? 'M' : 'L') + cx(m).toFixed(1) + ',' + y1(v).toFixed(1);
        if (first < 0) first = m;
        last = m;
      }
      if (first >= 0) {
        svg('path', { d: dl + 'L' + cx(last).toFixed(1) + ',' + b1 + 'L' + cx(first).toFixed(1) + ',' + b1 + 'Z', 'class': 'tl-area' }, g);
        svg('path', { d: dl, 'class': 'tl-line' }, g);
      }
      for (var s = 0; s < n; s++) {
        if (d.subContext[s] != null) svg('circle', { cx: cx(s), cy: y1(d.subContext[s]), r: n > 800 ? 1.3 : 2, 'class': 'tl-sub' }, g);
        if (d.rebuild[s]) {
          var rv = d.context[s] != null ? d.context[s] : d.subContext[s];
          svg('circle', { cx: cx(s), cy: y1(rv || 0), r: 4, 'class': 'tl-rb' }, g);
        }
      }
      // weighted tokens of every call
      var bw = Math.max(0.6, Math.min(14, band * (n > 200 ? 0.9 : 0.72)));
      for (var b = 0; b < n; b++) {
        var bx = cx(b) - bw / 2, acc = 0;
        if (d.parts && !d.rebuild[b]) {
          d.parts[b].forEach(function (p) {
            if (!(p.v > 0)) return;
            var ya = y2(acc + p.v);
            svg('rect', { x: bx, y: ya, width: bw, height: Math.max(0.5, y2(acc) - ya), style: 'fill:' + p.color }, g);
            acc += p.v;
          });
        } else {
          var w = d.weighted[b] || 0, yw = y2(w);
          svg('rect', { x: bx, y: yw, width: bw, height: Math.max(w > 0 ? 0.8 : 0, b2 - yw),
            style: 'fill:' + (d.rebuild[b] ? 'var(--bad)' : d.barColor[b]) }, g);
        }
        if (d.rebuild[b]) {
          var ty = y2(d.weighted[b] || 0) - 3;
          svg('path', { d: 'M' + (cx(b) - 4) + ',' + (ty - 6) + 'L' + (cx(b) + 4) + ',' + (ty - 6) + 'L' + cx(b) + ',' + ty + 'Z', 'class': 'tl-rbm' }, g);
        }
      }
      // requests and compactions on the row between the two panes
      svg('line', { x1: x0, x2: x1, y1: mTop + MR / 2, y2: mTop + MR / 2, 'class': 'tl-mrow' }, g);
      (d.marks || []).forEach(function (mk) {
        var mx = x0 + mk.i * band + (mk.kind === 'compact' ? 0 : band / 2), my = mTop + MR / 2;
        if (mk.kind === 'compact') {
          svg('line', { x1: mx, x2: mx, y1: top1, y2: b2, 'class': 'tl-cmp' + (mk.cold ? ' cold' : '') }, g);
          svg('rect', { x: mx - 4, y: my - 4, width: 8, height: 8, rx: 1.5, 'class': 'tl-cmpm' + (mk.cold ? ' cold' : '') }, g);
        } else {
          svg('path', { d: 'M' + (mx - 4.5) + ',' + (my - 4) + 'L' + (mx + 4.5) + ',' + (my - 4) + 'L' + mx + ',' + (my + 4) + 'Z',
            'class': 'tl-pr' + (mk.notif ? ' notif' : '') }, g);
        }
      });
      // pointer
      var guide = svg('line', { y1: top1, y2: b2, 'class': 'guide', visibility: 'hidden' }, g);
      var hit = svg('rect', { x: x0, y: top1, width: x1 - x0, height: b2 - top1, 'class': 'hit' }, root);
      columns(el, hit, n, function (i, ev) {
        guide.setAttribute('x1', cx(i)); guide.setAttribute('x2', cx(i)); guide.setAttribute('visibility', 'visible');
        if (opts.tip) tip.show(ev.clientX, ev.clientY - 8, opts.tip(i + off));
      }, function () { guide.setAttribute('visibility', 'hidden'); },
      opts.onClick ? function (i) { opts.onClick(i + off); } : null);
      brush(el, root, hit, N, off, n, x0, x1, top1, b2, function (a, b) {
        var la = opts.label ? opts.label(a) : String(a + 1), lb = opts.label ? opts.label(b) : String(b + 1);
        return la + ' – ' + lb + ' (' + n + ' ' + callsWord(n) + ')';
      }, opts);
      if (opts.legend) legend(el, typeof opts.legend === 'function' ? opts.legend(n) : opts.legend, null, null);
    }
    mount(el, draw);
  }


  // ------------------------------------------------------------------ scatter

  function median(a) {
    var v = a.slice().sort(function (p, q) { return p - q; }), n = v.length;
    return n % 2 ? v[(n - 1) >> 1] : (v[n / 2 - 1] + v[n / 2]) / 2;
  }

  /* round tick values for a log axis between lo and hi: 1, 2, 5 per decade */
  function logTicks(lo, hi) {
    var out = [], d = Math.floor(Math.log10(lo)), e = Math.ceil(Math.log10(hi));
    for (var k = d; k <= e; k++) [1, 2, 5].forEach(function (m) {
      var v = m * Math.pow(10, k);
      if (v >= lo && v <= hi) out.push(v);
    });
    if (out.length > 9) out = out.filter(function (v) { return /^[15]/.test(String(+v.toPrecision(2))); });
    return out;
  }

  /* points: [{x, y, size?, color?, tip: content for Charts.tip, label? (aria)}]
     opts: xFmt, yFmt, log (y axis logarithmic), medians (dashed median lines, default true), xTitle, yTitle,
           quadrants {bl, tl, br, tr} (labels of the four areas the median lines make), height,
           onClick(point), aria, empty. Medians and the quadrants are of all the points. */
  function scatter(el, pts, opts) {
    opts = opts || {};
    pts = (pts || []).filter(function (p) { return isFinite(p.x) && isFinite(p.y) && (!opts.log || p.y > 0); });
    el.classList.add('chart', 'sc-chart');
    if (!pts.length) return empty(el, opts);
    var xf = opts.xFmt || fmtTok, yf = opts.yFmt || fmtTok;
    var mx = median(pts.map(function (p) { return p.x; })), my = median(pts.map(function (p) { return p.y; }));
    var sizes = pts.map(function (p) { return p.size || 0; }), smax = Math.max.apply(null, sizes), smin = Math.min.apply(null, sizes);
    var selected = null, lastType = 'mouse';

    function draw() {
      el.textContent = '';
      var W = Math.max(280, el.clientWidth || 600), H = opts.height || (W < 480 ? 320 : 380);
      var xs = pts.map(function (p) { return p.x; }), ys = pts.map(function (p) { return p.y; });
      var xhi = Math.max.apply(null, xs);
      var ylo = Math.min.apply(null, ys), yhi = Math.max.apply(null, ys);
      var xt, yt, x, y, x0, x1, yTop = 12, yb = H - 42;
      var sx = xs.slice().sort(function (a, b) { return a - b; }), q97 = sx[Math.min(sx.length - 1, Math.floor(sx.length * 0.97))];
      if (xhi > q97 * 1.6) xhi = q97 * 1.15; // a few far outliers must not squeeze the rest: they sit on the right edge
      xt = ticks(xhi, 5);
      var xbase = 0, xtop = xt[xt.length - 1];
      if (opts.log) {
        var llo = Math.log10(ylo / 1.25), lhi = Math.log10(yhi * 1.25);
        yt = logTicks(Math.pow(10, llo), Math.pow(10, lhi));
        y = function (v) { return yb - (Math.log10(v) - llo) / (lhi - llo) * (yb - yTop); };
      } else {
        var yr = ticks(yhi, 4); yt = yr;
        y = function (v) { return yb - v / yr[yr.length - 1] * (yb - yTop); };
      }
      x0 = padLeft(yf(yt[yt.length - 1])) + (opts.yTitle ? 14 : 0); x1 = W - 10;
      x = function (v) { return x0 + (Math.min(v, xtop) - xbase) / (xtop - xbase) * (x1 - x0); };
      var root = svg('svg', { viewBox: '0 0 ' + W + ' ' + H, role: 'img', 'aria-label': opts.aria || '' }, el);
      var g = svg('g', {}, root);
      yt.forEach(function (v, i) {
        svg('line', { x1: x0, x2: x1, y1: y(v), y2: y(v), 'class': 'gl' }, g);
        svg('text', { x: x0 - 8, y: y(v) + 4, 'text-anchor': 'end', 'class': 'ax' }, g).textContent = yf(v);
      });
      xt.forEach(function (v) {
        if (x(v) > x1 + 1) return;
        svg('line', { x1: x(v), x2: x(v), y1: yTop, y2: yb, 'class': 'gl' }, g);
        svg('text', { x: x(v), y: yb + 16, 'text-anchor': 'middle', 'class': 'ax' }, g).textContent = xf(v);
      });
      svg('line', { x1: x0, x2: x1, y1: yb, y2: yb, 'class': 'gl gl0' }, g);
      if (opts.xTitle) svg('text', { x: (x0 + x1) / 2, y: H - 6, 'text-anchor': 'middle', 'class': 'ax sc-ax' }, g).textContent = opts.xTitle;
      if (opts.yTitle) svg('text', { transform: 'translate(11,' + (yTop + yb) / 2 + ') rotate(-90)', 'text-anchor': 'middle',
        'class': 'ax sc-ax' }, g).textContent = opts.yTitle;
      var med = opts.medians !== false;
      if (med) {
        svg('line', { x1: x(mx), x2: x(mx), y1: yTop, y2: yb, 'class': 'sc-med' }, g);
        svg('line', { x1: x0, x2: x1, y1: y(my), y2: y(my), 'class': 'sc-med' }, g);
        var mt = svg('text', { x: x(mx) + 4, y: yb - 4, 'class': 'sc-medt' }, g);
        mt.textContent = (opts.medianLabel || 'median') + ' ' + xf(mx);
        var mt2 = svg('text', { x: x1 - 4, y: y(my) - 4, 'text-anchor': 'end', 'class': 'sc-medt' }, g);
        mt2.textContent = (opts.medianLabel || 'median') + ' ' + yf(my);
      }
      var q = opts.quadrants;
      if (q) {
        var qt = function (txt, ax, ay, anchor, cls) {
          if (txt) svg('text', { x: ax, y: ay, 'text-anchor': anchor, 'class': 'sc-q ' + cls }, g).textContent = txt;
        };
        qt(q.tl, x0 + 8, yTop + 14, 'start', 'bad'); qt(q.tr, x1 - 8, yTop + 14, 'end', 'bad2');
        qt(q.bl, x0 + 8, yb - 8 - (med ? 14 : 0), 'start', 'good'); qt(q.br, x1 - 8, yb - 8 - (med ? 14 : 0), 'end', 'bad');
      }
      var rad = function (p) {
        if (!(smax > 0)) return 4.5;
        var f = smax === smin ? 0.5 : (Math.sqrt(p.size || 0) - Math.sqrt(smin)) / (Math.sqrt(smax) - Math.sqrt(smin));
        return 3 + 6 * Math.max(0, Math.min(1, f));
      };
      var dots = svg('g', {}, g), cur = null;
      // big dots first, so small ones stay clickable on top of them
      pts.map(function (p, i) { return i; }).sort(function (a, b) { return rad(pts[b]) - rad(pts[a]); }).forEach(function (i) {
        var p = pts[i];
        var c = svg('circle', { cx: x(p.x), cy: y(p.y), r: rad(p), 'class': 'sc-dot', style: 'fill:' + (p.color || opts.color || 'var(--s1)') }, dots);
        c.addEventListener('pointerdown', function (ev) { lastType = ev.pointerType || 'mouse'; });
        c.addEventListener('pointermove', function (ev) {
          if (lastType === 'touch') return;
          if (cur && cur !== c) cur.classList.remove('hot');
          cur = c; c.classList.add('hot');
          var r = c.getBoundingClientRect();
          tip.show(r.left + r.width / 2, r.top, p.tip);
        });
        c.addEventListener('pointerleave', function () { c.classList.remove('hot'); tip.hide(); });
        c.addEventListener('click', function () {
          if (lastType === 'touch' && selected !== p) { // a first tap shows the tooltip, the second one opens
            selected = p;
            if (cur) cur.classList.remove('hot');
            cur = c; c.classList.add('hot');
            var r = c.getBoundingClientRect();
            tip.show(r.left + r.width / 2, r.top, p.tip);
            return;
          }
          if (opts.onClick) opts.onClick(p);
        });
        if (opts.onClick) c.style.cursor = 'pointer';
      });
    }
    mount(el, draw);
  }
  window.Charts = { scatter: scatter, stacked: stacked, line: line, bars: bars, donut: donut, spark: spark, timeline: timeline,
    tip: tip, color: color, colors: COLORS, fmtTok: fmtTok, ticks: ticks };
})();

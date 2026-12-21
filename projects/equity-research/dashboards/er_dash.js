// Equity research dashboards (NextEra, Duke, NEE vs DUK, sector monitor). Plain JavaScript, no libraries.
// No valuation runs in the browser: every figure is looked up from dash_data.json, which build_data.py fills
// by running the approved Python engines. checks_dashboards.py runs the pure functions below in Node and
// compares each answer with the engines.
(function () {
  "use strict";

  var SCEN = ["bear", "base", "bull"];
  var NAME = { NEE: "NextEra", DUK: "Duke" };

  // ------------------------------------------------------------ pure functions (tested in Node)
  function idx(arr, v) {
    for (var i = 0; i < arr.length; i++) if (Math.abs(arr[i] - v) < 1e-9) return i;
    return -1;
  }
  // Fair value and its parts for one company, scenario, cost of equity shift and P/E shift.
  function value(D, tk, scen, coeShift, peShift) {
    var s = D[tk].scen[scen], i = idx(D.levers.coe, coeShift), j = idx(D.levers.pe, peShift);
    if (i < 0 || j < 0) return null;
    var g = s.grid, fv = g.fv[i][j];
    return { fv: fv, ddm: g.ddm[i][j], pe: g.pe[i][j], sotp: g.sotp[i][j], coe: g.coe[i][j],
             upside: fv / D[tk].price - 1, price: D[tk].price };
  }
  // 2030 EPS for a shift in allowed ROE and in the cost of new debt.
  function eps2030(D, tk, scen, roeShift, rateShift) {
    var i = idx(D.levers.roe, roeShift), j = idx(D.levers.rate, rateShift);
    if (i < 0 || j < 0) return null;
    var e = D[tk].scen[scen].eps2030[i][j], b = D[tk].scen[scen].eps[4];
    return { eps: e, vsCase: e / b - 1 };
  }
  // NEE vs DUK: each side's gap to fair value and the difference. noPremium removes the 0.5 point of extra
  // cost of equity that NextEra carries over Duke in every case (in matching cases the two rates are then equal).
  function compare(D, neeScen, dukScen, noPremium, neeMove) {
    var shift = noPremium ? -0.005 : 0;
    var n = value(D, "NEE", neeScen, shift, 0), d = value(D, "DUK", dukScen, 0, 0);
    if (!n || !d) return null;
    var nUp = n.fv / (D.NEE.price * (1 + (neeMove || 0))) - 1;
    return { nee: n, duk: d, neeUpside: nUp, dukUpside: d.upside, gap: d.upside - nUp, coeShift: shift,
             favours: Math.abs(d.upside - nUp) < 0.005 ? "even" : (d.upside > nUp ? "DUK" : "NEE") };
  }

  if (typeof module !== "undefined" && module.exports) {
    module.exports = { value: value, eps2030: eps2030, compare: compare, idx: idx };
    return;
  }

  // ------------------------------------------------------------ formatting and SVG helpers
  function usd(x, n) { return "$" + x.toFixed(n === undefined ? 2 : n); }
  function pct(x, n) { return (x * 100).toFixed(n === undefined ? 1 : n) + "%"; }
  function spct(x, n) { return (x >= 0 ? "+" : "") + pct(x, n); }
  function pts(x) { return (x >= 0 ? "+" : "") + (x * 100).toFixed(1) + " pts"; }
  function esc(s) { return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;"); }
  function $(root, sel) { return root.querySelector(sel); }
  function el(html) { var t = document.createElement("div"); t.innerHTML = html; return t; }

  // Horizontal range chart: one row per label, a bar from lo to hi (or a dot), price line.
  function rangeChart(rows, price, opts) {
    var vals = [price];
    rows.forEach(function (r) { [r.lo, r.hi, r.dot].forEach(function (x) { if (x !== undefined) vals.push(x); }); });
    var lo = Math.floor(Math.min.apply(null, vals) / 10) * 10, hi = Math.ceil(Math.max.apply(null, vals) / 10) * 10;
    var W = 640, L = 150, R = 600, rowH = 30, top = 22, H = top + rows.length * rowH + 26;
    function X(v) { return L + (v - lo) / (hi - lo) * (R - L); }
    var s = '<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="' + esc(opts.label) + '">';
    var step = (hi - lo) > 60 ? 20 : 10;
    for (var v = lo; v <= hi; v += step) {
      s += '<line class="ci-grid" x1="' + X(v) + '" x2="' + X(v) + '" y1="' + (top - 6) + '" y2="' + (H - 24) + '"/>' +
           '<text class="ci-tick" x="' + X(v) + '" y="' + (H - 8) + '" text-anchor="middle">$' + v + "</text>";
    }
    rows.forEach(function (r, k) {
      var y = top + k * rowH;
      s += '<text class="ci-tick" x="' + (L - 8) + '" y="' + (y + 13) + '" text-anchor="end">' + esc(r.label) + "</text>";
      if (r.hi !== undefined) {
        s += '<rect class="ci-paid" x="' + X(r.lo) + '" y="' + (y + 3) + '" width="' + Math.max(2, X(r.hi) - X(r.lo)) + '" height="14" rx="2" opacity="0.35"/>';
      }
      if (r.dot !== undefined) {
        s += '<circle class="' + (r.cls || "ci-growth") + '" cx="' + X(r.dot) + '" cy="' + (y + 10) + '" r="6.5" opacity="1"/>' +
             '<text class="ci-tick" x="' + (X(r.dot) + 10) + '" y="' + (y + 14) + '">' + usd(r.dot, 0) + "</text>";
      }
    });
    s += '<line class="ci-real" x1="' + X(price) + '" x2="' + X(price) + '" y1="' + (top - 10) + '" y2="' + (H - 24) + '"/>' +
         '<text class="ci-tick" x="' + (X(price) + 4) + '" y="' + (top - 12) + '">Price ' + usd(price) + "</text>";
    return s + "</svg>";
  }

  // Line chart of several series over the forecast years.
  function lineChart(years, series, opts) {
    var all = [];
    series.forEach(function (s) { s.v.forEach(function (x) { if (x !== null) all.push(x); }); });
    var lo = Math.min.apply(null, all), hi = Math.max.apply(null, all), pad = (hi - lo) * 0.12 || 1;
    lo -= pad; hi += pad;
    var W = 640, H = 220, L = 46, R = 600, T = 14, B = 190;
    function X(i) { return L + i / (years.length - 1) * (R - L); }
    function Y(v) { return B - (v - lo) / (hi - lo) * (B - T); }
    var s = '<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="' + esc(opts.label) + '">';
    for (var g = 0; g <= 4; g++) {
      var v = lo + (hi - lo) * g / 4;
      s += '<line class="ci-grid" x1="' + L + '" x2="' + R + '" y1="' + Y(v) + '" y2="' + Y(v) + '"/>' +
           '<text class="ci-tick" x="' + (L - 6) + '" y="' + (Y(v) + 4) + '" text-anchor="end">' + opts.fmt(v) + "</text>";
    }
    years.forEach(function (y, i) { s += '<text class="ci-tick" x="' + X(i) + '" y="' + (H - 10) + '" text-anchor="middle">' + y + "</text>"; });
    series.forEach(function (sr) {
      var pts = [];
      sr.v.forEach(function (x, i) { if (x !== null) pts.push(X(i) + "," + Y(x)); });
      s += '<polyline fill="none" stroke="' + sr.color + '" stroke-width="' + (sr.bold ? 2.6 : 1.6) + '"' + (sr.dash ? ' stroke-dasharray="5 4"' : "") + ' points="' + pts.join(" ") + '"/>';
      var last = sr.v.length - 1;
      if (sr.v[last] !== null) s += '<text class="ci-tick" x="' + (X(last) + 6) + '" y="' + (Y(sr.v[last]) + 4) + '">' + esc(sr.name) + "</text>";
    });
    return s + "</svg>";
  }

  // Paired horizontal bars (NEE vs DUK) for percentage effects.
  function pairBars(rows, opts) {
    var all = [0];
    rows.forEach(function (r) { all.push(r.a, r.b); });
    var lo = Math.min.apply(null, all), hi = Math.max.apply(null, all);
    lo = Math.floor(lo * 50) / 50; hi = Math.ceil(hi * 50) / 50; if (hi === lo) hi = lo + 0.02;
    var W = 640, L = 250, R = 600, rowH = 40, top = 10, H = top + rows.length * rowH + 24;
    function X(v) { return L + (v - lo) / (hi - lo) * (R - L); }
    var s = '<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="' + esc(opts.label) + '">';
    s += '<line class="ci-grid" x1="' + X(0) + '" x2="' + X(0) + '" y1="' + top + '" y2="' + (H - 22) + '"/>';
    rows.forEach(function (r, k) {
      var y = top + k * rowH;
      s += '<text class="ci-tick" x="' + (L - 10) + '" y="' + (y + 20) + '" text-anchor="end">' + esc(r.label) + "</text>";
      [[r.a, "er-nee", 4], [r.b, "er-duk", 19]].forEach(function (q) {
        var x0 = X(Math.min(0, q[0])), w = Math.abs(X(q[0]) - X(0));
        s += '<rect class="' + q[1] + '" x="' + x0 + '" y="' + (y + q[2]) + '" width="' + Math.max(1, w) + '" height="13" rx="1"/>' +
             '<text class="ci-tick" x="' + (q[0] < 0 ? x0 - 4 : x0 + w + 4) + '" y="' + (y + q[2] + 11) + '" text-anchor="' + (q[0] < 0 ? "end" : "start") + '">' + spct(q[0]) + "</text>";
      });
    });
    return s + "</svg>";
  }

  function buttons(root, attr, onPick) {
    var bs = Array.prototype.slice.call(root.querySelectorAll("[" + attr + "]"));
    function set(v) { bs.forEach(function (b) { b.setAttribute("aria-pressed", b.getAttribute(attr) === v ? "true" : "false"); }); }
    bs.forEach(function (b) { b.addEventListener("click", function () { set(b.getAttribute(attr)); onPick(b.getAttribute(attr)); }); });
    return set;
  }
  function scenButtons(attr) {
    return SCEN.map(function (s) { return '<button type="button" class="btn" ' + attr + '="' + s + '">' + s.charAt(0).toUpperCase() + s.slice(1) + "</button>"; }).join("");
  }
  function slider(id, label, n, start) {
    return '<label for="' + id + '">' + label + ': <strong id="' + id + '-v"></strong><input type="range" id="' + id + '" min="0" max="' + (n - 1) + '" step="1" value="' + start + '"></label>';
  }

  // ------------------------------------------------------------ company dashboard
  function companyDash(root, D) {
    var tk = root.getAttribute("data-er-company"), C = D[tk], L = D.levers;
    var st = { scen: "base", coe: 4, pe: 3, roe: 2, rate: 2 };
    root.innerHTML =
      '<div class="ci-scenarios" role="group" aria-label="Case">' + scenButtons("data-er-scen") + "</div>" +
      '<form class="dcf-in" onsubmit="return false">' +
      "<fieldset><legend>Valuation</legend>" + slider(tk + "-coe", "Cost of equity", L.coe.length, 4) + slider(tk + "-pe", "Forward P/E", L.pe.length, 3) + "</fieldset>" +
      "<fieldset><legend>2030 earnings</legend>" + slider(tk + "-roe", "Allowed utility ROE", L.roe.length, 2) + slider(tk + "-rate", "Cost of new debt", L.rate.length, 2) + "</fieldset>" +
      "</form>" +
      '<p class="ci-headline" aria-live="polite" data-o="head"></p><p class="ci-sub" data-o="sub"></p>' +
      '<dl class="ci-kpis"><div><dt>Fair value</dt><dd data-o="fv"></dd></div><div><dt>Against price</dt><dd data-o="up"></dd></div>' +
      '<div><dt>Dividend discount</dt><dd data-o="ddm"></dd></div><div><dt>P/E value</dt><dd data-o="pev"></dd></div>' +
      '<div><dt>Sum of the parts</dt><dd data-o="sotp"></dd></div><div><dt>2030 EPS</dt><dd data-o="eps"></dd></div></dl>' +
      '<div class="er-two"><div><h3 class="er-h">Value by method</h3><div class="ci-chart" data-o="range"></div></div>' +
      '<div><h3 class="er-h">EPS by case</h3><div class="ci-chart" data-o="line"></div></div></div>' +
      '<p class="be-test" data-o="note"></p>';
    var setScen = buttons(root, "data-er-scen", function (v) { st.scen = v; draw(); });
    ["coe", "pe", "roe", "rate"].forEach(function (k) {
      $(root, "#" + tk + "-" + k).addEventListener("input", function (e) { st[k] = +e.target.value; draw(); });
    });
    function draw() {
      var s = C.scen[st.scen], v = value(D, tk, st.scen, L.coe[st.coe], L.pe[st.pe]);
      var e = eps2030(D, tk, st.scen, L.roe[st.roe], L.rate[st.rate]);
      $(root, "#" + tk + "-coe-v").textContent = pct(v.coe, 2);
      $(root, "#" + tk + "-pe-v").textContent = (s.pe_mult + L.pe[st.pe]).toFixed(1) + "x 2027E";
      $(root, "#" + tk + "-roe-v").textContent = L.roe[st.roe] === 0 ? "case" : spct(L.roe[st.roe]).replace("%", " pt");
      $(root, "#" + tk + "-rate-v").textContent = L.rate[st.rate] === 0 ? "case" : spct(L.rate[st.rate]).replace("%", " pt");
      $(root, '[data-o="head"]').textContent = NAME[tk] + " fair value " + usd(v.fv) + ", " + spct(v.upside) + " against the " + usd(v.price) + " close on 18 Dec 2026.";
      $(root, '[data-o="sub"]').textContent = "Weighted 30% dividend discount, 40% P/E, 30% sum of the parts. " +
        st.scen.charAt(0).toUpperCase() + st.scen.slice(1) + " case; the price implies a " + pct(s.implied_coe, 2) + " cost of equity in the dividend model.";
      var o = { fv: usd(v.fv), up: spct(v.upside), ddm: usd(v.ddm), pev: usd(v.pe), sotp: usd(v.sotp), eps: usd(e.eps) + " (" + spct(e.vsCase) + ")" };
      Object.keys(o).forEach(function (k) { $(root, '[data-o="' + k + '"]').textContent = o[k]; });
      var rows = [
        { label: "Dividend discount", dot: v.ddm }, { label: "P/E", dot: v.pe }, { label: "Sum of the parts", dot: v.sotp },
        { label: "Fair value", lo: Math.min(v.ddm, v.pe, v.sotp), hi: Math.max(v.ddm, v.pe, v.sotp), dot: v.fv, cls: "ci-real-dot" },
        { label: "Bear to bull", lo: C.scen.bear.fv, hi: C.scen.bull.fv }
      ];
      $(root, '[data-o="range"]').innerHTML = rangeChart(rows, v.price, { label: NAME[tk] + " value by method against the share price" });
      $(root, '[data-o="line"]').innerHTML = lineChart(D.years, SCEN.map(function (k) {
        return { name: k.charAt(0).toUpperCase() + k.slice(1), v: C.scen[k].eps, color: k === "base" ? "var(--ink)" : (k === "bear" ? "var(--accent)" : "var(--blue)"), bold: k === st.scen };
      }), { label: NAME[tk] + " adjusted EPS by case, 2026 to 2030", fmt: function (x) { return "$" + x.toFixed(2); } });
      $(root, '[data-o="note"]').textContent = "Dots are your settings; the shaded bar on the last row runs from the bear to the bull case at case inputs. " +
        "The DCF (" + usd(s.methods.dcf) + ") and justified price to book (" + usd(s.methods.pb) + ") are cross checks at case inputs. All values per share; model estimates, not reported figures.";
    }
    setScen("base");
    draw();
  }

  // ------------------------------------------------------------ NEE vs DUK valuation dashboard
  function compareDash(root, D) {
    var st = { nee: "base", duk: "base", same: false, move: 0 };
    var MOVES = [-0.15, -0.1, -0.066, -0.05, 0, 0.05, 0.1];
    root.innerHTML =
      '<div class="er-two"><div class="ci-scenarios" role="group" aria-label="NextEra case"><span>NextEra</span>' + scenButtons("data-er-nee") + "</div>" +
      '<div class="ci-scenarios" role="group" aria-label="Duke case"><span>Duke</span>' + scenButtons("data-er-duk") + "</div></div>" +
      '<form class="dcf-in" onsubmit="return false"><fieldset><legend>Discount rate</legend><label class="er-check"><input type="checkbox" id="er-same"> Remove NextEra\'s 0.5 point cost of equity premium over Duke</label></fieldset>' +
      "<fieldset><legend>Price</legend>" + slider("er-move", "NextEra price move, Duke unchanged", MOVES.length, 4) + "</fieldset></form>" +
      '<p class="ci-headline" aria-live="polite" data-o="head"></p><p class="ci-sub" data-o="sub"></p>' +
      '<dl class="ci-kpis"><div><dt>NextEra fair value</dt><dd data-o="nfv"></dd></div><div><dt>NextEra vs price</dt><dd data-o="nup"></dd></div>' +
      '<div><dt>Duke fair value</dt><dd data-o="dfv"></dd></div><div><dt>Duke vs price</dt><dd data-o="dup"></dd></div><div><dt>Duke lead</dt><dd data-o="gap"></dd></div></dl>' +
      '<div class="er-two"><div><h3 class="er-h">Duke lead in every pair of cases</h3><div data-o="matrix"></div></div>' +
      '<div><h3 class="er-h">What each shock does</h3><div class="ci-chart" data-o="shocks"></div><p class="ci-legend"><span><span class="ci-sw er-nee"></span>NextEra</span><span><span class="ci-sw er-duk"></span>Duke</span></p></div></div>' +
      '<p class="be-test">Lead = Duke\'s gap to fair value minus NextEra\'s, in percentage points; positive favours Duke. Shocks: 2030 EPS for debt cost, ROE and capex; fair value for cost of equity and P/E. Model estimates.</p>';
    var setN = buttons(root, "data-er-nee", function (v) { st.nee = v; draw(); });
    var setD = buttons(root, "data-er-duk", function (v) { st.duk = v; draw(); });
    $(root, "#er-same").addEventListener("change", function (e) { st.same = e.target.checked; draw(); });
    $(root, "#er-move").addEventListener("input", function (e) { st.move = MOVES[+e.target.value]; draw(); });
    function matrix() {
      var h = '<table class="er-matrix"><thead><tr><th scope="col">NEE \\ DUK</th>';
      SCEN.forEach(function (d) { h += '<th scope="col">' + d + "</th>"; });
      h += "</tr></thead><tbody>";
      SCEN.forEach(function (n) {
        h += '<tr><th scope="row">' + n + "</th>";
        SCEN.forEach(function (d) {
          var c = compare(D, n, d, st.same, st.move), on = n === st.nee && d === st.duk;
          h += '<td class="' + (c.gap > 0 ? "er-pos" : "er-neg") + (on ? " er-on" : "") + '">' + pts(c.gap) + "</td>";
        });
        h += "</tr>";
      });
      return h + "</tbody></table>";
    }
    function draw() {
      var c = compare(D, st.nee, st.duk, st.same, st.move);
      $(root, "#er-move-v").textContent = st.move === 0 ? "none" : spct(st.move);
      var who = c.favours === "even" ? "The two are level" : (c.favours === "DUK" ? "Duke offers more value for its price" : "NextEra offers more value for its price");
      $(root, '[data-o="head"]').textContent = who + ": Duke " + spct(c.dukUpside) + ", NextEra " + spct(c.neeUpside) + ".";
      $(root, '[data-o="sub"]').textContent = "NextEra cost of equity " + pct(c.nee.coe, 2) + ", Duke " + pct(c.duk.coe, 2) +
        ". At the base cases NextEra draws level at about " + usd(D.breakevens.nee_price_at_parity) + " a share, a " + spct(D.breakevens.relative_move_at_parity) + " relative move.";
      var o = { nfv: usd(c.nee.fv), nup: spct(c.neeUpside), dfv: usd(c.duk.fv), dup: spct(c.dukUpside), gap: pts(c.gap) };
      Object.keys(o).forEach(function (k) { $(root, '[data-o="' + k + '"]').textContent = o[k]; });
      $(root, '[data-o="matrix"]').innerHTML = matrix();
      var keep = ["rate_100_common", "coe_50", "roe_50", "capex_90", "pe_minus1"];
      var lab = { rate_100_common: "Debt cost +1 pt (2030 EPS)", coe_50: "Cost of equity +0.5 pt (value)", roe_50: "Allowed ROE -0.5 pt (2030 EPS)", capex_90: "Capex 10% lower (2030 EPS)", pe_minus1: "P/E one turn lower (value)" };
      $(root, '[data-o="shocks"]').innerHTML = pairBars(D.shocks.filter(function (s) { return keep.indexOf(s.key) >= 0; }).map(function (s) {
        return { label: lab[s.key], a: s.nee, b: s.duk };
      }), { label: "Effect of each shock on NextEra and Duke" });
    }
    setN("base"); setD("base");
    draw();
  }

  // ------------------------------------------------------------ sector monitor
  function sectorDash(root, D) {
    var S = D.sector, sortKey = "pe_2026", asc = false;
    var COLS = [["ticker", "Company", null], ["price", "Price 18 Dec", function (x) { return usd(x); }],
      ["pe_2026", "P/E 2026E", function (x) { return x.toFixed(1) + "x"; }], ["lt_growth", "EPS growth target", function (x) { return x === null ? "n/a" : pct(x, 0); }],
      ["div_yield_2025", "Dividend yield", function (x) { return x === null ? "n/a" : pct(x, 1); }],
      ["capex_to_cfo_2025", "Capex / cash flow 2025", function (x) { return x.toFixed(2) + "x"; }],
      ["debt_to_ebitda_2025", "Debt / EBITDA 2025", function (x) { return x.toFixed(1) + "x"; }]];
    var events = S.regulatory.filter(function (r) { return /^\d{4}-\d{2}-\d{2}$/.test(r.value.replace(/^About /, "")); })
      .map(function (r) { return { date: r.value.replace(/^About /, ""), approx: /^About /.test(r.value), co: r.company, what: r.jurisdiction + ": " + r.item, src: r.source, label: r.label }; })
      .filter(function (e) { return e.date > D.as_of; })
      .sort(function (a, b) { return a.date < b.date ? -1 : 1; });
    root.innerHTML =
      '<dl class="ci-kpis"><div><dt>10 year Treasury</dt><dd>' + S.ust.ust_10y.toFixed(2) + '%</dd></div><div><dt>30 year Treasury</dt><dd>' + S.ust.ust_30y.toFixed(2) + "%</dd></div>" +
      '<div><dt>Regulated peers, median P/E 2026E</dt><dd data-o="med"></dd></div><div><dt>Next dated event</dt><dd>' + (events[0] ? events[0].date : "none") + "</dd></div></dl>" +
      '<div class="er-two"><div><h3 class="er-h">Price against growth target</h3><div class="ci-chart" data-o="scatter"></div></div>' +
      '<div><h3 class="er-h">Dated catalysts after 19 Dec 2026</h3><ol class="er-events">' + events.map(function (e) {
        return "<li><b>" + (e.approx ? "about " : "") + e.date + "</b> " + e.co + ". " + esc(e.what) + ' <small>(' + esc(e.label) + ", " + esc(e.src) + ")</small></li>";
      }).join("") + "</ol></div></div>" +
      '<div class="er-scroll"><table class="er-peers"><thead><tr data-o="head"></tr></thead><tbody data-o="body"></tbody></table></div>' +
      '<p class="be-test">P/E on each company\'s own 2026 guidance (Southern: last twelve months reported); growth targets are company guidance; capex, cash flow, debt and EBITDA from FY2025 10-K data. Dominion trades on the NextEra deal terms. Click a column to sort.</p>';
    var reg = S.peers.filter(function (p) { return /Regulated/.test(p.group) && p.ticker !== "D"; }).map(function (p) { return p.pe_2026; }).sort(function (a, b) { return a - b; });
    var m = Math.floor(reg.length / 2), med = reg.length % 2 ? reg[m] : (reg[m - 1] + reg[m]) / 2;
    $(root, '[data-o="med"]').textContent = med.toFixed(1) + "x";
    function table() {
      $(root, '[data-o="head"]').innerHTML = COLS.map(function (c) {
        return '<th scope="col"><button type="button" class="er-sort" data-k="' + c[0] + '">' + c[1] + (c[0] === sortKey ? (asc ? " ▲" : " ▼") : "") + "</button></th>";
      }).join("");
      var rows = S.peers.slice().sort(function (a, b) {
        var x = a[sortKey], y = b[sortKey];
        if (x === null) return 1; if (y === null) return -1;
        return (x < y ? -1 : x > y ? 1 : 0) * (asc ? 1 : -1);
      });
      $(root, '[data-o="body"]').innerHTML = rows.map(function (p) {
        return '<tr class="' + (p.group === "Subject" ? "er-subject" : "") + '">' + COLS.map(function (c) {
          return c[2] ? "<td>" + c[2](p[c[0]]) + "</td>" : '<th scope="row">' + p.ticker + " <small>" + esc(p.group) + "</small></th>";
        }).join("") + "</tr>";
      }).join("");
      Array.prototype.forEach.call(root.querySelectorAll(".er-sort"), function (b) {
        b.addEventListener("click", function () { var k = b.getAttribute("data-k"); asc = k === sortKey ? !asc : k === "ticker"; sortKey = k; table(); });
      });
    }
    function scatter() {
      var pts = S.peers.filter(function (p) { return p.lt_growth !== null; });
      var W = 640, H = 260, L = 50, R = 610, T = 16, B = 220;
      var gx = [0.05, 0.11], py = [14, 22];
      function X(g) { return L + (g - gx[0]) / (gx[1] - gx[0]) * (R - L); }
      function Y(p) { return B - (p - py[0]) / (py[1] - py[0]) * (B - T); }
      var s = '<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="P/E 2026E against long term EPS growth target">';
      for (var p = py[0]; p <= py[1]; p += 2) s += '<line class="ci-grid" x1="' + L + '" x2="' + R + '" y1="' + Y(p) + '" y2="' + Y(p) + '"/><text class="ci-tick" x="' + (L - 6) + '" y="' + (Y(p) + 4) + '" text-anchor="end">' + p + "x</text>";
      for (var g = 5; g <= 11; g++) s += '<text class="ci-tick" x="' + X(g / 100) + '" y="' + (B + 18) + '" text-anchor="middle">' + g + "%</text>";
      s += '<text class="ci-tick" x="' + R + '" y="' + (H - 6) + '" text-anchor="end">EPS growth target a year</text>';
      pts.forEach(function (q) {
        var sub = q.group === "Subject";
        s += '<circle class="' + (sub ? "er-nee" : "er-peer") + '" cx="' + X(q.lt_growth) + '" cy="' + Y(q.pe_2026) + '" r="' + (sub ? 7 : 5) + '"/>' +
             '<text class="ci-tick" x="' + (X(q.lt_growth) + 9) + '" y="' + (Y(q.pe_2026) + 4) + '">' + q.ticker + " " + q.pe_2026.toFixed(1) + "x</text>";
      });
      return s + "</svg>";
    }
    $(root, '[data-o="scatter"]').innerHTML = scatter();
    table();
  }

  // ------------------------------------------------------------ boot
  var roots = document.querySelectorAll("[data-er-company],[data-er-compare],[data-er-sector]");
  if (!roots.length) return;
  var src = (document.querySelector("[data-er-src]") || {}).getAttribute ? document.querySelector("[data-er-src]").getAttribute("data-er-src") : "/projects/equity-research/dashboards/dash_data.json";
  fetch(src).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }).then(function (D) {
    Array.prototype.forEach.call(roots, function (root) {
      if (root.hasAttribute("data-er-company")) companyDash(root, D);
      else if (root.hasAttribute("data-er-compare")) compareDash(root, D);
      else sectorDash(root, D);
    });
  }).catch(function () {
    Array.prototype.forEach.call(roots, function (root) {
      root.appendChild(el('<p class="be-test">The dashboard data did not load. The figures are in the PDF report and the Excel model.</p>').firstChild);
    });
  });
})();

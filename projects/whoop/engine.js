/* WHOOP reverse valuation explorer (whoop.html). Same maths as whoop.py and the Excel model.
   In Node: require("./engine.js") returns the model functions (used by checks.py). */
(function (root) {
  "use strict";
  var M0 = 2.5, TARGET = 10100 - 575, TAX = 0.21, G = 0.03;
  var FADE = { 2031: 0.15, 2032: 0.12, 2033: 0.09, 2034: 0.06, 2035: 0.03 };
  var PACE = 1 / (232 / 365.25); // 1M net new members from 31 Mar to 18 Nov 2026 (2.5M to 3.5M)
  var BASE = { price: 360, churn: 0.25, gm: 0.65, cac: 220, opex: 0.25, r: 0.12 };

  function path(n) {
    var m = { 2025: M0 };
    for (var t = 2026; t <= 2030; t++) m[t] = M0 + (n - M0) * (t - 2025) / 5;
    for (t = 2031; t <= 2035; t++) m[t] = m[t - 1] * (1 + FADE[t]);
    return m;
  }

  function value(n, p) {
    var m = path(n), v = 0, df = 1;
    for (var t = 2026; t <= 2035; t++) {
      var avg = (m[t - 1] + m[t]) / 2;
      var fresh = m[t] - m[t - 1] + p.churn * m[t - 1];
      var fcf = (p.price * avg * (p.gm - p.opex) - p.cac * fresh) * (1 - TAX);
      df = df / (1 + p.r);
      v += fcf * df;
    }
    var m35 = m[2035];
    var fcf36 = (p.price * m35 * (1 + G / 2) * (p.gm - p.opex) - p.cac * (G + p.churn) * m35) * (1 - TAX);
    return v + fcf36 / (p.r - G) * df;
  }

  // value is a straight line in n, so two runs give the exact answer
  function solve(p) {
    var v0 = value(M0, p), v1 = value(M0 + 1, p);
    if (v1 - v0 <= 0) return Infinity; // each new member destroys value: no member count works
    return M0 + (TARGET - v0) / (v1 - v0);
  }

  function unit(p) {
    var gpm = p.price * p.gm / 12, s = Math.pow(1 - p.churn, 1 / 12);
    // expected cash from one new member, counting the chance they leave each month
    var cum = [-p.cac], month = 0;
    for (var mo = 1; mo <= 600; mo++) {
      cum.push(cum[mo - 1] + gpm * Math.pow(s, mo - 1));
      if (!month && cum[mo] >= 0) month = mo;
      if (month && mo >= 24) break;
    }
    return { gpMonth: gpm, payback: p.cac / gpm, paybackMonth: month || Infinity, cum: cum,
      ltv: p.price * p.gm / p.churn, ltvCac: p.price * p.gm / p.churn / p.cac };
  }

  var api = { path: path, value: value, solve: solve, unit: unit, BASE: BASE, TARGET: TARGET, PACE: PACE, M0: M0 };
  if (typeof module === "object" && module.exports) { module.exports = api; return; }

  // ------------------------------------------------------------------ page
  var doc = root.document;
  if (!doc) return;
  var $ = function (id) { return doc.getElementById(id); };
  var form = $("wh-form");
  if (!form) return;
  var NS = "http://www.w3.org/2000/svg";
  var fmt1 = function (x) { return x.toFixed(1); };
  var pct = function (x) { return Math.round(x * 100) + "%"; };

  var sliders = {
    price: { el: $("wh-price"), out: $("wh-price-v"), show: function (v) { return "$" + v; }, k: 1 },
    churn: { el: $("wh-churn"), out: $("wh-churn-v"), show: function (v) { return v + "%"; }, k: 0.01 },
    gm: { el: $("wh-gm"), out: $("wh-gm-v"), show: function (v) { return v + "%"; }, k: 0.01 },
    r: { el: $("wh-r"), out: $("wh-r-v"), show: function (v) { return v + "%"; }, k: 0.01 }
  };

  function read() {
    var p = { price: BASE.price, churn: BASE.churn, gm: BASE.gm, cac: BASE.cac, opex: BASE.opex, r: BASE.r };
    Object.keys(sliders).forEach(function (key) {
      var s = sliders[key], v = parseFloat(s.el.value);
      s.out.textContent = s.show(v);
      p[key] = v * s.k;
    });
    return p;
  }

  function el(tag, attrs, text) {
    var e = doc.createElementNS(NS, tag);
    for (var a in attrs) e.setAttribute(a, attrs[a]);
    if (text != null) e.textContent = text;
    return e;
  }

  function width(box) { return Math.round(Math.max(320, Math.min(960, box.clientWidth || 960))); }

  function drawPaths(n) {
    var box = $("wh-chart");
    var W = width(box), H = W < 600 ? 280 : 380, L = 40, R = W < 600 ? 104 : 150, T = 18, B = 34;
    var reach = isFinite(n) && n <= 40;
    var top = Math.max(12, reach ? Math.ceil(n / 4) * 4 : 12, Math.ceil((M0 + 5 * PACE) / 4) * 4);
    top = Math.min(top, 40);
    var x = function (t) { return L + (t - 2025) / 5 * (W - L - R); };
    var y = function (v) { return T + (1 - Math.min(v, top) / top) * (H - T - B); };
    var svg = el("svg", { viewBox: "0 0 " + W + " " + H, role: "img", "aria-label": "Members needed against today's pace, 2025 to 2030" });
    for (var g = 0; g <= top; g += top / 4) {
      svg.appendChild(el("line", { "class": "ci-grid", x1: L, x2: W - R, y1: y(g), y2: y(g) }));
      svg.appendChild(el("text", { "class": "ci-tick", x: L - 6, y: y(g) + 4, "text-anchor": "end" }, g + "M"));
    }
    for (var t = 2025; t <= 2030; t++) svg.appendChild(el("text", { "class": "ci-tick", x: x(t), y: H - 12, "text-anchor": "middle" }, String(t)));
    var pace = [], need = [];
    for (t = 2025; t <= 2030; t++) { pace.push(x(t) + "," + y(M0 + PACE * (t - 2025))); }
    svg.appendChild(el("polyline", { points: pace.join(" "), fill: "none", stroke: "var(--ink-soft)", "stroke-width": 2, "stroke-dasharray": "5 4" }));
    var pEnd = M0 + 5 * PACE;
    var yN = reach ? y(n) : -99, yP = y(pEnd);
    if (reach && Math.abs(yN - yP) < 18) { if (n >= pEnd) { yN = yP - 18; } else { yN = yP + 18; } }
    svg.appendChild(el("text", { "class": "ci-tick", x: x(2030) + 8, y: yP + 4 }, (W < 600 ? "Pace " : "Today's pace ") + fmt1(pEnd) + "M"));
    if (reach) {
      var m = path(n);
      for (t = 2025; t <= 2030; t++) need.push(x(t) + "," + y(m[t]));
      svg.appendChild(el("polyline", { points: need.join(" "), fill: "none", stroke: "var(--accent)", "stroke-width": 3 }));
      svg.appendChild(el("circle", { cx: x(2030), cy: y(n), r: 5, fill: "var(--accent)" }));
      svg.appendChild(el("text", { "class": "ci-tick", x: x(2030) + 10, y: yN + 4, style: "font-weight:600;fill:var(--ink)" }, "Needed " + fmt1(n) + "M"));
    }
    // reported: 3.0M in July and 3.5M in November 2026 (model year 1 starts at the March 2026 raise)
    [[2025 + 3.25 / 12, 3.0], [2025 + 7.6 / 12, 3.5]].forEach(function (d) {
      svg.appendChild(el("circle", { cx: x(d[0]), cy: y(d[1]), r: 4, fill: "var(--ink)" }));
    });
    svg.appendChild(el("text", { "class": "ci-tick", x: x(2025 + 7.6 / 12) + 8, y: y(3.5) + 16 }, W < 600 ? "Reported" : "Reported: 3.0M Jul, 3.5M Nov 2026"));
    box.replaceChildren(svg);
  }

  function drawPayback(p) {
    var u = unit(p), box = $("wh-payback");
    var W = width(box), H = 260, L = 52, R = 16, T = 30, B = 34, months = 24;
    var bw = Math.min(16, (W - L - R) / months * 0.7);
    var lo = -p.cac, hi = Math.max(u.cum[months], 1);
    var span = hi - lo;
    var x = function (mo) { return L + mo / months * (W - L - R); };
    var y = function (v) { return T + (hi - v) / span * (H - T - B); };
    var svg = el("svg", { viewBox: "0 0 " + W + " " + H, role: "img", "aria-label": "Cumulative cash from one new member over 24 months" });
    svg.appendChild(el("line", { "class": "ci-grid", x1: L, x2: W - R, y1: y(0), y2: y(0) }));
    svg.appendChild(el("text", { "class": "ci-tick", x: L - 6, y: y(0) + 4, "text-anchor": "end" }, "$0"));
    svg.appendChild(el("text", { "class": "ci-tick", x: L - 6, y: y(lo) + 4, "text-anchor": "end" }, "-$" + Math.round(p.cac)));
    svg.appendChild(el("text", { "class": "ci-tick", x: L - 6, y: y(hi) + 4, "text-anchor": "end" }, "$" + Math.round(hi)));
    var pay = u.paybackMonth;
    for (var mo = 1; mo <= months; mo++) {
      var v = u.cum[mo];
      var y0 = y(Math.max(v, 0)), y1 = y(Math.min(v, 0));
      if (mo === pay && y1 - y0 < 6) y0 = y1 - 6; // keep the payback bar visible when it lands near $0
      svg.appendChild(el("rect", { x: x(mo) - bw / 2, y: y0, width: bw, height: Math.max(mo === pay ? 6 : 1, y1 - y0), rx: 1, fill: v < 0 ? "var(--rule)" : (mo === pay ? "var(--accent)" : "var(--blue)") }));
      if (mo % 6 === 0) svg.appendChild(el("text", { "class": "ci-tick", x: x(mo) - 1, y: H - 12, "text-anchor": "middle" }, "M" + mo));
    }
    if (pay <= months) svg.appendChild(W < 600
      ? el("text", { "class": "ci-tick", x: x(pay), y: y(0) - 8, "text-anchor": "middle", style: "font-weight:600;fill:var(--ink)" }, "M" + pay)
      : el("text", { "class": "ci-tick", x: x(pay) - 14, y: y(0) - 10, "text-anchor": "end", style: "font-weight:600;fill:var(--ink)" }, "Paid back in month " + pay + " ▸"));
    box.replaceChildren(svg);
    $("wh-pb-head").textContent = pay <= months ? "A new member pays back their up front cost in month " + pay + "." : "A new member takes more than two years to pay back.";
    $("wh-pb-gp").textContent = "$" + u.gpMonth.toFixed(2);
    $("wh-pb-cac").textContent = "$" + Math.round(p.cac);
    $("wh-pb-ltv").textContent = u.ltvCac.toFixed(1) + "x";
  }

  function update() {
    var p = read(), n = solve(p);
    var reach = isFinite(n) && n <= 40;
    $("wh-n").textContent = reach ? fmt1(n) + "M" : "Out of reach";
    $("wh-x").textContent = reach ? fmt1(n / M0) + "x" : "no member count works";
    $("wh-adds").textContent = reach ? ((n - M0) / 5).toFixed(2) + "M a year" : "n/a";
    $("wh-headline").textContent = !reach
      ? "With these settings each new member is worth less than they cost, so no member count reaches $10.1B."
      : n <= M0 + 5 * PACE
        ? "WHOOP needs " + fmt1(n) + "M members by 2030, which today's pace would deliver."
        : "WHOOP needs " + fmt1(n) + "M members by 2030: " + fmt1((n - M0) / 5 / PACE) + " times the members it adds a year today (" + fmt1(M0 + 5 * PACE) + "M by 2030 at today's pace).";
    drawPaths(n);
    drawPayback(p);
    if (root.pvTrack && update.ready) { clearTimeout(update.tm); update.tm = setTimeout(function () { root.pvTrack("whoop-explorer", {}); }, 1500); }
  }

  form.addEventListener("input", update);
  var lastW = 0;
  root.addEventListener("resize", function () { var w = width($("wh-chart")); if (w !== lastW) { lastW = w; update(); } });
  var reset = $("wh-reset");
  if (reset) reset.addEventListener("click", function () {
    sliders.price.el.value = 360; sliders.churn.el.value = 25; sliders.gm.el.value = 65; sliders.r.el.value = 12; update();
  });
  update();
  update.ready = true;
})(typeof window !== "undefined" ? window : this);

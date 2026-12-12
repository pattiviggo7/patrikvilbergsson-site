// Scenario engine for hubspot-plan.html. Plain JavaScript, no libraries.
// The same driver formulas as fpa.py and the Forecast tab of hubspot_plan_model.xlsx.
// projects/hubspot-plan/checks.py runs forecast() in Node for the three scenarios and the
// sensitivity rows and compares them with Python. Amounts in USD thousands.
(function () {
  "use strict";

  // Known on 11 February 2026 (fiscal 2025 results). Sources: data/quarterly_actuals.csv.
  var START = {
    customers: 288706,          // customers at 31 Dec 2025
    arpc: 11683,                // average subscription revenue per customer, Q4 2025, annualised (USD)
    rd: 220794,                 // R&D, Q4 2025
    ga: 81668,                  // G&A, Q4 2025
    other: 1009,                // restructuring, 2025 quarterly average
    svc: 67349 / 3063918        // services revenue / subscription revenue, fiscal 2025
  };
  var FY25_REVENUE = 3131266;

  var SCENARIOS = {
    Worst: { adds: 7500, arpc_g: 0.0, gm: 0.83, sm_pct: 0.4405, rd_g: 0.04, ga_g: 0.03 },
    Base: { adds: 10192, arpc_g: 0.005, gm: 0.8376, sm_pct: 0.4167, rd_g: 0.02, ga_g: 0.01 },
    Best: { adds: 11500, arpc_g: 0.01, gm: 0.845, sm_pct: 0.3929, rd_g: 0.0, ga_g: 0.0 }
  };
  var DRIVERS = ["adds", "arpc_g", "gm", "sm_pct", "rd_g", "ga_g"];
  var LABELS = {
    adds: "Net new customers a quarter",
    arpc_g: "Revenue per customer growth",
    gm: "Gross margin",
    sm_pct: "Sales and marketing, % of revenue",
    rd_g: "R&D spend growth",
    ga_g: "G&A spend growth"
  };
  // Reported Q1 to Q3 2026 (USD thousands) and the Q4 2026 guidance range.
  var ACTUAL = [
    { q: "Q1", rev: 880995, oi: 27943, cust: 299458 },
    { q: "Q2", rev: 911740, oi: 43319, cust: 306446 },
    { q: "Q3", rev: 947565, oi: 71892, cust: 311704 }
  ];
  var Q4_GUIDE = [945000, 947000];

  function forecast(d) {
    var out = [], cust = START.customers;
    for (var i = 1; i <= 4; i++) {
      var end = cust + d.adds, avg = (cust + end) / 2;
      var arpc = START.arpc * Math.pow(1 + d.arpc_g, i);
      var sub = avg * arpc / 4 / 1000, svc = sub * START.svc, rev = sub + svc;
      var gp = rev * d.gm, sm = rev * d.sm_pct;
      var rd = START.rd * Math.pow(1 + d.rd_g, i), ga = START.ga * Math.pow(1 + d.ga_g, i);
      out.push({ customers_end: end, arpc: arpc, subscription_revenue: sub, services_revenue: svc,
        total_revenue: rev, gross_profit: gp, sales_marketing: sm, research_development: rd,
        general_admin: ga, other_opex: START.other, operating_income: gp - sm - rd - ga - START.other });
      cust = end;
    }
    return out;
  }
  function sum(fc, k) { return fc.reduce(function (a, r) { return a + r[k]; }, 0); }
  function summary(fc) {
    var rev = sum(fc, "total_revenue"), oi = sum(fc, "operating_income");
    return { revenue: rev, operating_income: oi, operating_margin: oi / rev,
      customers_end: fc[3].customers_end, growth: rev / FY25_REVENUE - 1 };
  }
  function copy(d) { var x = {}; for (var k in d) x[k] = d[k]; return x; }
  // Sensitivity around any driver set: each driver alone to its worst and best value
  // ("range"), or +/- 10% of its own value ("pct").
  function tornado(d, mode) {
    var b = summary(forecast(d)).operating_income;
    return DRIVERS.map(function (k) {
      var lo = copy(d), hi = copy(d);
      if (mode === "pct") { lo[k] = d[k] * 0.9; hi[k] = d[k] * 1.1; }
      else { lo[k] = SCENARIOS.Worst[k]; hi[k] = SCENARIOS.Best[k]; }
      var l = summary(forecast(lo)).operating_income - b, h = summary(forecast(hi)).operating_income - b;
      return { driver: k, label: LABELS[k], low: l, high: h, swing: Math.abs(h - l) };
    }).sort(function (a, c) { return c.swing - a.swing; });
  }

  if (typeof module !== "undefined" && module.exports) {
    module.exports = { forecast: forecast, summary: summary, tornado: tornado, SCENARIOS: SCENARIOS, START: START };
    return;
  }

  // ---------------------------------------------------------------- page wiring
  var form = document.getElementById("fp-form");
  if (!form) return;
  var SLIDERS = {
    adds: { el: "fp-adds", scale: 1, fmt: function (v) { return Math.round(v).toLocaleString("en-US"); } },
    arpc_g: { el: "fp-arpc", scale: 100, fmt: pctFmt(1) },
    gm: { el: "fp-gm", scale: 100, fmt: pctFmt(1) },
    sm_pct: { el: "fp-sm", scale: 100, fmt: pctFmt(1) },
    rd_g: { el: "fp-rd", scale: 100, fmt: pctFmt(1) },
    ga_g: { el: "fp-ga", scale: 100, fmt: pctFmt(1) }
  };
  var mode = "range";
  function pctFmt(dp) { return function (v) { return (v * 100).toFixed(dp) + "%"; }; }
  function $(id) { return document.getElementById(id); }
  function money(v) { return "$" + (v / 1e6 >= 1 ? (v / 1e6).toFixed(2) + "B" : (v / 1000).toFixed(1) + "M"); }
  function mm(v) { return (v < 0 ? "−$" : "$") + Math.abs(v / 1000).toFixed(1) + "M"; }

  function read() {
    var d = {};
    DRIVERS.forEach(function (k) { d[k] = parseFloat($(SLIDERS[k].el).value) / SLIDERS[k].scale; });
    return d;
  }
  function set(d) {
    DRIVERS.forEach(function (k) { $(SLIDERS[k].el).value = +(d[k] * SLIDERS[k].scale).toFixed(4); });
  }
  function pressed(name) {
    document.querySelectorAll("[data-fp-scenario]").forEach(function (b) {
      b.setAttribute("aria-pressed", b.getAttribute("data-fp-scenario") === name ? "true" : "false");
    });
  }
  function which(d) {
    for (var n in SCENARIOS) {
      var s = SCENARIOS[n], same = DRIVERS.every(function (k) { return Math.abs(s[k] - d[k]) < 1e-9; });
      if (same) return n;
    }
    return "";
  }

  var NS = "http://www.w3.org/2000/svg";
  function el(tag, attrs, text) {
    var e = document.createElementNS(NS, tag);
    for (var a in attrs) e.setAttribute(a, attrs[a]);
    if (text != null) e.textContent = text;
    return e;
  }

  function width(id) {
    var w = $(id).clientWidth || 720;
    return Math.max(320, Math.min(720, Math.round(w)));
  }
  function drawQuarters(fc) {
    var W = width("fp-chart"), H = 300, x0 = 64, y0 = 24, y1 = 250, max = 1000000, min = 800000;
    var svg = el("svg", { viewBox: "0 0 " + W + " " + H, role: "img", "aria-label": "Quarterly revenue, forecast against reported" });
    function Y(v) { return y1 - (v - min) / (max - min) * (y1 - y0); }
    for (var v = min; v <= max; v += 50000) {
      svg.appendChild(el("line", { "class": "ci-grid", x1: x0, x2: W - 10, y1: Y(v), y2: Y(v) }));
      svg.appendChild(el("text", { "class": "ci-tick", x: x0 - 8, y: Y(v) + 4, "text-anchor": "end" }, "$" + (v / 1000) + "M"));
    }
    var bw = W < 560 ? 48 : 92, gap = (W - x0 - 10 - 4 * bw) / 4;
    fc.forEach(function (r, i) {
      var x = x0 + gap / 2 + i * (bw + gap), top = Math.max(Y(r.total_revenue), y0 - 6);
      var rect = el("rect", { "class": "ci-paid", x: x, y: top, width: bw, height: y1 - top, rx: 2 });
      rect.appendChild(el("title", {}, "Q" + (i + 1) + " forecast: " + mm(r.total_revenue)));
      svg.appendChild(rect);
      svg.appendChild(el("text", { "class": "ci-tick", x: x + bw / 2, y: top - 6, "text-anchor": "middle" }, mm(r.total_revenue)));
      svg.appendChild(el("text", { "class": "ci-tick", x: x + bw / 2, y: y1 + 18, "text-anchor": "middle" }, W < 560 ? "Q" + (i + 1) : "Q" + (i + 1) + " 2026"));
      if (i < 3) {
        var a = ACTUAL[i], cy = Y(a.rev);
        var line = el("line", { "class": "ci-real", x1: x - 8, x2: x + bw + 8, y1: cy, y2: cy });
        line.appendChild(el("title", {}, a.q + " reported: " + mm(a.rev)));
        svg.appendChild(line);
        svg.appendChild(el("circle", { cx: x + bw / 2, cy: cy, r: 5, fill: "var(--gold)" }));
      } else {
        var g0 = Y(Q4_GUIDE[1]) - 3, g1 = Y(Q4_GUIDE[0]) + 3;
        var band = el("rect", { x: x - 8, y: g0, width: bw + 16, height: g1 - g0, fill: "var(--gold)", opacity: 0.55 });
        band.appendChild(el("title", {}, "Q4 guidance: $945.0M to $947.0M"));
        svg.appendChild(band);
      }
    });
    var host = $("fp-chart");
    host.innerHTML = "";
    host.appendChild(svg);
  }

  function drawTornado(rows) {
    var W = width("fp-tornado"), narrow = W < 560;
    var rowH = narrow ? 52 : 40, x0 = narrow ? 8 : 250, top0 = narrow ? 30 : 14, H = rows.length * rowH + 40;
    var ext = Math.max.apply(null, rows.map(function (r) { return Math.max(Math.abs(r.low), Math.abs(r.high)); }));
    ext = Math.max(50000, Math.ceil(ext / 50000) * 50000);
    var cx = x0 + (W - 20 - x0) / 2, half = (W - 20 - x0) / 2;
    function X(v) { return cx + v / ext * half; }
    var svg = el("svg", { viewBox: "0 0 " + W + " " + H, role: "img", "aria-label": "Sensitivity of full year operating income to each driver" });
    (narrow ? [-ext, 0, ext] : [-ext, -ext / 2, 0, ext / 2, ext]).forEach(function (v) {
      svg.appendChild(el("line", { "class": "ci-grid", x1: X(v), x2: X(v), y1: 8, y2: H - 26 }));
      svg.appendChild(el("text", { "class": "ci-tick", x: X(v), y: H - 8, "text-anchor": v === -ext && narrow ? "start" : (v === ext && narrow ? "end" : "middle") }, (v > 0 ? "+" : "") + mm(v)));
    });
    rows.forEach(function (r, i) {
      var y = top0 + i * rowH;
      if (narrow) svg.appendChild(el("text", { "class": "ci-tick", x: x0, y: y - 6, style: "font-size:12px" }, r.label));
      else svg.appendChild(el("text", { "class": "ci-tick", x: x0 - 10, y: y + 17, "text-anchor": "end", style: "font-size:12px" }, r.label));
      [["low", r.low], ["high", r.high]].forEach(function (p) {
        var v = p[1], a = Math.min(X(0), X(v)), w = Math.abs(X(v) - X(0));
        var rect = el("rect", { "class": v < 0 ? "ci-growth" : "ci-paid", x: a, y: y, width: Math.max(w, 1), height: 24, rx: 2 });
        rect.appendChild(el("title", {}, r.label + " at its " + (p[0] === "low" ? (mode === "pct" ? "-10%" : "worst") : (mode === "pct" ? "+10%" : "best")) + " value: " + (v >= 0 ? "+" : "") + mm(v)));
        svg.appendChild(rect);
      });
    });
    var host = $("fp-tornado");
    host.innerHTML = "";
    host.appendChild(svg);
  }

  function render() {
    var d = read();
    DRIVERS.forEach(function (k) { $(SLIDERS[k].el + "-v").textContent = SLIDERS[k].fmt(d[k]); });
    pressed(which(d));
    var fc = forecast(d), s = summary(fc), base = summary(forecast(SCENARIOS.Base));
    $("fp-k-rev").textContent = money(s.revenue);
    $("fp-k-g").textContent = (s.growth * 100).toFixed(1) + "%";
    $("fp-k-oi").textContent = mm(s.operating_income);
    $("fp-k-m").textContent = (s.operating_margin * 100).toFixed(1) + "%";
    $("fp-k-c").textContent = Math.round(s.customers_end).toLocaleString("en-US");
    var dOi = s.operating_income - base.operating_income;
    $("fp-headline").textContent = "Fiscal 2026 revenue of " + money(s.revenue) + " and GAAP operating income of " + mm(s.operating_income) +
      " (" + (s.operating_margin * 100).toFixed(1) + "% margin).";
    $("fp-sub").textContent = Math.abs(dOi) < 50 ? "This is the budget: the base case set in February 2026." :
      "That is " + mm(Math.abs(dOi)).replace("−", "") + (dOi > 0 ? " more" : " less") + " operating income than the base case budget of " + mm(base.operating_income) + ".";
    drawQuarters(fc);
    var t = tornado(d, mode);
    drawTornado(t);
    $("fp-t-top").textContent = t[0].label + " moves operating income the most: " + mm(t[0].swing).replace("−", "") +
      " from end to end, " + (t[0].swing / t[t.length - 1].swing).toFixed(0) + " times the smallest driver.";
  }

  document.querySelectorAll("[data-fp-scenario]").forEach(function (b) {
    b.addEventListener("click", function () { set(SCENARIOS[b.getAttribute("data-fp-scenario")]); render(); });
  });
  document.querySelectorAll("[data-fp-mode]").forEach(function (b) {
    b.addEventListener("click", function () {
      mode = b.getAttribute("data-fp-mode");
      document.querySelectorAll("[data-fp-mode]").forEach(function (o) { o.setAttribute("aria-pressed", o === b ? "true" : "false"); });
      render();
    });
  });
  form.addEventListener("input", render);
  var lastW = window.innerWidth;
  window.addEventListener("resize", function () {
    if (Math.abs(window.innerWidth - lastW) > 40) { lastW = window.innerWidth; render(); }
  });
  set(SCENARIOS.Base);
  render();
})();

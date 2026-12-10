// Fair value explorer for eversource.html. Plain JavaScript, no libraries.
// The same formulas as the Fair value tab of eversource_model.xlsx. projects/eversource/checks.py
// runs compute() in Node for the bear, base and bull cases and compares it with its own Python.
(function () {
  "use strict";

  // Public inputs (see projects/eversource/data/market_inputs.csv and peers.csv for sources).
  var INPUTS = {
    price: 72.52,          // opening price, 3 Dec 2026
    eps2026: 4.66,         // 2026 non-GAAP guidance midpoint
    dividend: 3.15,        // annualised dividend after the December 2026 increase
    shares: 377.658965,    // Q3 2026 diluted shares, millions
    taxRate: 0.27,
    fercPer100bp: 70,      // after tax earnings, USD millions, per 100 bp of FERC base ROE
    refund: 880,           // incremental FERC refund exposure, USD millions pre tax
    clpRequest: 451,       // CL&P base revenue deficiency requested, USD millions
    clpPrecedent: 1 - 182 / 336, // share of the 2018 CL&P request PURA granted
    coeBase: (4.93 + (0.67 * 0.63 + 0.33) * 5.0) / 100, // CAPM
    peerPeg: null          // filled below from the peer table
  };

  // Peers on 23 Oct 2026: price, 2026 guidance range, long term growth range (percent).
  var PEERS = [
    ["ED", 115.74, 6.05, 6.15, 6, 7],
    ["PEG", 72.02, 4.28, 4.40, 6, 8],
    ["EXC", 44.43, 2.85, 2.91, 5, 7],
    ["PPL", 34.98, 1.92, 1.96, 7, 9],
    ["FE", 46.15, 2.62, 2.82, 6, 8]
  ];
  function median(xs) {
    var s = xs.slice().sort(function (a, b) { return a - b; });
    var m = Math.floor(s.length / 2);
    return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
  }
  INPUTS.peerPeg = median(PEERS.map(function (p) {
    var g = (p[4] + p[5]) / 2;
    var eps27 = (p[2] + p[3]) / 2 * (1 + g / 100);
    return p[1] / eps27 / g;
  }));

  var SCENARIOS = {
    Bear: { g: 0.05, fercBp: 0, ct: 0.30, refundP: 1.0, coeAdj: 0.005, gt: 0.03, w: 0.5 },
    Base: { g: 0.06, fercBp: 0, ct: INPUTS.clpPrecedent, refundP: 0.5, coeAdj: 0, gt: 0.035, w: 0.5 },
    Bull: { g: 0.07, fercBp: 100, ct: 0.70, refundP: 0.0, coeAdj: -0.005, gt: 0.04, w: 0.5 }
  };

  function compute(s) {
    var I = INPUTS, afterTax = 1 - I.taxRate;
    var epsCore = I.eps2026 * (1 + s.g);
    var epsFerc = s.fercBp / 100 * I.fercPer100bp / I.shares;
    var epsCt = (s.ct - I.clpPrecedent) * I.clpRequest * afterTax / I.shares;
    var eps = epsCore + epsFerc + epsCt;
    var pe = I.peerPeg * s.g * 100;
    var rel = pe * eps;
    var r = I.coeBase + s.coeAdj;
    var pv = 0, d = 0;
    for (var t = 1; t <= 5; t++) {
      d = I.dividend * Math.pow(1 + s.g, t - 1);
      pv += d / Math.pow(1 + r, t);
    }
    var tv = d * (1 + s.gt) / (r - s.gt);
    var ddm = pv + tv / Math.pow(1 + r, 5);
    var refund = s.refundP * I.refund * afterTax / I.shares;
    var fv = s.w * rel + (1 - s.w) * ddm - refund;
    return { eps: eps, epsCore: epsCore, epsFerc: epsFerc, epsCt: epsCt, pe: pe, rel: rel, coe: r,
             ddm: ddm, refund: refund, fv: fv, vs: fv / I.price - 1 };
  }

  if (typeof module !== "undefined" && module.exports) {
    module.exports = { compute: compute, SCENARIOS: SCENARIOS, INPUTS: INPUTS };
    return;
  }

  // ---------------------------------------------------------------- page
  var form = document.getElementById("es-form");
  if (!form) return;
  var FIELDS = [
    // id, scenario key, to model (slider value -> model value), format
    ["es-g", "g", function (v) { return v / 100; }, function (v) { return v.toFixed(1) + "%"; }],
    ["es-ct", "ct", function (v) { return v / 100; }, function (v) { return v.toFixed(0) + "%"; }],
    ["es-ferc", "fercBp", function (v) { return v; }, function (v) { return (9.57 + v / 100).toFixed(2) + "%"; }],
    ["es-refund", "refundP", function (v) { return v / 100; }, function (v) { return v.toFixed(0) + "%"; }],
    ["es-coe", "coeAdj", function (v) { return v / 100 - INPUTS.coeBase; }, function (v) { return v.toFixed(2) + "%"; }],
    ["es-gt", "gt", function (v) { return v / 100; }, function (v) { return v.toFixed(2) + "%"; }]
  ];
  function toSlider(key, s) {
    if (key === "g") return s.g * 100;
    if (key === "ct") return s.ct * 100;
    if (key === "fercBp") return s.fercBp;
    if (key === "refundP") return s.refundP * 100;
    if (key === "coeAdj") return (INPUTS.coeBase + s.coeAdj) * 100;
    return s.gt * 100;
  }
  function usd(x) { return "$" + x.toFixed(2); }
  function pct(x) { return (x >= 0 ? "+" : "") + (x * 100).toFixed(1) + "%"; }

  function read() {
    var s = { w: 0.5 };
    FIELDS.forEach(function (f) {
      var el = document.getElementById(f[0]);
      var v = parseFloat(el.value);
      s[f[1]] = f[2](v);
      document.getElementById(f[0] + "-v").textContent = f[3](v);
    });
    return s;
  }

  var buttons = Array.prototype.slice.call(document.querySelectorAll("[data-es-scenario]"));
  function setScenario(name) {
    var s = SCENARIOS[name];
    FIELDS.forEach(function (f) {
      var el = document.getElementById(f[0]);
      el.value = Math.round(toSlider(f[1], s) / parseFloat(el.step)) * parseFloat(el.step);
    });
    buttons.forEach(function (b) { b.setAttribute("aria-pressed", b.getAttribute("data-es-scenario") === name ? "true" : "false"); });
    read(); // refresh the slider labels
    render(s); // use the exact scenario values, not the rounded slider positions

  }

  var ref = { Bear: compute(SCENARIOS.Bear), Base: compute(SCENARIOS.Base), Bull: compute(SCENARIOS.Bull) };

  function bar(o) {
    // Horizontal scale from $40 to $100 with the three cases, your case and the price.
    var lo = 40, hi = 100, W = 640, x0 = 20, x1 = 620;
    function X(v) { return x0 + (Math.max(lo, Math.min(hi, v)) - lo) / (hi - lo) * (x1 - x0); }
    var svg = '<svg viewBox="0 0 ' + W + ' 96" role="img" aria-label="Your fair value against the bear, base and bull cases and the share price">';
    for (var v = lo; v <= hi; v += 10) {
      svg += '<line class="ci-grid" x1="' + X(v) + '" x2="' + X(v) + '" y1="16" y2="62"/>' +
             '<text class="ci-tick" x="' + X(v) + '" y="84" text-anchor="middle">$' + v + '</text>';
    }
    svg += '<rect class="ci-paid" x="' + X(ref.Bear.fv) + '" y="30" width="' + (X(ref.Bull.fv) - X(ref.Bear.fv)) + '" height="18" rx="2" opacity="0.35"/>';
    ["Bear", "Base", "Bull"].forEach(function (k) {
      svg += '<line stroke="currentColor" stroke-width="1.5" x1="' + X(ref[k].fv) + '" x2="' + X(ref[k].fv) + '" y1="28" y2="50"/>' +
             '<text class="ci-tick" x="' + X(ref[k].fv) + '" y="66" text-anchor="middle">' + k + '</text>';
    });
    svg += '<line class="ci-real" x1="' + X(INPUTS.price) + '" x2="' + X(INPUTS.price) + '" y1="14" y2="62"/>' +
           '<text class="ci-tick" x="' + (X(INPUTS.price) + 5) + '" y="12">Price $' + INPUTS.price.toFixed(2) + '</text>';
    svg += '<circle class="ci-growth" cx="' + X(o.fv) + '" cy="39" r="8" opacity="1"/>';
    return svg + "</svg>";
  }

  function render(exact) {
    var o = compute(exact || read());
    document.getElementById("es-headline").textContent =
      "Estimated fair value " + usd(o.fv) + ", " + pct(o.vs) + " against the $" + INPUTS.price.toFixed(2) + " share price.";
    document.getElementById("es-sub").textContent =
      "Half from peer P/E (" + o.pe.toFixed(1) + "x on run rate 2027 EPS of " + usd(o.eps) + "), half from the dividend discount model at a " +
      (o.coe * 100).toFixed(2) + "% cost of equity, less " + usd(o.refund) + " of expected FERC refund per share.";
    var k = { "es-k-eps": usd(o.eps), "es-k-rel": usd(o.rel), "es-k-ddm": usd(o.ddm), "es-k-ref": "-" + usd(o.refund), "es-k-fv": usd(o.fv) };
    Object.keys(k).forEach(function (id) { document.getElementById(id).textContent = k[id]; });
    document.getElementById("es-bar").innerHTML = bar(o);
  }

  form.addEventListener("input", function () {
    buttons.forEach(function (b) { b.setAttribute("aria-pressed", "false"); });
    render();
  });
  buttons.forEach(function (b) { b.addEventListener("click", function () { setScenario(b.getAttribute("data-es-scenario")); }); });
  setScenario("Base");
})();

// The deal board (NextEra and Dominion). Plain JavaScript, no libraries.
// run() is the merger model in model.py written a second time; checks.py runs it in Node across a grid of settings and
// compares every answer with the Python engine. The inputs are printed into the page by site/build_page.py.
(function () {
  "use strict";
  var YEARS = [2028, 2029, 2030];

  function run(base, over) {
    var I = Object.assign({}, base, over || {}), at = 1 - I.tax, o = { adj: {}, all: {} }, spent = 0, up = I.cash + I.costs - I.costs_tax;
    var dSh = I.d_ni_2027 / I.d_eps_2027, newSh = dSh * I.ratio + I.extra_sh, save = I.savings * at, first;
    YEARS.forEach(function (y, i) {
      var credit = i < I.credit_years ? I.credits / I.credit_years * at : 0, fund = (up + spent + credit / 2) * I.rate * at;
      var ni = I["nee_ni_" + y] + I["d_ni_" + y] * I.d_real - fund + save, sh = I["nee_sh_" + y] + newSh, alone = I["nee_ni_" + y] / I["nee_sh_" + y];
      spent += credit;
      o.adj[y] = ni / sh / alone - 1;
      o.all[y] = (ni - credit) / sh / alone - 1;
      if (!i) first = { ni: ni, sh: sh, alone: alone };
    });
    var n = I.nee_ni_2028, d = I.d_ni_2028 * I.d_real, peN = I.nee_price / first.alone;
    o.peD = I.d_price / (d / dSh);
    var pe = I.d_pe === undefined ? o.peD : I.d_pe, worth = peN * n + pe * d, mix = worth / (n + d), one = up + I.credits * at;
    o.pe = pe; o.peN = peN;
    o.value = (worth + mix * save - one) / first.sh;
    o.effect = o.value / I.nee_price - 1;
    o.dValue = o.value * I.ratio + I.cash_ps;
    o.dEffect = o.dValue / I.d_price - 1;
    var gap = I.nee_price * first.sh - (worth + mix * save - one);
    o.evenPe = pe + gap / (d * (1 + save / (n + d)));
    o.evenSave = I.savings + gap / mix / at;
    o.ratioEven = (first.ni / first.alone - I.nee_sh_2028 - I.extra_sh) / dSh;
    return o;
  }

  if (typeof module !== "undefined" && module.exports) { module.exports = { run: run }; return; }

  // ------------------------------------------------------------ the page
  function pc(x) { var r = Math.round(x * 1000) / 10; return (r > 0 ? "+" : "") + (r === 0 ? "0.0" : r.toFixed(1)) + "%"; }
  function bn(x) { return x === 0 ? "none" : "$" + (x / 1000).toFixed(x % 100 ? 2 : 1) + " billion"; }

  function mount(root, D) {
    var LO = -0.2, HI = 0.3, st = {}, B = D.base, signed = run(B), even = run(B).evenSave, same = run(B).peN;
    var DEF = { ratio: B.ratio, credits: B.credits, credit_years: B.credit_years, savings: 0, d_pe: signed.peD };
    var PRE = [["signed", "The deal as signed", {}], ["gov", "The Governor's bill credits", { credits: D.gov.credits, credit_years: D.gov.credit_years }],
               ["save", "Enough savings to break even", { savings: even }], ["rate", "Dominion valued like NextEra", { d_pe: same }]];
    var ROWS = [["adj", "2028 earnings per share", "before bill credits"], ["all", "2028 earnings per share", "after bill credits"],
                ["effect", "Worth of a NextEra share", "against 15 May 2026"], ["dEffect", "Worth of a Dominion share", "against 15 May 2026"]];
    var at = function (v) { return (Math.min(HI, Math.max(LO, v)) - LO) / (HI - LO) * 100; };
    root.innerHTML =
      '<div class="ci-scenarios" role="group" aria-label="Scenarios">' + PRE.map(function (p) { return '<button type="button" class="btn" data-pre="' + p[0] + '" aria-pressed="false">' + p[1] + "</button>"; }).join("") + "</div>" +
      '<p class="ci-headline" aria-live="polite" data-o="head"></p>' +
      '<div class="md-board">' + ROWS.map(function (r) {
        return '<div class="md-row" data-row="' + r[0] + '"><div class="md-name"><strong>' + r[1] + "</strong><span>" + r[2] + '</span></div><div class="md-track"><i class="md-zero" style="left:' + at(0) + '%"></i><i class="md-bar"></i></div><strong class="md-val"></strong></div>'; }).join("") + "</div>" +
      '<form class="dcf-in md-in" onsubmit="return false">' +
      '<fieldset><legend>The price</legend><label>NextEra shares per Dominion share: <strong data-o="ratio"></strong><input type="range" data-k="ratio" min="0.6" max="1" step="0.0001"></label><span class="md-tip" data-o="ratioTip"></span></fieldset>' +
      '<fieldset><legend>The market</legend><label>Price / earnings on Dominion\'s profit: <strong data-o="d_pe"></strong><input type="range" data-k="d_pe" min="13" max="23" step="0.1"></label><span class="md-tip" data-o="peTip"></span></fieldset>' +
      '<fieldset><legend>Savings</legend><label>Yearly savings shareholders keep: <strong data-o="savings"></strong><input type="range" data-k="savings" min="0" max="2500" step="50"></label><span class="md-tip" data-o="saveTip"></span></fieldset>' +
      '<fieldset><legend>The regulators</legend><label>Bill credits for customers: <strong data-o="credits"></strong><input type="range" data-k="credits" min="0" max="7000" step="50"></label><span class="md-tip" data-o="credTip"></span></fieldset></form>' +
      '<div class="ci-actions"><button type="button" class="btn" data-reset>Reset to the deal as signed</button></div>';
    var out = function (k) { return root.querySelector('[data-o="' + k + '"]'); };
    function draw() {
      var o = run(B, st), v = { adj: o.adj[2028], all: o.all[2028], effect: o.effect, dEffect: o.dEffect };
      ROWS.forEach(function (r) {
        var el = root.querySelector('[data-row="' + r[0] + '"]'), a = at(0), b = at(v[r[0]]), bar = el.querySelector(".md-bar");
        bar.style.left = Math.min(a, b) + "%"; bar.style.width = Math.abs(a - b) + "%"; bar.className = "md-bar " + (v[r[0]] < 0 ? "neg" : "pos");
        el.querySelector(".md-val").textContent = pc(v[r[0]]);
      });
      var e = Math.abs(o.effect) < 0.0005, up = o.adj[2028] >= 0;
      out("head").textContent = e ? "NextEra's shareholders break even." : o.effect > 0 ? "The deal pays off: a NextEra share is worth " + pc(o.effect).slice(1) + " more." :
        (up ? "Earnings per share rise, but a" : "Earnings per share fall, and a") + " NextEra share is worth " + pc(o.effect).slice(1) + " less.";
      out("ratio").textContent = st.ratio.toFixed(4);
      out("ratioTip").textContent = "Earnings per share rise up to " + o.ratioEven.toFixed(2);
      out("d_pe").textContent = st.d_pe.toFixed(1) + "x";
      out("peTip").textContent = "Break even at " + o.evenPe.toFixed(1) + "x. Before the deal: " + signed.peD.toFixed(1) + "x";
      out("savings").textContent = bn(Math.round(st.savings / 10) * 10);
      out("saveTip").textContent = o.evenSave > 0 ? "Break even at " + bn(Math.round(o.evenSave / 100) * 100) + " a year, before tax" : "Not needed to break even";
      out("credits").textContent = bn(st.credits);
      out("credTip").textContent = "Paid by shareholders over " + st.credit_years + " years";
      root.querySelectorAll("[data-k]").forEach(function (i) { i.value = st[i.getAttribute("data-k")]; });
      root.querySelectorAll("[data-pre]").forEach(function (b) {
        var w = Object.assign({}, DEF, PRE.filter(function (p) { return p[0] === b.getAttribute("data-pre"); })[0][2]);
        b.setAttribute("aria-pressed", String(Object.keys(w).every(function (k) { return Math.abs(w[k] - st[k]) < 1e-6; })));
      });
    }
    function pre(name) { st = Object.assign({}, DEF, PRE.filter(function (p) { return p[0] === name; })[0][2]); draw(); }
    root.addEventListener("input", function (e) { var k = e.target.getAttribute("data-k"); if (k) { st[k] = +e.target.value; draw(); } });
    root.addEventListener("click", function (e) {
      var b = e.target.closest("[data-pre]");
      if (b) pre(b.getAttribute("data-pre")); else if (e.target.closest("[data-reset]")) pre("signed");
    });
    pre("signed");
    if (window.pvTrack) root.addEventListener("change", function () { window.pvTrack("deal-explorer", { company: "NEE-D" }); }, { once: true });
  }

  var data = document.getElementById("deal-data"), root = document.querySelector("[data-deal]");
  if (data && root) mount(root, JSON.parse(data.textContent));
})();

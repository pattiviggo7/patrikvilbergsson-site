// The growth board (Visa, Mastercard). Plain JavaScript, no libraries.
// run() is the valuation model in model.py written a second time; checks.py runs it in Node across a grid of settings and
// compares every answer with the Python engine. The inputs are printed into the page by site/build_page.py.
(function () {
  "use strict";
  var COS = ["V", "MA"], N = 10;

  function run(base, over) {
    var I = Object.assign({}, base, over || {}), r = I.rf + I.beta * I.erp + I.shift, m0 = 1 - I.opex / I.rev, x = I.rev, pv = 0, t, g, f, d;
    for (t = 1; t <= N; t++) {
      g = t <= I.hold ? I.g : I.g + (I.gt - I.g) * (t - I.hold) / (N - I.hold);
      x *= 1 + g;
      f = x * (m0 + I.dm * Math.min(t, 5) / 5 - I.legal) * (1 - I.tax) * I.conv;
      d = Math.pow(1 + r, 0.5 - t);
      pv += f * d;
    }
    pv = (pv + f * (1 + I.gt) / (r - I.gt) * d) * Math.pow(1 + r, I.roll);
    var fv = (pv - I.debt + I.cash) / I.shares;
    return { fv: fv, up: fv / I.price - 1, r: r };
  }

  function solve(f, lo, hi) {
    var up = f(hi) > f(lo), i, m;
    for (i = 0; i < 60; i++) { m = (lo + hi) / 2; if ((f(m) < 0) === up) lo = m; else hi = m; }
    return (lo + hi) / 2;
  }
  // Growth at which fair value equals the price, and the yearly return the price offers at a given growth.
  function needed(base, over) { return solve(function (g) { return run(base, Object.assign({}, over, { g: g })).fv - base.price; }, -0.05, 0.45); }
  function offered(base, over) {
    var r0 = run(base).r;
    return r0 + solve(function (s) { return run(base, Object.assign({}, over, { shift: s })).fv - base.price; }, 0.045 - r0, 0.3 - r0);
  }

  if (typeof module !== "undefined" && module.exports) { module.exports = { run: run, needed: needed, offered: offered }; return; }

  // ------------------------------------------------------------ the page
  function usd(x) { return "$" + x.toFixed(0); }
  function pc(x, n) { return (x * 100).toFixed(n === undefined ? 1 : n) + "%"; }
  function spc(x) { return (x >= 0 ? "+" : "") + pc(x); }
  function pts(x) { return (x < -0.0005 ? "-" : "") + Math.abs(x * 100).toFixed(1) + " points"; }

  function mount(root, D) {
    var LO = 0.04, HI = 0.2, st = {}, V = D.V, M = D.MA;
    var at = function (v) { return Math.min(100, Math.max(0, (v - LO) / (HI - LO) * 100)); };
    var PRE = [["base", "My base case", function (c) { return D[c].g; }], ["five", "The last five years repeat", function (c) { return D[c].five; }],
               ["last", "The last year repeats", function (c) { return D[c].last; }], ["same", "Both grow 12%", function () { return 0.12; }]];
    root.innerHTML =
      '<div class="ci-scenarios" role="group" aria-label="Revenue growth">' + PRE.map(function (p) {
        return '<button type="button" class="btn" data-pre="' + p[0] + '" aria-pressed="false">' + p[1] + "</button>"; }).join("") + "</div>" +
      '<p class="ci-headline" aria-live="polite" data-o="head"></p>' +
      '<p class="bk-legend"><span><i class="bk-m avg"></i>Last five years</span><span><i class="bk-m need"></i>What the price needs</span><span><i class="bk-m you"></i>Your view: drag it</span></p>' +
      '<div class="bk-board">' + COS.map(function (c) {
        var d = D[c];
        return '<div class="bk-row" data-co="' + c + '"><div class="bk-name"><strong>' + d.name + "</strong><span>$" + d.price.toFixed(2) + ' a share</span></div>' +
          '<div class="bk-track"><div class="bk-in"><i class="bk-line"></i><i class="bk-gap"></i><i class="bk-m avg" style="left:' + at(d.five) + '%" title="Last five years"></i>' +
          '<i class="bk-m need"></i><b class="bk-needs"></b></div>' +
          '<input type="range" min="' + LO + '" max="' + HI + '" step="0.001" aria-label="' + d.name + ': revenue growth a year for five years"></div>' +
          '<div class="bk-val"><strong data-v="fv"></strong><span data-v="up"></span></div></div>'; }).join("") +
      '<div class="bk-row bk-axis" aria-hidden="true"><div></div><div class="bk-track"><div class="bk-in">' +
      [5, 8, 11, 14, 17].map(function (t) { return '<span style="left:' + at(t / 100) + '%">' + t + "%</span>"; }).join("") + "</div></div><div></div></div></div>" +
      '<dl class="ci-kpis" data-o="kpis"></dl>' +
      '<form class="dcf-in" onsubmit="return false">' +
      '<fieldset><legend>Return investors want</legend><label>Discount rate, both: <strong data-o="r"></strong><input type="range" data-k="shift" min="-0.02" max="0.02" step="0.0025"></label></fieldset>' +
      '<fieldset><legend>Visa\'s margin</legend><label>Change over five years: <strong data-o="dv"></strong><input type="range" data-k="dv" min="-0.05" max="0.05" step="0.005"></label></fieldset>' +
      '<fieldset><legend>Mastercard\'s margin</legend><label>Change over five years: <strong data-o="dm"></strong><input type="range" data-k="dm" min="-0.05" max="0.05" step="0.005"></label></fieldset></form>' +
      '<p class="ci-sub bk-note">Growth is revenue growth a year for five years, fading to 4% by year ten.</p><div class="ci-actions"><button type="button" class="btn" data-reset>Reset to the base case</button></div>';
    var out = function (k) { return root.querySelector('[data-o="' + k + '"]'); };
    function pre(name) { var f = PRE.filter(function (p) { return p[0] === name; })[0][2]; COS.forEach(function (c) { st[c] = f(c); }); }
    function reset() { st.shift = st.dv = st.dm = 0; pre("base"); }
    function draw() {
      var need = {}, ret = {};
      COS.forEach(function (c) {
        var d = D[c], o = { shift: st.shift, dm: c === "V" ? st.dv : st.dm }, el = root.querySelector('[data-co="' + c + '"]');
        var r = run(d, Object.assign({ g: st[c] }, o)), a = at(st[c]);
        need[c] = needed(d, o); ret[c] = offered(d, { g: st[c], dm: o.dm });
        var b = at(need[c]), i = el.querySelector("input"), n = el.querySelector(".bk-needs"), g = el.querySelector(".bk-gap");
        i.value = st[c]; i.setAttribute("aria-valuetext", pc(st[c]) + " a year, worth " + usd(r.fv));
        el.querySelector(".need").style.left = n.style.left = b + "%";
        n.textContent = need[c] > HI ? "over " + pc(HI, 0) : need[c] < LO ? "under " + pc(LO, 0) : "needs " + pc(need[c]);
        n.className = "bk-needs" + (b > 80 ? " end" : b < 15 ? " start" : "");
        g.style.left = Math.min(a, b) + "%"; g.style.width = Math.abs(a - b) + "%"; g.className = "bk-gap " + (r.up >= 0 ? "pos" : "neg");
        el.querySelector('[data-v="fv"]').textContent = usd(r.fv);
        el.querySelector('[data-v="up"]').textContent = pc(st[c]) + " growth · " + spc(r.up);
      });
      var diff = ret.MA - ret.V;
      out("head").textContent = Math.abs(diff) < 0.001 ? "At this growth the two shares offer the same return, about " + pc((ret.V + ret.MA) / 2) + " a year." :
        "At this growth " + (diff > 0 ? "Mastercard" : "Visa") + " offers the better return: " + pc(Math.max(ret.V, ret.MA)) + " a year against " + pc(Math.min(ret.V, ret.MA)) + ".";
      out("kpis").innerHTML = [["Lead you give Mastercard", pts(st.MA - st.V)], ["Lead its price needs", pts(need.MA - need.V)], ["Yearly return, Visa", pc(ret.V)], ["Yearly return, Mastercard", pc(ret.MA)]]
        .map(function (k) { return "<div><dt>" + k[0] + "</dt><dd>" + k[1] + "</dd></div>"; }).join("");
      out("r").textContent = pc(run(V, { shift: st.shift }).r);
      ["dv", "dm"].forEach(function (k) { out(k).textContent = st[k] === 0 ? "none" : (st[k] > 0 ? "+" : "") + pts(st[k]); });
      root.querySelectorAll("[data-k]").forEach(function (i) { i.value = st[i.getAttribute("data-k")]; });
      root.querySelectorAll("[data-pre]").forEach(function (b) {
        var f = PRE.filter(function (p) { return p[0] === b.getAttribute("data-pre"); })[0][2];
        b.setAttribute("aria-pressed", String(COS.every(function (c) { return Math.abs(st[c] - f(c)) < 1e-6; }))); });
    }
    root.addEventListener("input", function (e) {
      var k = e.target.getAttribute("data-k"), r = e.target.closest("[data-co]");
      if (k) st[k] = +e.target.value; else if (r) st[r.getAttribute("data-co")] = +e.target.value;
      draw();
    });
    root.addEventListener("click", function (e) {
      var b = e.target.closest("[data-pre]");
      if (b) { pre(b.getAttribute("data-pre")); draw(); }
      if (e.target.closest("[data-reset]")) { reset(); draw(); }
    });
    reset(); draw();
    if (window.pvTrack) root.addEventListener("change", function () { window.pvTrack("card-explorer", { company: "V-MA" }); }, { once: true });
  }

  var data = document.getElementById("card-data"), root = document.querySelector("[data-cards]");
  if (data && root) mount(root, JSON.parse(data.textContent));
})();

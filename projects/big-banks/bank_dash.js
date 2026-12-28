// The return board (JPMorgan, Bank of America, Wells Fargo, Citigroup). Plain JavaScript, no libraries.
// run() is the valuation model in model.py written a second time; checks.py runs it in Node across a grid of settings
// and compares every answer with the Python engine. The inputs are printed into the page by site/build_pages.py.
(function () {
  "use strict";
  var COS = ["JPM", "BAC", "WFC", "C"], N = 5;

  // One bank at one set of inputs. over: any input to replace, for example { lr: 0.17, stress: 0.5, dy: 0.01 }.
  function run(base, over) {
    var I = Object.assign({}, base, over || {}), g = I.g, t0 = I.tbvps * I.shares, half = 1 + g / 2;
    var lr = I.lr !== undefined ? I.lr : (I.avg + (I.t_lo + I.t_hi) / 2) / 2 + I.lr_shift;
    var ke = I.rf + I.beta * I.erp + I.ke_shift + I.dy;
    var pretax = I.nii + I.fees - I.exp - I.prov, common = pretax * (1 - I.tax) - I.pref;
    var move = (I.dy >= 0 ? I.nii_up : -I.nii_dn) * I.dy * 100 * (1 - I.tax) / (t0 * half), r0 = common / (t0 * half);
    var eq = t0, slope = 0, k, b, d, r, w;
    for (k = 0; k < N; k++) {
      b = t0 * Math.pow(1 + g, k); d = Math.pow(1 + ke, -(k + 1)); w = k / (N - 1);
      r = r0 + (lr - r0) * w + move;
      eq += (r * b * half - ke * b) * d; slope += w * b * half * d;
    }
    var end = t0 * Math.pow(1 + g, N), tail = end / (ke - g - I.fade) * d;
    eq += (r * half - ke) * tail; slope += half * tail;
    eq += I.excess * Math.max(0, I.cet1 - I.req - 0.01) * I.rwa * (1 - I.cash_yield / (ke - g));
    var hit = (pretax * 2.25 - I.fed_pretax) * 0.79;
    eq -= I.stress * hit;
    var fv = eq / I.shares; slope /= I.shares;
    return { fv: fv, up: fv / I.price - 1, implied: r + (I.price - fv) / slope, ke: ke, slope: slope / 100, r2027: r0 + move, hit: hit / I.shares, lr: lr, move: move };
  }

  // The yearly return the price offers if the bank earns lr for good.
  function offered(base, over) {
    var lo = -0.04, hi = 0.1, m, i;
    for (i = 0; i < 50; i++) {
      m = (lo + hi) / 2;
      if (run(base, Object.assign({}, over, { ke_shift: m })).fv > base.price) lo = m; else hi = m;
    }
    return run(base, Object.assign({}, over, { ke_shift: (lo + hi) / 2 })).ke;
  }

  if (typeof module !== "undefined" && module.exports) { module.exports = { run: run, offered: offered }; return; }

  // ------------------------------------------------------------ the page
  function usd(x, n) { return (x < 0 ? "-$" : "$") + Math.abs(x).toFixed(n === undefined ? 2 : n); }
  function pc(x, n) { return (x * 100).toFixed(n === undefined ? 1 : n) + "%"; }
  function spc(x) { return (x >= 0 ? "+" : "") + pc(x); }
  function list(a) { return a.length < 2 ? a.join("") : a.slice(0, -1).join(", ") + " and " + a[a.length - 1]; }

  function mount(root, D) {
    var only = root.getAttribute("data-bank"), all = only === "all", cos = all ? COS : [only];
    var LO = 0.04, HI = 0.28, st = { lr: {}, stress: 0, dy: 0, ke: 0 };
    var at = function (v) { return Math.min(100, Math.max(0, (v - LO) / (HI - LO) * 100)); };
    var mid = function (c) { return (D[c].t_lo + D[c].t_hi) / 2; };
    var PRE = [["base", "My base case", function (c) { return (D[c].avg + mid(c)) / 2; }], ["avg", "Last ten years repeat", function (c) { return D[c].avg; }],
               ["target", "Every target is met", mid], ["now", "2026 lasts for ever", function (c) { return D[c].now; }]];
    if (!all) PRE[2][1] = "The target is met";
    var ticks = [5, 10, 15, 20, 25].map(function (t) { return '<span style="left:' + at(t / 100) + '%">' + t + "%</span>"; }).join("");
    root.innerHTML =
      '<div class="ci-scenarios" role="group" aria-label="Long run return on equity">' + PRE.map(function (p) {
        return '<button type="button" class="btn" data-pre="' + p[0] + '" aria-pressed="false">' + p[1] + "</button>"; }).join("") + "</div>" +
      '<p class="ci-headline" aria-live="polite" data-o="head"></p>' +
      '<p class="bk-legend"><span><i class="bk-m avg"></i>Average 2016 to 2025</span><span><i class="bk-m band"></i>Management target</span>' +
      '<span><i class="bk-m need"></i>What the price needs</span><span><i class="bk-m you"></i>Your view: drag it</span></p>' +
      '<div class="bk-board' + (all ? "" : " one") + '">' + cos.map(function (c) {
        var d = D[c];
        return '<div class="bk-row" data-co="' + c + '"><div class="bk-name"><strong>' + d.name + '</strong><span>' + usd(d.price) + " a share</span></div>" +
          '<div class="bk-track"><div class="bk-in"><i class="bk-line"></i>' +
          '<i class="bk-m band" style="left:' + at(d.t_lo - 0.0015) + "%;width:" + (at(d.t_hi + 0.0015) - at(d.t_lo - 0.0015)) + '%" title="Target"></i>' +
          '<i class="bk-gap"></i><i class="bk-m avg" style="left:' + at(d.avg) + '%" title="Average 2016 to 2025"></i>' +
          '<i class="bk-m need"></i><b class="bk-needs"></b></div>' +
          '<input type="range" min="' + LO + '" max="' + HI + '" step="0.001" aria-label="' + d.name + ': long run return on tangible common equity"></div>' +
          '<div class="bk-val"><strong data-v="fv"></strong><span data-v="up"></span></div></div>'; }).join("") +
      '<div class="bk-row bk-axis" aria-hidden="true"><div></div><div class="bk-track"><div class="bk-in">' + ticks + "</div></div><div></div></div></div>" +
      (all ? "" : '<dl class="ci-kpis" data-o="kpis"></dl>') +
      '<form class="dcf-in" onsubmit="return false">' +
      '<fieldset><legend>A recession hits</legend><label>Share of the Fed\'s severe scenario: <strong data-o="stress"></strong><input type="range" data-k="stress" min="0" max="1" step="0.05"></label></fieldset>' +
      '<fieldset><legend>Interest rates move</legend><label>Change across the curve: <strong data-o="dy"></strong><input type="range" data-k="dy" min="-0.02" max="0.02" step="0.0025"></label></fieldset>' +
      '<fieldset><legend>Return investors want</legend><label>Cost of equity: <strong data-o="ke"></strong><input type="range" data-k="ke" min="-0.02" max="0.02" step="0.0025"></label></fieldset></form>' +
      '<p class="ci-sub bk-note" data-o="note"></p><div class="ci-actions"><button type="button" class="btn" data-reset>Reset to the base case</button></div>';
    var out = function (k) { return root.querySelector('[data-o="' + k + '"]'); };
    var row = {};
    cos.forEach(function (c) { row[c] = root.querySelector('[data-co="' + c + '"]'); });

    function pre(name) { var f = PRE.filter(function (p) { return p[0] === name; })[0][2]; cos.forEach(function (c) { st.lr[c] = f(c); }); }
    function draw() {
      var R = {}, o = { stress: st.stress, dy: st.dy, ke_shift: st.ke };
      cos.forEach(function (c) {
        var d = D[c], r = R[c] = run(d, Object.assign({ lr: st.lr[c] }, o)), el = row[c], a = at(st.lr[c]), b = at(r.implied - r.move);
        el.querySelector("input").value = st.lr[c];
        el.querySelector("input").setAttribute("aria-valuetext", pc(st.lr[c]) + ", worth " + usd(r.fv, 0));
        el.querySelector(".need").style.left = b + "%";
        var n = el.querySelector(".bk-needs"); n.textContent = (r.implied - r.move > HI ? "over " + pc(HI, 0) : "needs " + pc(r.implied - r.move));
        n.style.left = b + "%"; n.className = "bk-needs" + (b > 80 ? " end" : b < 15 ? " start" : "");
        var g = el.querySelector(".bk-gap"); g.style.left = Math.min(a, b) + "%"; g.style.width = Math.abs(a - b) + "%"; g.className = "bk-gap " + (r.up >= 0 ? "pos" : "neg");
        el.querySelector('[data-v="fv"]').textContent = usd(r.fv, 0);
        el.querySelector('[data-v="up"]').textContent = pc(st.lr[c]) + " return · " + spc(r.up);
      });
      root.querySelectorAll("[data-pre]").forEach(function (b) {
        var f = PRE.filter(function (p) { return p[0] === b.getAttribute("data-pre"); })[0][2];
        b.setAttribute("aria-pressed", String(cos.every(function (c) { return Math.abs(st.lr[c] - f(c)) < 1e-6; }))); });
      if (all) {
        var up = cos.filter(function (c) { return R[c].up >= 0; }).map(function (c) { return D[c].name; }), n = up.length;
        out("head").textContent = n === 4 ? "At these returns all four are worth more than their price." : n === 0 ? "At these returns none of the four is worth its price." :
          "At these returns " + list(up) + (n > 1 ? " are worth more than their price." : " is worth more than its price; the other three are not.");
      } else {
        var r = R[only], d = D[only];
        out("head").textContent = "If " + d.name + " earns " + pc(st.lr[only]) + " for good, a share is worth " + usd(r.fv, 0) + ", " + pc(Math.abs(r.up)) + (r.up < 0 ? " below" : " above") + " the price.";
        var ro = Object.assign({ lr: st.lr[only] }, o); delete ro.ke_shift;
        out("kpis").innerHTML = [["Return the price needs", pc(r.implied - r.move)], ["Yearly return the price offers", pc(offered(d, ro))], ["1 point of return is worth", usd(r.slope)],
          ["The Fed's severe recession", usd(-r.hit)]].map(function (k) { return "<div><dt>" + k[0] + "</dt><dd>" + k[1] + "</dd></div>"; }).join("");
      }
      var keb = run(D[cos[0]], o).ke;
      out("stress").textContent = pc(st.stress, 0);
      out("dy").textContent = st.dy === 0 ? "none" : (st.dy > 0 ? "+" : "") + (st.dy * 100).toFixed(2) + " points";
      out("ke").textContent = pc(keb, 2);
      out("note").textContent = st.dy > 0 ? "Higher rates add lending income every year, but they also raise the return investors ask of the shares. The second effect is larger." :
        st.dy < 0 ? "Lower rates cost lending income every year, but they also lower the return investors ask of the shares. The second effect is larger." :
        st.stress > 0 ? "The recession is a one time loss: nine quarters of normal profit less what the Federal Reserve's test leaves. The long run return is unchanged." :
        "Returns are on tangible common equity. A share is worth its price when your view sits on the marker of what the price needs.";
      root.querySelectorAll("[data-k]").forEach(function (i) { i.value = st[i.getAttribute("data-k")]; });
    }
    root.addEventListener("input", function (e) {
      var k = e.target.getAttribute("data-k"), r = e.target.closest("[data-co]");
      if (k) st[k] = +e.target.value; else if (r) st.lr[r.getAttribute("data-co")] = +e.target.value;
      draw();
    });
    root.addEventListener("click", function (e) {
      var b = e.target.closest("[data-pre]");
      if (b) { pre(b.getAttribute("data-pre")); draw(); }
      if (e.target.closest("[data-reset]")) { st.stress = st.dy = st.ke = 0; pre("base"); draw(); }
    });
    pre("base"); draw();
    if (window.pvTrack) root.addEventListener("change", function () { window.pvTrack("bank-explorer", { company: only }); }, { once: true });
  }

  var data = document.getElementById("bank-data");
  if (data) document.querySelectorAll("[data-bank]").forEach(function (r) { mount(r, JSON.parse(data.textContent)); });
})();

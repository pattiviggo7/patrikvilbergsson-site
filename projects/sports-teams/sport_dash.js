// The waiting board (listed sports teams). Plain JavaScript, no libraries.
// run() is the valuation model in model.py written a second time; checks.py runs it in Node across a grid of settings and
// compares every answer with the Python engine. The inputs are printed into the page by site/build_page.py.
(function () {
  "use strict";
  var COS = ["MSGK", "MSGR", "MANU", "BATRK"];

  function run(base, over) {
    var I = Object.assign({}, base, over || {}), r = I.rf + I.beta * I.erp + I.shift, step = (1 + I.g) / (1 + r);
    var implied = I.price * I.shares + I.debt - I.cash - I.property;
    var fv = (I.team * Math.pow(step, I.wait) + I.property - I.debt + I.cash) / I.shares;
    return { fv: fv, up: fv / I.price - 1, r: r, implied: implied, gap: implied / I.team - 1, wait: Math.log(implied / I.team) / Math.log(step) };
  }

  if (typeof module !== "undefined" && module.exports) { module.exports = { run: run }; return; }

  // ------------------------------------------------------------ the page
  function usd(x) { return "$" + x.toFixed(x < 100 ? 2 : 0); }
  function pc(x, n) { return (x * 100).toFixed(n === undefined ? 1 : n) + "%"; }
  function spc(x) { return (x >= 0 ? "+" : "") + pc(x, 0); }
  function yrs(x) { return x < 0.05 ? "no wait" : x < 9.95 ? x.toFixed(1) + " years" : x.toFixed(0) + " years"; }

  function mount(root, D) {
    var HI = 20, st = {};
    var at = function (v) { return Math.min(100, Math.max(0, v / HI * 100)); };
    var EST = [["base", "Middle estimate"], ["low", "Lowest"], ["high", "Highest"], ["deal", "What recent buyers paid"]];
    var WAIT = [["ten", "Ten years each", function () { return D[COS[0]].wait; }], ["three", "Sold in three years", function () { return 3; }],
                ["price", "What each price assumes", function (c) { return Math.min(HI, Math.max(0, need(c))); }]];
    function over(c) { return { team: D[c].values[st.est], g: st.g, shift: st.shift }; }
    function need(c) { return run(D[c], over(c)).wait; }
    var btn = function (k, p) { return '<button type="button" class="btn" data-' + k + '="' + p[0] + '" aria-pressed="false">' + p[1] + "</button>"; };
    root.innerHTML =
      '<p class="sp-pick"><strong>Years until the team is sold</strong></p><div class="ci-scenarios" role="group" aria-label="Years until a sale">' + WAIT.map(btn.bind(null, "wait")).join("") + "</div>" +
      '<p class="sp-pick"><strong>Value of each team</strong></p><div class="ci-scenarios" role="group" aria-label="Value of each team">' + EST.map(btn.bind(null, "est")).join("") + "</div>" +
      '<p class="ci-headline" aria-live="polite" data-o="head"></p>' +
      '<p class="bk-legend"><span><i class="bk-m need"></i>The wait the price assumes</span><span><i class="bk-m you"></i>Your view: drag it</span></p>' +
      '<div class="bk-board">' + COS.map(function (c) {
        var d = D[c];
        return '<div class="bk-row" data-co="' + c + '"><div class="bk-name"><strong>' + d.name + "</strong><span>" + c + ", $" + d.price.toFixed(2) + ' a share</span></div>' +
          '<div class="bk-track"><div class="bk-in"><i class="bk-line"></i><i class="bk-gap"></i><i class="bk-m need"></i><b class="bk-needs"></b></div>' +
          '<input type="range" min="0" max="' + HI + '" step="0.5" aria-label="' + d.name + ': years until the team is sold"></div>' +
          '<div class="bk-val"><strong data-v="fv"></strong><span data-v="up"></span></div></div>'; }).join("") +
      '<div class="bk-row bk-axis" aria-hidden="true"><div></div><div class="bk-track"><div class="bk-in">' +
      [0, 5, 10, 15, 20].map(function (t) { return '<span style="left:' + at(t) + '%">' + (t === 0 ? "Today" : t + " yrs") + "</span>"; }).join("") + "</div></div><div></div></div></div>" +
      '<form class="dcf-in" onsubmit="return false">' +
      '<fieldset><legend>Growth in team values</legend><label>A year until the sale: <strong data-o="g"></strong><input type="range" data-k="g" min="0" max="0.07" step="0.005"></label></fieldset>' +
      '<fieldset><legend>Return investors want</legend><label>Discount rate: <strong data-o="r"></strong><input type="range" data-k="shift" min="-0.01" max="0.03" step="0.005"></label></fieldset></form>' +
      '<div class="ci-actions"><button type="button" class="btn" data-reset>Reset to the base case</button></div>';
    var out = function (k) { return root.querySelector('[data-o="' + k + '"]'); };
    function waits(name) { var f = WAIT.filter(function (p) { return p[0] === name; })[0][2]; COS.forEach(function (c) { st[c] = f(c); }); st.w = name; }
    function reset() { st.est = "base"; st.g = D[COS[0]].g; st.shift = 0; waits("ten"); }
    function draw() {
      if (st.w === "price") waits("price");
      var above = [];
      COS.forEach(function (c) {
        var el = root.querySelector('[data-co="' + c + '"]'), r = run(D[c], Object.assign({ wait: st[c] }, over(c))), a = at(st[c]), b = at(r.wait);
        var i = el.querySelector("input"), n = el.querySelector(".bk-needs"), g = el.querySelector(".bk-gap");
        if (r.up > 0.005) above.push(D[c].short);
        i.value = st[c]; i.setAttribute("aria-valuetext", yrs(st[c]) + ", worth " + usd(r.fv) + " a share");
        el.querySelector(".need").style.left = n.style.left = b + "%";
        n.textContent = r.wait > HI ? "over " + HI + " years" : yrs(r.wait);
        n.className = "bk-needs" + (b > 80 ? " end" : b < 12 ? " start" : "");
        g.style.left = Math.min(a, b) + "%"; g.style.width = Math.abs(a - b) + "%"; g.className = "bk-gap " + (r.up >= 0 ? "pos" : "neg");
        el.querySelector('[data-v="fv"]').textContent = usd(r.fv);
        el.querySelector('[data-v="up"]').textContent = "worth a share, " + spc(r.up) + " on the price";
      });
      var list = above.length > 1 ? above.slice(0, -1).join(", ") + " and " + above[above.length - 1] : above[0];
      out("head").textContent = st.w === "price" ? "At these waits every share is worth exactly its price." :
        above.length === 0 ? "On this view every share costs more than it is worth." :
        above.length === COS.length ? "On this view all four shares are worth more than they cost." : "On this view only " + list + " shares are worth more than they cost.";
      out("g").textContent = pc(st.g); out("r").textContent = pc(run(D[COS[0]], { shift: st.shift }).r);
      root.querySelectorAll("[data-k]").forEach(function (i) { i.value = st[i.getAttribute("data-k")]; });
      root.querySelectorAll("[data-est]").forEach(function (b) { b.setAttribute("aria-pressed", String(st.est === b.getAttribute("data-est"))); });
      root.querySelectorAll("[data-wait]").forEach(function (b) { b.setAttribute("aria-pressed", String(st.w === b.getAttribute("data-wait"))); });
    }
    root.addEventListener("input", function (e) {
      var k = e.target.getAttribute("data-k"), r = e.target.closest("[data-co]");
      if (k) st[k] = +e.target.value; else if (r) { st[r.getAttribute("data-co")] = +e.target.value; st.w = ""; }
      draw();
    });
    root.addEventListener("click", function (e) {
      var w = e.target.closest("[data-wait]"), s = e.target.closest("[data-est]");
      if (w) waits(w.getAttribute("data-wait")); else if (s) st.est = s.getAttribute("data-est"); else if (e.target.closest("[data-reset]")) reset(); else return;
      draw();
    });
    reset(); draw();
    if (window.pvTrack) root.addEventListener("change", function () { window.pvTrack("sports-explorer", { company: "teams" }); }, { once: true });
  }

  var data = document.getElementById("sport-data"), root = document.querySelector("[data-teams]");
  if (data && root) mount(root, JSON.parse(data.textContent));
})();

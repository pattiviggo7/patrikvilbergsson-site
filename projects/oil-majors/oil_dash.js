// Oil price explorer (ExxonMobil, Chevron, ConocoPhillips). Plain JavaScript, no libraries.
// run() is the valuation model in model.py written a second time; checks.py runs it in Node across a grid of settings
// and compares every answer with the Python engine. The inputs are printed into the page by site/build_pages.py.
(function () {
  "use strict";
  var COS = ["XOM", "CVX", "COP"], PLAN = [2027, 2028, 2029, 2030];

  function planCfo(co, I, y, capex) {
    if (co === "XOM") return I.base_cf + I.delivery * I.plan_growth * (y - 2024) / 6;
    if (co === "CVX") return I.base_cf * Math.pow(1 + I.delivery * I.plan_growth, y - 2025) + capex;
    var step = { 2027: 2 / 7, 2028: 3 / 7, 2029: 1, 2030: 1 }[y];
    return (I.base_cf + I.delivery * I.plan_growth * step) * (y === 2030 ? 1 + I.infl : 1) + capex;
  }

  // One company at one set of inputs. over: any input to replace, for example { brent_lr: 75, delivery: 1 }.
  function run(co, base, over) {
    var I = Object.assign({}, base, over || {}), cfo = {}, fcf = {}, ref = {}, sens = {}, f = {}, be = {};
    var mcap = I.price * I.shares, wd = I.debt / (I.debt + mcap);
    var wacc = (1 - wd) * (I.rf + I.beta * I.erp) + wd * I.kd * (1 - I.tax) + I.wacc_shift;
    var infl = 1 + I.infl;
    PLAN.forEach(function (y) {
      var guide = y === 2027 ? I.capex_2027 : I.capex_lt, wind = y === 2027 ? I.windfall_2027 : 0;
      var brent = y === 2027 ? I.brent_2027 : y === 2028 ? I.brent_2028 : I.brent_lr * Math.pow(infl, y - 2026);
      ref[y] = I.ref_price * Math.pow(1 + I.ref_infl, y - I.ref_year);
      sens[y] = I.sens * Math.pow(1 + I.sens_g, y - 2026);
      var plan = planCfo(co, I, y, guide), capex = guide * (1 + I.overrun);
      cfo[y] = plan + sens[y] * (brent - ref[y]) + wind;
      fcf[y] = cfo[y] - capex;
      f[y] = fcf[y] + I.interest * (1 - I.tax);
      be[y] = ref[y] - (plan + wind - capex) / sens[y];
    });
    var y, pv = 0;
    for (y = 2031; y <= 2035; y++) f[y] = f[y - 1] * (1 + I.g2);
    function df(t) { return Math.pow(1 + wacc, -(t - 2026)); }
    for (y = 2027; y <= 2035; y++) pv += f[y] * df(y);
    var tail = (1 + I.g_term) / (wacc - I.g_term) * df(2035), m = Math.pow(1 + I.g2, 5) * tail;
    for (y = 2031; y <= 2035; y++) m += Math.pow(1 + I.g2, y - 2030) * df(y);
    var ev = pv + f[2035] * tail, nci = Math.max(I.nci_book, 15 * I.nci_earn);
    var fv = (ev - (I.debt - I.cash) - nci) / I.shares;
    var slope = (sens[2029] * Math.pow(infl, 3) * df(2029) + sens[2030] * Math.pow(infl, 4) * (df(2030) + m)) / I.shares;
    return { fv: fv, up: fv / I.price - 1, wacc: wacc, slope: slope, implied: I.brent_lr + (I.price - fv) / slope, price: I.price,
             fcf: fcf, yield2030: fcf[2030] / mcap,
             divBrent: (be[2030] + I.dps * I.shares / sens[2030]) / Math.pow(infl, 4) };
  }

  if (typeof module !== "undefined" && module.exports) { module.exports = { run: run }; return; }

  // ------------------------------------------------------------ the page
  function usd(x, n) { return "$" + x.toFixed(n === undefined ? 0 : n); }
  function pct(x) { return (x >= 0 ? "+" : "") + (x * 100).toFixed(1) + "%"; }
  function list(a) { return a.length < 2 ? a.join("") : a.slice(0, -1).join(", ") + " and " + a[a.length - 1]; }

  function mount(root, D) {
    var only = root.getAttribute("data-oil"), all = only === "all", cos = all ? COS : [only];
    var B0 = D.base_lr, st = { scen: "base", lr: B0, shift: 0, del: null };
    var LO = 45, HI = 100;
    root.innerHTML =
      '<div class="ci-scenarios" role="group" aria-label="Long run oil price">' +
      [["Glut", 50], ["Futures", B0], ["2024 average", 81], ["Early 2027 futures", 90]].map(function (p) {
        return '<button type="button" class="btn" data-lr="' + p[1] + '">' + p[0] + " " + usd(p[1]) + "</button>"; }).join("") + "</div>" +
      '<label class="oil-main" for="oil-lr"><span>Long run Brent from 2029, in 2026 dollars</span><strong data-o="lr"></strong>' +
      '<input type="range" id="oil-lr" min="' + LO + '" max="' + HI + '" step="0.5"></label>' +
      '<p class="ci-headline" aria-live="polite" data-o="head"></p>' +
      '<div class="oil-cards' + (all ? "" : " one") + '" data-o="cards"></div>' +
      '<div class="ci-chart oil-chart" data-o="chart"></div>' +
      '<p class="ci-sub" data-o="read"></p>' +
      '<form class="dcf-in" onsubmit="return false"><fieldset><legend>How much of the plan arrives</legend><label for="oil-del">Planned growth delivered: <strong data-o="del"></strong>' +
      '<input type="range" id="oil-del" min="0.4" max="1.2" step="0.05"></label></fieldset>' +
      '<fieldset><legend>Return required</legend><label for="oil-shift">Discount rate: <strong data-o="shift"></strong>' +
      '<input type="range" id="oil-shift" min="-0.015" max="0.015" step="0.0025"></label></fieldset></form>' +
      '<div class="ci-actions"><button type="button" class="btn" data-reset>Reset to the base case</button></div>';
    var $ = function (s) { return root.querySelector(s); }, out = function (k) { return $('[data-o="' + k + '"]'); };
    var iLr = $("#oil-lr"), iDel = $("#oil-del"), iSh = $("#oil-shift");
    function reset() { st.lr = B0; st.shift = 0; st.del = D.co[cos[0]].delivery; iLr.value = B0; iDel.value = st.del; iSh.value = 0; }
    function at(co, lr) { return run(co, D.co[co], { brent_lr: lr, wacc_shift: st.shift, delivery: st.del }); }

    function chart(R) {
      var box = out("chart"), W = Math.max(300, box.clientWidth || 680), small = W < 520, H = small ? 300 : 340;
      var L = 46, Rr = W - (small ? 14 : 24), T = 26, B = H - 40;
      var yl = all ? [0.4, 1.8] : [0, 0];
      if (!all) {
        var p = R[only].price, a = at(only, LO).fv, b = at(only, HI).fv;
        yl = [Math.floor(Math.min(a, p) / 50) * 50, Math.ceil(Math.max(b, p) / 50) * 50];
      }
      var X = function (v) { return L + (v - LO) / (HI - LO) * (Rr - L); };
      var Y = function (v) { return B - (v - yl[0]) / (yl[1] - yl[0]) * (B - T); };
      var s = '<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="Fair value against the share price at each long run oil price">';
      var ys = [], v;
      if (all) ys = [0.5, 0.75, 1, 1.25, 1.5, 1.75]; else for (v = yl[0]; v <= yl[1]; v += (yl[1] - yl[0]) > 250 ? 100 : 50) ys.push(v);
      ys.forEach(function (t) {
        s += '<line class="ci-grid" x1="' + L + '" x2="' + Rr + '" y1="' + Y(t) + '" y2="' + Y(t) + '"/><text class="ci-tick" x="' + (L - 6) + '" y="' + (Y(t) + 4) +
          '" text-anchor="end">' + (all ? Math.round(t * 100) + "%" : usd(t)) + "</text>"; });
      for (v = 50; v <= HI; v += 10) s += '<text class="ci-tick" x="' + X(v) + '" y="' + (B + 18) + '" text-anchor="middle">' + usd(v) + "</text>";
      s += '<text class="ci-tick" x="' + L + '" y="14">' + (all ? "Fair value as a share of the price" : "Fair value a share") + "</text>" +
        '<text class="ci-tick" x="' + Rr + '" y="' + (H - 6) + '" text-anchor="end">Long run Brent, 2026 dollars</text>';
      var py = all ? 1 : R[only].price;
      s += '<line class="oil-price" x1="' + L + '" x2="' + Rr + '" y1="' + Y(py) + '" y2="' + Y(py) + '"/><text class="ci-tick oil-strong" x="' + Rr + '" y="' + (Y(py) - 6) +
        '" text-anchor="end">' + (all ? "Share price" : "Share price " + usd(py, 2)) + "</text>";
      var cx = X(st.lr);
      s += '<line class="oil-cursor" x1="' + cx + '" x2="' + cx + '" y1="' + T + '" y2="' + B + '"/>';
      var order = cos.slice().sort(function (a, b) { return R[a].implied - R[b].implied; });
      cos.forEach(function (c) {
        var d = all ? R[c].price : 1, f1 = at(c, LO).fv / d, f2 = at(c, HI).fv / d, x1 = LO, x2 = HI, k = (f2 - f1) / (HI - LO);
        if (f1 < yl[0]) { x1 = LO + (yl[0] - f1) / k; f1 = yl[0]; }
        if (f2 > yl[1]) { x2 = HI - (f2 - yl[1]) / k; f2 = yl[1]; }
        s += '<line class="oil-line oil-' + c + '" x1="' + X(x1) + '" y1="' + Y(f1) + '" x2="' + X(x2) + '" y2="' + Y(f2) + '"/>';
        var im = R[c].implied, fy = R[c].fv / d;
        if (im > LO && im < HI) {
          var up = order.indexOf(c) % 2 === 0, n = all ? order.indexOf(c) : 0;
          var ly = up ? Y(py) - 26 - n * 9 : Y(py) + 34;
          s += '<line class="oil-lead" x1="' + X(im) + '" x2="' + X(im) + '" y1="' + Y(py) + '" y2="' + (up ? ly + 4 : ly - 12) + '"/>' +
            '<circle class="oil-dot oil-' + c + '" cx="' + X(im) + '" cy="' + Y(py) + '" r="5.5"/>' +
            '<text class="ci-tick oil-strong" x="' + X(im) + '" y="' + ly + '" text-anchor="' + (n === 0 && all ? "end" : "start") + '">' + (small && all ? c : D.co[c].name) + " " + usd(im) + "</text>";
        }
        if (fy >= yl[0] && fy <= yl[1]) s += '<circle class="oil-now oil-' + c + '" cx="' + cx + '" cy="' + Y(fy) + '" r="4.5"/>';
      });
      box.innerHTML = s + "</svg>";
      box.firstChild.__x = function (px) { return LO + (px - L) / (Rr - L) * (HI - LO); };
    }

    function draw() {
      var R = {};
      cos.forEach(function (c) { R[c] = at(c, st.lr); });
      out("lr").textContent = usd(st.lr, st.lr % 1 ? 1 : 0) + " a barrel";
      out("del").textContent = Math.round(st.del * 100) + "%";
      out("shift").textContent = all ? (st.shift ? pct(st.shift).replace("%", "") + " points" : "base case") : (R[only].wacc * 100).toFixed(2) + "%";
      root.querySelectorAll("[data-lr]").forEach(function (b) { b.setAttribute("aria-pressed", String(+b.getAttribute("data-lr") === st.lr)); });
      if (all) {
        var above = cos.filter(function (c) { return R[c].up >= 0; }).map(function (c) { return D.co[c].name; });
        out("head").textContent = "At " + usd(st.lr, st.lr % 1 ? 1 : 0) + " oil, " + (above.length === 3 ? "all three are worth more than their price." :
          above.length ? list(above) + (above.length > 1 ? " are" : " is") + (above.length === 1 ? " worth more than its price; the other two are not." : " worth more than their price; the third is not.") : "none of the three is worth its price.");
      } else {
        out("head").textContent = "At " + usd(st.lr, st.lr % 1 ? 1 : 0) + " oil, " + D.co[only].name + " is worth " + usd(R[only].fv, 2) + " a share, " + pct(R[only].up) + " against the price.";
      }
      out("cards").innerHTML = cos.map(function (c) {
        var r = R[c], w = Math.min(50, Math.abs(r.up) * 50), kp = all ? "" :
          '<dl class="ci-kpis"><div><dt>Brent the price needs</dt><dd>' + usd(r.implied, 1) + '</dd></div><div><dt>Free cash flow 2030</dt><dd>$' + (r.fcf[2030] / 1000).toFixed(1) + 'bn</dd></div>' +
          '<div><dt>Yield on today\'s price</dt><dd>' + (r.yield2030 * 100).toFixed(1) + '%</dd></div><div><dt>Brent that pays the dividend, 2030</dt><dd>' + usd(r.divBrent, 0) + "</dd></div></dl>";
        return '<div class="oil-card"><p class="oil-name"><i class="oil-key oil-' + c + '"></i>' + D.co[c].name + '</p><p class="oil-fv">' + usd(r.fv, all ? 0 : 2) +
          "<small>against " + usd(r.price, 2) + '</small></p><div class="oil-bar" aria-hidden="true"><i class="' + (r.up >= 0 ? "pos" : "neg") + '" style="' + (r.up >= 0 ? "left:50%" : "left:" + (50 - w) + "%") +
          ";width:" + w + '%"></i></div><p class="oil-up">' + pct(r.up) + (all ? " · needs " + usd(r.implied) + " oil" : "") + "</p>" + kp + "</div>";
      }).join("");
      out("read").textContent = "Each line crosses the share price at the oil price that share needs. Drag on the chart or use the slider.";
      chart(R);
    }
    iLr.addEventListener("input", function () { st.lr = +iLr.value; draw(); });
    iDel.addEventListener("input", function () { st.del = +iDel.value; draw(); });
    iSh.addEventListener("input", function () { st.shift = +iSh.value; draw(); });
    root.addEventListener("click", function (e) {
      var b = e.target.closest("[data-lr]");
      if (b) { st.lr = +b.getAttribute("data-lr"); iLr.value = st.lr; draw(); }
      if (e.target.closest("[data-reset]")) { reset(); draw(); }
    });
    var box = out("chart"), drag = false;
    function move(e) {
      var svg = box.firstChild, r = svg.getBoundingClientRect(), v = svg.__x((e.clientX - r.left) / r.width * svg.viewBox.baseVal.width);
      st.lr = Math.min(HI, Math.max(LO, Math.round(v * 2) / 2)); iLr.value = st.lr; draw();
    }
    box.addEventListener("pointerdown", function (e) { drag = true; try { box.setPointerCapture(e.pointerId); } catch (x) {} move(e); });
    box.addEventListener("pointermove", function (e) { if (drag) move(e); });
    ["pointerup", "pointercancel"].forEach(function (t) { box.addEventListener(t, function () { drag = false; }); });
    var w0 = 0;
    window.addEventListener("resize", function () { if (box.clientWidth !== w0) { w0 = box.clientWidth; draw(); } });
    reset(); draw();
    if (window.pvTrack) iLr.addEventListener("change", function () { window.pvTrack("oil-explorer", { company: only }); }, { once: true });
  }

  var data = document.getElementById("oil-data");
  if (data) document.querySelectorAll("[data-oil]").forEach(function (r) { mount(r, JSON.parse(data.textContent)); });
})();

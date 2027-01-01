// Portfolio optimisation engine for portfolio.html. Plain JavaScript, no libraries, runs in the browser.
// Markowitz (1952) mean variance optimisation with long only weights and per holding limits, plus
// Monte Carlo, Value at Risk, Conditional Value at Risk, stress tests, a walk forward backtest with
// transaction costs, and rebalancing trades.
// projects/portfolio-analyzer/validate.py checks every function against SciPy, pandas and NumPy.
(function (root) {
  'use strict';

  // ---------- Small linear algebra ----------
  function dot(a, b) { var s = 0; for (var i = 0; i < a.length; i++) s += a[i] * b[i]; return s; }
  function matVec(M, v) { return M.map(function (row) { return dot(row, v); }); }
  function quad(M, v) { return dot(v, matVec(M, v)); }
  function mean(a) { return a.reduce(function (s, x) { return s + x; }, 0) / a.length; }
  function covar(a, b) {
    var ma = mean(a), mb = mean(b), s = 0;
    for (var i = 0; i < a.length; i++) s += (a[i] - ma) * (b[i] - mb);
    return s / (a.length - 1);
  }
  // Gaussian elimination with partial pivoting; A is copied.
  function solveLinear(A, b) {
    var n = b.length, M = A.map(function (r, i) { return r.slice().concat([b[i]]); });
    for (var c = 0; c < n; c++) {
      var p = c;
      for (var r = c + 1; r < n; r++) if (Math.abs(M[r][c]) > Math.abs(M[p][c])) p = r;
      if (Math.abs(M[p][c]) < 1e-300) return null;
      var tmp = M[c]; M[c] = M[p]; M[p] = tmp;
      for (r = c + 1; r < n; r++) {
        var f = M[r][c] / M[c][c];
        if (f !== 0) for (var k = c; k <= n; k++) M[r][k] -= f * M[c][k];
      }
    }
    var x = new Array(n);
    for (var i = n - 1; i >= 0; i--) {
      var s = M[i][n];
      for (var j = i + 1; j < n; j++) s -= M[i][j] * x[j];
      x[i] = s / M[i][i];
    }
    return x;
  }

  // ---------- Inputs ----------
  // R: one array of monthly decimal returns per holding. Annualised: mean x 12, covariance x 12.
  // shrink (0 to 1) pulls each expected return toward the return it would have if every holding earned
  // the same Sharpe ratio (the average one): rf + average Sharpe x its volatility. A guard against
  // estimation error in the spirit of Jorion (1986); shrinking toward one common return would hand
  // short bonds stock like returns.
  function moments(R, rf, shrink, skip) {
    var k = R.length, mu = R.map(function (r) { return mean(r) * 12; }), S = [];
    for (var i = 0; i < k; i++) { S.push([]); for (var j = 0; j < k; j++) S[i].push(j < i ? S[j][i] : covar(R[i], R[j]) * 12); }
    var d = shrink || 0, rfa = mean(rf) * 12;
    if (d > 0) {
      var use = mu.map(function (_, i) { return !(skip && skip[i]); }), srs = [];
      mu.forEach(function (x, i) { if (use[i]) srs.push((x - rfa) / Math.sqrt(S[i][i])); });
      var sr = mean(srs);
      mu = mu.map(function (x, i) { return use[i] ? (1 - d) * x + d * (rfa + sr * Math.sqrt(S[i][i])) : x; });
    }
    return { mu: mu, S: S, rf: rfa };
  }

  // ---------- Quadratic programme ----------
  // Minimise 1/2 w'Qw - c'w  subject to  sum(w) = 1  and  lo <= w <= hi, with Q positive definite.
  // Primal active set method (Nocedal and Wright, 2006, ch. 16): exact on the final active set.
  function project(v, lo, hi) {
    // Euclidean projection onto the capped simplex: w = clip(v - tau, lo, hi) with sum 1.
    // sum(w) falls as tau rises and is linear between the breakpoints v - hi and v - lo, so sort the
    // breakpoints, find the segment where it crosses 1 and solve that line exactly.
    var f = function (t) { var s = 0; for (var i = 0; i < v.length; i++) s += Math.min(hi[i], Math.max(lo[i], v[i] - t)); return s - 1; };
    var bp = [];
    for (var i = 0; i < v.length; i++) bp.push(v[i] - hi[i], v[i] - lo[i]);
    bp.sort(function (x, y) { return x - y; });
    var tau = bp[0];
    for (var k = 1; k < bp.length; k++) {
      var fa = f(bp[k - 1]), fb = f(bp[k]);
      if (fa >= 0 && fb <= 0) { tau = fa === fb ? bp[k - 1] : bp[k - 1] + fa * (bp[k] - bp[k - 1]) / (fa - fb); break; }
    }
    return v.map(function (x, i) { return Math.min(hi[i], Math.max(lo[i], x - tau)); });
  }

  function solveQP(Q, c, lo, hi, warm) {
    var n = c.length, tol = 1e-12;
    var x = project(warm && warm.length === n ? warm : lo.map(function () { return 1 / n; }), lo, hi);
    // working set: 0 free, -1 at lower bound, +1 at upper bound
    var ws = x.map(function (v, i) { return v <= lo[i] + tol ? -1 : (v >= hi[i] - tol ? 1 : 0); });
    for (var iter = 0; iter < 500; iter++) {
      var F = [], i, j;
      for (i = 0; i < n; i++) if (!ws[i]) F.push(i);
      if (F.length) {
        // Exact minimiser with the working set fixed: KKT system on the free holdings.
        var A = [], rhs = [], fixedSum = 0;
        for (i = 0; i < n; i++) if (ws[i]) fixedSum += x[i];
        F.forEach(function (fi) {
          var row = F.map(function (fj) { return Q[fi][fj]; }); row.push(1); A.push(row);
          var r = c[fi]; for (var b = 0; b < n; b++) if (ws[b]) r -= Q[fi][b] * x[b];
          rhs.push(r);
        });
        A.push(F.map(function () { return 1; }).concat([0])); rhs.push(1 - fixedSum);
        var sol = solveLinear(A, rhs);
        if (!sol) return { w: x, ok: false };
        var p = new Array(n).fill(0), big = 0;
        F.forEach(function (fi, k) { p[fi] = sol[k] - x[fi]; big = Math.max(big, Math.abs(p[fi])); });
        if (big > 1e-13) {
          var alpha = 1, block = -1;
          F.forEach(function (fi) {
            if (p[fi] < 0) { var a1 = (lo[fi] - x[fi]) / p[fi]; if (a1 < alpha) { alpha = a1; block = fi; } }
            else if (p[fi] > 0) { var a2 = (hi[fi] - x[fi]) / p[fi]; if (a2 < alpha) { alpha = a2; block = fi; } }
          });
          alpha = Math.max(0, alpha);
          for (i = 0; i < n; i++) x[i] += alpha * p[i];
          if (block >= 0) { ws[block] = p[block] < 0 ? -1 : 1; x[block] = p[block] < 0 ? lo[block] : hi[block]; }
          if (block >= 0) continue;
        }
      }
      // Lagrange multipliers: gradient g = Qx - c; on free holdings g + nu = 0.
      var g = matVec(Q, x).map(function (v, k) { return v - c[k]; }), nu;
      if (F.length) nu = -mean(F.map(function (fi) { return g[fi]; }));
      else {
        var lowMax = -Infinity, hiMin = Infinity;
        for (i = 0; i < n; i++) { if (ws[i] < 0) lowMax = Math.max(lowMax, -g[i]); else hiMin = Math.min(hiMin, -g[i]); }
        nu = isFinite(lowMax) ? lowMax : hiMin;
      }
      var worst = -1e-11, drop = -1;
      for (i = 0; i < n; i++) {
        if (!ws[i] || hi[i] - lo[i] < 1e-15) continue; // a holding pinned by equal limits never moves
        var lam = ws[i] < 0 ? g[i] + nu : -(g[i] + nu);
        if (lam < worst) { worst = lam; drop = i; }
      }
      if (drop < 0) return { w: x.map(function (v, k) { return Math.min(hi[k], Math.max(lo[k], v)); }), ok: true, iters: iter + 1, nu: nu };
      ws[drop] = 0;

    }
    return { w: x, ok: false };
  }

  // ---------- Portfolio measures ----------
  function measures(w, m) {
    var ret = dot(w, m.mu), vol = Math.sqrt(Math.max(0, quad(m.S, w)));
    return { w: w, ret: ret, vol: vol, sharpe: (ret - m.rf) / vol };
  }

  function bounds(n, limits) {
    var lo = [], hi = [];
    for (var i = 0; i < n; i++) {
      lo.push(limits && limits.lo !== undefined ? (Array.isArray(limits.lo) ? limits.lo[i] : limits.lo) : 0);
      hi.push(limits && limits.hi !== undefined ? (Array.isArray(limits.hi) ? limits.hi[i] : limits.hi) : 1);
    }
    var sl = lo.reduce(function (s, x) { return s + x; }, 0), sh = hi.reduce(function (s, x) { return s + x; }, 0);
    if (sl > 1 + 1e-12 || sh < 1 - 1e-12) return null;
    return { lo: lo, hi: hi };
  }

  // Highest expected return within the limits: fill the best holdings first (a linear programme).
  function maxReturn(m, b) {
    var n = m.mu.length, w = b.lo.slice(), left = 1 - w.reduce(function (s, x) { return s + x; }, 0);
    var order = m.mu.map(function (x, i) { return i; }).sort(function (a, c) { return m.mu[c] - m.mu[a] || a - c; });
    order.forEach(function (i) { var add = Math.min(b.hi[i] - b.lo[i], left); w[i] += add; left -= add; });
    return w;
  }

  // Efficient frontier traced by risk tolerance t: minimise 1/2 w'Sw - t mu'w (Markowitz, 1952).
  // t = 0 gives the minimum variance portfolio; large t approaches the maximum return portfolio.
  function trace(m, b) {
    var n = m.mu.length, pts = [], warm = null;
    var ts = [0];
    for (var k = 0; k <= 160; k++) ts.push(Math.pow(10, -5 + 8 * k / 160));
    ts.forEach(function (t) {
      var r = solveQP(m.S, m.mu.map(function (x) { return t * x; }), b.lo, b.hi, warm);
      warm = r.w;
      var p = measures(r.w, m); p.t = t; pts.push(p);
    });
    var top = measures(maxReturn(m, b), m); top.t = Infinity; pts.push(top);
    // keep only the efficient part, in increasing volatility
    var out = [pts[0]];
    pts.forEach(function (p) { var last = out[out.length - 1]; if (p.vol > last.vol + 1e-10 && p.ret > last.ret + 1e-12) out.push(p); });
    out.raw = pts;
    return out;
  }

  function atT(m, b, t, warm) {
    if (t === Infinity) return measures(maxReturn(m, b), m);
    var p = measures(solveQP(m.S, m.mu.map(function (x) { return t * x; }), b.lo, b.hi, warm).w, m); p.t = t; return p;
  }

  function maxSharpe(m, b, pts) {
    pts = pts || trace(m, b);
    var raw = pts.raw || pts, k = 0;
    raw.forEach(function (p, i) { if (p.sharpe > raw[k].sharpe) k = i; });
    if (raw[k].t === Infinity || raw.length < 3) return raw[k];
    // The Sharpe ratio is flat in t wherever the solution sits on a corner, so the peak can hide just
    // past either end of a flat run of grid points. Search around both ends of the best run.
    var kl = k;
    while (kl + 1 < raw.length && isFinite(raw[kl + 1].t) && raw[k].sharpe - raw[kl + 1].sharpe < 1e-13) kl++;
    // Golden section search on t; a tie that equals the left end means the peak lies to the right.
    var golden = function (j) {
      var a = j > 0 ? raw[j - 1].t : 0, c = isFinite(raw[j + 1].t) ? raw[j + 1].t : raw[j].t * 2;
      var gr = (Math.sqrt(5) - 1) / 2, x1 = c - gr * (c - a), x2 = a + gr * (c - a), warm = raw[j].w;
      var fa = atT(m, b, a, warm).sharpe, f1 = atT(m, b, x1, warm), f2 = atT(m, b, x2, warm);
      for (var it = 0; it < 90; it++) {
        var tie = Math.abs(f1.sharpe - f2.sharpe) < 1e-14, left = tie ? Math.abs(f1.sharpe - fa) > 1e-14 : f1.sharpe > f2.sharpe;
        if (left) { c = x2; x2 = x1; f2 = f1; x1 = c - gr * (c - a); f1 = atT(m, b, x1, warm); }
        else { a = x1; fa = f1.sharpe; x1 = x2; f1 = f2; x2 = a + gr * (c - a); f2 = atT(m, b, x2, warm); }
      }
      return f1.sharpe >= f2.sharpe ? f1 : f2;
    };
    var g1 = golden(k), g2 = kl > k ? golden(kl) : g1;
    var best = g1.sharpe >= g2.sharpe ? g1 : g2;
    if (best.sharpe < raw[k].sharpe) best = raw[k];
    // Exact finish: with the limits that bind held fixed, w(t) = a + t b is a straight line, and the
    // Sharpe ratio along it peaks where t = (alpha B - beta A) / (beta B - alpha C).
    var t0 = best.t, t1 = t0 * (1 - 1e-7), t2 = t0 * (1 + 1e-7);
    if (t0 > 0 && isFinite(t0)) {
      var w1 = atT(m, b, t1, best.w).w, w2 = atT(m, b, t2, best.w).w;
      var pat = function (w) { return w.map(function (x, i) { return x <= b.lo[i] + 1e-12 ? 'l' : x >= b.hi[i] - 1e-12 ? 'h' : 'f'; }).join(''); };
      if (pat(w1) === pat(w2) && pat(w1) === pat(best.w)) {
        var bb = w1.map(function (x, i) { return (w2[i] - x) / (t2 - t1); }), aa = w1.map(function (x, i) { return x - t1 * bb[i]; });
        var al = dot(m.mu, aa) - m.rf, be = dot(m.mu, bb), Sa = matVec(m.S, aa), Sb = matVec(m.S, bb);
        var A = dot(aa, Sa), B = dot(aa, Sb), C = dot(bb, Sb), den = be * B - al * C;
        if (den !== 0) {
          var ts = (al * B - be * A) / den;
          if (ts > 0 && ts > t0 / 1.5 && ts < t0 * 1.5) {
            var exact = atT(m, b, ts, best.w);
            if (exact.sharpe >= best.sharpe) best = exact;
          }
        }
      }
    }
    return best;
  }

  // Highest expected return with volatility no higher than the target.
  function targetVol(m, b, target, pts) {
    pts = pts || trace(m, b);
    if (target <= pts[0].vol) { var lo0 = Object.assign({}, pts[0]); lo0.note = 'below'; return lo0; }
    var last = pts[pts.length - 1];
    if (target >= last.vol) { var hi0 = Object.assign({}, last); hi0.note = 'above'; return hi0; }
    var k = 1;
    while (pts[k].vol < target) k++;
    var a = pts[k - 1].t, c = pts[k].t, warm = pts[k - 1].w;
    if (!isFinite(c)) c = Math.max(a * 4, 1e4);
    var p = null;
    for (var it = 0; it < 100; it++) {
      var mid = (a + c) / 2; p = atT(m, b, mid, warm);
      if (p.vol > target) c = mid; else a = mid;
    }
    return atT(m, b, a, warm);
  }

  // Run every objective at once so the page can show how the optimal portfolio changes.
  function optimise(m, opts) {
    // opts.exclude: holdings the optimiser may not buy (cash, which is the risk free asset itself).
    var n = m.mu.length, ex = opts.exclude || [];
    var only = function (v) { return m.mu.map(function (_, i) { return ex[i] ? 0 : v; }); };
    var free = bounds(n, { lo: only(0), hi: only(1) });
    var lim = bounds(n, { lo: only(opts.floor || 0), hi: only(opts.cap === undefined ? 1 : opts.cap) });
    var pts = trace(m, free), out = { frontier: pts };
    out.minVol = pts[0];
    out.maxSharpe = maxSharpe(m, free, pts);
    out.target = targetVol(m, free, opts.targetVol, pts);
    out.maxReturn = pts[pts.length - 1];
    if (lim) {
      var lp = trace(m, lim);
      out.limited = maxSharpe(m, lim, lp); out.limitedFrontier = lp;
    } else out.limitsError = true;
    var k = n - ex.filter(Boolean).length;
    out.equal = measures(only(1 / k), m);
    return out;
  }

  // ---------- Risk measures ----------
  // Quantile with linear interpolation between order statistics (numpy default, Excel PERCENTILE.INC).
  function quantile(sorted, p) {
    var h = (sorted.length - 1) * p, f = Math.floor(h);
    return f + 1 < sorted.length ? sorted[f] + (h - f) * (sorted[f + 1] - sorted[f]) : sorted[f];
  }
  var Z = { 0.95: 1.6448536269514722, 0.99: 2.3263478740408408 };
  // VaR is the loss not exceeded with the given confidence; CVaR is the average loss in the tail
  // at or beyond VaR (Rockafellar and Uryasev, 2000). Both reported as positive fractions.
  function tailRisk(r, conf) {
    var s = r.slice().sort(function (a, b) { return a - b; }), q = quantile(s, 1 - conf);
    var tail = s.filter(function (x) { return x <= q; });
    var mu = mean(r), sd = Math.sqrt(covar(r, r));
    // Normal CVaR: mu - sd * pdf(z) / (1 - conf)
    var z = Z[conf], pdf = Math.exp(-z * z / 2) / Math.sqrt(2 * Math.PI);
    return { hVaR: -q, hCVaR: -mean(tail), pVaR: -(mu - z * sd), pCVaR: -(mu - sd * pdf / (1 - conf)), worst: -s[0], n: r.length };
  }

  // ---------- Monte Carlo ----------
  function mulberry32(seed) {
    var a = seed >>> 0;
    return function () {
      a = (a + 0x6D2B79F5) >>> 0;
      var t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  // Block bootstrap of historical months (blocks of 12 keep a year's run of returns together).
  // Every portfolio is resampled with the same months, so differences come from the weights only.
  function monteCarlo(series, opts) {
    var sims = opts.sims || 5000, years = opts.years || 10, block = opts.block || 12, seed = opts.seed || 20261220;
    var n = series[0].length, H = years * 12, rand = mulberry32(seed);
    var paths = series.map(function () { return []; }), year1 = series.map(function () { return []; });
    for (var s = 0; s < sims; s++) {
      var idx = [];
      while (idx.length < H) {
        var st = Math.floor(rand() * (n - block + 1));
        for (var b = 0; b < block && idx.length < H; b++) idx.push(st + b);
      }
      series.forEach(function (r, p) {
        var v = 1, row = [1];
        for (var t = 0; t < H; t++) { v *= 1 + r[idx[t]]; if ((t + 1) % 12 === 0) row.push(v); }
        paths[p].push(row); year1[p].push(row[1] - 1);
      });
    }
    var P = [0.05, 0.25, 0.5, 0.75, 0.95];
    return series.map(function (r, p) {
      var bands = [];
      for (var y = 0; y <= years; y++) {
        var col = paths[p].map(function (row) { return row[y]; }).sort(function (a, b) { return a - b; });
        bands.push(P.map(function (q) { return quantile(col, q); }));
      }
      var end = paths[p].map(function (row) { return row[years]; }).sort(function (a, b) { return a - b; });
      var y1 = year1[p].slice().sort(function (a, b) { return a - b; });
      var q5 = quantile(y1, 0.05), q1 = quantile(y1, 0.01);
      return {
        bands: bands, end: end,
        lossProb: end.filter(function (x) { return x < 1; }).length / sims,
        var95: -q5, cvar95: -mean(y1.filter(function (x) { return x <= q5; })),
        var99: -q1, cvar99: -mean(y1.filter(function (x) { return x <= q1; })),
        year1: y1
      };
    });
  }

  // ---------- Portfolio return series ----------
  function portSeries(R, w) {
    var T = R[0].length, out = new Array(T);
    for (var t = 0; t < T; t++) { var s = 0; for (var i = 0; i < R.length; i++) s += w[i] * R[i][t]; out[t] = s; }
    return out;
  }
  function pathStats(r, rf) {
    var v = 1, peak = 1, dd = 0, ex = r.map(function (x, i) { return x - rf[i]; });
    r.forEach(function (x) { v *= 1 + x; peak = Math.max(peak, v); dd = Math.min(dd, v / peak - 1); });
    return { growth: v, cagr: Math.pow(v, 12 / r.length) - 1, vol: Math.sqrt(covar(r, r) * 12),
      sharpe: mean(ex) * 12 / Math.sqrt(covar(ex, ex) * 12), maxdd: dd };
  }

  // ---------- Walk forward backtest ----------
  // Each January: estimate inputs on the trailing window, reoptimise, trade to the new weights and pay
  // costBps on the value traded. Weights drift with returns between Januaries. No look ahead.
  function backtest(R, rf, monthIdx, monthOf, opts) {
    var T = R[0].length, n = R.length, L = opts.lookback || 60, cost = (opts.costBps || 0) / 1e4;
    var first = -1;
    for (var t = L; t < T; t++) if (monthOf(monthIdx[t]) === 0) { first = t; break; }
    if (first < 0 || T - first < 24) return null;
    var strategies = opts.strategies;
    var res = strategies.map(function () { return { r: [], gross: [], turnover: 0, rebal: 0, promised: [], weights: [] }; });
    var held = strategies.map(function () { return null; });
    for (t = first; t < T; t++) {
      if (monthOf(monthIdx[t]) === 0) {
        var win = R.map(function (r) { return r.slice(t - L, t); });
        var m = moments(win, rf.slice(t - L, t), opts.shrink, opts.exclude);
        var o = optimise(m, opts);
        strategies.forEach(function (s, k) {
          var target = s === 'current' ? opts.current : s === 'limited' ? (o.limited || o.maxSharpe).w : o[s].w;
          var traded = 0;
          if (held[k]) for (var i = 0; i < n; i++) traded += Math.abs(target[i] - held[k][i]);
          res[k].turnover += traded / 2; res[k].rebal++;
          res[k].costNow = traded * cost;
          res[k].promised.push(measures(target, m).sharpe);
          res[k].weights.push({ t: t, w: target.slice() });
          held[k] = target.slice();
        });
      }
      strategies.forEach(function (s, k) {
        var w = held[k], g = 0, i;
        for (i = 0; i < n; i++) g += w[i] * R[i][t];
        var c = res[k].costNow || 0; res[k].costNow = 0;
        res[k].gross.push(g);
        res[k].r.push((1 - c) * (1 + g) - 1);
        held[k] = w.map(function (x, j) { return x * (1 + R[j][t]) / (1 + g); });
      });
    }
    var rfs = rf.slice(first);
    return {
      first: first, months: T - first,
      out: strategies.map(function (s, k) {
        var st = pathStats(res[k].r, rfs), gs = pathStats(res[k].gross, rfs);
        st.costDrag = gs.cagr - st.cagr;
        st.turnover = res[k].turnover / Math.max(1, res[k].rebal - 1);
        st.promised = mean(res[k].promised);
        st.r = res[k].r; st.weights = res[k].weights; st.key = s;
        return st;
      })
    };
  }

  // ---------- Stress tests: actual historical windows, rebalanced monthly ----------
  var STRESS = [
    { key: 'dotcom', label: 'Dot com bust', from: '2000-09', to: '2002-09' },
    { key: 'gfc', label: 'Global financial crisis', from: '2007-11', to: '2009-02' },
    { key: 'covid', label: 'Covid crash', from: '2020-02', to: '2020-03' },
    { key: 'rates', label: '2022 inflation and rate shock', from: '2022-01', to: '2022-12' },
    { key: 'bonds94', label: '1994 bond sell off', from: '1994-02', to: '1994-11' }
  ];
  function stress(seriesFor, keys, weights, idxOf) {
    return STRESS.map(function (s) {
      var a = idxOf(s.from), b = idxOf(s.to);
      return Object.assign({}, s, {
        r: weights.map(function (w) {
          var v = 1;
          for (var t = a; t <= b; t++) {
            var g = 0, ok = true;
            for (var i = 0; i < keys.length; i++) { var x = seriesFor(keys[i])[t]; if (x === null || x === undefined || !isFinite(x)) ok = false; else g += w[i] * x / 100; }
            if (!ok) return null;
            v *= 1 + g;
          }
          return v - 1;
        })
      });
    });
  }

  // ---------- Rebalancing trades ----------
  function trades(current, target, value, costBps, m) {
    var rows = current.map(function (w, i) { var d = target[i] - w; return { i: i, from: w, to: target[i], amount: d * value }; });
    var traded = rows.reduce(function (s, r) { return s + Math.abs(r.amount); }, 0);
    var cost = traded * costBps / 1e4;
    var gain = m ? (dot(target, m.mu) - dot(current, m.mu)) * value : null;
    return { rows: rows, traded: traded, turnover: traded / 2 / value, cost: cost, gainPerYear: gain,
      paybackMonths: gain > 0 ? 12 * cost / gain : null };
  }

  // The holding limit in force: the one chosen, unless n holdings at that limit cannot add to 100%.
  // Then the next 5% step above an equal split, so the optimiser still has a choice to make.
  function fitCap(cap, n) { return cap * n >= 1 - 1e-9 ? cap : Math.min(100, 5 * (Math.floor(20 / n + 1e-9) + 1)) / 100; }

  var api = { fitCap: fitCap, moments: moments, solveQP: solveQP, project: project, trace: trace, maxSharpe: maxSharpe,
    targetVol: targetVol, maxReturn: maxReturn, optimise: optimise, bounds: bounds, measures: measures,
    tailRisk: tailRisk, quantile: quantile, monteCarlo: monteCarlo, mulberry32: mulberry32,
    portSeries: portSeries, pathStats: pathStats, backtest: backtest, stress: stress, STRESS: STRESS, trades: trades };
  root.PortfolioOptimizer = api;
})(typeof window !== 'undefined' ? window : this);

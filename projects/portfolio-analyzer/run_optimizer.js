// Runs optimizer.js in Node for validate.py: reads a JSON list of cases on stdin, prints results.
const fs = require('fs'), vm = require('vm'), path = require('path');
const ctx = { window: {} }; vm.createContext(ctx);
for (const f of ['data.js', 'optimizer.js']) vm.runInContext(fs.readFileSync(path.join(__dirname, f), 'utf8'), ctx);
const O = ctx.window.PortfolioOptimizer, D = ctx.window.PA_DATA;
const M0 = Number(D.first.slice(5, 7)) - 1, Y0 = Number(D.first.slice(0, 4));
const idxOf = (ym) => (Number(ym.slice(0, 4)) - Y0) * 12 + Number(ym.slice(5, 7)) - 1 - M0;
const pick = (k, a, b) => D.r[k].slice(a, b + 1).map((x) => x / 100);
const cases = JSON.parse(fs.readFileSync(0, 'utf8'));
const out = cases.map((c) => {
  const a = idxOf(c.from), b = idxOf(c.to);
  const R = c.keys.map((k) => pick(k, a, b)), rf = pick('cash', a, b);
  const m = O.moments(R, rf, c.shrink || 0);
  const res = { mu: m.mu, S: m.S, rf: m.rf };
  if (c.optimise) {
    const o = O.optimise(m, { targetVol: c.targetVol, cap: c.cap, floor: c.floor || 0 });
    for (const k of ['minVol', 'maxSharpe', 'target', 'limited', 'maxReturn', 'equal']) if (o[k]) res[k] = { w: o[k].w, ret: o[k].ret, vol: o[k].vol, sharpe: o[k].sharpe, note: o[k].note || null };
    res.frontier = o.frontier.map((p) => ({ ret: p.ret, vol: p.vol, w: p.w }));
    res.limitsError = !!o.limitsError;
  }
  if (c.unconstrained) {
    const n = c.keys.length, r = O.solveQP(m.S, new Array(n).fill(0), new Array(n).fill(-10), new Array(n).fill(10));
    res.gmv = r.w;
  }
  if (c.weights) {
    res.tail = c.weights.map((w) => {
      const p = O.portSeries(R, w);
      return { p95: O.tailRisk(p, 0.95), p99: O.tailRisk(p, 0.99) };
    });
    const mc = O.monteCarlo(c.weights.map((w) => O.portSeries(R, w)), { sims: c.sims || 2000, years: c.years || 10, seed: c.seed });
    res.mc = mc.map((x) => ({ bands: x.bands, lossProb: x.lossProb, var95: x.var95, cvar95: x.cvar95, var99: x.var99, cvar99: x.cvar99 }));
    const keys = c.keys;
    res.stress = O.stress((k) => D.r[k], keys, c.weights, idxOf).map((s) => ({ key: s.key, r: s.r }));
    res.trades = O.trades(c.weights[0], c.weights[1], 100000, 10, m);
  }
  if (c.backtest) {
    const months = []; for (let t = a; t <= b; t++) months.push(t);
    const bt = O.backtest(R, rf, months, (i) => (M0 + i) % 12, Object.assign({ strategies: c.strategies }, c.backtest));
    res.backtest = bt && { first: bt.first, months: bt.months, out: bt.out.map((s) => ({ key: s.key, cagr: s.cagr, vol: s.vol, sharpe: s.sharpe, maxdd: s.maxdd, turnover: s.turnover, costDrag: s.costDrag, promised: s.promised, growth: s.growth, weights: s.weights.map((x) => x.w) })) };
  }
  return res;
});
process.stdout.write(JSON.stringify(out));

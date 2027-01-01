// "Use these weights" on portfolio.html: the rounded weights must still be the mix the optimiser showed.
const test = require('node:test'), assert = require('node:assert');
const fs = require('fs'), vm = require('vm'), path = require('path');
const ctx = { window: {} }; vm.createContext(ctx);
for (const f of ['data.js', 'optimizer.js', 'analyzer.js']) vm.runInContext(fs.readFileSync(path.join(__dirname, f), 'utf8'), ctx);
const O = ctx.window.PortfolioOptimizer, A = ctx.window.PortfolioAnalyzer, D = ctx.window.PA_DATA;
const sum = (a) => a.reduce((s, x) => s + x, 0);

test('weights round to one decimal and add to exactly 100', () => {
  for (const w of [[1 / 3, 1 / 3, 1 / 3], [0.99949, 0.00051], [1, 0], new Array(7).fill(1 / 7), [0.25, 0.25, 0.25 - 1e-12, 0.25 + 1e-12]]) {
    const r = A.roundWeights(w);
    assert.strictEqual(Math.round(sum(r) * 10), 1000);
    r.forEach((x, i) => assert.ok(Math.abs(x - w[i] * 100) < 0.1 + 1e-9));
  }
});

test('the holding limit rises only when the holdings cannot add to 100% under it', () => {
  assert.deepStrictEqual([2, 3, 4, 8].map((n) => O.fitCap(0.25, n)), [0.55, 0.35, 0.25, 0.25]);
  for (let n = 2; n <= 10; n++) for (let c = 5; c <= 100; c += 5) {
    const f = O.fitCap(c / 100, n);
    assert.ok(f * n >= 1 - 1e-9 && f <= 1 && (c * n >= 100 ? f === c / 100 : f * n > 1), `${n} holdings, ${c}%`);
  }
});

test('every preset and objective: limits hold, and return and volatility match the optimiser', () => {
  for (const [name, preset] of Object.entries(A.PRESETS)) {
    const keys = preset.h.map((h) => h[0]), cap = O.fitCap(0.25, keys.length), floor = 0.02;
    const R = keys.map((k) => D.r[k].map((x) => x / 100)), m = O.moments(R, D.r.cash.map((x) => x / 100), 0);
    const o = O.optimise(m, { targetVol: 0.1, cap, floor });
    for (const id of ['minVol', 'maxSharpe', 'target', 'limited']) {
      const pct = A.roundWeights(o[id].w), got = O.measures(pct.map((x) => x / 100), m);
      assert.ok(Math.abs(got.ret - o[id].ret) < 1e-4 && Math.abs(got.vol - o[id].vol) < 2e-4, `${name} ${id}`);
      if (id === 'limited') pct.forEach((x) => assert.ok(x <= cap * 100 + 1e-9 && x >= floor * 100 - 1e-9, `${name} limits ${pct}`));
    }
  }
});

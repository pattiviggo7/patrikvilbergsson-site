# Portfolio Analyzer and Optimizer: methodology, backtest and validation

Patrik Vilbergsson · patrikvilbergsson.com/portfolio · December 2026

## 1. Summary

The page lets a visitor pick up to ten holdings from 22 public return series (July 1990 to September 2026), choose one of four investment objectives and see how the optimal portfolio changes. It reports the efficient frontier, the allocation, Value at Risk and Conditional Value at Risk, five crisis stress tests, a Monte Carlo simulation, a walk forward backtest with trading costs and the trades needed to rebalance. Everything runs in the browser in plain JavaScript and is validated by an independent Python engine (2,233 checks, 0 failures) and an Excel workbook.

* **The promise shrinks in real time.** Rebuilt each January from the previous five years, the maximum Sharpe portfolio expected a Sharpe ratio of 1.35 on average and delivered 0.37, the lowest of six strategies. Equal weight delivered 0.60 and a fixed mix 0.62. The promise beat delivery in all 14 robustness variants.
* **Holding limits are the cheap fix.** A 25% cap per holding delivered 0.57 and beat the unconstrained optimum in 13 of 14 variants. Trading costs were small: 0.07% a year at 10 basis points.
* **Bell curves understate the bad months.** In its worst 5% of months the eight asset mix lost 6.6% on average (historical CVaR) against 5.3% under a normal distribution.

## 2. Data and the SQL price store

Monthly total returns in US dollars, July 1990 to September 2026 (435 months). Stocks, size and value portfolios, nine industries and five regions come from the Kenneth R. French Data Library; cash is the one month Treasury bill from the same library. Ten and two year Treasury returns are rebuilt from FRED's GS10 and GS2 yields by repricing a par bond each month (Swinkels, 2019). All data are public.

The returns are stored in SQLite (sql/prices.sqlite) as total return index levels, base 100 in June 1990: tables *assets*, *prices* (9,592 rows) and *treasury_yields*. Returns are derived, never stored: the view *monthly_returns* uses LAG() OVER (PARTITION BY asset_key ORDER BY month), and *annual_returns* compounds them with EXP(SUM(LN(1 + r))). The Python validation reads every input through these views; a round trip test matches the page's data to 3e-14 percentage points.

## 3. Theory: Markowitz mean variance optimisation

Markowitz (1952) frames portfolio choice as a trade off between expected return, w'mu, and variance, w'Sw, where w are the weights, mu the expected returns and S the covariance matrix. A portfolio is efficient if no other mix has a higher expected return for the same variance. With a risk free asset, the best risky portfolio is the tangency portfolio, which maximises the Sharpe ratio (w'mu - rf) / sqrt(w'Sw) (Tobin, 1958; Sharpe, 1994).

* **Inputs.** mu is each holding's average monthly return times 12; S is the sample covariance matrix times 12; rf is the average T bill return times 12, all over the chosen period. An option shrinks each expected return halfway toward rf + (average Sharpe ratio) x its volatility, so every holding starts from the same reward per unit of risk (in the spirit of Jorion, 1986). Shrinking toward a single common return was tried first and rejected: it gave short Treasuries stock like returns and a promised Sharpe ratio of 3.5.
* **Constraints.** Long only, weights add to 100%, and each holding stays between a floor and a cap. Cash is the risk free asset and is never bought.

## 4. The optimisation engine

* **Quadratic programme.** For a risk tolerance t the engine solves: minimise 1/2 w'Sw - t mu'w subject to sum(w) = 1 and lo <= w <= hi. It uses a primal active set method (Nocedal and Wright, 2006): solve the equality constrained problem on the free holdings exactly (a small linear system), step until a bound blocks, and release a bound whose Lagrange multiplier has the wrong sign. Each solve is warm started from the previous one and is exact on its final active set.
* **Efficient frontier.** t = 0 and 160 log spaced values from 1e-5 to 1e3, plus the maximum return portfolio (a linear programme: fill the highest return holdings up to their caps).
* **Minimise volatility.** The frontier at t = 0.
* **Maximise risk adjusted return.** The best grid point, then a golden section search on t between its neighbours, then an exact finish: with the binding limits held fixed the weights move on a straight line w(t) = a + t b, and the Sharpe ratio along it peaks at t = (alpha B - beta A) / (beta B - alpha C), where alpha = a'mu - rf, beta = b'mu, A = a'Sa, B = a'Sb and C = b'Sb. Where the solution sits on a corner, the Sharpe ratio is flat in t, so the search runs around both ends of any flat run of grid points.
* **Target volatility.** The highest expected return whose volatility equals the target, by 100 bisection steps on t. If the target is below the minimum volatility or above the maximum return portfolio's volatility, the page says so and returns that end of the frontier.
* **Within holding limits.** The maximum Sharpe search with every holding between the floor and the cap.

![Figure 1. The eight asset mix: efficient frontier, capital market line and the four objectives.](img/frontier.png)

*Figure 1. The eight asset mix: efficient frontier, capital market line and the four objectives.*

![Figure 2. Weights along the frontier: holdings enter and leave as risk rises.](img/transition-map.png)

*Figure 2. Weights along the frontier: holdings enter and leave as risk rises.*

## 5. Risk measures

* **Historical VaR** at 95% (99%) is minus the 5th (1st) percentile of monthly returns, with linear interpolation between order statistics, the rule of NumPy's default and Excel's PERCENTILE.INC. **Historical CVaR** is minus the average of the months at or below that percentile (Rockafellar and Uryasev, 2000).
* **Normal VaR and CVaR** use the same mean m and standard deviation s: VaR = -(m - z s) and CVaR = -(m - s phi(z) / (1 - c)).
* **Stress tests** apply the weights, rebalanced monthly, to five real windows: the dot com bust (Sep 2000 to Sep 2002), the global financial crisis (Nov 2007 to Feb 2009), the Covid crash (Feb to Mar 2020), the 2022 rate shock (calendar 2022) and the 1994 bond sell off (Feb to Nov 1994).

| Eight asset mix, monthly | VaR 95% | CVaR 95% | Normal CVaR 95% | VaR 99% | CVaR 99% |
|---|---|---|---|---|---|
| Your portfolio | 4.51% | 6.60% | 5.27% | 7.58% | 9.59% |
| Lowest volatility | 0.41% | 0.60% | 0.64% | 0.68% | 0.85% |
| Best risk adjusted | 0.79% | 1.20% | 1.10% | 1.51% | 2.02% |
| Target 10% volatility | 3.90% | 6.32% | 5.14% | 7.22% | 9.34% |
| Best within 25% limits | 2.43% | 3.95% | 3.30% | 4.79% | 6.07% |

![Figure 3. Monthly returns of the eight asset mix against a normal curve with the same mean and volatility.](img/tail-risk.png)

*Figure 3. Monthly returns of the eight asset mix against a normal curve with the same mean and volatility.*

| Stress window | Your portfolio | Lowest volatility | Best risk adjusted | Target 10% volatility | Best within 25% limits |
|---|---|---|---|---|---|
| Dot com bust | -21.7% | 16.5% | 8.1% | -22.9% | -8.6% |
| Financial crisis | -36.0% | 7.5% | -1.8% | -34.3% | -19.9% |
| Covid crash | -14.8% | 1.5% | -1.9% | -15.6% | -9.0% |
| 2022 rates | -11.5% | -3.6% | -4.4% | -9.4% | -7.8% |
| 1994 bonds | -4.6% | -0.8% | -1.9% | -6.6% | -5.6% |

## 6. Monte Carlo simulation

Each path strings together random 12 month blocks of the actual history (a moving block bootstrap: Künsch, 1989; Efron and Tibshirani, 1993), so fat tails, crashes, autocorrelation within a year and the co-movement of holdings are kept. Each portfolio is rebalanced monthly, and every portfolio sees the same random blocks (common random numbers). The generator is mulberry32 with a fixed seed, so the numbers are reproducible; validate.py replicates the generator in Python and gets identical percentiles.

| 10 years, 5,000 paths, $1 start | 5th pct | Median | 95th pct | P(loss) | 1y VaR 95% | 1y CVaR 95% |
|---|---|---|---|---|---|---|
| Your portfolio | 1.33 | 2.40 | 3.81 | 1.1% | 9.1% | 16.3% |
| Lowest volatility | 1.19 | 1.40 | 1.67 | 0.0% | 0.2% | 1.8% |
| Best risk adjusted | 1.33 | 1.59 | 1.90 | 0.0% | 0.8% | 2.2% |
| Target 10% volatility | 1.46 | 2.66 | 4.23 | 0.7% | 9.4% | 16.7% |
| Best within 25% limits | 1.47 | 2.16 | 2.97 | 0.1% | 4.9% | 9.2% |

## 7. Backtest design and results

A walk forward test with no look ahead. Every January from 1996, each strategy is reoptimised on the previous 60 months only, the portfolio trades from its drifted weights to the new ones and pays 10 basis points on the value traded, and the weights then drift with returns until the next January. Strategies: the fixed eight asset mix, equal weight and the four objectives (target 10% volatility, 25% cap). 'Promised' is the average Sharpe ratio the optimiser expected each January from its own inputs.

| Jan 1996 to Sep 2026 | Promised Sharpe | Delivered Sharpe | Return a year | Volatility | Worst fall | Traded a year | Cost a year |
|---|---|---|---|---|---|---|---|
| Your fixed mix | 0.70 | 0.62 | 8.5% | 10.2% | 34% | 5% | 0.01% |
| Equal weight | 0.65 | 0.60 | 8.7% | 11.1% | 36% | 5% | 0.01% |
| Lowest volatility | 0.64 | 0.54 | 3.1% | 1.5% | 6% | 2% | 0.00% |
| Max Sharpe | 1.35 | 0.37 | 5.3% | 8.9% | 44% | 32% | 0.07% |
| Target 10% volatility | 1.08 | 0.41 | 6.7% | 12.0% | 41% | 37% | 0.08% |
| Max Sharpe, 25% cap | 1.06 | 0.57 | 6.9% | 8.3% | 36% | 18% | 0.04% |

![Figure 4. Growth of $10,000 after trading costs (pandas and SciPy rebuild of the page's backtest).](img/backtest-growth.png)

*Figure 4. Growth of $10,000 after trading costs (pandas and SciPy rebuild of the page's backtest).*

Why the optimum failed: in January 2008, after five strong years, it held 51% emerging markets and 44% utilities and no bonds, and fell 44% by February 2009; in January 2009 it moved 69% into two year Treasuries and missed most of the recovery. Optimisers lean hardest on the holdings whose recent returns were luckiest (Michaud, 1989), and simple mixes are hard to beat out of sample (DeMiguel et al., 2009).

## 8. Robustness

The headline was attacked 14 ways. The maximum Sharpe portfolio delivered less than it promised in every variant, and the 25% cap beat it in 13. Two results did not survive and are not claimed: equal weight beat the capped optimum in the base case, and with a 10 year window the unconstrained optimum did best. Shrinking expected returns closed most of the gap, which points to estimation error in expected returns as the cause; caps help because they act like shrinkage of the covariance estimate (Jagannathan and Ma, 2003).

| Variant | Equal | Fixed mix | Min vol | Max Sharpe (promised) | 25% cap |
|---|---|---|---|---|---|
| Base: 60 month window, 10 bps, 25% cap | 0.60 | 0.62 | 0.54 | 0.37 (1.35) | 0.57 |
| 36 month window | 0.60 | 0.63 | 0.48 | 0.26 (1.61) | 0.58 |
| 120 month window | 0.61 | 0.61 | 0.58 | 0.66 (1.12) | 0.61 |
| No trading costs | 0.60 | 0.62 | 0.54 | 0.38 (1.35) | 0.58 |
| 50 bps trading costs | 0.60 | 0.62 | 0.53 | 0.34 (1.35) | 0.56 |
| Cap 20% | 0.60 | 0.62 | 0.54 | 0.37 (1.35) | 0.65 |
| Cap 35% | 0.60 | 0.62 | 0.54 | 0.37 (1.35) | 0.48 |
| Returns shrunk halfway to a common Sharpe ratio | 0.60 | 0.62 | 0.54 | 0.60 (1.06) | 0.66 |
| Start 2007 | 0.69 | 0.79 | -0.08 | 0.80 (1.31) | 0.81 |
| Stop 2009 | 0.52 | 0.46 | 0.94 | 0.07 (1.40) | 0.37 |
| Universe: ten | 0.63 | 0.63 | 0.55 | 0.42 (1.40) | 0.62 |
| Universe: regions | 0.48 | 0.48 | 0.47 | 0.40 (1.28) | 0.64 |
| Universe: styles | 0.64 | 0.64 | 0.51 | 0.56 (1.16) | 0.65 |
| Universe: sectors | 0.65 | 0.65 | 0.56 | 0.60 (1.12) | 0.65 |

![Figure 5. Promised against delivered Sharpe ratio in every variant.](img/robustness.png)

*Figure 5. Promised against delivered Sharpe ratio in every variant.*

## 9. Model validation report

| Area | Independent method | Result |
|---|---|---|
| SQL store | Returns derived in SQL against the page's data | Max gap 3e-14 points |
| Inputs | pandas mean and covariance | Max gap 1e-13 |
| Minimum volatility | SciPy SLSQP, 8 starts, 60 cases | Page variance never higher |
| Maximum Sharpe, limits | SciPy SLSQP, 60 cases + 60 random | Largest Sharpe gap 1e-10 |
| Target volatility | SciPy with a volatility constraint | Target hit to 1e-9, return never lower |
| Efficient frontier | SciPy minimum variance at each return | Largest gap 4e-11 |
| Optimality | KKT conditions, holding by holding | Largest violation 8e-09 |
| Closed form | inverse(S) 1 / 1' inverse(S) 1 | Gap under 1e-9 |
| VaR and CVaR | NumPy percentile, SciPy normal | Gap under 1e-12 |
| Monte Carlo | Python replica of generator and bootstrap | Identical percentiles; median within 1 point a year of history |
| Stress tests and trades | pandas compounding, NumPy | Gap under 1e-12 |
| Backtest | pandas rebuild with SciPy weights | All six strategies agree |
| Excel workbook | COVARIANCE.S, MMULT, MINVERSE, PERCENTILE.INC, AVERAGEIF; recalculated by LibreOffice | Every check cell TRUE |
| Total | validate.py | 2,233 checks, 0 failures |

## 10. Limitations

* One history. 1990 to 2026 includes a long bond bull market as yields fell from 8% to near zero; statistics are not forecasts.
* The frontier treats the inputs as known. The backtest measures what estimation error costs, but the page's frontier does not show error bands.
* Long only and unlevered: the tangency portfolio is not useful to an investor who cannot borrow, which is why target volatility is offered.
* Trading costs are a flat rate per dollar traded, with no market impact or crisis widening of spreads. No taxes, fees or currency hedging.
* Monthly data hide moves within a month and liquidity in a crisis. Index portfolios are not investable funds.

## References

* Black, F., & Litterman, R. (1992). Global portfolio optimization. *Financial Analysts Journal, 48*(5), 28–43. https://doi.org/10.2469/faj.v48.n5.28
* Board of Governors of the Federal Reserve System. (2026a). *Market yield on U.S. Treasury securities at 2-year constant maturity, quoted on an investment basis* [Data set, GS2]. Federal Reserve Bank of St. Louis, FRED. https://fred.stlouisfed.org/series/GS2
* Board of Governors of the Federal Reserve System. (2026b). *Market yield on U.S. Treasury securities at 10-year constant maturity, quoted on an investment basis* [Data set, GS10]. Federal Reserve Bank of St. Louis, FRED. https://fred.stlouisfed.org/series/GS10
* DeMiguel, V., Garlappi, L., & Uppal, R. (2009). Optimal versus naive diversification: How inefficient is the 1/N portfolio strategy? *The Review of Financial Studies, 22*(5), 1915–1953. https://doi.org/10.1093/rfs/hhm075
* Efron, B., & Tibshirani, R. J. (1993). *An introduction to the bootstrap*. Chapman & Hall/CRC. https://doi.org/10.1201/9780429246593
* French, K. R. (n.d.). *Data library* [Data set]. Tuck School of Business at Dartmouth. Retrieved November 4, 2026, from https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html
* Jagannathan, R., & Ma, T. (2003). Risk reduction in large portfolios: Why imposing the wrong constraints helps. *The Journal of Finance, 58*(4), 1651–1683. https://doi.org/10.1111/1540-6261.00580
* Jorion, P. (1986). Bayes-Stein estimation for portfolio analysis. *Journal of Financial and Quantitative Analysis, 21*(3), 279–292. https://doi.org/10.2307/2331042
* Künsch, H. R. (1989). The jackknife and the bootstrap for general stationary observations. *The Annals of Statistics, 17*(3), 1217–1241. https://doi.org/10.1214/aos/1176347265
* Markowitz, H. (1952). Portfolio selection. *The Journal of Finance, 7*(1), 77–91. https://doi.org/10.1111/j.1540-6261.1952.tb01525.x
* Michaud, R. O. (1989). The Markowitz optimization enigma: Is 'optimized' optimal? *Financial Analysts Journal, 45*(1), 31–42. https://doi.org/10.2469/faj.v45.n1.31
* Nocedal, J., & Wright, S. J. (2006). *Numerical optimization* (2nd ed.). Springer. https://doi.org/10.1007/978-0-387-40065-5
* Rockafellar, R. T., & Uryasev, S. (2000). Optimization of conditional value-at-risk. *Journal of Risk, 2*(3), 21–41. https://doi.org/10.21314/JOR.2000.038
* Sharpe, W. F. (1994). The Sharpe ratio. *The Journal of Portfolio Management, 21*(1), 49–58. https://doi.org/10.3905/jpm.1994.409501
* Swinkels, L. (2019). Treasury bond return data starting in 1962. *Data, 4*(3), Article 91. https://doi.org/10.3390/data4030091
* Tobin, J. (1958). Liquidity preference as behavior towards risk. *The Review of Economic Studies, 25*(2), 65–86. https://doi.org/10.2307/2296205

# Portfolio Analyzer and Optimizer

The page is `portfolio.html` at the site root. Everything behind it lives here.

## What runs in the browser

| File | What it does |
| --- | --- |
| `data.js` | Monthly returns for every holding, July 1990 to September 2026 (built by `build.py`). |
| `analyzer.js` | The original analyzer: growth, drawdowns, risk share, correlation, rolling figures. |
| `optimizer.js` | The optimisation engine: Markowitz frontier (active set quadratic programming), maximum Sharpe, lowest volatility, target volatility, holding limits, VaR and CVaR, stress windows, block bootstrap Monte Carlo, walk forward backtest with trading costs. |
| `optimizer-ui.js` | The "Optimise the mix" section: objectives, controls and the six tabs. "Use these weights" puts the selected mix into the holdings above (`applyWeights` in `analyzer.js`), with the original weights kept for comparison, for "Restore my weights" and in the page link. |

## What checks it

| File | What it does |
| --- | --- |
| `build_db.py` | Loads the returns into `sql/prices.sqlite` (schema in `sql/schema.sql`, returns rebuilt with SQL window functions). |
| `validate.py` | Independent engine in pandas, NumPy and SciPy that reads the SQLite store and checks every optimiser output, the backtest, Monte Carlo and the Excel workbook. `--report` also writes `docs/validation-results.json`, the charts in `docs/img/` and the chart in `portfolio.html`. |
| `run_optimizer.js` | Lets Python call the JavaScript engine with the same inputs. |
| `build_excel.py` | Builds `docs/portfolio-optimizer-validation.xlsx`, an Excel check with live formulas (needs LibreOffice to recalculate). |
| `build_report.py` | Builds `docs/methodology-and-validation.pdf` and `docs/METHODOLOGY.md`. |
| `apply.test.js` | Node test of the weights "Use these weights" fills in: they add to exactly 100%, respect the limits and give the risk and return the optimiser showed. Runs with `npm test`. |
| `checks.py` | Runs every analyzer check and then `validate.py`. |

## Rebuild everything

```
python3 build.py
python3 build_db.py
python3 validate.py --report
python3 build_excel.py
python3 build_report.py
python3 checks.py
```

Needs Python 3 with pandas, NumPy, SciPy, matplotlib, openpyxl and reportlab, plus Node for `run_optimizer.js`.

Data: public monthly returns from the Kenneth R. French Data Library, plus Treasury bond returns rebuilt from FRED yields (see `build.py`). No licensed data.

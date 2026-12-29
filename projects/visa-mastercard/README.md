# Visa and Mastercard (visa-vs-mastercard.html)

| File | What it does |
|---|---|
| `data/` | Inputs with sources, quarterly revenue, cash record, legal costs. All public |
| `model.py` | The valuation engine, solved backwards for the growth each price needs, and the twelve tests |
| `build_model.py` | `visa_mastercard_model.xlsx`, live formulas, case selector in Inputs!B3 |
| `card_dash.js` | The interactive growth board, the same model in JavaScript |
| `charts.py`, `site/build_page.py` | The page and `data/coverage.json` for the Equity Research hub |
| `checks.py` | A second valuation, Excel in three cases, JavaScript grid, findings, number trace |

Method, tests and limits: [METHODOLOGY.md](METHODOLOGY.md).

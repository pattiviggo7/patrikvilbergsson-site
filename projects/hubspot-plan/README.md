# HubSpot's 2026 Budget: Right on Revenue, Wrong on Why

FP&A project on public data. Page: `hubspot-plan.html`. A driver based budget for HubSpot's
fiscal 2026, set with only what was public on 11 February 2026, then tested against the
reported Q1 to Q3 2026 results.

## Run it

    python3 fpa.py           # engine: scenarios, sensitivity, variance, bridge, rolling forecast (data/out_*.csv)
    python3 build_model.py   # hubspot_plan_model.xlsx (formula driven, scenario switch, Check figures tab)
    python3 checks.py        # independent reconciliation (Python, Excel via LibreOffice, engine.js via Node); ends "All checks tie."
    python3 charts.py        # charts and tables on hubspot-plan.html

`engine.js` is the page's scenario engine: the same formulas in plain JavaScript.

## Data (public)

`data/quarterly_actuals.csv`: one row per quarter, Q4 2024 (customers only) to Q3 2026, USD thousands.
`data/guidance.csv`: HubSpot's quarterly and full year revenue guidance as issued during 2026.
`data/reported_growth.csv`: reported and constant currency revenue growth, Q1 to Q3 2026.

| Quarter | Source |
|---|---|
| Q4 2024 customers | Form 10-K for fiscal 2025, https://www.sec.gov/Archives/edgar/data/1404655/000119312526046646/hubs-20251231.htm |
| Q1 2025 | https://www.sec.gov/Archives/edgar/data/1404655/000095017025066998/hubs-ex99_1.htm |
| Q2 2025 | https://www.sec.gov/Archives/edgar/data/1404655/000095017025104127/hubs-ex99_1.htm |
| Q3 2025 | https://www.sec.gov/Archives/edgar/data/1404655/000119312525267023/hubs-ex99_1.htm |
| Q4 2025 and FY2026 guidance | https://www.sec.gov/Archives/edgar/data/1404655/000119312526046563/hubs-ex99_1.htm |
| Q1 2026 | https://www.businesswire.com/news/home/20260507857014/en/ |
| Q2 2026 | https://www.businesswire.com/news/home/20260805185463/en/HubSpot-Reports-Q2-2026-Results |
| Q3 2026 | https://www.sec.gov/Archives/edgar/data/0001404655/000119312526447249/hubs-ex99_1.htm |

Retrieved 11 December 2026. The 2025 quarters agree with the SEC XBRL facts used in
`projects/hubspot/` to within USD 1K. Restructuring is the income statement residual.

## Definitions

* ARPC: average subscription revenue per customer, annualised, as HubSpot reports it. The model
  uses subscription revenue × 4 ÷ average of opening and closing customers, which matches the
  reported figure within 0.1% in every quarter.
* Operating income is GAAP. HubSpot guides on non-GAAP operating income, so only revenue is
  compared with guidance.
* Favourable: revenue, customers or ARPC above budget, or a cost below it. Flag: unfavourable by more than 5%.

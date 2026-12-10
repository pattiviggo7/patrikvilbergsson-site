# Eversource: Is the Discount to Peers a Bargain or a Growth Gap?

Equity research thesis memo on Eversource Energy (NYSE: ES), 12 month horizon, built on public
data only. Page: `eversource.html`. PDF memo: `Eversource-thesis-memo.pdf`. Neutral analytical
framing: an estimated fair value range, not investment advice.

## Run it

    python3 build_model.py   # eversource_model.xlsx (formula driven, Check figures tab)
    python3 checks.py        # independent reconciliation, ends with "All checks tie."
    python3 charts.py        # redraws the four SVG charts inside eversource.html
    node make_pdf.js         # prints memo/memo.html to Eversource-thesis-memo.pdf

`checks.py` and `charts.py` need LibreOffice (`soffice`) to recalculate the workbook; `checks.py`
also runs `explorer.js` (the page's fair value explorer) in Node and compares it with Python.

## Data (public)

Every input file in `data/` names its source on each row.

| File | What | Source |
|---|---|---|
| `filings_annual.csv`, `balance_2025.csv` | 2023 to 2025 income statement, cash flow, dividends; Dec 2024 and Dec 2025 balance sheet ($000) | Form 10-K for 2025, accession 0001628280-26-008461, XBRL viewer pages R3, R5, R8, R9: https://www.sec.gov/Archives/edgar/data/72741/000162828026008461/ |
| `segment_eps.csv` | Non-GAAP EPS by segment, FY2024, FY2025, 9M 2025, 9M 2026 | FY2025 and Q3 2026 earnings releases |
| `quarterly_2026.csv` | Q1 to Q3 2026 EPS | Q1 2026 call, Q2 2026 earnings report, Q3 2026 release |
| `guidance.csv` | 2026 guidance history (Feb, Mar, Nov 2026) | Earnings releases and Q2 2026 report |
| `capex_plan.csv` | Capital plan by segment, 2024A to 2030E | Q2 2026 earnings report (slides) |
| `rate_base.csv` | Rate base 2024, 2025, 2030 | Q4 2025 and Q2 2026 earnings materials |
| `peers.csv` | Peer prices (close 23 Oct 2026), 2026 guidance and growth targets | Q3 2026 releases (SEC 8-K exhibits); StockAnalysis price history pages |
| `market_inputs.csv` | Price, dividend, shares, rates, FERC and Connecticut figures | See the source column |

Peer price pages (StockAnalysis, retrieved 24 to 27 October 2026):
https://stockanalysis.com/stocks/es/history/, https://stockanalysis.com/stocks/ed/history/,
https://stockanalysis.com/stocks/peg/history/, https://stockanalysis.com/stocks/exc/history/,
https://stockanalysis.com/stocks/ppl/history/, https://stockanalysis.com/stocks/fe/history/

The build machine cannot reach sec.gov or price APIs directly, so figures were read from the
filings' XBRL viewer pages and the releases, then tested against accounting identities in
`checks.py` (all statements balance and rebuild to the dollar). No PitchBook or other licensed data.

## Definitions

* Free cash flow = cash from operations + investments in property, plant and equipment (negative).
* Run rate 2027 EPS = $4.66 x (1 + growth) + FERC ROE effect + Connecticut effect (full year).
* Relative value = peer median (P/E on 2027E / growth midpoint in points) x Eversource growth x run rate 2027 EPS.
* Dividend discount value: $3.15 growing at the EPS growth rate for five years, then Gordon growth,
  at a CAPM cost of equity (4.93% + Blume beta 0.75 x 5.0%).
* Fair value = 50% relative + 50% dividend discount, minus probability x after tax FERC refund per share.

## Refreshing prices

Change `price_2026_10_23` in `peers.csv` (one date for all six) and `price_now` in
`market_inputs.csv` (and the matching constants at the top of `explorer.js`), then rerun the four
commands. `checks.py` fails if the page calculator and the model drift apart.

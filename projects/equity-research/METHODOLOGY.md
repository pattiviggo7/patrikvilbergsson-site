# Methodology and sources: NextEra Energy and Duke Energy research

Independent student research by Patrik Vilbergsson. Research cutoff 19 December 2026; share prices are the close of
18 December 2026. Public information only. The format is an estimated fair value range for each company and a
comparison that says which stock the evidence favours and for which investor. There are no ratings and no price targets.
Not investment advice.

## 1. What every figure is

Every input and output carries one of four labels, in the CSVs, the workbooks and the reports.

| Label | Meaning | Examples |
|---|---|---|
| Reported | Taken from a filing or a market data page as published | 10-K and 10-Q figures, allowed ROEs in rate orders, closing prices, Treasury yields |
| Guidance | Stated by management as a target or range | NEE 2026 adjusted EPS $3.92 to $4.02, DUK 5% to 7% EPS growth to 2030 |
| Consensus | Sell side average estimates | **Not used.** No consensus feed is available from public sources; peers are valued on their own guidance |
| Assumption | My judgement, stated with a reason and a range | Allowed ROE earned, capex delivery, cost of equity premium, exit P/E |

Two further rules: fiscal 2026 is a guidance year and is never treated as reported, and figures from the Dominion
merger proxy (DEFM14A) are labelled "Management forecast", which is guidance prepared for the merger vote.

## 2. Data

* **Historical database** (`shared/`): five fiscal years (FY2021 to FY2025) plus 9M 2025 and 9M 2026 for NEE, DUK and nine
  peers, parsed from the XBRL instance documents of each 10-K and 10-Q on SEC EDGAR, cross checked against SEC company facts.
* **Company disclosures** (`shared/data/company_disclosures.csv`): adjusted EPS, guidance and deal terms from earnings releases
  (Form 8-K, Exhibit 99), each row with its accession number.
* **Regulation** (`comparison/data/regulatory.csv`): allowed ROEs, equity ratios, rate plans, ratings and Dominion approval
  dates, each with its filing and accession number.
* **Market**: closing prices from StockAnalysis (18 Dec 2026), U.S. Treasury par yields, Damodaran industry betas and
  implied equity risk premium.
* No PitchBook, Bloomberg, FactSet or broker data is used anywhere in the project.

## 3. Forecast method (2026 to 2030)

* **NextEra**: FPL earnings = net plant x equity share x earned ROE, with the capital plan from the merger proxy; NEER = the
  management forecast x a delivery factor (bear, base, bull); corporate costs and interest from the funding plan.
* **Duke**: utility earnings = net plant x equity share x earned ROE across six utilities, with the published $103 billion
  plan split by year (the split is an assumption: only the total is published); gas and Brookfield's 19.7% share of
  Duke Energy Florida modelled separately.
* **Funding**: operating cash flow less capex and dividends is funded by equity (units, ATM, recycling) and new debt as the
  balancing item. New debt costs the Treasury yield plus a spread; the bear case adds 0.75 point.
* **Dominion** (NEE only): kept separate. Standalone is the base; the pro forma view applies the merger terms (0.8138 NEE
  shares per Dominion share, about $0.41 cash, bill credits, costs) from the first full year after closing and is
  probability weighted at 80% in the base case. The combination is never treated as completed.

## 4. Valuation

* **Cost of equity** = 10 year Treasury (4.98%) + beta 0.65 (Damodaran power industry beta 0.48, Blume adjusted)
  x implied equity risk premium 4.62% + a company premium (NEE +0.5 point for NEER development and merchant exposure;
  DUK none). Both companies use the same formula.
* **Methods weighted into fair value**: three stage dividend discount model 30%, forward P/E on 2027E EPS 40%, sum of the
  parts 30% (segment P/E multiples). **Cross checks, not weighted**: FCFE DCF, justified price to book, EV/EBITDA.
* **Range**: the lowest and highest of the three weighted methods in the base case; bear and bull cases are shown beside it.
* **Comparison**: each company's gap between fair value and price, the same 33 metrics in all three cases, all nine pairs
  of cases, common definition shocks (the debt cost shock is applied the same way to both), and break-evens (the price,
  P/E or cost of equity at which the two are level).

## 5. Reconciliation

`python3 checks.py` must end with "N of N checks pass". It:

* ties the database to SEC company facts and rebuilds derived lines;
* recalculates each Excel model in LibreOffice in all three cases and compares it line by line with the Python engine;
* recomputes the comparison workbook from both company workbooks, and tests that each finding holds in other cases;
* extracts every number printed in the reports, one page summaries and decks and fails on any figure that is not a model
  output or a figure registered with its source;
* recomputes every cell of the dashboard data with the engines and runs the dashboard JavaScript in Node.

## 6. Limitations

* No consensus estimates: where an analyst would compare to consensus, this work compares to company guidance.
* Duke's capex split by year and NEER's delivery factor are assumptions; both are flexed in the cases.
* Allowed ROE and earned ROE differ; the earned ROE is an assumption inside the allowed range.
* Prices are one day's close. A 6.6% relative price move between the two stocks erases Duke's lead in the base case.
* Dominion approvals (Virginia, South Carolina, North Carolina, FERC, NRC) were pending at the cutoff.

## 7. Rebuild

    python3 shared/build_database.py && python3 shared/build_workbook.py
    python3 nextera/build_model.py && python3 duke/build_model.py
    python3 comparison/compare.py && python3 comparison/build_workbook.py
    python3 shared/charts.py
    python3 reports/build_nextera.py && python3 reports/build_duke.py && python3 reports/build_comparison.py && python3 reports/build_summaries.py
    reports/build_decks.sh        # needs pptxgenjs: npm install --prefix /tmp/deckbuild pptxgenjs
    python3 dashboards/build_data.py
    python3 checks.py

## 8. Sources (APA 7th edition)

* Damodaran, A. (2026a). Betas by sector (US) [Data set]. NYU Stern School of Business. https://pages.stern.nyu.edu/~adamodar/New_Home_Page/datafile/Betas.html
* Damodaran, A. (2026b). Implied equity risk premium, December 1, 2026 [Data set]. NYU Stern School of Business. https://pages.stern.nyu.edu/~adamodar/New_Home_Page/home.htm
* Dominion Energy, Inc., & NextEra Energy, Inc. (2026). Joint proxy statement/prospectus (Form DEFM14A, accession 0001104659-26-087585). U.S. Securities and Exchange Commission. https://www.sec.gov/
* Duke Energy Corporation. (2026a). Annual report on Form 10-K for the fiscal year ended December 31, 2025 (accession 0001326160-26-000014). U.S. Securities and Exchange Commission. https://www.sec.gov/
* Duke Energy Corporation. (2026b). Quarterly report on Form 10-Q for the quarter ended September 30, 2026 (accession 0001326160-26-000051). U.S. Securities and Exchange Commission. https://www.sec.gov/
* Duke Energy Corporation. (2026c). Duke Energy reports third quarter 2026 financial results (Form 8-K, Exhibit 99.1, accession 0001326160-26-000048). U.S. Securities and Exchange Commission. https://www.sec.gov/
* Duke Energy Corporation. (2026d). Fourth quarter 2025 financial results (Form 8-K, Exhibit 99.1, accession 0001326160-26-000007). U.S. Securities and Exchange Commission. https://www.sec.gov/
* Duke Energy Corporation. (2026e). Current report on Form 8-K: North Carolina Utilities Commission orders (accession 0001104659-26-128747). U.S. Securities and Exchange Commission. https://www.sec.gov/Archives/edgar/data/1326160/000110465926128747/tm2629986d1_8k.htm
* Duke Energy Corporation. (2026f). Current report on Form 8-K: Senior notes offering (accession 0001104659-26-130154). U.S. Securities and Exchange Commission. https://www.sec.gov/
* Duke Energy Corporation. (2026g). Current report on Form 8-K: Duke Energy Indiana rate filing (accession 0001104659-26-132820). U.S. Securities and Exchange Commission. https://www.sec.gov/
* Florida Power & Light Company. (2026). First mortgage bonds offering (Form 8-K filed by NextEra Energy, accession 0000753308-26-000092). U.S. Securities and Exchange Commission. https://www.sec.gov/
* NextEra Energy, Inc. (2026a). Annual report on Form 10-K for the fiscal year ended December 31, 2025 (accession 0000753308-26-000015). U.S. Securities and Exchange Commission. https://www.sec.gov/
* NextEra Energy, Inc. (2026b). Quarterly report on Form 10-Q for the quarter ended September 30, 2026 (accession 0000753308-26-000081). U.S. Securities and Exchange Commission. https://www.sec.gov/
* NextEra Energy, Inc. (2026c). NextEra Energy reports third-quarter 2026 financial results (Form 8-K, Exhibit 99, accession 0000753308-26-000077). U.S. Securities and Exchange Commission. https://www.sec.gov/
* NextEra Energy, Inc. (2026d). Fourth-quarter and full-year 2025 financial results (Form 8-K, Exhibit 99, accession 0000753308-26-000007). U.S. Securities and Exchange Commission. https://www.sec.gov/
* NextEra Energy, Inc. (2026e). Rule 425 communication: Regulatory update on the proposed combination with Dominion Energy (accession 0001104659-26-138570). U.S. Securities and Exchange Commission. https://www.sec.gov/Archives/edgar/data/753308/000110465926138570/tm2627455d17_425.htm
* StockAnalysis. (2026). Historical stock prices, close of December 18, 2026. https://stockanalysis.com/
* U.S. Department of the Treasury. (2026). Daily Treasury par yield curve rates, December 18, 2026 [Data set]. https://home.treasury.gov/
* Peer earnings releases (Form 8-K, Exhibit 99.1), Q3 2026: American Electric Power (0000004904-26-000069), Constellation Energy (0001868275-26-000116), Dominion Energy (0001193125-26-439883), Duke Energy (0001326160-26-000048), Entergy (0000065984-26-000322), Eversource Energy (0001104659-26-122703), NextEra Energy (0000753308-26-000077), Southern Company (0000092122-26-000071), Xcel Energy (0000072903-26-000178).

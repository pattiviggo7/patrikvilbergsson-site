# Wide test, 10 December 2026

`sweep.js` run against the preview deployment on 120 US listed companies across every sector (tech, banks, insurers, pharma, energy, consumer, industrials, utilities, REITs, plus two foreign filers). It reads `/api/financials` only, so no model calls.

## Rounds

| Round | Clean | What it found | Fix |
|---|---|---|---|
| 1 | 78 of 120 | Seven big banks and asset managers (JPMorgan, Bank of America, Wells Fargo, Citigroup, Goldman Sachs, Morgan Stanley, BlackRock) returned "no 10-K": they file thousands of prospectus supplements a year, so the 10-K sat beyond the 400 filings the function kept. | Keep every annual report form from the full list (test added). |
| 1 | | 16 companies (Lilly, Pfizer, Merck, Chevron, IBM, Deere, GE, insurers, REITs) have no operating income line. | Pre-tax margin shown instead, under its own name, with the reason (test added). |
| 1 | | Verizon, Lilly and Dominion tag capex with less common tags. | Three more capex tags (test added). |
| 2 | 104 of 120 | Equinix debt missing: it tags senior notes and loans by current and non-current part. | New debt instrument tags (test added). |
| 3 | 105 of 120 | Remaining items below are honest gaps, each explained on the page. | |

## Remaining flags (all shown on the page with a reason)

* Capex not tagged with a standard label, so no free cash flow: Airbnb, ConocoPhillips, NextEra; and the insurers AIG, Chubb, Cigna, MetLife, Prudential, Travelers.
* Welltower reports neither operating nor pre-tax income with a standard tag (net margin is shown).
* Nvidia: short-term investments moved to a custom tag; the page warns that net debt is overstated.
* BlackRock and Shopify: four years of history (new SEC registration, and a recent switch to 10-K filing).
* Exxon Mobil: the ticker now maps to a new holding company that has not filed a 10-K yet; the page says so.
* TSMC: files a 20-F, not covered.

## Spot checks

Bank results look right against the companies' reported figures: JPMorgan ROE 16.1%, Bank of America 10.2%, Citigroup 6.8%, Morgan Stanley 15.6%. Apple's history (FY2022 $394.3B, FY2023 $383.3B) matches its 10-Ks.

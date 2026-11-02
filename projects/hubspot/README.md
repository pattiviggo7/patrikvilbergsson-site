# HubSpot: Growing on New Customers, Breaking Even on Stock Pay

Company deep dive on public SEC data, built in Tableau Public. Page: `hubspot.html`.

## Run it

    python3 build.py         # data/annual.csv, data/half_year.csv, extracts/*.csv
    python3 build_model.py   # hubspot_model.xlsx (formula driven, Check figures tab)
    python3 checks.py        # independent reconciliation, ends with "All checks tie."
    python3 build_twb.py     # tableau/hubspot.twbx (needs tableauhyperapi)

Recalculate the Excel file (open it in Excel, or LibreOffice headless) after `checks.py`
writes the Python values into the Check figures tab.

## Data (public)

* `data/raw_xbrl_facts.csv`: 270 facts for HubSpot, Inc. (CIK 1404655) from
  https://data.sec.gov/api/xbrl/companyfacts/CIK0001404655.json, retrieved 1 November 2026.
  Annual periods, year end balances, and the 2025 and 2026 quarters. Latest filed value kept.
  Retrieved in a browser, because the build machine cannot reach sec.gov; the API is open
  and needs no key.
* `data/kpi_10k.csv`: Customers, Average Subscription Revenue per Customer and the retention
  rate, from the Key Business Metrics table of these Form 10-K filings:

| Fiscal year of 10-K | Years used | Link |
|---|---|---|
| 2018 | 2017 | https://www.sec.gov/Archives/edgar/data/1404655/000156459019002699/hubs-10k_20181231.htm |
| 2020 | 2018 | https://www.sec.gov/Archives/edgar/data/1404655/000156459021006083/hubs-10k_20201231.htm |
| 2021 | 2019 | https://www.sec.gov/Archives/edgar/data/1404655/000095017022001221/hubs-20211231.htm |
| 2022 | 2020 | https://www.sec.gov/Archives/edgar/data/1404655/000095017023003077/hubs-20221231.htm |
| 2023 | 2021 | https://www.sec.gov/Archives/edgar/data/1404655/000095017024015277/hubs-20231231.htm |
| 2024 | 2022 | https://www.sec.gov/Archives/edgar/data/1404655/000095017025018873/hubs-20241231.htm |
| 2025 | 2023 to 2025 | https://www.sec.gov/Archives/edgar/data/1404655/000119312526046646/hubs-20251231.htm |

The customer definition changed in the fiscal 2021 10-K (business entities only). 2019 and
later are on the new basis; 2017 and 2018 are on the old "Total Customers" basis.

## Definitions

* Free cash flow = cash from operations - purchases of property and equipment - capitalised software.
* Free cash flow after stock pay = free cash flow - stock based compensation (cash flow statement).
* Rule of 40 = revenue growth + free cash flow margin (Feld, 2015).

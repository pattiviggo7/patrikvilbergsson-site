# Build spec: Massachusetts Private Capital in SEC Form D Filings (Power BI)

Goal: one report page that answers "how much private capital do Massachusetts life sciences, technology and energy companies raise, and is the post 2021 slowdown over?"

## As built (1 November 2026)

Built in the Power BI service in Chrome: report "Massachusetts Private Capital, SEC Form D" on semantic model "Massachusetts Form D Offerings" in My workspace. The model reads `ma_form_d_model.xlsx` from OneDrive (Website/ma-form-d). Measures and relationships were added as a TMDL script; `dim_date[year]`, `month`, `in_jan_to_sep` and `dim_industry[group_order]` are set to Don't summarize, `month_name` sorts by `month` and `industry_group` by `group_order`. Verified with a DAX query against `checks.py`: every figure ties.

Layout (1280 x 720): title and source line; one card with four KPIs and an industry group slicer; stacked column of capital by year; clustered column of January to September capital; $100M+ offerings by year; line of new offerings; table of largest issuers sorted by capital (total 50,455.7).

## Model

1. Get data from `ma_form_d_model.xlsx`: tables `fact_offerings`, `dim_issuer`, `dim_industry`, `dim_date` (leave out the Check figures sheet and the helper columns `industry_group`, `year`, `month` in `fact_offerings` if you like; the measures do not use them).
2. Relationships, all one to many, single direction:
   * `dim_issuer[cik]` 1 to many `fact_offerings[cik]`
   * `dim_industry[industry]` 1 to many `fact_offerings[industry]`
   * `dim_date[date]` 1 to many `fact_offerings[first_filed_date]`
3. Mark `dim_date` as the date table. Sort `dim_industry[industry_group]` by `group_order` and `dim_date[month_name]` by `month`.
4. Add every measure in `measures.dax` to `fact_offerings`. Formats: $M measures `#,##0.0`, percentages `0%`.

## Palette

Life sciences `#3f6c9b` (site blue), Technology `#c9a227` (site gold), Energy and climate `#8a99a8` (grey, context only).

## Page: "Massachusetts private capital, SEC Form D, 2019 to Sep 2026"

| # | Visual | Fields | Notes | Expected with no slicers |
|---|--------|--------|-------|--------------------------|
| 1 | Card | Capital Raised ($M) | title "Capital raised, excl. acquisitions ($M)" | 50,455.7 |
| 2 | Card | Offerings | | 3,205 |
| 3 | Card | Median Offering ($M) | | 3.8 (all groups) |
| 4 | Card | Business Combinations Excluded ($M) | title "Acquisition filings left out ($M)" | 5,945.1 |
| 5 | Stacked column | X `dim_date[year]`, Y Capital Raised ($M), legend `industry_group` | title "Capital raised by year: the 2021 peak has not come back"; subtitle "2026 is January to September" | 2021: 12,617.7; 2025: 4,251.6 |
| 6 | Clustered column | X `dim_date[year]`, Y Capital Jan to Sep ($M), legend `industry_group`, filter `industry_group` is Life sciences or Technology | title "January to September only: tech passed life sciences in 2026" | 2026: Tech 2,060.0, Life sciences 1,830.1 |
| 7 | Column | X `dim_date[year]`, Y Offerings $100M+, filter Technology | title "Technology offerings of $100M or more" | 2026: 7, 2021: 6 |
| 8 | Line | X `dim_date[year]`, Y Offerings, legend `industry_group` | title "Number of new offerings" | 2021: 498, 2025: 344 in total |
| 9 | Table | `issuer_name`, `industry_group`, `first_filed_date`, Capital Raised ($M) | top 15 by capital, title "Largest offerings in the selection" | |
| 10 | Slicers | `industry_group` (buttons), `dim_date[year]` (between) | top right | |

Footer text box: "Source: U.S. Securities and Exchange Commission, Form D data sets, 2019 Q1 to 2026 Q3. Massachusetts operating companies in life sciences, technology and energy. Business combinations excluded. Built by Patrik Vilbergsson."

## Checks before publishing

Compare the cards and the tooltips above with `ma_form_d_model.xlsx`, Check figures tab, and with `python3 checks.py`.

## Publish

Patrik signs in to Power BI, then File, Embed report, Publish to web (public). Send the iframe link back; Claude puts it in `ma-form-d.html` in place of the placeholder.

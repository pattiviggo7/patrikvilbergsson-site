# Build spec: How Long Until the Money Comes Back? (Power BI)

Goal: one report page that lets a fund or LP answer in 10 seconds: **what share of venture backed companies actually exit within 7 years of the first round?** Answer at the top: 19%, not the 63% an exited only list suggests.

Expected values below are with no slicers and come from `checks.py` (fictional data, seed 20261115, snapshot 30 September 2026). Check every card against them before publishing.

## As built (15 November 2026)

Built in the Power BI service in Chrome: report "How Long Until the Money Comes Back" on semantic model "Boston Venture Time to Exit Model" in My workspace. The model reads `Boston Venture Time to Exit.xlsx` from OneDrive (Website folder). Measures, the fact_round to dim_company relationship and the column properties were added as TMDL scripts; Power BI autodetected the other relationships (dim_company to fact_outcome is one to one, both directions). Verified with DAX queries: every card, the cohort values and the counts tie to `checks.py`. Published with Publish to web on 15 November 2026.

Differences from the plan below: visual 8 has no extra tooltips (the web editor would not drop fields into the Tooltips well), and three card labels show the measure names.

## Model

1. Get data: Text/CSV, every file in `data/model/` except `expected_cumulative_incidence.csv` (or load the same tables from `time_to_exit_model.xlsx`, leaving out the Check figures sheet).
2. Relationships, all one to many, single direction:
   * `dim_company[company_id]` to `fact_outcome[company_id]`
   * `dim_company[company_id]` to `fact_round[company_id]`
   * `dim_investor[investor_id]` to `fact_round[investor_id]`
   * `dim_stage[stage]` to `fact_round[stage]`
   * `dim_band[raised_band]` to `fact_outcome[raised_band]`
   * `dim_quarter`: **no relationship**. Delete any relationship Power BI autodetects on it.
3. Sort `dim_band[raised_band]` by `band_order`, `dim_stage[stage]` by `stage_order`. Set `dim_quarter[quarter]`, `years`, `band_order`, `duration_q`, `is_exit`, `is_event`, `value_disclosed` to Don't summarize.
4. Add every measure in `measures.dax` to `fact_outcome`. Formats: probabilities and shares `0%`, years `0.0`, multiples `0.0"x"`, $M `#,##0.0`.
5. Turn off Auto date/time (the model has no date table and does not need one).

## Palette

Exit `#3f6c9b` (site blue), Shut down `#b5543c` (muted red), Still private `#8a99a8` (grey), exited only view `#c9a227` (site gold). Cohorts: 2009 to 2012 `#1f3b5c`, 2013 to 2016 `#3f6c9b`, 2017 to 2021 `#c9a227`.

## Page: "How long until the money comes back? Boston venture companies, first funded 2009 to 2021"

Canvas 1280 x 720. Subtitle text box: "Fictional dataset: 900 companies, 1,821 rounds, followed to 30 Sep 2026. Survival estimates count still private companies until the date they were last observed."

| # | Visual | Fields | Title (states the finding) | Expected, no slicers |
|---|--------|--------|----------------------------|----------------------|
| 1 | Card | Exit Probability 7 Years | "Exited within 7 years, all companies" | 19% |
| 2 | Card | Exits Within 7 Years (Exited Only) | "Exited within 7 years, exited companies only" | 63% |
| 3 | Card | Still Private 10 Years | "Still private after 10 years" | 27% |
| 4 | Card | Shutdown Probability 10 Years | "Shut down within 10 years" | 42% |
| 5 | Line chart | X: `dim_quarter[years]` (continuous, filter quarter <= 48). Y: Exit Probability and Exits Completed by Quarter (Exited Only) | "A list of past exits says most companies sell by year 7. Counting every company, 1 in 5 does" | at 7 years: 19% and 63%; at 10 years: 31% and 89% |
| 6 | 100% stacked area | X: `dim_quarter[years]` (quarter <= 48). Y: Exit Probability, Shutdown Probability, Still Private Share | "After 10 years more companies have shut down (42%) than exited (31%), and 27% are still private" | at 10 years: 31% / 42% / 27% |
| 7 | Line chart | X: `dim_quarter[years]` (quarter <= 28). Y: Exit Probability. Legend: `dim_company[cohort]` | "Companies first funded 2017 to 2021 exited half as often in their first five years as the 2009 to 2012 cohort" | at 5 years: 12% / 10% / 6% |
| 8 | Clustered bar | Y: `dim_band[raised_band]` (sorted by band_order). X: Confirmed 3x Exits Share. Tooltips: Median Capital Multiple (Disclosed), Undisclosed Share, Exits | "Companies that raised less sell for more per dollar, but half of the smallest exits never disclose a price" | see table below |
| 9 | Slicer | `dim_company[sector]` (tile, single select off) | | |

Visual 8 expected values:

| Raised band | Exits | Disclosed | Median multiple (disclosed) | Confirmed 3x share | Undisclosed share |
|---|---|---|---|---|---|
| Under $10M | 68 | 24 | 8.0x | 32% | 65% |
| $10M to $25M | 67 | 45 | 3.6x | 37% | 33% |
| $25M to $50M | 59 | 48 | 2.3x | 32% | 19% |
| $50M to $100M | 31 | 27 | 2.2x | 29% | 13% |
| $100M or more | 30 | 29 | 1.6x | 20% | 3% |

Annotations:
* Visual 5: a vertical line at 7 years (Analytics pane, X axis constant line), label "7 years".
* Visual 5 and 6: stop the axis at 12 years. After 12 years fewer than 63 companies are still at risk, so the curve gets noisy.
* Visual 8: a footnote text box: "Bars count only disclosed exits at 3x or more over all exits, so they hold whatever the undisclosed exits sold for."

Every chart earns its place:
* 5 answers the 10 second question and shows why exited only statistics mislead.
* 6 shows where the rest of the companies went (shutdown as a competing risk, not ignored).
* 7 shows the 2022 to 2024 exit slowdown hitting the youngest cohort.
* 8 is the capital efficiency question, with the disclosure caveat built into the measure.

## Tooltips and interactions

* Visuals 5 to 7: add At Risk to the tooltip so the viewer can see how many companies sit behind each point.
* Sector slicer filters every visual. Smallest sector (Consumer) has about 100 companies; the cohort chart filtered to one sector gets thin, which At Risk in the tooltip makes visible.

## Publish

1. Save as `time-to-exit.pbix` outside the repo (or in `projects/time-to-exit/` if under 10 MB).
2. Publish to My workspace, then File > Embed report > Publish to web (public). This is public: the data is fictional, so that is fine.
3. Send Claude the embed link (`https://app.powerbi.com/view?r=...`). It replaces the placeholder on `time-to-exit.html`.

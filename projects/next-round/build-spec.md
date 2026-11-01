# Build spec: Is It Harder to Raise the Next Round? (Tableau Public)

Goal: one dashboard that answers "has it become harder for venture backed companies to raise their next round, and where in the funnel is the squeeze?" Build time target: about 90 minutes.

## Quick path: open the ready workbook

`tableau/next-round.twbx` contains all six sheets below, the dashboard (size Automatic), the calculated fields and the data as Hyper extracts. `build_twb.py` generates the starting workbook; the committed file is that workbook opened, finished and saved in Tableau Public 2026.2 on 1 November 2026:

* Sector and HQ region filters apply to all worksheets using `stage_cohorts`.
* KPI tiles show the rate, the cohort size and the era as one label; the tile title is hidden on the dashboard so the numbers fit.
* Vintages 2025 and 2026 (no 24 month history yet) are filtered out of sheet 3.
* Checked with all filters cleared: KPI row 41%, 44%, 22% (545, 290 and 295 Seed companies).

To publish: open the file in Tableau Public, File, Save to Tableau Public As, workbook name "Is It Harder to Raise the Next Round". Send the link back.

If Tableau will not open the file, or asks where the data is, point it at the CSVs in `extracts/` or use the manual build below.

## Manual build: before you start

1. In this folder run `python3 generate.py && python3 build_db.py && python3 checks.py`. The last line must read "All checks tie."
2. In Tableau Public, connect to `extracts/stage_cohorts.csv`, then add `seed_curve.csv`, `months_between_rounds.csv`, `months_by_period.csv` and `capital_by_year.csv` as separate data sources (no joins or relationships needed; each sheet uses one source).
3. Create the calculated fields in `calculated-fields.md`.
4. Dashboard size: **Automatic** (so the embed works on phones). Layout: one vertical container.

## Palette and format

* Eras: Pre boom `#3f6c9b` (site blue), Boom `#c9a227` (site gold), Reset `#b5524a` (muted red). Use the same three colours on every sheet.
* Font: Tableau Book. Percentages with 0 decimals, months with 1 decimal, dollars as $#,##0M.
* Every tooltip shows the cohort size or round count, so viewers can judge the sample.

## Sheets

### 1. KPI tiles: "Seed to Series A within 24 months"
* Source: `stage_cohorts.csv`.
* Three text tiles side by side: **Seed Rate: Pre Boom**, **Seed Rate: Boom**, **Seed Rate: Reset**.
* Large number, era name underneath, and a small caption "of N Seed companies" using the matching cohort size.
* Expected: 41%, 44%, 22%.

### 2. Line chart: "How fast Seed companies reach Series A"
* Source: `seed_curve.csv`.
* Columns: `months_since_seed` (continuous, 0 to 48). Rows: `cumulative_share` (SUM). Colour: `era`.
* Reference lines: vertical lines at 12, 24 and 36 months, labelled.
* Tooltip: era, month, cumulative share, companies at risk.
* Caption under the chart: "Each point counts only companies with at least that many months of history, so the Reset line stops early and gets thinner."
* Expected at 24 months: 40.7%, 43.8%, 22.0%. At 36 months: 61.1%, 52.4%, 37.0%.

### 3. Bar chart: "Seed to Series A within 24 months, by Seed vintage"
* Source: `stage_cohorts.csv`, filter `stage_id` = 1 and `observed_24m` = 1.
* Columns: `vintage` (discrete, 2014 to 2024). Rows: **Graduation Rate 24m**. Colour: `era`.
* Label: rate on top of each bar. Tooltip adds **Observed Cohort**.
* Reference line: average of the Pre boom vintages, dashed, labelled "Pre boom average".
* Note under the chart: "2024 covers Seed rounds from January to September 2024 only, the latest with 24 months of history."

### 4. Grouped bar: "Where the squeeze is: 24 month graduation by stage"
* Source: `stage_cohorts.csv`, filter `observed_24m` = 1.
* Columns: **Transition** (sorted by `stage_id`), then `era` (sorted by **Era Order**). Rows: **Graduation Rate 24m**. Colour: `era`.
* Tooltip: rate, **Observed Cohort**, **Rate vs Pre Boom**, **Sample Flag**.
* Expected: Seed 41/44/22, A 48/47/36, B 49/42/37, C 45/37/34 (percent).

### 5. Line chart: "Median months between rounds"
* Source: `months_between_rounds.csv`, filter **Reliable Year** = True.
* Columns: `round_year`. Rows: `median_months`. Colour: `transition` (four lines, use greys with Seed to Series A in site blue so it stands out).
* Tooltip: transition, year, median months, rounds.
* Side table (optional, from `months_by_period.csv`): Seed to Series A median of 16.9 months for rounds raised 2016 to 2021, 13.7 for 2022 to 2023, 25.1 for 2024 to 2026.

### 6. Context bar: "Capital raised by year and stage"
* Source: `capital_by_year.csv`.
* Columns: `round_year`. Rows: SUM(`capital_usd_m`). Colour: `stage_name` sorted by `stage_order` (sequential blues).
* Keep it small at the bottom. Expected peak: 2021 at $11,733.0M across 419 rounds. Total $53,798.5M.

## Filters and actions

* Filters on `stage_cohorts.csv`: `sector` and `hq_region`, multiple values dropdown, shown at the top, applied to sheets 1, 3 and 4. Add both to context so **Rate vs Pre Boom** respects them.
* Highlight action: hovering an era on sheet 2 or 4 highlights that era across sheets 2, 3 and 4.

## Titles and text

* Dashboard title: "Is It Harder to Raise the Next Round?"
* Subtitle: "Seed companies from 2022 onward reached Series A within two years about half as often as earlier cohorts. Fictional dataset of 1,235 companies, modelled in SQL."
* Footer: "Fictional data generated with a fixed seed. Snapshot 30 September 2026. Built by Patrik Vilbergsson."

## Publish

* Tableau Public workbook name: "Is It Harder to Raise the Next Round".
* Before publishing, tick off the expected values above with all filters cleared.
* Share the embed code (Share, Copy Embed Code) or the view URL back to Claude.

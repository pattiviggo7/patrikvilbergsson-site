# Tableau calculated fields: Is It Harder to Raise the Next Round?

Data sources (all in `extracts/`, written by `build_db.py` from the SQL layer):

| Source | Grain | Used for |
|---|---|---|
| `stage_cohorts.csv` | one row per company per stage reached (Seed to Series C) | graduation bars, KPI tiles, sector and region filters |
| `seed_curve.csv` | one row per era per month since Seed (0 to 48) | Seed to Series A curve |
| `months_between_rounds.csv` | one row per transition per year the later round was raised | wait between rounds line |
| `months_by_period.csv` | one row per transition per period | wait between rounds tile and table |
| `capital_by_year.csv` | one row per year per stage | context bar |

Set `observed_24m`, `graduated_24m`, `stage_id` and `vintage` to Dimension or Measure as noted below. Turn off "Aggregate Measures" nowhere; every field below is written to be used aggregated.

## On `stage_cohorts.csv`

**Transition** (string, dimension). Readable label for the stage a company is leaving.
```
CASE [stage_id]
  WHEN 1 THEN "Seed to Series A"
  WHEN 2 THEN "Series A to Series B"
  WHEN 3 THEN "Series B to Series C"
  WHEN 4 THEN "Series C to Series D+"
END
```

**Observed Cohort** (number, measure). Companies that have had at least 24 months since reaching the stage. This is the denominator; recent companies are left out instead of counted as failures.
```
SUM([observed_24m])
```

**Graduated in 24 Months** (number, measure). Observed companies that raised the next stage within 24 months.
```
SUM(IF [observed_24m] = 1 THEN [graduated_24m] END)
```

**Graduation Rate 24m** (number, percentage, 0 decimals). The headline measure.
```
[Graduated in 24 Months] / [Observed Cohort]
```

**Sample Flag** (string). Marks any mark built on fewer than 10 companies, shown in tooltips and as a lighter colour.
```
IF [Observed Cohort] < 10 THEN "Small sample (n < 10)" ELSE "OK" END
```

**Era Order** (number, dimension). Sort key so eras read left to right in time.
```
CASE [era]
  WHEN "Pre boom (2014 to 2019)" THEN 1
  WHEN "Boom (2020 to 2021)" THEN 2
  WHEN "Reset (2022 onward)" THEN 3
END
```

**Rate vs Pre Boom** (number, percentage points). Difference from the Pre boom rate for the same transition. Uses FIXED so it ignores the era on the view but respects the Sector and Region filters (add both filters to context).
```
[Graduation Rate 24m]
- {FIXED [stage_id] : SUM(IF [era] = "Pre boom (2014 to 2019)" AND [observed_24m] = 1 THEN [graduated_24m] END)
                    / SUM(IF [era] = "Pre boom (2014 to 2019)" THEN [observed_24m] END)}
```

**Seed Rate: Pre Boom**, **Seed Rate: Boom**, **Seed Rate: Reset** (number, percentage). One per KPI tile.
```
SUM(IF [stage_id] = 1 AND [era] = "Pre boom (2014 to 2019)" AND [observed_24m] = 1 THEN [graduated_24m] END)
/ SUM(IF [stage_id] = 1 AND [era] = "Pre boom (2014 to 2019)" THEN [observed_24m] END)
```
(Repeat with `"Boom (2020 to 2021)"` and `"Reset (2022 onward)"`.)

## On `seed_curve.csv`

No calculated fields needed: `cumulative_share` is already a share. Format as percentage, 0 decimals. Use `companies_at_risk` in the tooltip so viewers can see the curve thinning out at long horizons.

## On `months_between_rounds.csv`

**Reliable Year** (boolean, filter to True). Hides years built on fewer than 10 rounds and the first two years, which only contain unusually quick follow ons because the data starts in 2014.
```
[sample_flag] <> "Small sample" AND [round_year] >= 2016
```

## Expected values (from `checks.py`, all filters cleared)

| Measure | Pre boom | Boom | Reset |
|---|---|---|---|
| Seed to Series A in 24 months | 40.7% (545) | 43.8% (290) | 22.0% (295) |
| Series A to Series B in 24 months | 48.1% (239) | 46.5% (187) | 35.6% (146) |
| Series B to Series C in 24 months | 48.9% (88) | 41.7% (127) | 37.4% (91) |
| Series C to Series D+ in 24 months | 45.5% (22) | 37.3% (59) | 34.3% (70) |

Numbers in brackets are observed cohort sizes.

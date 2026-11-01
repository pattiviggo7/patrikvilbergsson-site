"""Independent reconciliation of every headline number for the "next round" project.

Recomputes the figures with pandas straight from data/*.csv (no SQL), prints them,
and compares them with the SQL extracts in extracts/ that feed Tableau.
Exits with an error if anything fails to tie.

    python3 generate.py && python3 build_db.py && python3 checks.py
"""
from pathlib import Path
import sys
import pandas as pd

HERE = Path(__file__).resolve().parent
SNAPSHOT = pd.Timestamp("2026-09-30")
fails = []


def check(label, ours, theirs, tol=0.0):
    ok = abs(float(ours) - float(theirs)) <= tol
    if not ok:
        fails.append(label)
    print(f"{'OK  ' if ok else 'FAIL'} {label:<58} python={ours:<12} sql={theirs}")


def era(y):
    return ("Pre boom (2014 to 2019)" if y <= 2019 else
            "Boom (2020 to 2021)" if y <= 2021 else "Reset (2022 onward)")


def add_months(d, m):
    # Same convention as SQLite date(d, '+m months'): overflow days roll into the next month.
    base = (d.dt.to_period("M") + m).dt.to_timestamp()
    return base + pd.to_timedelta(d.dt.day - 1, unit="D")


companies = pd.read_csv(HERE / "data/companies.csv")
investors = pd.read_csv(HERE / "data/investors.csv")
rounds = pd.read_csv(HERE / "data/rounds.csv", parse_dates=["round_date"])
equity = rounds[rounds.deal_type == "Equity"].copy()
equity["stage_id"] = equity["stage_id"].astype(int)
x = {k: pd.read_csv(HERE / f"extracts/{k}.csv") for k in
     ["headline_figures", "graduation_by_era", "graduation_by_vintage", "seed_curve",
      "months_by_period", "capital_by_year"]}
head = x["headline_figures"].set_index("metric")["value"]

print("== Dataset totals")
check("Companies", len(companies), head["companies"])
check("Lead investors", len(investors), head["investors"])
check("Equity rounds", len(equity), head["equity_rounds"])
check("Acquisitions", int((rounds.deal_type == "Acquisition").sum()), head["acquisitions"])
check("Equity capital raised ($M)", round(equity.amount_usd_m.sum(), 1), head["equity_capital_usd_m"], 0.05)
check("Capital by year extract sums to total ($M)", round(equity.amount_usd_m.sum(), 1),
      round(x["capital_by_year"].capital_usd_m.sum(), 1), 0.5)

# First date each company reached each stage.
firsts = equity.groupby(["company_id", "stage_id"]).round_date.min().unstack()
cohorts = []
for s in [1, 2, 3, 4]:
    d = firsts[firsts[s].notna()][[s]].rename(columns={s: "reached"})
    d["next"] = firsts.loc[d.index, s + 1] if s + 1 in firsts else pd.NaT
    d["stage_id"] = s
    cohorts.append(d)
cohorts = pd.concat(cohorts)
cohorts["vintage"] = cohorts.reached.dt.year
cohorts["era"] = cohorts.vintage.map(era)
cohorts["deadline"] = add_months(cohorts.reached, 24)
cohorts["observed"] = cohorts.deadline <= SNAPSHOT
cohorts["grad24"] = cohorts.next.notna() & (cohorts.next <= cohorts.deadline)
obs = cohorts[cohorts.observed]
check("Seed companies with 24 months of history", int(obs[obs.stage_id == 1].shape[0]),
      head["seed_companies_observed_24m"])

print("\n== 24 month graduation rate by stage and era (headline finding)")
ge = x["graduation_by_era"].set_index(["stage_id", "era"])
for (s, e), g in obs.groupby(["stage_id", "era"]):
    check(f"Stage {s} {e}: cohort size", len(g), ge.loc[(s, e), "cohort_size"])
    check(f"Stage {s} {e}: graduation rate", round(g.grad24.mean(), 4), ge.loc[(s, e), "graduation_rate_24m"], 0.00005)

print("\n== 24 month graduation by vintage (every row of the Tableau extract)")
gv = x["graduation_by_vintage"].set_index(["stage_id", "vintage"])
n_rows = 0
for (s, v), g in obs.groupby(["stage_id", "vintage"]):
    n_rows += 1
    if (len(g) != gv.loc[(s, v), "cohort_size"]) or (int(g.grad24.sum()) != gv.loc[(s, v), "graduated_24m"]):
        fails.append(f"vintage {s} {v}")
check("Vintage rows that tie on cohort size and graduates", n_rows - sum(f.startswith("vintage") for f in fails), len(gv))
small = gv[gv.cohort_size < 10]
print(f"     Small samples flagged (fewer than 10 companies): {[f'stage {s} {v} (n={int(r.cohort_size)})' for (s, v), r in small.iterrows()]}")

print("\n== Seed to Series A curve (months since Seed)")
seed = cohorts[cohorts.stage_id == 1]
curve = x["seed_curve"].set_index(["era", "months_since_seed"])
for e in ["Pre boom (2014 to 2019)", "Boom (2020 to 2021)", "Reset (2022 onward)"]:
    for m in [12, 24, 36]:
        g = seed[(seed.era == e) & (add_months(seed.reached, m) <= SNAPSHOT)]
        share = (g.next.notna() & (g.next <= add_months(g.reached, m))).mean()
        check(f"{e} at {m} months: companies counted", len(g), curve.loc[(e, m), "companies_at_risk"])
        check(f"{e} at {m} months: share with Series A", round(share, 4), curve.loc[(e, m), "cumulative_share"], 0.00005)

print("\n== Why the observation window matters")
ever = seed.groupby("vintage").next.apply(lambda n: n.notna().mean())
print(f"     Naive 'ever raised a Series A' by Seed vintage: 2019 {ever[2019]:.1%}, 2023 {ever[2023]:.1%}, 2025 {ever[2025]:.1%}")
print("     Recent vintages look weak partly because they have not had time; hence the 24 month window.")

print("\n== Median months between rounds by period of the later round")
eq = equity.sort_values(["company_id", "round_date", "stage_id"]).copy()
eq["prev_stage"] = eq.groupby("company_id").stage_id.shift()
eq["prev_date"] = eq.groupby("company_id").round_date.shift()
eq = eq[(eq.prev_stage == eq.stage_id - 1) & (eq.round_date.dt.year >= 2016)].copy()
eq["months"] = (eq.round_date - eq.prev_date).dt.days / 30.4375
eq["period"] = pd.cut(eq.round_date.dt.year, [2015, 2021, 2023, 2026],
                      labels=["2016 to 2021", "2022 to 2023", "2024 to 2026"])
mp = x["months_by_period"].set_index(["to_stage_id", "period"])
for (s, p), g in eq.groupby(["stage_id", "period"], observed=True):
    check(f"To stage {s}, {p}: rounds", len(g), mp.loc[(s, p), "rounds"])
    check(f"To stage {s}, {p}: median months", round(g.months.median(), 1), mp.loc[(s, p), "median_months"], 0.051)

print("\n== Context")
by_year = equity.groupby(equity.round_date.dt.year).amount_usd_m.agg(["size", "sum"])
peak = by_year["sum"].idxmax()
print(f"     Peak year for capital: {peak}, {by_year.loc[peak, 'size']} rounds, ${by_year.loc[peak, 'sum']:,.1f}M")
print(f"     Status at snapshot: {companies.status.value_counts().to_dict()}")

print("\nAll checks tie." if not fails else f"\n{len(fails)} checks failed: {fails}")
sys.exit(1 if fails else 0)

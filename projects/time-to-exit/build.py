"""Build the Power BI star schema for "How Long Until the Money Comes Back?".

Reads data/companies.csv, investors.csv, rounds.csv, outcomes.csv (from generate.py) and writes
data/model/*.csv plus time_to_exit_model.xlsx (the same tables and a Check figures tab).

Run: python3 build.py
"""
from pathlib import Path
import math
import numpy as np
import pandas as pd

HERE = Path(__file__).parent
RAW = HERE / "data"
OUT = RAW / "model"
SNAPSHOT = pd.Timestamp("2026-09-30")
QUARTER_DAYS = 365.25 / 4
MAX_Q = 72  # 18 years

STAGE_ORDER = {"Seed": 1, "Series A": 2, "Series B": 3, "Series C": 4, "Series D+": 5}
BANDS = [(0, 10, "Under $10M", 1), (10, 25, "$10M to $25M", 2), (25, 50, "$25M to $50M", 3),
         (50, 100, "$50M to $100M", 4), (100, 1e9, "$100M or more", 5)]


def cohort(year):
    if year <= 2012:
        return "2009 to 2012"
    if year <= 2016:
        return "2013 to 2016"
    return "2017 to 2021"


def band(x):
    for lo, hi, name, order in BANDS:
        if lo <= x < hi:
            return name, order
    raise ValueError(x)


def main():
    OUT.mkdir(exist_ok=True)
    comp = pd.read_csv(RAW / "companies.csv")
    inv = pd.read_csv(RAW / "investors.csv")
    rnd = pd.read_csv(RAW / "rounds.csv", parse_dates=["round_date"])
    out = pd.read_csv(RAW / "outcomes.csv", parse_dates=["outcome_date"])

    # dim_stage
    dim_stage = pd.DataFrame({"stage": list(STAGE_ORDER), "stage_order": list(STAGE_ORDER.values())})

    # fact_round
    fact_round = rnd.copy()
    fact_round["round_year"] = fact_round.round_date.dt.year
    fact_round["round_date"] = fact_round.round_date.dt.date

    # dim_company
    g = rnd.groupby("company_id")
    first = g.round_date.min().rename("first_round_date")
    dim_company = comp.merge(first, left_on="company_id", right_index=True)
    dim_company["first_round_year"] = dim_company.first_round_date.dt.year
    dim_company["cohort"] = dim_company.first_round_year.map(cohort)

    # fact_outcome: one row per company
    fo = out.merge(dim_company[["company_id", "first_round_date"]], on="company_id")
    raised = g.amount_usd_m.sum().round(2).rename("total_raised_usd_m")
    n_rounds = g.size().rename("rounds_raised")
    last_stage = rnd.assign(o=rnd.stage.map(STAGE_ORDER)).groupby("company_id").o.max().map(
        {v: k for k, v in STAGE_ORDER.items()}).rename("last_stage")
    fo = fo.merge(raised, left_on="company_id", right_index=True).merge(
        n_rounds, left_on="company_id", right_index=True).merge(last_stage, left_on="company_id", right_index=True)
    fo["outcome_group"] = fo.outcome.map({"Acquired": "Exit", "IPO": "Exit", "Shut Down": "Shut down",
                                          "Private": "Still private"})
    fo["is_exit"] = (fo.outcome_group == "Exit").astype(int)
    fo["is_event"] = (fo.outcome_group != "Still private").astype(int)
    end = fo.outcome_date.fillna(SNAPSHOT)
    days = (end - fo.first_round_date).dt.days
    fo["years_observed"] = (days / 365.25).round(3)
    # event in quarter k means it happened during quarter k after the first round;
    # a censored company is counted at risk for every full quarter it was observed
    fo["duration_q"] = [max(1, math.ceil(d / QUARTER_DAYS)) if e else math.floor(d / QUARTER_DAYS)
                        for d, e in zip(days, fo.is_event)]
    fo["value_disclosed"] = fo.value_disclosed.fillna(0).astype(int)
    fo["capital_multiple"] = np.where(fo.value_disclosed == 1,
                                      (fo.exit_value_usd_m / fo.total_raised_usd_m).round(3), np.nan)
    b = fo.total_raised_usd_m.map(band)
    fo["raised_band"] = [x[0] for x in b]
    fo["band_order"] = [x[1] for x in b]
    fo["outcome_date"] = fo.outcome_date.dt.date
    fo = fo.drop(columns="first_round_date")
    dim_company["first_round_date"] = dim_company.first_round_date.dt.date

    # dim_quarter: disconnected table that the survival measures iterate over
    dim_quarter = pd.DataFrame({"quarter": range(1, MAX_Q + 1)})
    dim_quarter["years"] = dim_quarter.quarter / 4
    dim_quarter["is_year_end"] = (dim_quarter.quarter % 4 == 0).astype(int)

    dim_band = pd.DataFrame([(n, o) for _, _, n, o in BANDS], columns=["raised_band", "band_order"])

    tables = {"dim_company": dim_company, "dim_investor": inv, "dim_stage": dim_stage, "dim_band": dim_band,
              "dim_quarter": dim_quarter, "fact_round": fact_round, "fact_outcome": fo}
    for name, df in tables.items():
        df.to_csv(OUT / f"{name}.csv", index=False)

    # expected values of the DAX survival measures, written the way the DAX computes them
    cif = dax_style_cif(fo)
    cif.to_csv(OUT / "expected_cumulative_incidence.csv", index=False)

    write_excel(tables)
    print("Wrote", ", ".join(f"{k} ({len(v)})" for k, v in tables.items()))


def dax_style_cif(fo):
    """Mirror of the DAX: for each quarter q, At Risk = rows with duration_q >= q,
    S(q) = PRODUCTX over k <= q of (1 - events(k) / at risk(k)),
    Exit CIF(q) = SUMX over k <= q of S(k-1) * exits(k) / at risk(k)."""
    rows = []
    s_prev, cif_e, cif_f = 1.0, 0.0, 0.0
    for q in range(1, MAX_Q + 1):
        n = int((fo.duration_q >= q).sum())
        at_q = fo[fo.duration_q == q]
        d_exit = int(at_q.is_exit.sum())
        d_any = int(at_q.is_event.sum())
        if n > 0:
            cif_e += s_prev * d_exit / n
            cif_f += s_prev * (d_any - d_exit) / n
            s_prev *= 1 - d_any / n
        rows.append({"quarter": q, "years": q / 4, "at_risk": n, "exits": d_exit, "shutdowns": d_any - d_exit,
                     "still_private_share": round(s_prev, 6), "exit_cif": round(cif_e, 6),
                     "shutdown_cif": round(cif_f, 6)})
    return pd.DataFrame(rows)


def write_excel(tables):
    try:
        from openpyxl import Workbook
        from openpyxl.utils import get_column_letter
        from openpyxl.worksheet.table import Table, TableStyleInfo
        from openpyxl.worksheet.formula import ArrayFormula
    except ImportError:
        print("openpyxl not installed: skipped time_to_exit_model.xlsx")
        return
    wb = Workbook()
    wb.remove(wb.active)
    for name in ["fact_outcome", "fact_round", "dim_company", "dim_investor", "dim_stage", "dim_band", "dim_quarter"]:
        df = tables[name]
        ws = wb.create_sheet(name)
        ws.append(list(df.columns))
        for row in df.itertuples(index=False):
            ws.append([None if (isinstance(v, float) and math.isnan(v)) else v for v in row])
        ref = f"A1:{get_column_letter(df.shape[1])}{len(df) + 1}"
        t = Table(displayName=name, ref=ref)
        t.tableStyleInfo = TableStyleInfo(name="TableStyleLight9", showRowStripes=True)
        ws.add_table(t)
    ws = wb.create_sheet("Check figures", 0)
    fo = tables["fact_outcome"]
    rd = tables["fact_round"]
    disc = fo[fo.value_disclosed == 1]
    expected = [len(fo), len(rd), round(rd.amount_usd_m.sum(), 1), int(fo.is_exit.sum()),
                int((fo.outcome_group == "Shut down").sum()), int((fo.outcome_group == "Still private").sum()),
                int(fo.value_disclosed.sum()), round(fo[fo.is_exit == 1].years_observed.median(), 2),
                round(disc[disc.band_order <= 2].capital_multiple.median(), 2),
                round(disc[disc.band_order >= 4].capital_multiple.median(), 2)]
    checks = [
        ("Companies", "=ROWS(fact_outcome[company_id])"),
        ("Funding rounds", "=ROWS(fact_round[round_id])"),
        ("Capital raised ($M)", "=ROUND(SUM(fact_round[amount_usd_m]),1)"),
        ("Exits (acquired or IPO)", "=SUM(fact_outcome[is_exit])"),
        ("Shut down", '=COUNTIFS(fact_outcome[outcome_group],"Shut down")'),
        ("Still private at 30 Sep 2026", '=COUNTIFS(fact_outcome[outcome_group],"Still private")'),
        ("Exits with a disclosed value", "=SUM(fact_outcome[value_disclosed])"),
        ("Median years to exit, exited companies only",
         '=ROUND(MEDIAN(IF(fact_outcome[is_exit]=1,fact_outcome[years_observed])),2)'),
        ("Median multiple, raised under $25M (disclosed exits)",
         '=ROUND(MEDIAN(IF((fact_outcome[value_disclosed]=1)*(fact_outcome[band_order]<=2),fact_outcome[capital_multiple])),2)'),
        ("Median multiple, raised $50M or more (disclosed exits)",
         '=ROUND(MEDIAN(IF((fact_outcome[value_disclosed]=1)*(fact_outcome[band_order]>=4),fact_outcome[capital_multiple])),2)'),
    ]
    ws.append(["Check", "Excel formula", "Expected (build.py)", "Ties"])
    for i, ((label, f), exp) in enumerate(zip(checks, expected), start=2):
        ws.cell(i, 1, label)
        ws.cell(i, 2, ArrayFormula(f"B{i}", f) if "IF(" in f else f)
        ws.cell(i, 3, exp)
        ws.cell(i, 4, f'=IF(ABS(B{i}-C{i})<0.005,"Ties","Check")')
    ws.append([])
    ws.append(["The survival measures (share exited within 5, 7 and 10 years) need the quarter by quarter "
               "iteration in measures.dax and are reconciled in checks.py, not here."])
    ws.column_dimensions["A"].width = 58
    ws.column_dimensions["B"].width = 22
    ws.column_dimensions["C"].width = 20
    ws.column_dimensions["D"].width = 8
    wb.save(HERE / "time_to_exit_model.xlsx")


if __name__ == "__main__":
    main()

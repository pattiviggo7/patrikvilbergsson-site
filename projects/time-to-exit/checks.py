"""Independent reconciliation for "How Long Until the Money Comes Back?".

Recomputes every headline number from the raw CSVs in data/ (not from the model tables),
compares it with the Power BI model tables in data/model/ and with the expected values of
the DAX survival measures, then runs the robustness checks quoted on the project page.

Run: python3 checks.py   (must end with "All checks tie.")
"""
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path(__file__).parent
RAW, MODEL = HERE / "data", HERE / "data" / "model"
SNAPSHOT = np.datetime64("2026-09-30")
QD = 365.25 / 4
fails = []


def tie(label, model, python, tol=0.0005):
    ok = (pd.isna(model) and pd.isna(python)) or abs(float(model) - float(python)) <= tol
    print(f"{'TIES' if ok else 'FAIL'}  {label:<62} model {model!s:>10}  python {python!s:>10}")
    if not ok:
        fails.append(label)


def flag_small(label, n):
    if n < 10:
        print(f"  SMALL SAMPLE: {label} has only {n} companies; not used for a finding")


# ---------- independent rebuild from raw data ----------
comp = pd.read_csv(RAW / "companies.csv")
rnd = pd.read_csv(RAW / "rounds.csv")
out = pd.read_csv(RAW / "outcomes.csv")
rnd["d"] = rnd.round_date.astype("datetime64[ns]")
first = rnd.groupby("company_id").d.min()
raised = rnd.groupby("company_id").amount_usd_m.sum()

df = out.set_index("company_id").join(first.rename("first")).join(raised.rename("raised"))
df["exit"] = df.outcome.isin(["Acquired", "IPO"])
df["event"] = df.outcome != "Private"
end = pd.to_datetime(df.outcome_date).fillna(pd.Timestamp(SNAPSHOT))
df["days"] = (end - df["first"]).dt.days
df["q"] = np.where(df.event, np.maximum(1, np.ceil(df.days / QD)), np.floor(df.days / QD)).astype(int)
df["years"] = df.days / 365.25
df["multiple"] = df.exit_value_usd_m / df.raised
df["fy"] = df["first"].dt.year


def aalen_johansen(d, horizon_q):
    """Cumulative incidence of exit and of shutdown with shutdown as a competing risk."""
    ev = d[d.event].groupby("q").agg(n_ev=("event", "size"), n_ex=("exit", "sum"))
    q_all = np.arange(1, horizon_q + 1)
    at_risk = np.array([(d.q >= k).sum() for k in q_all])
    n_ev = ev.n_ev.reindex(q_all, fill_value=0).to_numpy()
    n_ex = ev.n_ex.reindex(q_all, fill_value=0).to_numpy()
    haz_any = np.divide(n_ev, at_risk, out=np.zeros(len(q_all)), where=at_risk > 0)
    haz_ex = np.divide(n_ex, at_risk, out=np.zeros(len(q_all)), where=at_risk > 0)
    surv = np.cumprod(1 - haz_any)
    surv_before = np.concatenate([[1.0], surv[:-1]])
    cif_ex = np.cumsum(surv_before * haz_ex)
    cif_sd = np.cumsum(surv_before * (haz_any - haz_ex))
    return pd.DataFrame({"quarter": q_all, "at_risk": at_risk, "surv": surv, "cif_exit": cif_ex, "cif_shut": cif_sd})


aj = aalen_johansen(df, 72)

# ---------- 1. model tables tie to the raw rebuild ----------
print("\n1. Model tables against the raw data")
fo = pd.read_csv(MODEL / "fact_outcome.csv").set_index("company_id")
fr = pd.read_csv(MODEL / "fact_round.csv")
tie("Companies", len(fo), len(df))
tie("Funding rounds", len(fr), len(rnd))
tie("Capital raised ($M)", round(fr.amount_usd_m.sum(), 1), round(rnd.amount_usd_m.sum(), 1))
tie("Exits (acquired or IPO)", fo.is_exit.sum(), int(df.exit.sum()))
tie("  of which IPO", (fo.outcome == "IPO").sum(), int((df.outcome == "IPO").sum()))
tie("Shut down", (fo.outcome_group == "Shut down").sum(), int((df.outcome == "Shut Down").sum()))
tie("Still private at 30 Sep 2026", (fo.outcome_group == "Still private").sum(), int((~df.event).sum()))
tie("Exits with a disclosed value", fo.value_disclosed.sum(), int(df.exit_value_usd_m.notna().sum()))
j = fo.join(df, rsuffix="_py")
tie("Rows where total raised differs", int((abs(j.total_raised_usd_m - j.raised) > 0.01).sum()), 0)
tie("Rows where duration in quarters differs", int((j.duration_q != j.q).sum()), 0)
tie("Rows where capital multiple differs",
    int((abs(j.capital_multiple.fillna(-1) - j.multiple.round(3).fillna(-1)) > 0.001).sum()), 0)

# ---------- 2. DAX survival measures tie ----------
print("\n2. DAX survival measures (expected values) against an independent Aalen Johansen estimate")
exp = pd.read_csv(MODEL / "expected_cumulative_incidence.csv")
tie("Quarters where exit CIF differs by more than 0.0001",
    int((abs(exp.exit_cif - aj.cif_exit) > 1e-4).sum()), 0)
tie("Quarters where still private share differs", int((abs(exp.still_private_share - aj.surv) > 1e-4).sum()), 0)
tie("Quarters where at risk count differs", int((exp.at_risk != aj.at_risk).sum()), 0)

# ---------- 3. headline numbers ----------
print("\n3. Headline numbers")
H = {}
ex = df[df.exit]
H["median_years_exited_only"] = round(ex.years.median(), 1)
H["share_of_exits_within_7y"] = round((ex.years <= 7).mean() * 100, 0)
for y in (5, 7, 10):
    H[f"exit_cif_{y}y"] = round(aj.cif_exit[aj.quarter == 4 * y].item() * 100, 0)
H["shut_cif_10y"] = round(aj.cif_shut[aj.quarter == 40].item() * 100, 0)
H["still_private_10y"] = round(aj.surv[aj.quarter == 40].item() * 100, 0)
H["at_risk_10y"] = int(aj.at_risk[aj.quarter == 40].item())
for k, v in H.items():
    print(f"      {k:<34} {v}")
tie("Exit CIF at 7 years, DAX mirror (%)", round(exp.exit_cif[exp.quarter == 28].item() * 100, 0), H["exit_cif_7y"])
tie("Exit CIF at 10 years, DAX mirror (%)", round(exp.exit_cif[exp.quarter == 40].item() * 100, 0), H["exit_cif_10y"])
tie("Still private at 10 years, DAX mirror (%)",
    round(exp.still_private_share[exp.quarter == 40].item() * 100, 0), H["still_private_10y"])
tie("Median years to exit, exited only (model column)", round(fo[fo.is_exit == 1].years_observed.median(), 1),
    H["median_years_exited_only"])

# capital efficiency
disc = df[df.exit & df.exit_value_usd_m.notna()].copy()
disc["small"] = disc.raised < 25
disc["large"] = disc.raised >= 50
H["mult_small"] = round(disc[disc.small].multiple.median(), 1)
H["mult_large"] = round(disc[disc.large].multiple.median(), 1)
H["n_small"], H["n_large"] = int(disc.small.sum()), int(disc.large.sum())
H["share_3x_small"] = round((disc[disc.small].multiple >= 3).mean() * 100, 0)
H["share_3x_large"] = round((disc[disc.large].multiple >= 3).mean() * 100, 0)
print(f"      median multiple raised < $25M: {H['mult_small']}x (n={H['n_small']}); "
      f"$50M or more: {H['mult_large']}x (n={H['n_large']})")
print(f"      share of disclosed exits at 3x or more: {H['share_3x_small']}% against {H['share_3x_large']}%")
dfo = fo[fo.value_disclosed == 1]
tie("Median multiple raised < $25M (model)", round(dfo[dfo.band_order <= 2].capital_multiple.median(), 1), H["mult_small"])
tie("Median multiple raised $50M+ (model)", round(dfo[dfo.band_order >= 4].capital_multiple.median(), 1), H["mult_large"])
band_tab = dfo.groupby(["band_order", "raised_band"]).capital_multiple.agg(["count", "median"]).round(2)
print(band_tab.to_string())
for (o, b), r in band_tab.iterrows():
    flag_small(b, int(r["count"]))

# cohorts
print("\n      Exit CIF at 5 years by first round cohort")
coh = {}
for name, lo, hi in [("2009 to 2012", 2009, 2012), ("2013 to 2016", 2013, 2016), ("2017 to 2021", 2017, 2021)]:
    sub = df[(df.fy >= lo) & (df.fy <= hi)]
    a = aalen_johansen(sub, 40)
    coh[name] = round(a.cif_exit[a.quarter == 20].item() * 100, 0)
    print(f"      {name}: {coh[name]}% (n={len(sub)})")
    flag_small(name, len(sub))
H["cohort_5y"] = coh

# Excel check figures tab
try:
    from openpyxl import load_workbook
    ws = load_workbook(HERE / "time_to_exit_model.xlsx")["Check figures"]
    exp_xl = {ws.cell(i, 1).value: ws.cell(i, 3).value for i in range(2, 12)}
    tie("Excel tab: median years to exit", exp_xl["Median years to exit, exited companies only"], round(ex.years.median(), 2), 0.006)
    tie("Excel tab: median multiple raised < $25M",
        exp_xl["Median multiple, raised under $25M (disclosed exits)"], round(disc[disc.small].multiple.median(), 2), 0.006)
    tie("Excel tab: median multiple raised $50M+",
        exp_xl["Median multiple, raised $50M or more (disclosed exits)"], round(disc[disc.large].multiple.median(), 2), 0.006)
except ImportError:
    print("      openpyxl not installed: Excel tab not checked")

# ---------- 4. robustness ----------
print("\n4. Robustness checks")
# a) no censoring at all: companies with a full 7 years of history
full7 = df[df["first"] <= pd.Timestamp("2019-09-30")]
direct7 = ((full7.exit) & (full7.years <= 7)).mean() * 100
print(f"   a) Companies with 7 full years of history (n={len(full7)}): {direct7:.0f}% exited within 7 years "
      f"(survival estimate on all companies: {H['exit_cif_7y']:.0f}%)")
full10 = df[df["first"] <= pd.Timestamp("2016-09-30")]
direct10 = ((full10.exit) & (full10.years <= 10)).mean() * 100
print(f"      Companies with 10 full years (n={len(full10)}): {direct10:.0f}% exited within 10 years "
      f"(survival estimate: {H['exit_cif_10y']:.0f}%)")
H["direct7"], H["direct10"], H["n_full7"], H["n_full10"] = round(direct7), round(direct10), len(full7), len(full10)
# b) monthly instead of quarterly steps
dm = df.copy()
dm["q"] = np.where(dm.event, np.maximum(1, np.ceil(dm.days / (365.25 / 12))), np.floor(dm.days / (365.25 / 12))).astype(int)
am = aalen_johansen(dm, 120)
print(f"   b) Monthly steps instead of quarterly: exit CIF at 7 years {am.cif_exit[am.quarter == 84].item()*100:.1f}% "
      f"(quarterly {aj.cif_exit[aj.quarter == 28].item()*100:.1f}%)")
# c) the naive mistake: treating shutdowns as censored (1 minus Kaplan Meier) overstates exits
dk = df.copy()
dk["event"] = dk.exit
km = aalen_johansen(dk, 40)
print(f"   c) 1 minus Kaplan Meier with shutdowns treated as censored: {km.cif_exit[km.quarter == 40].item()*100:.0f}% "
      f"at 10 years, against {H['exit_cif_10y']:.0f}% with shutdowns as a competing risk")
H["km_wrong_10y"] = round(km.cif_exit[km.quarter == 40].item() * 100)
# d) undisclosed exit values
allx = df[df.exit].copy()
for fill in (1.0, 0.5):
    m = allx.multiple.fillna(fill)
    s, l = m[allx.raised < 25].median(), m[allx.raised >= 50].median()
    print(f"   d) Undisclosed exits set to {fill}x raised: median {s:.1f}x (under $25M) against {l:.1f}x ($50M or more)")
undisc_share = allx.exit_value_usd_m.isna().groupby(allx.raised < 25).mean()
print(f"      Undisclosed share of exits: {undisc_share[True]*100:.0f}% (under $25M), {undisc_share[False]*100:.0f}% ($25M or more)")
H["undisc_small"] = round(undisc_share[True] * 100)
#    lower bound that holds whatever the undisclosed exits sold for: confirmed 3x exits over ALL exits
lb_s = (allx[allx.raised < 25].multiple >= 3).sum() / (allx.raised < 25).sum() * 100
lb_l = (allx[allx.raised >= 50].multiple >= 3).sum() / (allx.raised >= 50).sum() * 100
H["lb3x_small"], H["lb3x_large"] = round(lb_s), round(lb_l)
H["n_exits_small"], H["n_exits_large"] = int((allx.raised < 25).sum()), int((allx.raised >= 50).sum())
print(f"      Confirmed 3x or more over all exits (lower bound): {lb_s:.0f}% (under $25M, n={H['n_exits_small']}) "
      f"against {lb_l:.0f}% ($50M or more, n={H['n_exits_large']})")
xo = fo[fo.is_exit == 1]
tie("Confirmed 3x exits share, raised < $25M (model, %)",
    round((xo[xo.total_raised_usd_m < 25].capital_multiple >= 3).sum() / (xo.total_raised_usd_m < 25).sum() * 100),
    H["lb3x_small"])
tie("Confirmed 3x exits share, raised $50M+ (model, %)",
    round((xo[xo.total_raised_usd_m >= 50].capital_multiple >= 3).sum() / (xo.total_raised_usd_m >= 50).sum() * 100),
    H["lb3x_large"])
# e) without IPOs
nx = disc[disc.outcome == "Acquired"]
print(f"   e) Acquisitions only: {nx[nx.small].multiple.median():.1f}x against {nx[nx.large].multiple.median():.1f}x")
# f) time window: does the 2022 to 2024 slowdown explain the gap?
pre = df.copy()
pre_cut = pd.Timestamp("2021-12-31")
pre_end = pd.to_datetime(pre.outcome_date).fillna(pd.Timestamp(SNAPSHOT))
cens = pre_end > pre_cut
pre.loc[cens, "event"] = False
pre.loc[cens, "exit"] = False
pre["days"] = (pre_end.where(~cens, pre_cut) - pre["first"]).dt.days
pre["q"] = np.where(pre.event, np.maximum(1, np.ceil(pre.days / QD)), np.floor(pre.days / QD)).astype(int)
ap = aalen_johansen(pre, 40)
print(f"   f) Follow up stopped at 31 Dec 2021 (before the slowdown): exit CIF at 7 years "
      f"{ap.cif_exit[ap.quarter == 28].item()*100:.0f}%")
H["pre2022_7y"] = round(ap.cif_exit[ap.quarter == 28].item() * 100)

print("\nHEADLINE", H)
if fails:
    print(f"\n{len(fails)} checks FAILED: {fails}")
    raise SystemExit(1)
print("\nAll checks tie.")

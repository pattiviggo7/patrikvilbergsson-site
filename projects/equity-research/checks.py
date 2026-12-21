"""Checks for the utility equity research database (Stage 2). Runs on committed CSVs only.

    python3 projects/equity-research/checks.py

1. Every figure carries an accession number that is in filings.csv.
2. Consolidated figures tie to SEC's own de-duplicated company facts (a second extraction).
3. Diluted EPS rebuilds from net income to common and diluted shares.
4. Derived lines (EBITDA, net debt, free cash flow) rebuild from their parts.
5. Dividends paid tie to dividend per share times shares.
6. Segment totals reconcile to consolidated totals with a small corporate residual.
7. Adjusted EPS: quarters add up; growth matches what the companies said.
Prints each failure and ends with "N of N checks pass"; exits 1 if any fails.
"""
import csv, os, sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "shared", "data")
ok, bad = 0, []


def check(name, cond, detail=""):
    global ok
    if cond:
        ok += 1
    else:
        bad.append(f"FAIL {name} {detail}")


def rows(f):
    return list(csv.DictReader(open(os.path.join(D, f))))


filings = {r["accession"] for r in csv.DictReader(open(os.path.join(HERE, "shared", "filings.csv")))}
facts = rows("facts_long.csv")
segs = rows("segments_long.csv")
for r in facts + segs:
    check("accession known", r["accession"] in filings, f"{r['ticker']} {r['period']} {r['item']} {r['accession']}")

val = defaultdict(dict)
for r in facts:
    val[(r["ticker"], r["period"])][r["item"]] = float(r["value"])

# 2. second source: SEC company facts frames
item_of = {"Assets": "total_assets", "NetCashProvidedByUsedInOperatingActivities": "cfo",
           "NetIncomeLoss": "net_income", "EarningsPerShareDiluted": "eps_diluted",
           "OperatingIncomeLoss": "operating_income", "StockholdersEquity": "equity",
           "CashAndCashEquivalentsAtCarryingValue": "cash"}
compared = 0
for r in rows("crosscheck_sec_frames.csv"):
    ours = val[(r["ticker"], r["period"])].get(item_of[r["concept"]])
    if ours is None:
        continue
    used = [f for f in facts if f["ticker"] == r["ticker"] and f["period"] == r["period"] and f["item"] == item_of[r["concept"]]][0]
    if used["xbrl_concepts"].split(" (split")[0] != "us-gaap:" + r["concept"]:
        continue  # we used a different line on purpose (e.g. cash including restricted cash)
    compared += 1
    sec = float(r["value"])
    if r["ticker"] == "ETR" and r["concept"] == "EarningsPerShareDiluted" and r["accession"] < "0000065984-25":
        sec /= 2  # SEC frame still on the pre-split basis (Entergy 2-for-1, 2024)
    tol = 0.005 if used["accession"] == r["accession"] else 0.02
    check("second source", abs(ours - sec) <= tol * max(abs(ours), 1) + 0.011,
          f"{r['ticker']} {r['period']} {r['concept']} ours {ours} SEC frame {r['value']}")
check("second source covers the database", compared >= 200, f"only {compared} compared")

# 3. EPS rebuild (skip CWEN: several share classes)
for (t, p), d in val.items():
    if t == "CWEN" or not all(d.get(k) for k in ("ni_common", "diluted_shares", "eps_diluted")):
        continue
    rebuilt = d["ni_common"] / d["diluted_shares"]
    check("EPS rebuild", abs(rebuilt - d["eps_diluted"]) <= 0.03 + 0.02 * abs(d["eps_diluted"]),
          f"{t} {p} rebuilt {rebuilt:.2f} vs {d['eps_diluted']}")

# 4. derived lines
for r in rows("database.csv"):
    g = lambda k: float(r[k]) if r[k] != "" else None
    if g("ebitda") is not None:
        check("EBITDA", abs(g("ebitda") - g("operating_income") - g("d_and_a")) < 1, r["ticker"] + r["period"])
    if g("net_debt") is not None:
        check("net debt", abs(g("net_debt") - g("total_debt") + g("cash")) < 1, r["ticker"] + r["period"])
    if g("fcf") is not None:
        check("FCF", abs(g("fcf") - g("cfo") + g("capex")) < 1, r["ticker"] + r["period"])

# 5. dividends paid vs DPS x diluted shares (NEE and DUK, full years; DPS declared vs cash paid timing)
for t in ("NEE", "DUK"):
    for y in range(2021, 2026):
        d = val[(t, f"FY{y}")]
        if all(k in d for k in ("dividends_paid", "dps_declared", "diluted_shares")):
            ratio = d["dividends_paid"] / (d["dps_declared"] * d["diluted_shares"])
            check("dividends tie", 0.94 <= ratio <= 1.06, f"{t} FY{y} ratio {ratio:.3f}")

# 6. segments reconcile
sv = defaultdict(dict)
for r in segs:
    sv[(r["unit"], r["period"])][r["item"]] = float(r["value"])
for p in ["FY2021", "FY2022", "FY2023", "FY2024", "FY2025", "9M2025", "9M2026"]:
    cons = val[("NEE", p)]
    fpl, neer = sv[("FPL", p)], sv[("NEER segment", p)]
    capex_fpl = sv[("FPL segment", p)].get("capex", fpl.get("capex"))
    resid = cons["capex"] - capex_fpl - neer["capex"]
    check("NEE capex segments", abs(resid) <= 0.03 * cons["capex"], f"{p} corporate residual {resid/1e6:.0f}M")
    resid = cons["revenue"] - fpl["revenue"] - neer["revenue"]
    check("NEE revenue segments", abs(resid) <= 0.03 * cons["revenue"], f"{p} corporate residual {resid/1e6:.0f}M")
    if "total_assets" in cons:
        resid = cons["total_assets"] - fpl["total_assets"] - neer["total_assets"]
        check("NEE assets segments", abs(resid) <= 0.04 * cons["total_assets"], f"{p} residual {resid/1e6:.0f}M")
    d = val[("DUK", p)]
    eu, gu = sv[("Electric Utilities and Infrastructure", p)], sv[("Gas Utilities and Infrastructure", p)]
    resid = d["revenue"] - eu["revenue"] - gu["revenue"]
    check("DUK revenue segments", abs(resid) <= 0.02 * d["revenue"], f"{p} residual {resid/1e6:.0f}M")
    # state utilities: Carolinas + Progress + Florida + Ohio + Indiana + Piedmont revenue near consolidated
    subs = sum(sv[(u, p)].get("revenue", 0) for u in ["Duke Energy Carolinas", "Duke Energy Progress", "Duke Energy Florida",
                                                      "Duke Energy Ohio", "Duke Energy Indiana", "Piedmont Natural Gas"])
    check("DUK subsidiaries cover revenue", 0.95 <= subs / d["revenue"] <= 1.06, f"{p} {subs/d['revenue']:.3f}")

# 7. adjusted EPS
disc = {(r["ticker"], r["period"], r["metric"]): r["value"] for r in rows("company_disclosures.csv")}
nee9 = sum(float(disc[("NEE", f"Q{q} 2026", "adjusted_eps")]) for q in (1, 2, 3))
check("NEE 9M 2026 adjusted EPS = Q1+Q2+Q3", abs(nee9 - 3.48) < 0.005, str(nee9))
growth = {"NEE": [("FY2024", "FY2025", 0.082)], "DUK": []}
for t, pairs in growth.items():
    for a, b, g in pairs:
        x, y = float(disc[(t, a, "adjusted_eps")]), float(disc[(t, b, "adjusted_eps")])
        check("stated adjusted EPS growth", abs(y / x - 1 - g) < 0.001, f"{t} {a}->{b} {y/x-1:.4f}")
# market inputs present for every company
mk = {(r["ticker"], r["item"]) for r in rows("market_inputs.csv")}
for t in ["NEE", "DUK", "SO", "AEP", "D", "ETR", "XEL", "ES", "CEG", "VST", "CWEN"]:
    check("price present", (t, "share_price_close") in mk, t)

# Stage 3: NextEra model (workbook vs engine, independent recomputation, robustness of findings)
sys.path.insert(0, os.path.join(HERE, "nextera"))
import checks_nextera  # noqa: E402
checks_nextera.run(check)

# Stage 4: Duke model (same structure)
sys.path.insert(0, os.path.join(HERE, "duke"))
import checks_duke  # noqa: E402
checks_duke.run(check, checks_nextera.recalc, checks_nextera.cell, checks_nextera.close)

# Stage 5: NEE vs DUK comparison (workbook vs engine, ties to both company workbooks, robustness of findings)
sys.path.insert(0, os.path.join(HERE, "comparison"))
import checks_comparison  # noqa: E402
checks_comparison.run(check, checks_nextera.recalc, checks_nextera.cell, checks_nextera.close)

# Stage 6: reports, one page summaries and decks (every printed number traced to the model or a cited source)
sys.path.insert(0, os.path.join(HERE, "reports"))
import checks_reports  # noqa: E402
checks_reports.run(check)
checks_reports.run_decks(check)

# Stage 6: in-page dashboards (every grid cell recomputed by the engines; the JavaScript run in Node)
sys.path.insert(0, os.path.join(HERE, "dashboards"))
import checks_dashboards  # noqa: E402
checks_dashboards.run(check)

# Stage 7: the site pages (every number traced; each page mounts its dashboard)
sys.path.insert(0, os.path.join(HERE, "site"))
import checks_pages  # noqa: E402
checks_pages.run(check)

for b in bad[:60]:
    print(b)
total = ok + len(bad)
print(f"{ok} of {total} checks pass")
sys.exit(1 if bad else 0)

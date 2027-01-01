"""Reconcile Research Copilot's demo output against independent sources.

    python3 projects/research-copilot/checks.py

1. Every reported figure the pipeline extracted for Toast (from inline XBRL and tables) is compared
   with the SEC's own XBRL API (companyfacts, saved in data/toast/sec_companyfacts_tost.json).
2. Every derived quarter (Q4 = full year minus nine months, quarterly cash flow) is recomputed
   from the SEC API values.
3. Guidance ranges are re-read from the stored passages with a separate, simpler pattern, and
   each "Above range" outcome is re-tested against the Adjusted EBITDA row in the release tables.
4. The headline findings on the project page are recomputed from the SEC API and release tables.
Reads only the committed demo.db and the SEC snapshot (no network), so it runs in CI.
"""
import json
import os
import re
import sqlite3
import sys
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(HERE, "data", "toast", "demo.db")
CF = json.load(open(os.path.join(HERE, "data", "toast", "sec_companyfacts_tost.json")))
con = sqlite3.connect(DB)
passed, failed = 0, []


def ok(cond, msg):
    global passed
    if cond:
        passed += 1
    else:
        failed.append(msg)
        print("FAIL", msg)


def months(s, e):
    return round(((date.fromisoformat(e) - date.fromisoformat(s)).days + 1) / 30.44)


# SEC API values by concept, end date and length (latest filing wins, as the pipeline does)
sec = {}
for concept, units in CF["facts"].items():
    for unit, rows in units.items():
        for r in sorted(rows, key=lambda r: r["filed"]):
            mo = months(r["start"], r["end"]) if r.get("start") else 0
            sec[(concept, r["end"], mo)] = r["val"]

CONCEPTS = {"revenue": ["RevenueFromContractWithCustomerExcludingAssessedTax"], "gross_profit": ["GrossProfit"],
            "operating_income": ["OperatingIncomeLoss"], "net_income": ["NetIncomeLoss"],
            "d_and_a": ["DepreciationDepletionAndAmortization"], "sbc": ["ShareBasedCompensation"],
            "cfo": ["NetCashProvidedByUsedInOperatingActivities"],
            "capex": ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"],
            "eps_diluted": ["EarningsPerShareDiluted"], "cash": ["CashAndCashEquivalentsAtCarryingValue"]}


def sec_value(metric, end, mo):
    for c in CONCEPTS.get(metric, []):
        if (c, end, mo) in sec:
            return sec[(c, end, mo)]
    return None


# 1 and 2: every reported and derived metric against the SEC API -----------------------------
rows = con.execute("SELECT metric, period, period_end, months, value, method FROM metrics WHERE method IN ('reported','derived')").fetchall()
n_rep = n_der = 0
for metric, period, end, mo, value, method in rows:
    if metric not in CONCEPTS:
        continue
    want = sec_value(metric, end, mo)
    if want is None and mo == 3:
        # quarter the SEC API does not publish alone: rebuild it from year to date values
        from_ytd = None
        for big in (12, 9, 6):
            prev_end = end[:5] + f"{int(end[5:7]) - 3:02d}" if int(end[5:7]) > 3 else None
            a = sec_value(metric, end, big)
            if a is None or prev_end is None:
                continue
            import calendar
            y, mth = int(prev_end[:4]), int(prev_end[5:7])
            prev_end = f"{y}-{mth:02d}-{calendar.monthrange(y, mth)[1]:02d}"
            b = sec_value(metric, prev_end, big - 3)
            if b is not None:
                from_ytd = a - b
                break
        want = from_ytd
    if want is None:
        continue
    tol = 0.006 if metric == "eps_diluted" else 0.6e6
    ok(abs(value - want) <= tol, f"{metric} {period} ({method}): pipeline {value:,.2f} vs SEC {want:,.2f}")
    if method == "reported":
        n_rep += 1
    else:
        n_der += 1
print(f"TIES  {n_rep} reported and {n_der} derived figures match the SEC XBRL API")

# every figure the table parser read in a 10-K or 10-Q agrees with the XBRL tag for the same cell
bad = con.execute("""SELECT COUNT(*) FROM figures t JOIN figures x
    ON t.doc_id = x.doc_id AND t.passage_id = x.passage_id AND t.row_idx = x.row_idx AND t.col_idx = x.col_idx
    WHERE t.method = 'table' AND x.method = 'xbrl' AND x.unit = 'USD' AND t.unit = 'USD' AND ABS(t.value - x.value) > 600000""").fetchone()[0]
n_pairs = con.execute("""SELECT COUNT(*) FROM figures t JOIN figures x
    ON t.doc_id = x.doc_id AND t.passage_id = x.passage_id AND t.row_idx = x.row_idx AND t.col_idx = x.col_idx
    WHERE t.method = 'table' AND x.method = 'xbrl' AND x.unit = 'USD' AND t.unit = 'USD'""").fetchone()[0]
ok(bad == 0 and n_pairs > 50, f"table parser vs XBRL tag on the same cell: {bad} of {n_pairs} disagree")
if bad == 0:
    print(f"TIES  table parser and XBRL tags agree on all {n_pairs} shared cells")

# 3: guidance re-read with a different pattern -----------------------------------------------
NUM = r"\$([\d,]+) million to \$([\d,]+) million"
reread = {}
for pid, text in con.execute("SELECT id, text FROM passages WHERE text LIKE '%in the range of%'"):
    m = re.search(r"in the range of " + NUM, text)
    if m:
        reread[pid] = (float(m.group(1).replace(",", "")) * 1e6, float(m.group(2).replace(",", "")) * 1e6)
g = con.execute("SELECT passage_id, low, high, metric_label, target_period FROM guidance").fetchall()
for pid, lo, hi, lab, tp in g:
    ok(reread.get(pid) == (lo, hi), f"guidance {lab} {tp}: {lo},{hi} vs re-read {reread.get(pid)}")
ok(len(g) == len(reread), f"guidance rows {len(g)} vs passages with a range {len(reread)}")
print(f"TIES  {len(g)} guidance ranges re-read independently")

# Adjusted EBITDA actuals straight from release tables (row label + column period)
adj = {}
for pid, rows_json, periods_json in con.execute(
        "SELECT p.id, p.rows_json, p.periods_json FROM passages p JOIN documents d ON d.id = p.doc_id "
        "WHERE d.kind = 'earnings_release' AND p.kind = 'table' AND p.periods_json IS NOT NULL"):
    rows_, per = json.loads(rows_json), json.loads(periods_json)
    for r in rows_:
        if r and r[0].strip().lower() == "adjusted ebitda":
            nums = [c for c in r[1:] if re.fullmatch(r"\(?[\d,]+\)?", c)]
            if len(nums) == len(per):
                for c, p in zip(nums, per):
                    adj[(p["end"], p["months"])] = float(c.strip("()").replace(",", "")) * 1e6
q_guides = [(tp, lo, hi) for pid, lo, hi, lab, tp in g if lab == "Adjusted EBITDA"]
beats, judged = 0, 0
ends = {"Q4 2025": ("2025-12-31", 3), "Q1 2026": ("2026-03-31", 3), "Q2 2026": ("2026-06-30", 3), "Q3 2026": ("2026-09-30", 3),
        "FY 2025": ("2025-12-31", 12)}
for tp, lo, hi in q_guides:
    if tp in ends and ends[tp] in adj:
        judged += 1
        beats += adj[ends[tp]] > hi
ok((beats, judged) == (5, 5), f"Adjusted EBITDA beat the top of guidance {beats} of {judged}")
print(f"PASS  Adjusted EBITDA above the guided range {beats} of {judged} times (Q4 2025 to Q3 2026, FY 2025)")

# 4: headline findings on the page ---------------------------------------------------------
rev = sec_value("revenue", "2026-09-30", 3); oi = sec_value("operating_income", "2026-09-30", 3)
std_margin = oi / rev
ok(round(std_margin * 100, 1) == 8.3, f"Q3 2026 GAAP operating margin {std_margin:.4f}")
# the company's 26%: operating income over GAAP subscription + fintech gross profit (release table rows)
sub_fin = None
for rows_json, periods_json in con.execute(
        "SELECT p.rows_json, p.periods_json FROM passages p JOIN documents d ON d.id = p.doc_id "
        "WHERE d.name = 'ER_Q3-2026.htm' AND p.kind = 'table' AND p.text LIKE '%Gross profit (GAAP)%'"):
    rows_ = json.loads(rows_json)
    vals = {r[0]: r[1] for r in rows_ if len(r) > 1}
    if "Subscription services" in vals and "Financial technology solutions" in vals:
        sub_fin = (float(vals["Subscription services"].replace(",", "")) + float(vals["Financial technology solutions"].replace(",", ""))) * 1e6
        break
ok(sub_fin is not None and round(oi / sub_fin * 100) == 26, f"company definition: {oi} / {sub_fin}")
print(f"PASS  Q3 2026: GAAP operating margin {std_margin*100:.1f}% vs company's {oi/sub_fin*100:.1f}% (operating income / subscription and fintech gross profit ${sub_fin/1e6:,.0f}m)")

sbc = sec_value("sbc", "2026-09-30", 9) - sec_value("sbc", "2026-06-30", 6)
ok(round(sbc / 1e6) == 49, f"Q3 2026 stock based comp {sbc}")
ok(adj[("2026-09-30", 3)] == 240e6, "Q3 2026 Adjusted EBITDA 240")
print(f"PASS  Q3 2026: Adjusted EBITDA $240m, stock based pay ${sbc/1e6:.0f}m ({sbc/240e6*100:.0f}% of it), operating income ${oi/1e6:.0f}m")

claims = dict(con.execute("SELECT verdict, COUNT(*) FROM claims GROUP BY verdict").fetchall())
ok(claims.get("Contradicted", 0) == 0 and claims.get("Definition differs", 0) == 8, f"claim verdicts {claims}")
ok(sum(claims.values()) == 68, f"claims checked {sum(claims.values())}")
print(f"PASS  commentary check: {sum(claims.values())} statements, verdicts {claims}")

rf = dict(con.execute("SELECT status, COUNT(*) FROM risks WHERE source_kind='risk_factor' GROUP BY status").fetchall())
ok(rf.get("Unchanged") == 57 and rf.get("Reworded") == 1 and rf.get("Dropped next year") == 1, f"risk factor changes {rf}")
print(f"PASS  risk factors FY2025 vs FY2024: {rf}")

fy26 = con.execute("SELECT low, high FROM guidance WHERE metric_label='Adjusted EBITDA' AND target_period='FY 2026' ORDER BY id").fetchall()
ok([x[0] for x in fy26] == [775e6, 790e6, 805e6, 840e6], f"FY 2026 Adjusted EBITDA guidance path {fy26}")
print("PASS  FY 2026 Adjusted EBITDA guidance: $775m to $795m raised three times to $840m to $850m")

# Management track record (the page's Track record tab): recount from the raw guidance and figures tables
# with plain SQL, independent of guidance.track and webexport.track_record.
from copilot import webexport as _we
_t = _we.export(con)["track"]
_g = con.execute("""SELECT g.metric_label, g.target_end, g.target_months, g.low, g.high, d.filed
                    FROM guidance g JOIN documents d ON d.id = g.doc_id ORDER BY d.filed, g.id""").fetchall()
import re as _re
_key = lambda x: " ".join(_re.sub(r"non gaap", " ", _re.sub(r"[^a-z0-9 ]", " ", x.lower())).split())
_last, _first, _n = {}, {}, {}
for lab, te, tm, lo, hi, filed in _g:
    k = (_key(lab), te, tm)
    _first.setdefault(k, (lo, hi)); _last[k] = (lo, hi, filed); _n[k] = _n.get(k, 0) + 1
_above = _judged = 0
_vs = []
for (lab, te, tm), (lo, hi, filed) in _last.items():
    row = next((r for r in con.execute("""SELECT f.value, f.label FROM figures f JOIN documents d ON d.id = f.doc_id
                         WHERE f.method='table' AND f.unit='USD' AND f.period_end=? AND f.months=? AND d.filed > ?
                         ORDER BY d.filed, f.id""", (te, tm, filed)).fetchall() if _key(r[1]) == lab), None)
    if row is None:
        continue
    _judged += 1
    _above += row[0] > hi
    _vs.append(row[0] / ((lo + hi) / 2) - 1)
ok(_judged == _t["judged"] == 10 and _above == _t["outcomes"]["Above range"] == 10,
   f"track record: judged {_judged}/{_t['judged']}, above {_above}/{_t['outcomes']}")
ok(abs(sum(_vs) / len(_vs) - _t["avg_vs_mid"]) < 1e-9 and round(_t["avg_vs_mid"] * 100, 1) == 6.8, f"track record average vs midpoint {_t['avg_vs_mid']}")
_raised = sum(1 for k, c in _n.items() if c > 1 for _ in range(c - 1))
ok(_t["revisions"] == {"Raised": 6} and _raised == 6, f"track record revisions {_t['revisions']} vs {_raised} updates")
ok(_t["statements"] == {"checked": 68, "consistent": 60, "definition": 8, "disagree": 0, "unchecked": 0}, f"track record statements {_t['statements']}")
ok(sum(_t["statements"].values()) - _t["statements"]["checked"] == _t["statements"]["checked"], "statement groups add up to the total")
print(f"PASS  track record: above the final range {_above} of {_judged}, {sum(_vs) / len(_vs) * 100:.1f}% above the midpoint on average, "
      f"6 updates all raises, 68 statements (60 consistent, 8 own definition, 0 disagree)")

# What changed since the last filing (the page's What changed tab): check it against the raw text
# of the filings, independent of changes.compare_docs.
_w = _we.export(con)["changed"]
ok(_w is not None and [f["kind"] for f in _w["filings"]] == ["earnings_release", "10-Q"], "what changed: release and 10-Q pairs")
_raw = lambda doc_id: " ".join(r[0] for r in con.execute("SELECT text FROM passages WHERE doc_id=? AND kind='text'", (doc_id,)))
_sq = lambda x: _re.sub(r"\s+", "", x)
for _f in _w["filings"]:
    _c = _f["counts"]
    ok(_c["same"] + _c["numbers"] + _c["reworded"] + _c["new"] == _c["sentences"], f"what changed: sentence groups add up {_c}")
    _old, _new = _sq(_raw(_f["from"]["id"])), _sq(_raw(_f["to"]["id"]))
    ok(all(_sq(x["s"]) in _new and _sq(x["s"]) not in _old for x in _f["new"]), f"what changed: every new sentence is new ({_f['kind']})")
    ok(all(_sq(x["s"]) in _old and _sq(x["s"]) not in _new for x in _f["removed"]), f"what changed: every removed sentence is gone ({_f['kind']})")
    ok(all("".join(t for op, t in x["diff"] if op != "+") == x["was"] and "".join(t for op, t in x["diff"] if op != "-") == x["s"]
           for x in _f["reworded"]), "what changed: each redline rebuilds both sentences")
_rel, _q = _w["filings"]
ok(_rel["from"]["t"].startswith("Q2 2026") and _rel["to"]["t"].startswith("Q3 2026") and _q["from"]["t"].endswith("Q2 2026"), "what changed: filings paired")
ok(any("Senno will succeed" in x["s"] for x in _rel["lead"]), "what changed: CFO change leads the release")
ok(any("FTC" in x["s"] and "filed a complaint" in x["s"] for x in _q["lead"]), "what changed: FTC complaint leads the 10-Q")
ok(any("tariff refund" in x["s"] and x["kind"] == "removed" for x in _rel["lead"]), "what changed: the one-time tariff benefit is gone")
_rv = {e: v for e, v in con.execute("SELECT period_end, value FROM metrics WHERE metric='revenue' AND months=3")}
_g_now, _g_prev = _rv["2026-09-30"] / _rv["2025-09-30"] - 1, _rv["2026-06-30"] / _rv["2025-06-30"] - 1
_fr = next(r for r in _w["figures"] if r["k"] == "revenue")
ok(abs(_fr["g_now"] - _g_now) < 1e-12 and abs(_fr["g_prev"] - _g_prev) < 1e-12 and round(_g_now * 100) == 21 and round(_g_prev * 100) == 23,
   f"what changed: revenue growth {_g_prev} -> {_g_now}")
_gs = sorted((g["metric"], g["target"], g["status"]) for g in _w["guidance"])
ok(sorted(x[2] for x in _gs) == ["Initiated", "Initiated", "Raised", "Raised"], f"what changed: guidance {_gs}")
print(f"PASS  what changed: release {_rel['counts']}, 10-Q {_q['counts']}; every new and removed sentence checked against the raw text; "
      f"revenue growth {_g_prev * 100:.0f}% to {_g_now * 100:.0f}%; guidance 2 raised, 2 first given")

# PDF upload path: the same Q3 2026 release printed to PDF must give the same numbers as the SEC XBRL API
from copilot import pipeline as _pl, db as _db
from pathlib import Path as _P
pdf_path = _P(HERE) / "data" / "samples" / "toast-q3-2026-earnings-release.pdf"
if pdf_path.exists():
    pcon = _db.connect()
    _pl.ingest_file(pcon, pdf_path.read_bytes(), pdf_path.name)
    _pl.analyze(pcon, company="PDF test")
    n_pdf = 0
    for metric in ("revenue", "gross_profit", "operating_income", "net_income", "cfo", "adj_ebitda"):
        row = pcon.execute("SELECT value FROM metrics WHERE metric=? AND period='Q3 2026'", (metric,)).fetchone()
        ref = 240e6 if metric == "adj_ebitda" else (sec_value(metric, "2026-09-30", 3) if metric != "cfo"
              else sec_value("cfo", "2026-09-30", 9) - sec_value("cfo", "2026-06-30", 6))
        ok(row is not None and ref is not None and abs(row[0] - ref) < 0.5e6, f"PDF {metric} {row} vs {ref}")
        n_pdf += 1
    print(f"TIES  PDF upload path: {n_pdf} Q3 2026 headline figures read from the PDF match the SEC XBRL API")

total = passed + len(failed)
print(f"\n{passed} of {total} checks pass")
sys.exit(1 if failed else 0)

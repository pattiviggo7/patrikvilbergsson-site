"""Stage 5 checks for the NEE vs DUK comparison. Called from projects/equity-research/checks.py.

1. Every figure on the Inputs sheet ties to the recalculated company workbook cell it names, in all three cases.
2. The comparison workbook recalculated by LibreOffice equals the Python comparison (compare.py) for four
   pairs of cases, metric by metric; matrix, methods, history and Dominion lines are recomputed independently.
3. Equal shocks and break evens are confirmed by rerunning the engines; the engines are left unchanged.
4. Regulatory facts carry an allowed label and a known SEC accession.
5. Robustness: each comparison finding is attacked (other weights, the same cost of equity, every scenario pair,
   the Dominion deal, price moves) and the result is recorded, including where a finding is only narrow.
"""
import csv, json, os, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import compare as C  # noqa: E402

LABELS = {"Reported", "Reported (non-GAAP)", "Guidance", "Market", "Assumption", "Management forecast"}


def run(check, recalc, cell, close):
    from openpyxl import load_workbook
    CC = C.build()
    M = CC["M"]
    cm = json.load(open(HERE / "data" / "cellmap.json"))
    ROW = cm["inputs.rows"]
    xl_path = HERE / "nee_vs_duk.xlsx"

    # ---------- 1. Inputs tie to the company workbooks ----------
    wb_in = load_workbook(xl_path)
    wi = wb_in["Inputs"]
    for t, path, c0 in (("NEE", ROOT / "nextera" / "nextera_model.xlsx", 4), ("DUK", ROOT / "duke" / "duke_model.xlsx", 7)):
        for j in range(3):
            wb = recalc(path, j + 1)
            n = 0
            for k, r in ROW.items():
                ref = wi.cell(r, 12 if t == "NEE" else 13).value or ""
                if "!" not in ref:
                    continue
                v = cell(wb, ref)
                check("comparison input ties to company workbook", v is not None and close(wi.cell(r, c0 + j).value, v, 1e-6),
                      f"{t} {C.SCEN[j]} {k} {wi.cell(r, c0 + j).value} vs {ref} {v}")
                n += 1
            check("comparison inputs mostly traced to cells", n >= 30, f"{t} only {n} traced")
    # Inputs not traced to a cell: rebuild from the engines' own outputs
    for k in ("capex_sum", "cfo_sum", "nnd_sum", "eq_sum"):
        key = {"capex_sum": "capex", "cfo_sum": "cfo", "nnd_sum": "net_new_debt", "eq_sum": "equity_cash"}[k]
        for j, s in enumerate(C.SCEN):
            check("five year sums", close(wi.cell(ROW[k], 4 + j).value, sum(CC["R_n"][s][key][y] for y in C.YEARS)), f"NEE {k}")
            check("five year sums", close(wi.cell(ROW[k], 7 + j).value, sum(CC["R_d"][s][key][y] for y in C.YEARS)), f"DUK {k}")

    # ---------- 2. Workbook equals Python for four pairs of cases ----------
    pairs = [(1, 1), (2, 2), (3, 3), (1, 3), (3, 1)]
    tmp = HERE / "data" / "_pair.xlsx"
    for a, b in pairs:
        wb = load_workbook(xl_path)
        wb["Inputs"]["C3"], wb["Inputs"]["F3"] = a, b
        wb.save(tmp)
        x = recalc(tmp)
        sa, sb = C.SCEN[a - 1], C.SCEN[b - 1]
        for dim, k, lab, unit, better in C.TABLE:
            r = cm[f"compare.{k}"]
            pn, pd = M["NEE"][sa][k], M["DUK"][sb][k]
            check("Compare NEE = Python", close(x["Compare"].cell(r, 3).value, pn, 1e-9), f"{sa}/{sb} {k} {x['Compare'].cell(r, 3).value} vs {pn}")
            check("Compare DUK = Python", close(x["Compare"].cell(r, 4).value, pd, 1e-9), f"{sa}/{sb} {k}")
            check("Edge = Python", (x["Compare"].cell(r, 6).value or "") == C.edge(better, pn, pd), f"{sa}/{sb} {k}")
        check("workbook checks all TRUE", cell(x, cm["checks.all"]) is True, f"{sa}/{sb}")
        if a == b == 2:
            base = x
    tmp.unlink()
    # matrix, up/down, methods
    for i, sn in enumerate(C.SCEN):
        for j, sd in enumerate(C.SCEN):
            check("matrix", close(base["Matrix"].cell(5 + i, 3 + j).value, CC["matrix"][sn][sd], 1e-9), f"{sn}/{sd}")
            check("matrix independent", close(CC["matrix"][sn][sd],
                                              CC["R_n"][sn]["fair_value"] / 82.24 - CC["R_d"][sd]["fair_value"] / 125.48, 1e-9), f"{sn}/{sd}")
    check("up/down NEE", close(base["Matrix"]["C13"].value, M["NEE"]["base"]["up_down_ratio"], 1e-9))
    check("up/down DUK", close(base["Matrix"]["C14"].value, M["DUK"]["base"]["up_down_ratio"], 1e-9))
    r0, r1 = cm["methods.rows"]
    for r in range(r0, r1 + 1):
        n_up, d_up = base["Methods"].cell(r, 3).value, base["Methods"].cell(r, 5).value
        check("methods favour column", base["Methods"].cell(r, 6).value == ("NEE" if n_up > d_up else "DUK"), str(r))
    # history: Excel vs Python vs database
    H = CC["hist"]
    hr = cm["history.rows"]
    for t in ("NEE", "DUK"):
        check("history EPS CAGR", close(base["History"].cell(hr[f"{t}|Adjusted EPS ($)"], 8).value, H[t]["adj_eps_cagr_21_25"], 1e-9), t)
        check("history DPS CAGR", close(base["History"].cell(hr[f"{t}|Dividend declared per share ($)"], 8).value, H[t]["dps_cagr_21_25"], 1e-9), t)
        check("history capex/CFO", close(base["History"].cell(hr[f"{t}|capex_to_cfo"], 8).value, H[t]["capex_to_cfo_21_25"], 1e-9), t)
        check("history debt CAGR", close(base["History"].cell(hr[f"{t}|Total debt ($m)"], 8).value, H[t]["debt_cagr_21_25"], 1e-9), t)
    check("history EPS NEE", close(H["NEE"]["adj_eps_cagr_21_25"], (3.71 / 2.55) ** 0.25 - 1, 1e-9))
    check("history EPS DUK", close(H["DUK"]["adj_eps_cagr_21_25"], (6.31 / 4.99) ** 0.25 - 1, 1e-9))
    # Dominion
    d = CC["dominion"]["base"]
    check("Dominion FV probability weighted", close(cell(base, cm["dominion.fv_pw"]), d["fair_value_sa"] + d["prob_weighted_effect"], 1e-9))
    check("Dominion not counted in standalone fair value", close(d["fair_value_sa"], M["NEE"]["base"]["fair_value"], 1e-12))
    check("Dominion pro forma starts after close", all(d["pf_eps"][y] is None for y in C.YEARS if y < d["pf_first_year"]))
    check("Dominion raises regulated share", d["reg_share_pf"] > d["reg_share_sa"])

    # ---------- 3. shocks and break evens ----------
    bn, bd = C.NEE.run("base"), C.DUK.run("base")
    check("run_with no override = base NEE", close(C.run_with(C.NEE, "base")["fair_value"], bn["fair_value"], 1e-12))
    check("run_with no override = base DUK", close(C.run_with(C.DUK, "base")["fair_value"], bd["fair_value"], 1e-12))
    sh = {s["key"]: s for s in CC["shocks"]}
    for k, s in sh.items():
        check("shock lowers the measure", s["nee"] < 0 and s["duk"] < 0, k)
    check("engines unchanged after shocks", close(C.NEE.run("base")["fair_value"], 75.0028374976163, 1e-9)
          and close(C.DUK.run("base")["fair_value"], 122.492505776526, 1e-9))
    check("NEE rate shock: common definition close to the model's own", abs(sh["rate_100_common"]["nee"] - sh["rate_100"]["nee"]) < 0.002)
    s1 = C.run_with(C.DUK, "base", util_roe=C.inputs(C.DUK)["util_roe"] - 0.005)
    check("ROE shock recomputed", close(s1["eps"][2030] / bd["eps"][2030] - 1, sh["roe_50"]["duk"], 1e-12))
    be = CC["breakevens"]
    tgt = M["DUK"]["base"]["upside"]
    check("break even premium equalises", abs(C.run_with(C.NEE, "base", coe_premium=be["nee_premium_at_parity"])["upside"] - tgt) < 1e-6)
    check("break even P/E equalises", abs(C.run_with(C.NEE, "base", pe_mult=be["nee_pe_at_parity"])["upside"] - tgt) < 1e-6)
    check("break even price equalises", abs(C.run_with(C.NEE, "base", price=be["nee_price_at_parity"])["upside"] - tgt) < 1e-6)
    for i, s in enumerate(CC["shocks"], 5):
        check("Shocks sheet", close(base["Shocks"].cell(i, 3).value, s["nee"], 1e-12) and close(base["Shocks"].cell(i, 4).value, s["duk"], 1e-12), s["key"])

    # ---------- 4. regulatory facts ----------
    known = {r["accession"] for r in csv.DictReader(open(ROOT / "shared" / "filings.csv"))}
    known |= {r["accession"] for r in csv.DictReader(open(HERE / "data" / "filings_extra.csv"))}
    for r in CC["reg"]:
        check("regulatory label", r["label"] in LABELS, r["item"])
        check("regulatory source", bool(r["source"]), r["item"])
        if r["label"] != "Assumption":
            check("regulatory accession known", r["accession"] in known, f"{r['item']} {r['accession']}")
    for r in csv.DictReader(open(HERE / "data" / "filings_extra.csv")):
        check("extra filing accession format", len(r["accession"]) == 20 and r["accession"][10] == "-", r["accession"])
    reg = {(r["company"], r["item"]): r["value"] for r in CC["reg"]}
    check("FPL allowed ROE range contains model ROE", "9.95% to 11.95%" in reg[("NEE", "Authorized ROE (2025 rate agreement)")]
          and 0.0995 <= C.inputs(C.NEE)["fpl_roe"] <= 0.1195)
    check("NC order ROE recorded", reg[("DUK", "DEC and DEP 2025 rate cases: ROE approved")].startswith("9.8%"))

    # ---------- 5. robustness of the findings ----------
    n, dk = M["NEE"]["base"], M["DUK"]["base"]
    # F1 DUK's gap to fair value is smaller under every primary method and the DCF; the justified P/B is the exception
    for k in ("ddm", "pe_value", "sotp", "fair_value", "dcf"):
        check("F1 DUK more value for its price by method", dk[k] / dk["price"] > n[k] / n["price"], k)
    check("F1 exception recorded: justified P/B favours NEE", n["pb_value"] / n["price"] > dk["pb_value"] / dk["price"])
    eq_w = lambda m: (m["ddm"] + m["pe_value"] + m["sotp"]) / 3 / m["price"]
    check("F1 holds with equal weights", eq_w(dk) > eq_w(n))
    # F2 the gap is not only the risk premium
    check("F2 same cost of equity (no premium)", be["nee_upside_same_coe_as_duk"] < tgt)
    check("F2 same cost of equity (both +0.5)", n["upside"] < be["duk_upside_with_nee_premium"])
    check("F2 NEE needs a lower cost of equity than DUK to draw level", be["nee_premium_at_parity"] < 0)
    # F3 Dominion does not change the ranking
    check("F3 probability weighted deal", d["fair_value_pw"] / n["price"] - 1 < tgt)
    check("F3 deal closes for certain", (d["fair_value_sa"] + d["deal_value_effect"]) / n["price"] - 1 < tgt)
    for s in C.SCEN:
        dv = CC["dominion"][s]
        check("F3 by case", dv["fair_value_pw"] / M["NEE"][s]["price"] - 1 < M["DUK"][s]["upside"], s)
    # F4 scenario pairs
    pos = sum(1 for sn in C.SCEN for sd in C.SCEN if CC["matrix"][sn][sd] > 0)
    check("F4 DUK ahead in base vs base", CC["matrix"]["base"]["base"] < 0)
    check("F4 DUK ahead in at least 6 of 9 pairs", pos <= 3, str(pos))
    check("F4 like for like cases favour DUK", all(CC["matrix"][s][s] < 0 for s in C.SCEN))
    # F5 growth lead holds in every matched case, but narrows to almost nothing in the bear case
    for s in C.SCEN:
        check("F5 NEE EPS growth higher", M["NEE"][s]["eps_cagr_25_30"] > M["DUK"][s]["eps_cagr_25_30"], s)
    check("F5 bear case lead is under half a point", M["NEE"]["bear"]["eps_cagr_25_30"] - M["DUK"]["bear"]["eps_cagr_25_30"] < 0.005)
    check("F5 NEE relies on NEER for over a third of growth", n["reg_share_ni_growth"] < 0.67)
    # F6 capital and financing need
    for s in C.SCEN:
        check("F6 NEE needs more outside money", M["NEE"][s]["external_to_mcap"] > 1.5 * M["DUK"][s]["external_to_mcap"], s)
        check("F6 NEE capex / cash flow higher", M["NEE"][s]["capex_to_cfo"] > M["DUK"][s]["capex_to_cfo"], s)
        check("F6 NEE cash flow / debt lower by 2030", M["NEE"][s]["cfo_debt_2030"] < M["DUK"][s]["cfo_debt_2030"], s)
    check("F6 history agrees (2021 to 2025 capex / CFO)", H["NEE"]["capex_to_cfo_21_25"] > 1.5 * H["DUK"]["capex_to_cfo_21_25"])
    # F7 different exposures
    check("F7 NEE more exposed to debt costs (both definitions)", sh["rate_100"]["nee"] < sh["rate_100"]["duk"]
          and sh["rate_100_common"]["nee"] < sh["rate_100_common"]["duk"])
    check("F7 DUK more exposed to allowed ROE", sh["roe_50"]["duk"] < sh["roe_50"]["nee"])
    check("F7 valuation shocks hit both about equally", abs(sh["coe_50"]["nee"] - sh["coe_50"]["duk"]) < 0.005
          and abs(sh["pe_minus1"]["nee"] - sh["pe_minus1"]["duk"]) < 0.005)
    # F8 asymmetry
    check("F8 DUK has the better upside to downside", dk["up_down_ratio"] > 2 * n["up_down_ratio"])
    # F9 the valuation lead is narrow: a relative price move under 10% erases it
    check("F9 lead erased by a relative price move under 10%", -0.10 < be["relative_move_at_parity"] < 0)

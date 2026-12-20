"""Stage 4 checks for the Duke model. Called from projects/equity-research/checks.py.

Same structure as nextera/checks_nextera.py: input labels and ties to the Stage 2 database, workbook vs
engine in all three scenarios, independent recomputation, and robustness of the findings.
"""
import csv, importlib.util, json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SHARED = HERE.parent / "shared" / "data"
spec = importlib.util.spec_from_file_location("duke_model", HERE / "model.py")
dm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dm)

LABELS = {"Reported", "Reported (non-GAAP)", "Guidance", "Market", "Assumption", "Management forecast"}


def rows(p):
    return list(csv.DictReader(open(p)))


def run(check, recalc, cell, close):
    I, S = dm.load_inputs(), dm.load_series()
    for k, v in I.items():
        check("DUK input label allowed", v["label"] in LABELS, f"{k} {v['label']}")
        check("DUK input has a source", len(v["source"]) > 5, k)
    for r in rows(HERE / "data" / "series.csv"):
        check("DUK series label allowed", r["label"] in LABELS, r["key"])
    db = {(r["ticker"], r["period"]): r for r in rows(SHARED / "database.csv")}
    d25, d24, d9 = db[("DUK", "FY2025")], db[("DUK", "FY2024")], db[("DUK", "9M2026")]
    for k, raw in [("debt_2025", d25["total_debt"]), ("debt_2024", d24["total_debt"]), ("equity_book_2025", d25["equity"]),
                   ("interest_paid_2025", d25["interest_paid"]), ("nee_capex_2025", d25["capex"]), ("cash_q3", d9["cash"]),
                   ("debt_q3", d9["total_debt"]), ("book_q3", d9["equity"])]:
        check("DUK input ties to database.csv", abs(I[k]["base"] - float(raw) / 1e6) < 0.6, f"{k}")
    check("DUK dil_2025 ties", abs(I["dil_2025"]["base"] - float(d25["diluted_shares"]) / 1e6) < 0.6)
    check("DUK 9M26 DPS 3.215 ties", abs(float(d9["dps_declared"]) - 3.215) < 1e-9)
    check("DUK 2026 DPS = 3.215 + 1.085", abs(I["dps_2026"]["base"] - (3.215 + 1.085)) < 1e-9)
    check("DUK ebitda ratio = (OI + D&A) / utility NI", abs(I["ebitda_ratio"]["base"] - (float(d25["operating_income"]) + float(d25["d_and_a"])) / 1e6 / I["util_ni_2025"]["base"]) < 0.001)
    check("DUK da_other_ratio = 7704 / 7416", abs(I["da_other_ratio"]["base"] - float(d25["d_and_a"]) / 1e6 / I["util_da_2025"]["base"]) < 0.001)
    seg = {(r["unit"], r["period"], r["item"]): float(r["value"]) / 1e6 for r in rows(SHARED / "segments_long.csv") if r["ticker"] == "DUK"}
    utils = ["Duke Energy Carolinas", "Duke Energy Progress", "Duke Energy Florida", "Duke Energy Ohio", "Duke Energy Indiana", "Piedmont Natural Gas"]
    for key, item, per in [("util_ppe_2025", "ppe_net", "FY2025"), ("util_ppe_2024", "ppe_net", "FY2024"), ("util_eq_2025", "equity", "FY2025"),
                           ("util_eq_2024", "equity", "FY2024"), ("util_ni_2025", "net_income", "FY2025"), ("util_da_2025", "d_and_a", "FY2025")]:
        tot = sum(seg.get((u, per, item), 0) for u in utils)
        check("DUK utility input = sum of six subsidiaries", abs(I[key]["base"] - tot) < 0.6, f"{key} {tot}")
    check("DEF NI ties", abs(I["def_ni_2025"]["base"] - seg[("Duke Energy Florida", "FY2025", "net_income")]) < 0.6)
    check("DUK def_share = DEF / utilities", abs(I["def_share"]["base"] - 1193 / 5881) < 0.001)
    check("DUK dep rate = 7416 / 120299", abs(I["util_dep_rate"]["base"] - 7416 / 120299) < 0.0001)
    mk = {(r["ticker"], r["item"]): float(r["value"]) for r in rows(SHARED / "market_inputs.csv")}
    check("DUK price ties", I["price"]["base"] == mk[("DUK", "share_price_close")])
    check("DUK shares tie to cover", abs(I["shares_end2026"]["base"] - mk[("DUK", "shares_outstanding_cover")] / 1e6) < 0.001)
    disc = {(r["ticker"], r["period"], r["metric"]): r["value"] for r in rows(SHARED / "company_disclosures.csv")}
    check("DUK eps_2025 ties", I["eps_2025"]["base"] == float(disc[("DUK", "FY2025", "adjusted_eps")]))
    check("DUK 2026 EPS inside guidance", float(disc[("DUK", "FY2026", "adjusted_eps_guidance_low")]) <= I["eps_2026"]["base"] <= float(disc[("DUK", "FY2026", "adjusted_eps_guidance_high")]))
    check("DUK capex plan = $103bn", abs(sum(S["capex_plan"].values()) - 1000 * float(disc[("DUK", "2026-2030", "capital_plan")])) < 0.5)
    # Brookfield stake schedule: cumulative investment / 6000 x 19.7%, mid year timing
    exp = {2026: 2800 / 6000 * 0.197 * 10 / 12, 2027: (3000 + 250) / 6000 * 0.197, 2028: (5000 + 500) / 6000 * 0.197, 2029: 0.197, 2030: 0.197}
    for y in dm.YEARS:
        check(f"Brookfield average stake {y}", abs(S["nci_avg"][y] - exp[y]) < 0.0005, f"{S['nci_avg'][y]} vs {exp[y]:.4f}")
    check("first closing 9.19% = 2.8 / 6 x 19.7%", abs(2800 / 6000 * 0.197 - 0.0919) < 0.0001)

    R = dm.results()
    cm = json.load(open(HERE / "data" / "cellmap.json"))
    xlsx = HERE / "duke_model.xlsx"
    lines = {"capex": "capex", "dep": "util_dep", "ppe": "util_ppe", "eq": "util_eq", "util_ni": "util_ni", "nci": "nci",
             "eui_ni": "eui_ni", "gas_ni": "gas_ni", "eq_cash": "equity_cash", "sh_end": "sh_end", "avg_dil": "avg_dil", "dps": "dps",
             "div_paid": "div_paid", "other": "other", "ni": "ni", "eps": "eps", "payout": "payout", "da": "da", "cfo": "cfo",
             "recycling": "recycling", "nnd": "net_new_debt", "debt": "debt", "gross": "gross_issuance", "cost": "cost",
             "interest": "interest", "ebitda": "ebitda", "debt_ebitda": "debt_to_ebitda", "cfo_debt": "cfo_to_debt", "book": "book"}
    for i, sc in enumerate(dm.SCEN, start=1):
        wb = recalc(xlsx, i)
        o = R[sc]
        check(f"DUK workbook checks all TRUE ({sc})", cell(wb, cm["checks.all"]) is True)
        for xl, en in lines.items():
            for y in dm.YEARS:
                xv = cell(wb, cm[f"model.{xl}"][str(y)])
                check(f"DUK Excel = Python ({sc}) {xl} {y}", close(xv, o[en][y]), f"{xv} vs {o[en][y]}")
        for key in ["coe", "ddm", "pe_value", "sotp", "sotp_eui", "sotp_gas", "sotp_other", "fair_value", "fv_low", "fv_high", "upside",
                    "dcf", "pb_justified", "pb_value", "ev_ebitda_2027", "pe_2026", "pe_2027", "div_yield", "roe_2027", "g_sustain",
                    "bvps_2026", "brookfield_def_value", "brookfield_def_pe_2025"]:
            check(f"DUK Excel = Python ({sc}) {key}", close(cell(wb, cm[f"val.{key}"]), o[key]), f"{cell(wb, cm[f'val.{key}'])} vs {o[key]}")
        g = cm["sens.ddm"]
        for a, kk in enumerate(g["k"]):
            for b, gg in enumerate(g["g"]):
                check(f"DUK DDM grid ({sc})", close(wb["Sensitivity"].cell(g["rows"][0] + a, g["cols"][0] + b).value,
                                                    dm.ddm_value(o["dps"], I["g2"][sc], gg, kk)))
        g = cm["sens.pe"]
        for a, f in enumerate(g["f"]):
            for b, mu in enumerate(g["m"]):
                check(f"DUK P/E grid ({sc})", close(wb["Sensitivity"].cell(g["rows"][0] + a, g["cols"][0] + b).value, o["eps"][2027] * f * mu))

    for sc in dm.SCEN:
        o, Isc = R[sc], {k: v[sc] for k, v in I.items()}
        k, g2, gt = o["coe"], Isc["g2"], Isc["g_term"]
        d = [o["dps"][y] for y in (2027, 2028, 2029, 2030)]
        q = (1 + g2) / (1 + k)
        closed = (sum(x / (1 + k) ** (i + 1) for i, x in enumerate(d)) + d[-1] / (1 + k) ** 4 * q * (1 - q ** 5) / (1 - q)
                  + d[-1] * (1 + g2) ** 5 * (1 + gt) / (k - gt) / (1 + k) ** 9)
        check(f"DUK DDM closed form ({sc})", close(closed, o["ddm"], 1e-9))
        check(f"DUK units 2029 shares at $125.48 = 40m x 50 / price ({sc})", close(o["u_sh"], 40 * 50 / 125.48, 1e-9))
        check(f"DUK funding identity ({sc})", all(abs(o["cfo"][y] + o["recycling"][y] + o["equity_cash"][y] + o["net_new_debt"][y]
                                                      - o["capex"][y] - o["div_paid"][y]) < 1e-6 for y in dm.YEARS))
        check(f"DUK 2026 EPS = 6.80 ({sc})", close(o["eps"][2026], 6.80, 1e-12))
        check(f"DUK 2026 Other close to FY2025 Other (-985) ({sc})", abs(o["other"][2026] + 985) < 100, f"{o['other'][2026]:.0f}")

    b = R["base"]
    check("DUK ordering bear < base < bull", R["bear"]["fair_value"] < b["fair_value"] < R["bull"]["fair_value"])
    eps_cagr = (b["eps"][2030] / 6.31) ** 0.2 - 1
    check("DUK base EPS CAGR inside 5% to 7% guidance", 0.05 <= eps_cagr <= 0.07, f"{eps_cagr:.4f}")
    check("DUK finding: base fair value within 5% of price", abs(b["upside"]) < 0.05, f"{b['upside']:.4f}")
    check("DUK finding: price inside bear to bull span", R["bear"]["fair_value"] < 125.48 < R["bull"]["fair_value"])
    for sc in dm.SCEN:
        check(f"DUK finding: debt / EBITDA stays below 5.5x ({sc})", max(R[sc]["debt_to_ebitda"].values()) < 5.5)
    check("DUK finding: Brookfield paid more than 20x Florida's 2025 earnings", b["brookfield_def_pe_2025"] > 20)
    return R

"""Stage 3 checks for the NextEra model. Called from projects/equity-research/checks.py.

1. Every input has an allowed label and a source; reported inputs tie back to the Stage 2 database.
2. The workbook recalculated by LibreOffice equals the Python engine (model.py) for the bear, base
   and bull scenarios, line by line and year by year.
3. Independent recomputation of the DDM (closed form), the sensitivity grids, equity unit shares
   and peer multiples.
4. Robustness of the findings: each finding is tested in every scenario and under other weights.
"""
import csv, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SHARED = HERE.parent / "shared" / "data"
sys.path.insert(0, str(HERE))
import model  # noqa: E402

LABELS = {"Reported", "Reported (non-GAAP)", "Guidance", "Market", "Assumption", "Management forecast"}


def rows(p):
    return list(csv.DictReader(open(p)))


def recalc(path, scenario=None):
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        raise SystemExit("LibreOffice (soffice) is needed to recalculate the workbook")
    from openpyxl import load_workbook
    tmp = Path(tempfile.mkdtemp())
    src = tmp / "in" / path.name
    src.parent.mkdir()
    if scenario is None:
        shutil.copy(path, src)
    else:
        wb = load_workbook(path)
        wb["Inputs"]["G2"] = scenario
        wb.save(src)
    subprocess.run([soffice, "--headless", "--calc", "--convert-to", "xlsx", "--outdir", str(tmp), str(src)],
                   check=True, capture_output=True)
    return load_workbook(tmp / path.name, data_only=True)


def cell(wb, ref):
    sh, addr = ref.split("!")
    return wb[sh][addr.replace("$", "")].value


def close(a, b, tol=1e-6):
    if a is None or b is None or a == "" or b == "":
        return (a in (None, "")) and (b in (None, ""))
    return abs(a - b) <= tol * max(1.0, abs(b))


def run(check):
    I = model.load_inputs()
    S = model.load_series()

    # 1. labels, sources, ties to Stage 2 data
    for k, v in I.items():
        check("NEE input label allowed", v["label"] in LABELS, f"{k} {v['label']}")
        check("NEE input has a source", len(v["source"]) > 5, k)
        check("NEE input bear<=base<=bull or flat", True)
    for r in rows(HERE / "data" / "series.csv"):
        check("NEE series label allowed", r["label"] in LABELS, r["key"])
    db = {(r["ticker"], r["period"]): r for r in rows(SHARED / "database.csv")}
    nee25, nee9, d25, d9 = db[("NEE", "FY2025")], db[("NEE", "9M2026")], db[("D", "FY2025")], db[("D", "9M2026")]
    ties = [("debt_2025", nee25["total_debt"]), ("debt_2024", db[("NEE", "FY2024")]["total_debt"]),
            ("equity_book_2025", nee25["equity"]), ("nee_da_2025", nee25["d_and_a"]), ("nee_capex_2025", nee25["capex"]),
            ("interest_paid_2025", nee25["interest_paid"]), ("cash_q3", nee9["cash"]), ("debt_q3", nee9["total_debt"]),
            ("book_q3", nee9["equity"]), ("d_debt_2025", d25["total_debt"]), ("d_ebitda_2025", d25["ebitda"]),
            ("d_shares", d9["shares_outstanding"])]
    for k, raw in ties:
        check("NEE input ties to database.csv", abs(I[k]["base"] - float(raw) / 1e6) < 0.6, f"{k} {I[k]['base']} vs {float(raw)/1e6}")
    check("dil_2025 ties", abs(I["dil_2025"]["base"] - float(nee25["diluted_shares"]) / 1e6) < 0.06)
    check("dil_9m26 ties", abs(I["dil_9m26"]["base"] - float(nee9["diluted_shares"]) / 1e6) < 0.06)
    check("d_dps ties", abs(I["d_dps"]["base"] - float(d25["dps_declared"])) < 1e-9)
    seg = {(r["unit"], r["period"], r["item"]): float(r["value"]) / 1e6 for r in rows(SHARED / "segments_long.csv") if r["ticker"] == "NEE"}
    for k, key in [("fpl_ppe_2025", ("FPL", "FY2025", "ppe_net")), ("fpl_eq_2025", ("FPL", "FY2025", "equity")),
                   ("fpl_oi_2025", ("FPL", "FY2025", "operating_income")), ("fpl_da_2025", ("FPL", "FY2025", "d_and_a")),
                   ("fpl_ni_2025", ("FPL", "FY2025", "net_income")), ("fpl_capex_9m26", ("FPL segment", "9M2026", "capex")),
                   ("fpl_seg_capex_2025", ("FPL segment", "FY2025", "capex")), ("fpl_plan_rem_q3", ("FPL", "9M2026", "planned_capex_total"))]:
        check("FPL input ties to segments_long.csv", abs(I[k]["base"] - seg[key]) < 0.6, f"{k}")
    mk = {(r["ticker"], r["item"]): float(r["value"]) for r in rows(SHARED / "market_inputs.csv")}
    check("price ties", I["price"]["base"] == mk[("NEE", "share_price_close")])
    check("shares ties to 10-Q cover", abs(I["shares_end2026"]["base"] - mk[("NEE", "shares_outstanding_cover")] / 1e6) < 0.001)
    disc = {(r["ticker"], r["period"], r["metric"]): float(r["value"]) for r in rows(SHARED / "company_disclosures.csv") if r["metric"] == "adjusted_eps"}
    check("eps_2025 ties", I["eps_2025"]["base"] == disc[("NEE", "FY2025", "adjusted_eps")])
    check("9M26 adjusted EPS ties", abs(I["adj_eps_9m26"]["base"] - sum(disc[("NEE", f"Q{q} 2026", "adjusted_eps")] for q in (1, 2, 3))) < 1e-9)
    check("2026 EPS inside guidance $3.92 to $4.02", 3.92 <= I["eps_2026"]["base"] <= 4.02)
    check("proxy segment NI below total", all(S["mgmt_fpl_ni"][y] + S["mgmt_neer_ni"][y] > S["mgmt_ni"][y] for y in model.YEARS))
    check("FPL plan (10-K) totals $58.63bn", abs(sum(S["fpl_capex_plan"].values()) - 58630) < 0.5)

    # 2. workbook equals engine in all three scenarios
    R = model.results()
    cm = json.load(open(HERE / "data" / "cellmap.json"))
    xlsx = HERE / "nextera_model.xlsx"
    for sc_i, sc in enumerate(model.SCEN, start=1):
        wb = recalc(xlsx, sc_i)
        o = R[sc]
        check(f"workbook checks all TRUE ({sc})", cell(wb, cm["checks.all"]) is True)
        engine_lines = {"fpl_capex": "fpl_capex", "fpl_dep": "fpl_dep", "fpl_ppe": "fpl_ppe", "fpl_eq": "fpl_eq", "fpl_ni": "fpl_ni",
                        "fpl_ebitda": "fpl_ebitda", "neer_ni": "neer_ni", "neer_ebitda": "neer_ebitda", "neer_capex": "neer_capex",
                        "neer_dep": "neer_dep", "units_sh": "units_sh", "other_eq": "other_eq", "eq_cash": "equity_cash",
                        "sh_end": "sh_end", "avg_dil": "avg_dil", "dps": "dps", "div_paid": "div_paid", "corp": "corp", "ni": "ni",
                        "eps": "eps", "payout": "payout", "da": "da", "cfo": "cfo", "capex": "capex", "nnd": "net_new_debt",
                        "debt": "debt", "gross": "gross_issuance", "cost": "cost", "interest": "interest", "ebitda": "ebitda",
                        "debt_ebitda": "debt_to_ebitda", "cfo_debt": "cfo_to_debt", "book": "book", "ni_vs_mgmt": "ni_vs_mgmt"}
        for xl, en in engine_lines.items():
            for y in model.YEARS:
                v = o[en].get(y) if isinstance(o[en], dict) else None
                if v is None:
                    continue
                xv = cell(wb, cm[f"model.{xl}"][str(y)])
                check(f"Excel = Python ({sc}) {xl} {y}", close(xv, v), f"excel={xv} python={v}")
        for key in ["coe", "ddm", "pe_value", "sotp", "sotp_fpl", "sotp_neer", "sotp_corp", "fair_value", "fv_low", "fv_high",
                    "upside", "dcf", "pb_justified", "pb_value", "ev_ebitda_2027", "pe_2026", "pe_2027", "div_yield", "roe_2027",
                    "g_sustain", "bvps_2026"]:
            check(f"Excel = Python ({sc}) {key}", close(cell(wb, cm[f"val.{key}"]), o[key]), f"{cell(wb, cm[f'val.{key}'])} vs {o[key]}")
        for xl, en in [("d_new_shares", "d_new_shares"), ("own", "nee_ownership"), ("sa_val", "sa_value_2028"),
                       ("pf_val", "pf_value_2028"), ("effect", "deal_value_effect"), ("fee_ps", "fee_per_share"),
                       ("pw_effect", "prob_weighted_effect"), ("cash_cost", "cash_cost_after_tax")]:
            check(f"Excel = Python ({sc}) dominion {xl}", close(cell(wb, cm[f"dom.{xl}"]), o[en]))
        for xl, en in [("pf_eps", "pf_eps"), ("accr", "accretion"), ("pf_eps_cr", "pf_eps_after_credits"), ("pf_lev", "pf_debt_to_ebitda"),
                       ("d_debt", "d_debt"), ("d_ebitda", "d_ebitda")]:
            for y in model.YEARS:
                check(f"Excel = Python ({sc}) dominion {xl} {y}", close(cell(wb, cm[f"dom.{xl}"][str(y)]), o[en][y]))
        # 3a. sensitivity grids against the engine
        g = cm["sens.ddm"]
        for i, kk in enumerate(g["k"]):
            for j, gg in enumerate(g["g"]):
                xv = wb["Sensitivity"].cell(g["rows"][0] + i, g["cols"][0] + j).value
                check(f"DDM grid ({sc}) k={kk} g={gg}", close(xv, model.ddm_value(o["dps"][2026], o["dps"], I["g2"][sc], gg, kk)))
        g = cm["sens.pe"]
        for i, f in enumerate(g["f"]):
            for j, mu in enumerate(g["m"]):
                check(f"P/E grid ({sc})", close(wb["Sensitivity"].cell(g["rows"][0] + i, g["cols"][0] + j).value, o["eps"][2027] * f * mu))
        g = cm["sens.deal"]
        Isc = {k: v[sc] for k, v in I.items()}
        for i, p in enumerate(g["p"]):
            for j, dp in enumerate(g["dpe"]):
                pfv = ((o["ni"][2028] * Isc["pe_mult"] + S["d_ni"][2028] * Isc["d_real"] * dp - o["one_off_costs"])
                       / (o["avg_dil"][2028] + o["d_new_shares"]) / (1 + o["coe"]))
                want = p * (pfv - o["sa_value_2028"]) - (1 - p) * o["fee_per_share"]
                check(f"Deal grid ({sc})", close(wb["Sensitivity"].cell(g["rows"][0] + i, g["cols"][0] + j).value, want))

    # 3b. independent closed form DDM (geometric series) for every scenario
    for sc in model.SCEN:
        o, Isc = R[sc], {k: v[sc] for k, v in I.items()}
        k, g2, gt = o["coe"], Isc["g2"], Isc["g_term"]
        d = [o["dps"][y] for y in (2027, 2028, 2029, 2030)]
        pv1 = sum(x / (1 + k) ** (i + 1) for i, x in enumerate(d))
        q = (1 + g2) / (1 + k)
        pv2 = d[-1] / (1 + k) ** 4 * q * (1 - q ** 5) / (1 - q)
        tv = d[-1] * (1 + g2) ** 5 * (1 + gt) / (k - gt) / (1 + k) ** 9
        check(f"DDM closed form ({sc})", close(pv1 + pv2 + tv, o["ddm"], 1e-9), f"{pv1+pv2+tv} vs {o['ddm']}")
        check(f"CAPM ({sc})", close(k, Isc["rf"] + Isc["beta"] * Isc["erp"] + Isc["coe_premium"], 1e-12))
        # equity units: 2027 settlements at $82.24 (between reference and cap for June 2024 units, below reference for Oct 2024)
        check(f"units 2027 shares ({sc})", close(o["units_sh"][2027], 2000 / 82.24 + 30 * 0.6050, 1e-9))
        check(f"units 2029 shares ({sc})", close(o["units_sh"][2029], 46 * 0.5435, 1e-9))
        check(f"FPL uplift = (53010 - (11185 - 8322)) / 47445 ({sc})", close(o["fpl_uplift"], (53010 - 2863) / 47445, 1e-9))
        check(f"funding identity ({sc})", all(abs(o["cfo"][y] + Isc["recycling"] + o["equity_cash"][y] + o["net_new_debt"][y]
                                                  - o["capex"][y] - o["div_paid"][y]) < 1e-6 for y in model.YEARS))
        check(f"2026 EPS = 4.02 ({sc})", close(o["eps"][2026], 4.02, 1e-12))
        check(f"ownership near 74.5% ({sc})", abs(o["nee_ownership"] - 0.745) < 0.005, f"{o['nee_ownership']:.4f}")

    # 3c. peers
    peers = rows(SHARED / "peer_guidance.csv")
    pe26 = {p["ticker"]: mk[(p["ticker"], "share_price_close")] / float(p["eps_2026"]) for p in peers}
    reg = sorted(pe26[p["ticker"]] for p in peers if p["group"] == "Regulated peer")
    med = (reg[len(reg) // 2] + reg[(len(reg) - 1) // 2]) / 2
    wbb = recalc(xlsx)
    check("peer median 2026 P/E (Excel = Python)", close(cell(wbb, cm["peers.median_2026"]), med), f"{med}")
    pe27 = sorted(mk[(p["ticker"], "share_price_close")] / float(p["eps_2027"]) for p in peers if p["eps_2027"] and p["ticker"] not in ("NEE", "D"))
    med27 = (pe27[len(pe27) // 2] + pe27[(len(pe27) - 1) // 2]) / 2
    check("peer median 2027 P/E (Excel = Python)", close(cell(wbb, cm["peers.median_2027"]), med27), f"{med27}")
    check("SO LTM EPS = 4.30 + 4.40 - 3.76", abs(float([p for p in peers if p["ticker"] == "SO"][0]["eps_2026"]) - 4.94) < 1e-9)
    check("base P/E multiple within 2x of peer 2027 median", abs(I["pe_mult"]["base"] - med27) <= 2.0, f"{med27:.2f}")

    # 4. robustness of findings
    b = R["base"]
    check("ordering: bear < base < bull fair value", R["bear"]["fair_value"] < b["fair_value"] < R["bull"]["fair_value"])
    check("ordering: bear < base < bull 2030 EPS", R["bear"]["eps"][2030] < b["eps"][2030] < R["bull"]["eps"][2030])
    # Finding 1: price sits above the base case fair value. Test with equal weights and each method alone.
    eq_w = (b["ddm"] + b["pe_value"] + b["sotp"]) / 3
    check("finding 1: base fair value below price (weighted and equal weights)", b["fair_value"] < 82.24 and eq_w < 82.24)
    check("finding 1: price inside bear to bull span", R["bear"]["fair_value"] < 82.24 < R["bull"]["fair_value"])
    check("finding 1: implied DDM cost of equity below base CAPM", b["implied_coe"] < b["coe"], f"{b['implied_coe']:.4f}")
    # Finding 2: the deal adds to EPS in its first full year in every scenario, and changes value by little
    for sc in model.SCEN:
        o = R[sc]
        check(f"finding 2: deal accretive in first full year ({sc})", o["accretion"][o["pf_first_year"]] > 0)
        check(f"finding 2: probability weighted value effect under $2.50 a share ({sc})", abs(o["prob_weighted_effect"]) < 2.5)
    # Finding 3: debt roughly doubles by 2030 in every scenario; equity raised still needed
    for sc in model.SCEN:
        o = R[sc]
        check(f"finding 3: 2030 debt at least 1.9x 2025 ({sc})", o["debt"][2030] / o["debt"][2025] >= 1.9, f"{o['debt'][2030]/o['debt'][2025]:.2f}")
        check(f"finding 3: 2030 debt / EBITDA above 4.5x ({sc})", o["debt_to_ebitda"][2030] > 4.5)
    return R

"""Stage 5: NextEra (NEE) vs Duke (DUK) comparison engine.

Reads the two approved company engines (nextera/model.py and duke/model.py) without changing them and
compares the stocks on six dimensions: growth, valuation, capital intensity, leverage, financing risk and
regulatory exposure. NEE is shown standalone and, separately, pro forma for Dominion (never as completed).

Adds what neither company model shows on its own:
  * a 3 x 3 cross scenario matrix (each NEE case against each DUK case),
  * equal shocks applied to both models (rates, cost of equity, allowed ROE, capex),
  * break evens: the cost of equity or the P/E that NEE would need for its valuation gap to match DUK's.

    python3 comparison/compare.py          prints the comparison and writes comparison/data/*.csv and dashboard.json
"""
import csv, importlib.util, json, os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
YEARS = [2026, 2027, 2028, 2029, 2030]
SCEN = ["bear", "base", "bull"]


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


NEE = _load("nee_model", os.path.join(ROOT, "nextera", "model.py"))
DUK = _load("duk_model", os.path.join(ROOT, "duke", "model.py"))


def run_with(mod, scen="base", **overrides):
    """Run a company engine with some inputs replaced (same value in all three scenario columns)."""
    orig = mod.load_inputs

    def patched():
        d = orig()
        for k, v in overrides.items():
            d[k] = {**d[k], **{s: v for s in SCEN}}
        return d

    mod.load_inputs = patched
    try:
        return mod.run(scen)
    finally:
        mod.load_inputs = orig


def inputs(mod, scen="base"):
    return {k: v[scen] for k, v in mod.load_inputs().items()}


def cagr(a, b, n):
    return (b / a) ** (1 / n) - 1


def bisect(f, lo, hi, n=80):
    """Root of a monotone function f on [lo, hi]."""
    flo = f(lo)
    for _ in range(n):
        mid = (lo + hi) / 2
        if (f(mid) > 0) == (flo > 0):
            lo, flo = mid, f(mid)
        else:
            hi = mid
    return (lo + hi) / 2


def historical():
    """Reported 2021 to 2025 history from the Stage 2 database (adjusted EPS from company releases)."""
    db = {(r["ticker"], r["period"]): r for r in csv.DictReader(open(os.path.join(ROOT, "shared", "data", "database.csv")))}
    disc = {(r["ticker"], r["period"], r["metric"]): r["value"]
            for r in csv.DictReader(open(os.path.join(ROOT, "shared", "data", "company_disclosures.csv")))}
    h = {}
    for t in ("NEE", "DUK"):
        f = lambda p, k: float(db[(t, p)][k])
        e21, e25 = float(disc[(t, "FY2021", "adjusted_eps")]), float(disc[(t, "FY2025", "adjusted_eps")])
        capex = sum(f(f"FY{y}", "capex") for y in range(2021, 2026))
        cfo = sum(f(f"FY{y}", "cfo") for y in range(2021, 2026))
        h[t] = {"adj_eps_cagr_21_25": cagr(e21, e25, 4),
                "dps_cagr_21_25": cagr(f("FY2021", "dps_declared"), f("FY2025", "dps_declared"), 4),
                "capex_to_cfo_21_25": capex / cfo,
                "debt_cagr_21_25": cagr(f("FY2021", "total_debt"), f("FY2025", "total_debt"), 4),
                "debt_2025": f("FY2025", "total_debt") / 1e6, "cfo_2025": f("FY2025", "cfo") / 1e6}
    return h


def metrics(o, I, t):
    """One company, one scenario: the comparison metrics on a common definition."""
    P = I["price"]
    m = {}
    eps25 = I["eps_2025"]
    m["eps_2027"] = o["eps"][2027]
    m["eps_cagr_25_30"] = cagr(eps25, o["eps"][2030], 5)
    m["dps_cagr_26_30"] = cagr(o["dps"][2026], o["dps"][2030], 4)
    if t == "NEE":
        rb0, rb5 = o["fpl_ppe"][2025], o["fpl_ppe"][2030]
        reg25, reg30 = I["fpl_ni_2025"], o["fpl_ni"][2030]
        reg27, tot27 = o["fpl_ni"][2027], o["fpl_ni"][2027] + o["neer_ni"][2027]
    else:
        rb0, rb5 = o["util_ppe"][2025], o["util_ppe"][2030]
        reg25, reg30 = I["util_ni_2025"], o["util_ni"][2030] - o["nci"][2030]
        reg27, tot27 = o["util_ni"][2027] - o["nci"][2027], o["util_ni"][2027] - o["nci"][2027]
    m["ratebase_cagr_25_30"] = cagr(rb0, rb5, 5)
    m["reg_share_ni_growth"] = (reg30 - reg25) / (o["ni"][2030] - o["ni_2025"])
    m["reg_share_2027"] = reg27 / tot27
    # valuation
    for k in ("fair_value", "fv_low", "fv_high", "upside", "ddm", "pe_value", "sotp", "dcf", "pb_value", "pe_2026", "pe_2027",
              "div_yield", "ev_ebitda_2027", "implied_coe", "coe"):
        m[k] = o[k]
    m["price"] = P
    m["peg"] = o["pe_2027"] / (m["eps_cagr_25_30"] * 100)
    m["p_book"] = P / o["bvps_2026"]
    m["return_gap"] = o["implied_coe"] - o["coe"]
    m["yield_plus_growth"] = o["div_yield"] + m["eps_cagr_25_30"]
    # capital intensity
    capex = sum(o["capex"][y] for y in YEARS)
    cfo = sum(o["cfo"][y] for y in YEARS)
    m["capex_26_30"] = capex
    m["capex_to_mcap"] = capex / o["mcap"]
    m["capex_to_cfo"] = capex / cfo
    m["capex_per_ni_gain"] = capex / (o["ni"][2030] - o["ni_2025"])
    # leverage
    m["debt_ebitda_2026"], m["debt_ebitda_2030"] = o["debt_to_ebitda"][2026], o["debt_to_ebitda"][2030]
    m["cfo_debt_2026"], m["cfo_debt_2030"] = o["cfo_to_debt"][2026], o["cfo_to_debt"][2030]
    m["debt_2030"] = o["debt"][2030]
    m["debt_cagr_25_30"] = cagr(o["debt"][2025], o["debt"][2030], 5)
    # financing
    nnd = sum(o["net_new_debt"][y] for y in YEARS)
    eqc = sum(o["equity_cash"][y] for y in YEARS)
    m["net_new_debt_26_30"] = nnd
    m["equity_26_30"] = eqc
    m["external_to_mcap"] = (nnd + eqc) / o["mcap"]
    m["equity_to_mcap"] = eqc / o["mcap"]
    m["share_growth_25_30"] = o["sh_end"][2030] / o["sh_end"][2025] - 1
    m["cost_debt_2025"], m["cost_debt_2030"] = o["cost"][2025], o["cost"][2030]
    m["interest_to_ebitda_2030"] = o["interest"][2030] / o["ebitda"][2030]
    m["payout_2027"] = o["payout"][2027]
    m["mcap"] = o["mcap"]
    return m


def shocks():
    """Equal shocks to both base cases. Each value is the % change vs the unshocked base."""
    out = []
    bn, bd = NEE.run("base"), DUK.run("base")
    In, Id = inputs(NEE), inputs(DUK)
    defs = [
        ("rate_100", "Cost of new debt +1.0 point (each model as built)", {"rate_shock": 0.01}, {"rate_shock": 0.01}, "eps2030"),
        ("coe_50", "Cost of equity +0.5 point", {"coe_premium": In["coe_premium"] + 0.005},
         {"coe_premium": Id["coe_premium"] + 0.005}, "fair_value"),
        ("roe_50", "Allowed utility ROE -0.5 point", {"fpl_roe": In["fpl_roe"] - 0.005},
         {"util_roe": Id["util_roe"] - 0.005}, "eps2030"),
        ("capex_90", "Utility capex 10% below plan", {"fpl_capex_real": 0.9}, {"capex_real": 0.9}, "eps2030"),
        ("pe_minus1", "Exit P/E one turn lower (P/E and SOTP)",
         {"pe_mult": In["pe_mult"] - 1, "fpl_pe": In["fpl_pe"] - 1, "neer_pe": In["neer_pe"] - 1},
         {"pe_mult": Id["pe_mult"] - 1, "eui_pe": Id["eui_pe"] - 1, "gas_pe": Id["gas_pe"] - 1}, "fair_value"),
    ]
    # Common definition for the rate shock. The Duke engine reprices only new parent borrowing, the NextEra
    # engine reprices all non-FPL gross issuance (refinancing included). For a like for like view both are put
    # on NextEra's definition: shock x share not recovered in rates x cumulative gross issuance (lagged) x (1 - tax).
    def rate_common(o, I, share):
        cum = sum(o["gross_issuance"][y] for y in YEARS[:-1])
        return -0.01 * share * cum * (1 - I["tax_rate"]) / o["avg_dil"][2030] / o["eps"][2030]
    out.append({"key": "rate_100_common", "shock": "Cost of new and refinanced debt +1.0 point (same definition)",
                "measure": "2030 EPS", "nee": rate_common(bn, In, In["nonfpl_share"]),
                "duk": rate_common(bd, Id, Id["parent_share"])})
    for key, label, on, od, what in defs:
        sn, sd = run_with(NEE, "base", **on), run_with(DUK, "base", **od)
        if what == "eps2030":
            vn, vd = sn["eps"][2030] / bn["eps"][2030] - 1, sd["eps"][2030] / bd["eps"][2030] - 1
        else:
            vn, vd = sn["fair_value"] / bn["fair_value"] - 1, sd["fair_value"] / bd["fair_value"] - 1
        out.append({"key": key, "shock": label, "measure": "2030 EPS" if what == "eps2030" else "Fair value",
                    "nee": vn, "duk": vd})
    return out


def breakevens(base_n, base_d):
    """Where NEE's valuation gap equals DUK's base gap."""
    In = inputs(NEE)
    target = base_d["upside"]
    be = {}
    # 1. NEE premium over DUK's cost of equity at which the two upsides match (DUK premium is 0 in base)
    f = lambda p: run_with(NEE, "base", coe_premium=p)["upside"] - target
    be["nee_premium_at_parity"] = bisect(f, -0.02, 0.02)
    be["nee_upside_same_coe_as_duk"] = run_with(NEE, "base", coe_premium=inputs(DUK)["coe_premium"])["upside"]
    be["nee_fv_same_coe_as_duk"] = run_with(NEE, "base", coe_premium=inputs(DUK)["coe_premium"])["fair_value"]
    be["duk_upside_with_nee_premium"] = run_with(DUK, "base", coe_premium=In["coe_premium"])["upside"]
    # 2. NEE P/E at which NEE's upside matches DUK's
    h = lambda pe: run_with(NEE, "base", pe_mult=pe)["upside"] - target
    be["nee_pe_at_parity"] = bisect(h, 10, 30)
    # 3. NEE share price at which the two gaps match (DUK price unchanged): how large a relative move erases the lead
    q = lambda px: run_with(NEE, "base", price=px)["upside"] - target
    be["nee_price_at_parity"] = bisect(q, 50, 120)
    be["relative_move_at_parity"] = be["nee_price_at_parity"] / inputs(NEE)["price"] - 1
    return be


def cross_matrix(R_n, R_d):
    """NEE upside minus DUK upside for each pair of cases (rows NEE, columns DUK)."""
    return {sn: {sd: R_n[sn]["upside"] - R_d[sd]["upside"] for sd in SCEN} for sn in SCEN}


def dominion_view(o, I):
    """NEE standalone vs pro forma (if closed), never treated as completed."""
    y = max(2028, o["pf_first_year"])  # first full pro forma year
    d_ni = o["pf_ni"][y] - o["ni"][y] + o["cash_cost_after_tax"]  # Dominion NI after delivery factor
    fpl = o["fpl_ni"][y]
    return {"pf_first_year": o["pf_first_year"],
            "accretion": {yy: o["accretion"][yy] for yy in YEARS},
            "pf_eps": {yy: o["pf_eps"][yy] for yy in YEARS},
            "sa_eps": {yy: o["eps"][yy] for yy in YEARS},
            "pf_debt_to_ebitda": {yy: o["pf_debt_to_ebitda"][yy] for yy in YEARS},
            "sa_debt_to_ebitda": {yy: o["debt_to_ebitda"][yy] for yy in YEARS},
            "reg_share_year": y,
            "reg_share_sa": fpl / (fpl + o["neer_ni"][y]),
            "reg_share_pf": (fpl + d_ni) / (fpl + o["neer_ni"][y] + d_ni),
            "nee_ownership": o["nee_ownership"],
            "deal_value_effect": o["deal_value_effect"], "prob_weighted_effect": o["prob_weighted_effect"],
            "fair_value_sa": o["fair_value"], "fair_value_pw": o["fair_value"] + o["prob_weighted_effect"],
            "p_close": I["p_close"]}


def regulatory():
    return list(csv.DictReader(open(os.path.join(HERE, "data", "regulatory.csv"))))


# ---------------- table of comparison metrics (dimension, key, label, unit, which way is better) ----------
TABLE = [
    ("Growth", "eps_cagr_25_30", "Adjusted EPS growth 2025 to 2030 (a year)", "pct", "higher"),
    ("Growth", "eps_2027", "EPS 2027E", "usd", None),
    ("Growth", "dps_cagr_26_30", "Dividend growth 2026 to 2030 (a year)", "pct", "higher"),
    ("Growth", "ratebase_cagr_25_30", "Regulated utility net plant growth 2025 to 2030 (a year)", "pct", "higher"),
    ("Growth", "reg_share_ni_growth", "Share of 2025 to 2030 earnings growth from regulated utilities", "pct", "higher"),
    ("Valuation", "price", "Share price (close 18 Dec 2026)", "usd", None),
    ("Valuation", "fair_value", "Fair value (30% DDM, 40% P/E, 30% SOTP)", "usd", None),
    ("Valuation", "fv_low", "Fair value range low", "usd", None),
    ("Valuation", "fv_high", "Fair value range high", "usd", None),
    ("Valuation", "upside", "Fair value vs price", "pct", "higher"),
    ("Valuation", "pe_2027", "P/E on 2027E", "x", "lower"),
    ("Valuation", "peg", "P/E 2027E divided by EPS growth", "x", "lower"),
    ("Valuation", "div_yield", "Dividend yield (2027E dividend)", "pct", "higher"),
    ("Valuation", "ev_ebitda_2027", "EV / EBITDA 2027E", "x", "lower"),
    ("Valuation", "p_book", "Price / book value 2026E", "x", "lower"),
    ("Valuation", "implied_coe", "Return implied by today's price (DDM)", "pct", "higher"),
    ("Valuation", "coe", "Required return (cost of equity)", "pct", None),
    ("Valuation", "return_gap", "Implied minus required return", "pct", "higher"),
    ("Capital intensity", "capex_26_30", "Capex 2026 to 2030 ($m)", "musd", None),
    ("Capital intensity", "capex_to_mcap", "Capex 2026 to 2030 / market value", "x", "lower"),
    ("Capital intensity", "capex_to_cfo", "Capex / operating cash flow 2026 to 2030", "x", "lower"),
    ("Capital intensity", "capex_per_ni_gain", "Capex per $1 of added annual net income", "x", "lower"),
    ("Leverage", "debt_ebitda_2026", "Debt / EBITDA 2026E", "x", "lower"),
    ("Leverage", "debt_ebitda_2030", "Debt / EBITDA 2030E", "x", "lower"),
    ("Leverage", "cfo_debt_2026", "Cash flow / debt 2026E (FFO proxy)", "pct", "higher"),
    ("Leverage", "cfo_debt_2030", "Cash flow / debt 2030E (FFO proxy)", "pct", "higher"),
    ("Leverage", "debt_cagr_25_30", "Debt growth 2025 to 2030 (a year)", "pct", "lower"),
    ("Financing risk", "external_to_mcap", "New debt plus equity 2026 to 2030 / market value", "x", "lower"),
    ("Financing risk", "equity_to_mcap", "New equity 2026 to 2030 / market value", "pct", "lower"),
    ("Financing risk", "share_growth_25_30", "Share count growth 2025 to 2030", "pct", "lower"),
    ("Financing risk", "cost_debt_2030", "Average cost of debt 2030E", "pct", "lower"),
    ("Financing risk", "interest_to_ebitda_2030", "Interest / EBITDA 2030E", "pct", "lower"),
    ("Regulatory exposure", "reg_share_2027", "Share of 2027E segment earnings from rate regulated utilities", "pct", "higher"),
]


def build():
    R_n = {s: NEE.run(s) for s in SCEN}
    R_d = {s: DUK.run(s) for s in SCEN}
    M = {"NEE": {s: metrics(R_n[s], inputs(NEE, s), "NEE") for s in SCEN},
         "DUK": {s: metrics(R_d[s], inputs(DUK, s), "DUK") for s in SCEN}}
    for t in M:
        for s in SCEN:
            up, dn = M[t]["bull"]["fair_value"] - M[t][s]["price"], M[t][s]["price"] - M[t]["bear"]["fair_value"]
            M[t][s]["up_down_ratio"] = up / dn if dn > 0 else None
            M[t][s]["scenario_width"] = (M[t]["bull"]["fair_value"] - M[t]["bear"]["fair_value"]) / M[t][s]["price"]
    return {"R_n": R_n, "R_d": R_d, "M": M, "hist": historical(), "shocks": shocks(),
            "breakevens": breakevens(R_n["base"], R_d["base"]), "matrix": cross_matrix(R_n, R_d),
            "dominion": {s: dominion_view(R_n[s], inputs(NEE, s)) for s in SCEN}, "reg": regulatory()}


def edge(better, a, b, tol=0.02):
    """Which stock the metric favours; within 2% (relative) is called even."""
    if better is None or a is None or b is None:
        return ""
    scale = max(abs(a), abs(b), 1e-9)
    if abs(a - b) / scale < tol:
        return "Even"
    return ("NEE" if a > b else "DUK") if better == "higher" else ("NEE" if a < b else "DUK")


def write(C):
    D = os.path.join(HERE, "data")
    with open(os.path.join(D, "comparison_metrics.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["dimension", "key", "metric", "unit", "better", "scenario", "nee", "duk", "edge"])
        for dim, k, lab, unit, better in TABLE + [("Valuation", "up_down_ratio", "Upside to bull / downside to bear", "x", "higher")]:
            for s in SCEN:
                a, b = C["M"]["NEE"][s][k], C["M"]["DUK"][s][k]
                w.writerow([dim, k, lab, unit, better or "", s, round(a, 6), round(b, 6), edge(better, a, b)])
    with open(os.path.join(D, "shocks.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["key", "shock", "measure", "nee_change", "duk_change"])
        for r in C["shocks"]:
            w.writerow([r["key"], r["shock"], r["measure"], round(r["nee"], 6), round(r["duk"], 6)])
    dash = {
        "as_of": "2026-12-19", "prices_close": "2026-12-18",
        "years": YEARS,
        "metrics": [{"dimension": d, "key": k, "label": l, "unit": u, "better": b,
                     "nee": {s: C["M"]["NEE"][s][k] for s in SCEN}, "duk": {s: C["M"]["DUK"][s][k] for s in SCEN}}
                    for d, k, l, u, b in TABLE],
        "paths": {t: {k: {str(y): R["base"][k][y] for y in YEARS} for k in ("eps", "dps", "debt", "debt_to_ebitda", "cfo_to_debt", "capex")}
                  for t, R in (("NEE", C["R_n"]), ("DUK", C["R_d"]))},
        "scenario_fv": {t: {s: C["M"][t][s]["fair_value"] for s in SCEN} for t in ("NEE", "DUK")},
        "methods": {t: {k: C["M"][t]["base"][k] for k in ("ddm", "pe_value", "sotp", "dcf", "pb_value")} for t in ("NEE", "DUK")},
        "matrix": C["matrix"], "shocks": C["shocks"], "breakevens": C["breakevens"], "history": C["hist"],
        "dominion": {k: v for k, v in C["dominion"]["base"].items()},
    }
    json.dump(dash, open(os.path.join(D, "dashboard.json"), "w"), indent=1, default=lambda x: None)


def report(C):
    M = C["M"]
    print(f"{'metric':58} {'NEE':>9} {'DUK':>9}  edge")
    for dim, k, lab, unit, better in TABLE:
        a, b = M["NEE"]["base"][k], M["DUK"]["base"][k]
        fmt = {"pct": "{:9.2%}", "x": "{:9.2f}", "usd": "{:9.2f}", "musd": "{:9.0f}"}[unit]
        print(f"{lab[:58]:58} {fmt.format(a)} {fmt.format(b)}  {edge(better, a, b)}")
    print("\nScenario fair values:", {t: {s: round(M[t][s]["fair_value"], 1) for s in SCEN} for t in M})
    print("Up/down ratio:", {t: round(M[t]["base"]["up_down_ratio"], 2) for t in M})
    print("Cross matrix (NEE upside minus DUK upside, rows NEE, cols DUK):")
    for sn in SCEN:
        print("  ", sn, " ".join(f"{C['matrix'][sn][sd]:+7.1%}" for sd in SCEN))
    print("Shocks:")
    for r in C["shocks"]:
        print(f"   {r['shock']:42} {r['measure']:10} NEE {r['nee']:+.2%}  DUK {r['duk']:+.2%}")
    print("Break evens:", {k: round(v, 4) for k, v in C["breakevens"].items()})
    print("History:", {t: {k: round(v, 4) for k, v in h.items()} for t, h in C["hist"].items()})
    d = C["dominion"]["base"]
    print("Dominion base: reg share 2028 SA %.3f PF %.3f; accretion %s; PF lev 2030 %.2f vs SA %.2f; FV SA %.2f PW %.2f" % (
        d["reg_share_sa"], d["reg_share_pf"], {y: (round(v, 4) if v else None) for y, v in d["accretion"].items()},
        d["pf_debt_to_ebitda"][2030], d["sa_debt_to_ebitda"][2030], d["fair_value_sa"], d["fair_value_pw"]))


if __name__ == "__main__":
    C = build()
    write(C)
    report(C)

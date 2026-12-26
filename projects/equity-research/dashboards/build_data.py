"""Builds dash_data.json for the three in-page dashboards (company, NEE vs DUK valuation, sector monitor).

The browser never runs a valuation model. Every value a dashboard can show is computed here by the approved
engines (nextera/model.py, duke/model.py) and stored in grids; the JavaScript only looks values up and draws them.
checks_dashboards.py recomputes every grid cell independently and tests the JavaScript lookups in node.

Levers (all relative to the chosen scenario's own approved inputs):
  coe   cost of equity shift, -1.0 to +1.0 point in 0.25 steps (via coe_premium)
  pe    exit / forward P/E shift, -3 to +3 turns (pe_mult and the segment multiples together, as in the Stage 5 shock)
  roe   allowed utility ROE shift, -1.0 to +1.0 point in 0.5 steps (fpl_roe / util_roe)
  rate  cost of new debt shift, -1.0 to +1.0 point in 0.5 steps (rate_shock)
"""
import csv, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "comparison"))
import compare as C  # noqa: E402

SCEN = ["bear", "base", "bull"]
YEARS = [2026, 2027, 2028, 2029, 2030]
COE = [round(-0.01 + 0.0025 * i, 4) for i in range(9)]
PE = [-3, -2, -1, 0, 1, 2, 3]
ROE = [-0.01, -0.005, 0.0, 0.005, 0.01]
RATE = [-0.01, -0.005, 0.0, 0.005, 0.01]
CO = {"NEE": {"mod": C.NEE, "roe": "fpl_roe", "pe": ["pe_mult", "fpl_pe", "neer_pe"], "sotp": ["sotp_fpl", "sotp_neer", "sotp_corp"]},
      "DUK": {"mod": C.DUK, "roe": "util_roe", "pe": ["pe_mult", "eui_pe", "gas_pe"], "sotp": ["sotp_eui", "sotp_gas", "sotp_other"]}}


def run_shift(tk, scen, coe=0.0, pe=0, roe=0.0, rate=0.0):
    """Run one engine in one scenario with each lever added to that scenario's own input."""
    c, mod = CO[tk], CO[tk]["mod"]
    shifts = {"coe_premium": coe, c["roe"]: roe, "rate_shock": rate}
    shifts.update({k: pe for k in c["pe"]})
    orig = mod.load_inputs

    def patched():
        d = orig()
        for k, v in shifts.items():
            if v:
                d[k] = {**d[k], scen: d[k][scen] + v}
        return d

    mod.load_inputs = patched
    try:
        return mod.run(scen)
    finally:
        mod.load_inputs = orig


def r(x, n=4):
    return None if x is None else round(float(x), n)


def company(tk):
    c = CO[tk]
    out = {"price": r(C.inputs(c["mod"])["price"], 2), "scen": {}}
    for s in SCEN:
        b = run_shift(tk, s)
        val = {"fv": [], "ddm": [], "pe": [], "sotp": [], "coe": []}
        for dc in COE:
            row = {k: [] for k in val}
            for dp in PE:
                o = run_shift(tk, s, coe=dc, pe=dp)
                row["fv"].append(r(o["fair_value"], 3))
                row["ddm"].append(r(o["ddm"], 3))
                row["pe"].append(r(o["pe_value"], 3))
                row["sotp"].append(r(o["sotp"], 3))
                row["coe"].append(r(o["coe"], 5))
            for k in val:
                val[k].append(row[k])
        eps = [[r(run_shift(tk, s, roe=dr, rate=dq)["eps"][2030], 4) for dq in RATE] for dr in ROE]
        out["scen"][s] = {
            "eps": [r(b["eps"][y], 4) for y in YEARS], "dps": [r(b["dps"][y], 4) for y in YEARS],
            "debt": [r(b["debt"][y] / 1000, 2) for y in YEARS], "capex": [r(b["capex"][y] / 1000, 2) for y in YEARS],
            "cfo": [r(b["cfo"][y] / 1000, 2) for y in YEARS],
            "debt_to_ebitda": [r(b["debt_to_ebitda"][y], 3) for y in YEARS],
            "methods": {"ddm": r(b["ddm"], 3), "pe": r(b["pe_value"], 3), "sotp": r(b["sotp"], 3),
                        "dcf": r(b["dcf"], 3), "pb": r(b["pb_value"], 3)},
            "sotp_parts": [r(b[k], 3) for k in c["sotp"]],
            "fv": r(b["fair_value"], 3), "fv_low": r(b["fv_low"], 3), "fv_high": r(b["fv_high"], 3),
            "coe": r(b["coe"], 5), "implied_coe": r(b["implied_coe"], 5), "div_yield": r(b["div_yield"], 5),
            "pe_2027": r(b["pe_2027"], 3), "ev_ebitda_2027": r(b["ev_ebitda_2027"], 3),
            "grid": val, "eps2030": eps,
            "pe_mult": r(c["mod"].load_inputs()["pe_mult"][s], 2),
        }
        if tk == "NEE":
            out["scen"][s]["dominion"] = {"accretion": [r(b["accretion"].get(y), 4) for y in YEARS],
                                          "pf_eps": [r(b["pf_eps"].get(y), 4) for y in YEARS],
                                          "prob_weighted_effect": r(b["prob_weighted_effect"], 3),
                                          "fv_prob_weighted": r(b["fair_value_prob_weighted"], 3)}
    return out


def sector():
    db = {(row["ticker"], row["period"]): row for row in csv.DictReader(open(os.path.join(ROOT, "shared", "data", "database.csv")))}
    mk = list(csv.DictReader(open(os.path.join(ROOT, "shared", "data", "market_inputs.csv"))))
    price = {m["ticker"]: float(m["value"]) for m in mk if m["item"] == "share_price_close"}
    ust = {m["item"]: float(m["value"]) for m in mk if m["ticker"] == "ALL" and m["item"].startswith("ust_")}
    peers = []
    for g in csv.DictReader(open(os.path.join(ROOT, "shared", "data", "peer_guidance.csv"))):
        t = g["ticker"]
        f = lambda k: float(db[(t, "FY2025")][k]) if db[(t, "FY2025")][k] not in ("", None) else None  # noqa: E731
        peers.append({
            "ticker": t, "group": g["group"], "price": price[t],
            "eps_2026": float(g["eps_2026"]), "eps_2026_basis": g["eps_2026_basis"],
            "pe_2026": r(price[t] / float(g["eps_2026"]), 3),
            "lt_growth": float(g["lt_growth"]) if g["lt_growth"] else None, "lt_growth_basis": g["lt_growth_basis"],
            "div_yield_2025": r(f("dps_declared") / price[t], 5) if f("dps_declared") else None,
            "capex_to_cfo_2025": r(f("capex") / f("cfo"), 4),
            "debt_to_ebitda_2025": r(f("total_debt") / f("ebitda"), 4),
        })
    reg = list(csv.DictReader(open(os.path.join(ROOT, "comparison", "data", "regulatory.csv"))))
    return {"peers": peers, "ust": ust, "regulatory": reg}


def main():
    d = json.load(open(os.path.join(ROOT, "comparison", "data", "dashboard.json")))
    data = {"as_of": d["as_of"], "prices_close": d["prices_close"], "years": YEARS,
            "levers": {"coe": COE, "pe": PE, "roe": ROE, "rate": RATE},
            "NEE": company("NEE"), "DUK": company("DUK"),
            "shocks": d["shocks"], "breakevens": d["breakevens"], "sector": sector()}
    with open(os.path.join(HERE, "dash_data.json"), "w") as fh:
        json.dump(data, fh, separators=(",", ":"))
    print("wrote dash_data.json", os.path.getsize(os.path.join(HERE, "dash_data.json")), "bytes")


if __name__ == "__main__":
    main()

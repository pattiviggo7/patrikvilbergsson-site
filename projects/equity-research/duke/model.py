"""Duke Energy (DUK) forecast and valuation engine (Stage 4). Same method as nextera/model.py.

Regulated utilities (Carolinas, Progress, Florida, Ohio, Indiana, Piedmont) = net PP&E x equity share x ROE,
less Brookfield's growing minority share of Duke Energy Florida; parent ("Other") cost grows with parent debt.
Funding plan with debt as the balancing item; three stage DDM, forward P/E and sum of the parts, with FCFE DCF,
justified P/B and market multiples as cross checks. build_model.py writes the same logic as Excel formulas.

    python3 model.py
"""
import csv, os

HERE = os.path.dirname(os.path.abspath(__file__))
YEARS = [2026, 2027, 2028, 2029, 2030]
SCEN = ["bear", "base", "bull"]


def load_inputs():
    out = {}
    for r in csv.DictReader(open(os.path.join(HERE, "data", "inputs.csv"))):
        out[r["key"]] = {s: float(r[s]) for s in SCEN} | {"label": r["label"], "source": r["source"],
                                                          "description": r["description"], "unit": r["unit"]}
    return out


def load_series():
    out = {}
    for r in csv.DictReader(open(os.path.join(HERE, "data", "series.csv"))):
        out[r["key"]] = {y: (float(r[str(y)]) if r[str(y)] != "" else None) for y in YEARS}
    return out


def unit_shares(notional, mx, mn, ref, cap, price):
    per_unit = mx if price <= ref else (mn if price >= cap else 50.0 / price)
    return notional / 50.0 * per_unit


def ddm_value(dps_path, g2, gt, k):
    pv, d = 0.0, None
    for i, y in enumerate(YEARS[1:], start=1):
        d = dps_path[y]
        pv += d / (1 + k) ** i
    for i in range(5, 10):
        d = d * (1 + g2)
        pv += d / (1 + k) ** i
    return pv + d * (1 + gt) / (k - gt) / (1 + k) ** 9


def run(scen="base"):
    I = {k: v[scen] for k, v in load_inputs().items()}
    S = load_series()
    o = {"scenario": scen}
    P = I["price"]

    # ---------- capex and utility rate base proxy ----------
    capex = {y: S["capex_plan"][y] * (1 if y == 2026 else I["capex_real"]) for y in YEARS}
    ppe, eq, dep = {2025: I["util_ppe_2025"]}, {2025: I["util_eq_2025"]}, {}
    for y in YEARS:
        dep[y] = I["util_dep_rate"] * ppe[y - 1]
        ppe[y] = ppe[y - 1] + capex[y] * I["util_capex_share"] - dep[y]
        eq[y] = I["util_eq_share"] * ppe[y]
    roe25 = I["util_ni_2025"] / ((I["util_eq_2024"] + I["util_eq_2025"]) / 2)
    util_ni = {y: (roe25 if y == 2026 else I["util_roe"]) * (eq[y - 1] + eq[y]) / 2 for y in YEARS}
    nci = {y: I["def_share"] * util_ni[y] * S["nci_avg"][y] for y in YEARS}
    o.update(capex=capex, util_ppe=ppe, util_eq=eq, util_dep=dep, util_ni=util_ni, roe_2025=roe25, nci=nci)

    # ---------- shares ----------
    sh_end = {2025: I["shares_end2025"], 2026: I["shares_end2026"]}
    u_sh = unit_shares(I["u_notional"], I["u_max"], I["u_min"], I["u_ref"], I["u_cap"], P)
    new_sh = {2026: 0, 2027: I["fwd_shares"], 2028: 0, 2029: u_sh, 2030: 0}
    other_eq = {y: (0 if y == 2026 else I["other_eq"]) for y in YEARS}
    eq_cash = {y: other_eq[y] + {2027: I["fwd_cash"], 2029: I["u_notional"]}.get(y, 0) for y in YEARS}
    for y in YEARS[1:]:
        sh_end[y] = sh_end[y - 1] + new_sh[y] + other_eq[y] / P
    avg_dil = {y: (sh_end[y - 1] + sh_end[y]) / 2 + I["dil_securities"] for y in YEARS}
    dps = {2026: I["dps_2026"]}
    for y in YEARS[1:]:
        dps[y] = dps[y - 1] * (1 + I["dps_g"])
    div_paid = {y: dps[y] * (avg_dil[y] - I["dil_securities"]) for y in YEARS}
    o.update(u_sh=u_sh, new_sh=new_sh, other_eq=other_eq, equity_cash=eq_cash, sh_end=sh_end, avg_dil=avg_dil,
             dps=dps, div_paid=div_paid)

    # ---------- earnings, cash flow, debt ----------
    new_rate = I["new_debt_rate"] + I["rate_shock"]
    debt = {2025: I["debt_2025"]}
    cost = {2025: I["interest_paid_2025"] / ((I["debt_2024"] + I["debt_2025"]) / 2)}
    other, ni, eps, da, cfo, rec, nnd, gross, interest = {}, {}, {}, {}, {}, {}, {}, {}, {}
    for y in YEARS:
        if y == 2026:
            ni[y] = I["eps_2026"] * avg_dil[y]
            other[y] = ni[y] - util_ni[y] + nci[y]
        else:
            other[y] = other[y - 1] - new_rate * I["parent_share"] * nnd[y - 1] * (1 - I["tax_rate"])
            ni[y] = util_ni[y] - nci[y] + other[y]
        eps[y] = ni[y] / avg_dil[y]
        da[y] = dep[y] * I["da_other_ratio"]
        cfo[y] = I["cfo_conv"] * (ni[y] + da[y])
        rec[y] = S["brookfield_cash"][y] + S["asset_sales"][y]
        nnd[y] = capex[y] + div_paid[y] - cfo[y] - rec[y] - eq_cash[y]
        debt[y] = debt[y - 1] + nnd[y]
        gross[y] = nnd[y] + S["maturities"][y]
        cost[y] = (cost[y - 1] * (debt[y - 1] - S["maturities"][y]) + new_rate * gross[y]) / debt[y]
        interest[y] = (cost[y - 1] + cost[y]) / 2 * (debt[y - 1] + debt[y]) / 2
    ebitda = {y: I["ebitda_ratio"] * util_ni[y] for y in YEARS}
    book = {2025: I["equity_book_2025"]}
    book[2026] = I["book_q3"] + ni[2026] - I["adj_eps_9m26"] * I["dil_9m26"] - (I["dps_2026"] - 3.215) * I["shares_end2026"]
    for y in YEARS[1:]:
        book[y] = book[y - 1] + ni[y] - div_paid[y] + eq_cash[y]
    eui_share = I["eui_ni_2025"] / (I["eui_ni_2025"] + I["gas_ni_2025"])
    o.update(other=other, ni=ni, eps=eps, da=da, cfo=cfo, recycling=rec, net_new_debt=nnd, debt=debt, gross_issuance=gross,
             cost=cost, interest=interest, ebitda=ebitda, book=book, new_rate=new_rate, eui_share=eui_share)
    o["eui_ni"] = {y: util_ni[y] * eui_share - nci[y] for y in YEARS}
    o["gas_ni"] = {y: util_ni[y] * (1 - eui_share) for y in YEARS}
    o["debt_to_ebitda"] = {y: debt[y] / ebitda[y] for y in YEARS}
    o["cfo_to_debt"] = {y: cfo[y] / debt[y] for y in YEARS}
    o["payout"] = {y: dps[y] / eps[y] for y in YEARS}
    o["ni_2025"] = I["eps_2025"] * I["dil_2025"]

    # ---------- valuation ----------
    k = I["rf"] + I["beta"] * I["erp"] + I["coe_premium"]
    o["coe"] = k
    v = o
    v["ddm"] = ddm_value(dps, I["g2"], I["g_term"], k)
    v["pe_value"] = eps[2027] * I["pe_mult"]
    v["sotp_eui"] = o["eui_ni"][2027] * I["eui_pe"] / avg_dil[2027]
    v["sotp_gas"] = o["gas_ni"][2027] * I["gas_pe"] / avg_dil[2027]
    v["sotp_other"] = other[2027] * I["pe_mult"] / avg_dil[2027]
    v["sotp"] = v["sotp_eui"] + v["sotp_gas"] + v["sotp_other"]
    w = I["w_ddm"] + I["w_pe"] + I["w_sotp"]
    v["fair_value"] = (I["w_ddm"] * v["ddm"] + I["w_pe"] * v["pe_value"] + I["w_sotp"] * v["sotp"]) / w
    v["fv_low"] = min(v["ddm"], v["pe_value"], v["sotp"])
    v["fv_high"] = max(v["ddm"], v["pe_value"], v["sotp"])
    v["upside"] = v["fair_value"] / P - 1
    pv = 0.0
    for i, y in enumerate(YEARS[1:], start=1):
        pv += (cfo[y] - capex[y] + rec[y] + nnd[y]) / (1 + k) ** i
    fc31 = ni[2030] * (1 + I["g_term"]) * (1 - I["g_term"] / I["roe_long"])
    v["dcf"] = (pv + fc31 / (k - I["g_term"]) / (1 + k) ** 4) / sh_end[2026]
    roe27 = ni[2027] / ((book[2026] + book[2027]) / 2)
    gs = roe27 * (1 - o["payout"][2027])
    bvps = book[2026] / sh_end[2026]
    v.update(roe_2027=roe27, g_sustain=gs, bvps_2026=bvps)
    v["pb_justified"] = (roe27 - gs) / (k - gs) if k > gs else None
    v["pb_value"] = v["pb_justified"] * bvps if v["pb_justified"] else None
    mcap = P * sh_end[2026]
    ev = mcap + I["debt_q3"] + I["nci_q3"] + I["pref_q3"] - I["cash_q3"]
    v.update(mcap=mcap, ev=ev, ev_ebitda_2027=ev / ebitda[2027], pe_2026=P / eps[2026], pe_2027=P / eps[2027],
             div_yield=dps[2027] / P)
    v["brookfield_def_value"] = I["brookfield_total"] / I["nci_final"]
    v["brookfield_def_pe_2025"] = v["brookfield_def_value"] / I["def_ni_2025"]
    lo, hi = I["g_term"] + 0.0005, 0.20
    for _ in range(100):
        mid = (lo + hi) / 2
        if ddm_value(dps, I["g2"], I["g_term"], mid) > P:
            lo = mid
        else:
            hi = mid
    v["implied_coe"] = (lo + hi) / 2
    return o


def results():
    return {s: run(s) for s in SCEN}


if __name__ == "__main__":
    R = results()
    for s in SCEN:
        o = R[s]
        print(f"\n=== {s.upper()} === COE {o['coe']:.2%}  ROE 2025 {o['roe_2025']:.2%}")
        for key, fmt in [("util_ni", "{:9.0f}"), ("nci", "{:9.0f}"), ("other", "{:9.0f}"), ("ni", "{:9.0f}"), ("avg_dil", "{:9.1f}"),
                         ("eps", "{:9.2f}"), ("dps", "{:9.3f}"), ("payout", "{:9.1%}"), ("cfo", "{:9.0f}"), ("capex", "{:9.0f}"),
                         ("net_new_debt", "{:9.0f}"), ("debt", "{:9.0f}"), ("debt_to_ebitda", "{:9.2f}"), ("cfo_to_debt", "{:9.1%}"),
                         ("util_ppe", "{:9.0f}")]:
            print(f"{key:13}" + " ".join(fmt.format(o[key][y]) for y in YEARS))
        print(f"  EPS CAGR 2025-30 {(o['eps'][2030]/6.31)**0.2-1:.2%}  PPE CAGR {(o['util_ppe'][2030]/o['util_ppe'][2025])**0.2-1:.2%}")
        for kk in ["ddm", "pe_value", "sotp", "sotp_eui", "sotp_gas", "sotp_other", "fair_value", "fv_low", "fv_high", "upside", "dcf",
                   "pb_justified", "pb_value", "ev_ebitda_2027", "pe_2026", "pe_2027", "div_yield", "implied_coe", "brookfield_def_pe_2025"]:
            print(f"  {kk:24} {o[kk]:.4f}")

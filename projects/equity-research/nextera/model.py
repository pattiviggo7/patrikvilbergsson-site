"""NextEra Energy (NEE) forecast and valuation engine (Stage 3).

The same logic is written as live formulas in nextera_model.xlsx by build_model.py. checks.py
recalculates the workbook and compares it with this engine, so the two can never drift apart.

Units: $ millions and millions of shares unless stated; per share figures in dollars.
Years: 2025 is the last reported year, 2026 is a guidance year (not reported), 2027 to 2030 are forecasts.

    python3 model.py            # prints the base, bear and bull results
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
    """Shares issued when equity units settle (stock purchase contract rule)."""
    per_unit = mx if price <= ref else (mn if price >= cap else 50.0 / price)
    return notional / 50.0 * per_unit


def run(scen="base"):
    I = {k: v[scen] for k, v in load_inputs().items()}
    S = load_series()
    o = {"scenario": scen}
    P = I["price"]

    # ---------- FPL: rate base proxy (net PP&E) x equity share x ROE ----------
    plan_2730 = sum(S["fpl_capex_plan"][y] for y in YEARS[1:])
    uplift = (I["fpl_plan_rem_q3"] - (S["fpl_capex_plan"][2026] - I["fpl_capex_9m26"])) / plan_2730
    o["fpl_uplift"] = uplift
    ppe, eq = {2025: I["fpl_ppe_2025"]}, {2025: I["fpl_eq_2025"]}
    capex, dep, ni = {}, {}, {}
    for y in YEARS:
        capex[y] = S["fpl_capex_plan"][y] * (1 if y == 2026 else uplift * I["fpl_capex_real"])
        dep[y] = I["fpl_dep_rate"] * ppe[y - 1]
        ppe[y] = ppe[y - 1] + capex[y] - dep[y]
        eq[y] = I["fpl_eq_share"] * ppe[y]
        ni[y] = S["mgmt_fpl_ni"][y] if y == 2026 else I["fpl_roe"] * (eq[y - 1] + eq[y]) / 2
    ebitda_ratio = (I["fpl_oi_2025"] + I["fpl_da_2025"]) / I["fpl_ni_2025"]
    o.update(fpl_capex=capex, fpl_dep=dep, fpl_ppe=ppe, fpl_eq=eq, fpl_ni=ni,
             fpl_ebitda={y: ebitda_ratio * ni[y] for y in YEARS}, fpl_ebitda_ratio=ebitda_ratio)

    # ---------- NEER: management forecast x delivery factor ----------
    real = {y: (1 if y == 2026 else (1 - (1 - I["neer_real"]) * I["neer_ramp"] if y == 2027 else I["neer_real"])) for y in YEARS}
    o["neer_realisation"] = real
    o["neer_ni"] = {y: S["mgmt_neer_ni"][y] * real[y] for y in YEARS}
    o["neer_ebitda"] = {y: S["mgmt_neer_ebitda"][y] * real[y] for y in YEARS}
    nee_capex_total = {y: S["pf_capex"][y] - S["d_capex"][y] for y in YEARS}  # derived from the proxy
    base_fpl_capex = {y: S["fpl_capex_plan"][y] * (1 if y == 2026 else uplift) for y in YEARS}
    o["neer_capex"] = {y: nee_capex_total[y] - base_fpl_capex[y] for y in YEARS}
    o["nee_capex_derived"] = nee_capex_total
    neer_dep = {2025: I["nee_da_2025"] - I["fpl_da_2025"]}
    neer_capex_prev = {2025: I["nee_capex_2025"] - I["fpl_seg_capex_2025"]}
    for y in YEARS:
        prev_capex = neer_capex_prev[2025] if y == 2026 else o["neer_capex"][y - 1]
        neer_dep[y] = neer_dep[y - 1] + prev_capex / I["neer_life"]
    o["neer_dep"] = neer_dep

    # ---------- Shares ----------
    sh_end = {2025: I["shares_end2025"], 2026: I["shares_end2026"]}
    u1 = unit_shares(I["u1_notional"], I["u1_max"], I["u1_min"], I["u1_ref"], I["u1_cap"], P)
    u2 = unit_shares(I["u2_notional"], I["u2_max"], I["u2_min"], I["u2_ref"], I["u2_cap"], P)
    u3 = unit_shares(I["u3_notional"], I["u3_max"], I["u3_min"], I["u3_ref"], I["u3_cap"], P)
    units_sh = {2026: 0, 2027: u1 + u2, 2028: 0, 2029: u3, 2030: 0}
    units_cash = {2026: 0, 2027: I["u1_notional"] + I["u2_notional"], 2028: 0, 2029: I["u3_notional"], 2030: 0}
    other_eq = {y: (0 if y == 2026 else I["other_equity"]) for y in YEARS}
    equity_cash = {y: units_cash[y] + other_eq[y] for y in YEARS}
    for y in YEARS[1:]:
        sh_end[y] = sh_end[y - 1] + units_sh[y] + other_eq[y] / P
    avg_dil = {y: (sh_end[y - 1] + sh_end[y]) / 2 + I["dil_securities"] for y in YEARS}
    o.update(units_sh=units_sh, units_cash=units_cash, other_eq=other_eq, equity_cash=equity_cash,
             sh_end=sh_end, avg_dil=avg_dil, u1=u1, u2=u2, u3=u3)

    # ---------- Dividends ----------
    dps = {2026: 4 * I["dps_q_2026"]}
    for y in YEARS[1:]:
        dps[y] = dps[y - 1] * (1 + (I["dps_g_2728"] if y <= 2028 else I["dps_g_2930"]))
    div_paid = {y: dps[y] * (avg_dil[y] - I["dil_securities"]) for y in YEARS}
    o.update(dps=dps, div_paid=div_paid)

    # ---------- Year loop: corporate, NI, cash flow, debt ----------
    new_rate = I["new_debt_rate"] + I["rate_shock"]
    mgmt_corp = {y: S["mgmt_ni"][y] - S["mgmt_fpl_ni"][y] - S["mgmt_neer_ni"][y] for y in YEARS}
    debt = {2025: I["debt_2025"]}
    cost = {2025: I["interest_paid_2025"] / ((I["debt_2024"] + I["debt_2025"]) / 2)}
    corp, ni_tot, eps, da, cfo, capex_tot, ndebt, gross, interest, cum_gross = {}, {}, {}, {}, {}, {}, {}, {}, {}, {2025: 0}
    for y in YEARS:
        if y == 2026:
            ni_tot[y] = I["eps_2026"] * avg_dil[y]
            corp[y] = ni_tot[y] - o["fpl_ni"][y] - o["neer_ni"][y]
        else:
            corp[y] = mgmt_corp[y] - I["rate_shock"] * I["nonfpl_share"] * cum_gross[y - 1] * (1 - I["tax_rate"])
            ni_tot[y] = o["fpl_ni"][y] + o["neer_ni"][y] + corp[y]
        eps[y] = ni_tot[y] / avg_dil[y]
        da[y] = dep[y] + neer_dep[y]
        cfo[y] = I["cfo_conv"] * (ni_tot[y] + da[y])
        capex_tot[y] = capex[y] + o["neer_capex"][y]
        ndebt[y] = capex_tot[y] + div_paid[y] - cfo[y] - I["recycling"] - equity_cash[y]
        debt[y] = debt[y - 1] + ndebt[y]
        gross[y] = ndebt[y] + S["maturities"][y]
        cum_gross[y] = cum_gross[y - 1] + (gross[y] if y >= 2026 else 0)
        cost[y] = (cost[y - 1] * (debt[y - 1] - S["maturities"][y]) + new_rate * gross[y]) / debt[y]
        interest[y] = (cost[y - 1] + cost[y]) / 2 * (debt[y - 1] + debt[y]) / 2
    ebitda = {y: o["fpl_ebitda"][y] + o["neer_ebitda"][y] for y in YEARS}
    book = {2025: I["equity_book_2025"]}
    # 2026 starts from the reported 30 Sep 2026 balance (GAAP hedge gains lifted it), then adds Q4
    book[2026] = I["book_q3"] + ni_tot[2026] - I["adj_eps_9m26"] * I["dil_9m26"] - I["dps_q_2026"] * I["shares_end2026"]
    for y in YEARS[1:]:
        book[y] = book[y - 1] + ni_tot[y] - div_paid[y] + equity_cash[y]
    o.update(mgmt_corp=mgmt_corp, corp=corp, ni=ni_tot, eps=eps, da=da, cfo=cfo, capex=capex_tot,
             net_new_debt=ndebt, debt=debt, gross_issuance=gross, cost=cost, interest=interest, ebitda=ebitda,
             book=book, new_rate=new_rate)
    o["cfo_to_debt"] = {y: cfo[y] / debt[y] for y in YEARS}
    o["debt_to_ebitda"] = {y: debt[y] / ebitda[y] for y in YEARS}
    o["payout"] = {y: dps[y] / eps[y] for y in YEARS}
    o["ni_2025"] = I["eps_2025"] * I["dil_2025"]
    o["ni_vs_mgmt"] = {y: ni_tot[y] / S["mgmt_ni"][y] - 1 for y in YEARS}

    # ---------- Valuation (as at 31 Dec 2026; price 18 Dec 2026) ----------
    k = I["rf"] + I["beta"] * I["erp"] + I["coe_premium"]
    o["coe"] = k
    o.update(valuation(I, o, k))

    # ---------- Dominion combination (pro forma, kept separate) ----------
    o.update(dominion(I, S, o, k))
    return o


def ddm_value(dps2026, dps_path, g2, gt, k):
    """Three stage DDM at 31 Dec 2026: explicit 2027 to 2030, g2 for 2031 to 2035, gt after."""
    pv, d = 0.0, None
    for i, y in enumerate(YEARS[1:], start=1):
        d = dps_path[y]
        pv += d / (1 + k) ** i
    for i in range(5, 10):  # 2031..2035 -> discount years 5..9
        d = d * (1 + g2)
        pv += d / (1 + k) ** i
    tv = d * (1 + gt) / (k - gt)
    return pv + tv / (1 + k) ** 9


def valuation(I, o, k):
    v = {}
    v["ddm"] = ddm_value(o["dps"][2026], o["dps"], I["g2"], I["g_term"], k)
    v["pe_value"] = o["eps"][2027] * I["pe_mult"]
    sotp_eq = (o["fpl_ni"][2027] * I["fpl_pe"] + o["neer_ni"][2027] * I["neer_pe"] + o["corp"][2027] * I["pe_mult"])
    v["sotp_fpl"] = o["fpl_ni"][2027] * I["fpl_pe"] / o["avg_dil"][2027]
    v["sotp_neer"] = o["neer_ni"][2027] * I["neer_pe"] / o["avg_dil"][2027]
    v["sotp_corp"] = o["corp"][2027] * I["pe_mult"] / o["avg_dil"][2027]
    v["sotp"] = sotp_eq / o["avg_dil"][2027]
    w = I["w_ddm"] + I["w_pe"] + I["w_sotp"]
    v["fair_value"] = (I["w_ddm"] * v["ddm"] + I["w_pe"] * v["pe_value"] + I["w_sotp"] * v["sotp"]) / w
    v["fv_low"] = min(v["ddm"], v["pe_value"], v["sotp"])
    v["fv_high"] = max(v["ddm"], v["pe_value"], v["sotp"])
    v["upside"] = v["fair_value"] / I["price"] - 1
    # Cross check 1: FCFE DCF (dividends less new equity = FCFE by construction of the funding plan)
    pv = 0.0
    for i, y in enumerate(YEARS[1:], start=1):
        fcfe = o["cfo"][y] - o["capex"][y] + I["recycling"] + o["net_new_debt"][y]
        pv += fcfe / (1 + k) ** i
    ni31 = o["ni"][2030] * (1 + I["g_term"])
    fcfe31 = ni31 * (1 - I["g_term"] / I["roe_long"])
    tv = fcfe31 / (k - I["g_term"])
    v["dcf"] = (pv + tv / (1 + k) ** 4) / o["sh_end"][2026]
    # Cross check 2: justified P/B with sustainable growth
    roe27 = o["ni"][2027] / ((o["book"][2026] + o["book"][2027]) / 2)
    gs = roe27 * (1 - o["payout"][2027])
    bvps = o["book"][2026] / o["sh_end"][2026]
    v.update(roe_2027=roe27, g_sustain=gs, bvps_2026=bvps)
    v["pb_justified"] = (roe27 - gs) / (k - gs) if k > gs else None
    v["pb_value"] = v["pb_justified"] * bvps if v["pb_justified"] else None
    # Cross check 3: market multiples at today's price
    mcap = I["price"] * o["sh_end"][2026]
    ev = mcap + I["debt_q3"] + I["nci_q3"] - I["cash_q3"]
    v.update(mcap=mcap, ev=ev, ev_ebitda_2027=ev / o["ebitda"][2027], pe_2026=I["price"] / o["eps"][2026],
             pe_2027=I["price"] / o["eps"][2027], div_yield=o["dps"][2027] / I["price"])
    # Implied cost of equity in the DDM at today's price (bisection)
    lo, hi = I["g_term"] + 0.0005, 0.20
    for _ in range(100):
        mid = (lo + hi) / 2
        if ddm_value(o["dps"][2026], o["dps"], I["g2"], I["g_term"], mid) > I["price"]:
            lo = mid
        else:
            hi = mid
    v["implied_coe"] = (lo + hi) / 2
    return v


def dominion(I, S, o, k):
    d = {}
    new_sh = I["d_shares"] * I["exch_ratio"]
    d["d_new_shares"] = new_sh
    d["nee_ownership"] = o["sh_end"][2026] / (o["sh_end"][2026] + new_sh)
    first = int(I["close_year"]) + 1
    at = 1 - I["tax_rate"]
    cash_cost = I["cash_consid"] * o["new_rate"] * at
    pf_ni, pf_sh, pf_eps, accr, pf_eps_credits = {}, {}, {}, {}, {}
    for y in YEARS:
        if y >= first:
            pf_ni[y] = o["ni"][y] + S["d_ni"][y] * I["d_real"] - cash_cost
            pf_sh[y] = o["avg_dil"][y] + new_sh
            pf_eps[y] = pf_ni[y] / pf_sh[y]
            accr[y] = pf_eps[y] / o["eps"][y] - 1
            credit = I["bill_credits"] / 2 * at if y < first + 2 else 0
            pf_eps_credits[y] = (pf_ni[y] - credit) / pf_sh[y]
        else:
            pf_ni[y] = pf_sh[y] = pf_eps[y] = accr[y] = pf_eps_credits[y] = None
    d.update(pf_first_year=first, pf_ni=pf_ni, pf_shares=pf_sh, pf_eps=pf_eps, accretion=accr,
             pf_eps_after_credits=pf_eps_credits, cash_cost_after_tax=cash_cost)
    # Value on 2028E run rate earnings (both sides), discounted one year to 31 Dec 2026
    y = 2028
    sa_val = o["ni"][y] * I["pe_mult"] / o["avg_dil"][y] / (1 + k)
    one_off = I["cash_consid"] + I["bill_credits"] * at + I["txn_costs"]
    pf_val = (o["ni"][y] * I["pe_mult"] + S["d_ni"][y] * I["d_real"] * I["d_pe"] - one_off) / (o["avg_dil"][y] + new_sh) / (1 + k)
    fee_ps = I["fee_nee"] * I["fee_q"] / o["sh_end"][2026]
    d.update(sa_value_2028=sa_val, pf_value_2028=pf_val, deal_value_effect=pf_val - sa_val, one_off_costs=one_off,
             fee_per_share=fee_ps)
    d["prob_weighted_effect"] = I["p_close"] * (pf_val - sa_val) - (1 - I["p_close"]) * fee_ps
    d["fair_value_prob_weighted"] = o["fair_value"] + d["prob_weighted_effect"] if "fair_value" in o else None
    # Pro forma leverage
    d_debt = {2025: I["d_debt_2025"]}
    for yy in YEARS:
        d_debt[yy] = d_debt[yy - 1] - S["d_ufcf"][yy] + I["d_dps"] * I["d_shares"] + I["d_int_rate"] * d_debt[yy - 1] * at
    d_ebitda = {yy: I["d_ebitda_2025"] * S["d_ni"][yy] / S["d_ni"][2026] for yy in YEARS}
    d["d_debt"] = d_debt
    d["d_ebitda"] = d_ebitda
    d["pf_debt_to_ebitda"] = {yy: (o["debt"][yy] + d_debt[yy] + I["cash_consid"]) / (o["ebitda"][yy] + d_ebitda[yy]) for yy in YEARS}
    return d


def results():
    return {s: run(s) for s in SCEN}


if __name__ == "__main__":
    R = results()
    for s in SCEN:
        o = R[s]
        o["fair_value_prob_weighted"] = o["fair_value"] + o["prob_weighted_effect"]
        print(f"\n=== {s.upper()} ===  COE {o['coe']:.2%}  FPL capex uplift {o['fpl_uplift']:.3f}")
        print("year      " + " ".join(f"{y:>9}" for y in YEARS))
        for key, fmt in [("fpl_ni", "{:9.0f}"), ("neer_ni", "{:9.0f}"), ("corp", "{:9.0f}"), ("ni", "{:9.0f}"),
                         ("avg_dil", "{:9.1f}"), ("eps", "{:9.2f}"), ("dps", "{:9.3f}"), ("payout", "{:9.1%}"),
                         ("cfo", "{:9.0f}"), ("capex", "{:9.0f}"), ("net_new_debt", "{:9.0f}"), ("debt", "{:9.0f}"),
                         ("cfo_to_debt", "{:9.1%}"), ("debt_to_ebitda", "{:9.2f}"), ("ni_vs_mgmt", "{:9.1%}"),
                         ("pf_eps", "{:>9}"), ("accretion", "{:>9}"), ("pf_debt_to_ebitda", "{:9.2f}")]:
            vals = []
            for y in YEARS:
                v = o[key][y]
                vals.append(fmt.format(v) if v is not None and "{:>9}" != fmt else (f"{v:9.3f}" if v is not None else "        -"))
            print(f"{key:10}" + " ".join(vals))
        for kk in ["ddm", "pe_value", "sotp", "sotp_fpl", "sotp_neer", "sotp_corp", "fair_value", "fv_low", "fv_high",
                   "upside", "dcf", "pb_justified", "pb_value", "ev_ebitda_2027", "pe_2026", "pe_2027", "div_yield",
                   "implied_coe", "nee_ownership", "sa_value_2028", "pf_value_2028", "deal_value_effect",
                   "fee_per_share", "prob_weighted_effect", "fair_value_prob_weighted"]:
            print(f"  {kk:26} {o[kk]:.4f}" if o[kk] is not None else f"  {kk:26} n/a")

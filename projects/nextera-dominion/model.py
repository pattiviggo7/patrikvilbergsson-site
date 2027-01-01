"""NextEra and Dominion: the merger model.

Three questions, one engine:
  1. Earnings: what does one NextEra share earn with and without Dominion, before and after the customer bill credits?
  2. Value: priced as on 15 May 2026, the last day before the deal, what is a NextEra share worth with Dominion inside?
  3. Break even: what has to be true for a NextEra holder to be no worse off?
"""
import csv, os

HERE = os.path.dirname(os.path.abspath(__file__))
CASES = ("cautious", "base", "company")
YEARS = (2028, 2029, 2030)


def rows():
    return list(csv.DictReader(open(os.path.join(HERE, "data", "inputs.csv"))))


def inputs(case="base"):
    return {r["key"]: float(r[case]) for r in rows()}


def run(case="base", **over):
    """All inputs can be overridden by name. d_pe: P/E the market puts on Dominion's earnings after the deal."""
    I = inputs(case)
    d_pe = over.pop("d_pe", None)
    I.update(over)
    o = {"I": I}
    at = 1 - I["tax"]
    # Dominion shares at closing: the count its own 2027 forecast implies (it keeps issuing shares until the deal closes)
    o["d_sh"] = I["d_ni_2027"] / I["d_eps_2027"]
    o["new_sh"] = o["d_sh"] * I["ratio"] + I["extra_sh"]
    up = I["cash"] + I["costs"] - I["costs_tax"]
    for k in ("eps0", "d_ni", "ni_adj", "ni_all", "sh", "eps_adj", "eps_all", "acc_adj", "acc_all", "fund", "credit"):
        o[k] = {}
    spent = 0.0
    for i, y in enumerate(YEARS):
        credit = I["credits"] / I["credit_years"] * at if i < I["credit_years"] else 0.0
        fund = (up + spent + credit / 2) * I["rate"] * at   # interest on cash already spent, half a year on this year's credits
        spent += credit
        save = I["savings"] * at
        o["eps0"][y] = I[f"nee_ni_{y}"] / I[f"nee_sh_{y}"]
        o["d_ni"][y] = I[f"d_ni_{y}"] * I["d_real"]
        o["fund"][y], o["credit"][y] = fund, credit
        o["ni_adj"][y] = I[f"nee_ni_{y}"] + o["d_ni"][y] - fund + save
        o["ni_all"][y] = o["ni_adj"][y] - credit
        o["sh"][y] = I[f"nee_sh_{y}"] + o["new_sh"]
        o["eps_adj"][y] = o["ni_adj"][y] / o["sh"][y]
        o["eps_all"][y] = o["ni_all"][y] / o["sh"][y]
        o["acc_adj"][y] = o["eps_adj"][y] / o["eps0"][y] - 1
        o["acc_all"][y] = o["eps_all"][y] / o["eps0"][y] - 1
    # ------------------------------------------------ price paid
    o["offer"] = I["ratio"] * I["nee_price"] + I["cash_ps"]
    o["premium"] = o["offer"] / I["d_price"] - 1
    o["d_eps"] = o["d_ni"][2028] / o["d_sh"]
    o["pe_nee"] = I["nee_price"] / o["eps0"][2028]
    o["pe_d"] = I["d_price"] / o["d_eps"]
    o["pe_offer"] = o["offer"] / o["d_eps"]
    o["ratio_even"] = ((o["ni_adj"][2028] / o["eps0"][2028] - I["nee_sh_2028"]) - I["extra_sh"]) / o["d_sh"]
    # ------------------------------------------------ value to a NextEra holder, on 2028 earnings at the 15 May P/Es
    o["d_pe"] = o["pe_d"] if d_pe is None else d_pe
    o["one_off"] = up + I["credits"] * at
    worth = o["pe_nee"] * I["nee_ni_2028"] + o["d_pe"] * o["d_ni"][2028]
    o["pe_mix"] = worth / (I["nee_ni_2028"] + o["d_ni"][2028])
    save = I["savings"] * at
    o["value"] = (worth + o["pe_mix"] * save - o["one_off"]) / o["sh"][2028]
    o["effect"] = o["value"] / I["nee_price"] - 1
    o["d_value"] = o["value"] * I["ratio"] + I["cash_ps"]
    o["d_effect"] = o["d_value"] / I["d_price"] - 1
    o["value_ex_one_off"] = (worth + o["pe_mix"] * save) / o["sh"][2028]
    o["gap"] = I["nee_price"] * o["sh"][2028] - (worth + o["pe_mix"] * save - o["one_off"])   # $m short of break even
    # ------------------------------------------------ break even, one lever at a time
    o["even_d_pe"] = o["d_pe"] + (o["gap"]) / (o["d_ni"][2028] * (1 + save / (I["nee_ni_2028"] + o["d_ni"][2028])))
    o["even_savings"] = I["savings"] + o["gap"] / o["pe_mix"] / at
    base = o["pe_mix"] * o["eps0"][2028]
    o["even_eps_lift"] = (I["nee_price"] + o["one_off"] / o["sh"][2028]) / base - 1
    # ------------------------------------------------ the Dominion holder: income given up
    o["d_eps_get"] = I["ratio"] * o["eps_adj"][2028] / o["d_eps"] - 1
    o["d_div_get"] = I["ratio"] * I["nee_dps_2028"] / I["d_dps"] - 1
    return o


def growth_lift(years, fast=0.09, slow=0.08):
    """How much higher EPS is after so many years at 9% a year instead of 8%."""
    return ((1 + fast) / (1 + slow)) ** years - 1


def years_to(lift, fast=0.09, slow=0.08):
    n = 0
    while growth_lift(n, fast, slow) < lift:
        n += 1
    return n


def pace():
    """NextEra shares a year if Dominion's plan keeps issuing as from 2026 to 2027: 3,150 / 3.57 then 3,454 / 3.78."""
    return (3454 / 3.78 - 3150 / 3.57) * inputs()["ratio"]


GOV = {"credits": 5000 + 2250 - 1780, "credit_years": 4}   # Governor's office: over $5bn in Virginia; the rest as filed
NOW = {"credits": 1870 + 2250 - 1780, "credit_years": 4}   # Virginia raised to $1.87bn over four years


def tests():
    return [("Base case", "base", {}), ("NextEra earns what its managers forecast", "company", {}), ("Cautious case for both companies", "cautious", {}),
            ("Dominion keeps issuing shares after closing", "base", {"extra_sh": pace()}), ("Share count of announcement day", "base", {"extra_sh": 731.1 - 3454 / 3.78 * 0.8138}),
            ("Virginia credits at the latest offer, four years", "base", NOW), ("The Governor's credits, over four years", "base", GOV), ("No bill credits at all", "base", {"credits": 0})]


if __name__ == "__main__":
    for nm, c, kw in tests():
        o = run(c, **kw)
        print(f"{nm:46}", " ".join(f"{o['acc_adj'][y]:+.1%}/{o['acc_all'][y]:+.1%}" for y in YEARS), f"value {o['value']:.2f} {o['effect']:+.1%} D {o['d_effect']:+.1%} | evenPE {o['even_d_pe']:.1f} sav {o['even_savings']:.0f} lift {o['even_eps_lift']:.1%} ratio {o['ratio_even']:.3f}")
    o = run()
    for k in ("d_sh", "new_sh", "offer", "premium", "pe_nee", "pe_d", "pe_offer", "pe_mix", "eps0", "eps_adj", "eps_all", "d_eps", "one_off", "d_eps_get", "d_div_get", "fund", "gap"):
        print(k, o[k])
    print(growth_lift(7), years_to(o["even_eps_lift"]), pace())

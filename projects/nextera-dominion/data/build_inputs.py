"""Writes data/inputs.csv. NextEra's own earnings and share counts come from the NextEra report's engine
(projects/equity-research/nextera/model.py), so the two studies can never disagree about NextEra alone."""
import csv, importlib.util, os

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(os.path.dirname(HERE))
_s = importlib.util.spec_from_file_location("nee_model", os.path.join(PROJ, "equity-research", "nextera", "model.py"))
N = importlib.util.module_from_spec(_s)
_s.loader.exec_module(N)
S = {r["key"]: r for r in csv.DictReader(open(os.path.join(PROJ, "equity-research", "nextera", "data", "series.csv")))}
PROXY = "Joint proxy statement (DEFM14A, 28 July 2026, accession 0001104659-26-087585)"
MODEL = "projects/equity-research/nextera model"

R = N.results()
rows = []


def add(key, desc, unit, val, label, src):
    v = val if isinstance(val, tuple) else (val,) * 3
    rows.append([key, desc, unit, *[round(x, 6) for x in v], label, src])


for y in (2028, 2029, 2030):
    add(f"nee_ni_{y}", f"NextEra alone: adjusted net income {y}", "$m", (R["bear"]["ni"][y], R["base"]["ni"][y], float(S["mgmt_ni"][str(y)])),
        "Assumption; company forecast", f"{MODEL}, bear and base cases; company case is NextEra management's forecast in the {PROXY}")
for y in (2028, 2029, 2030):
    add(f"nee_sh_{y}", f"NextEra alone: average diluted shares {y}", "m", (R["bear"]["avg_dil"][y], R["base"]["avg_dil"][y], R["base"]["avg_dil"][y]), "Assumption", f"{MODEL}; base share count also used for the company case")
for y in (2028, 2029, 2030):
    add(f"d_ni_{y}", f"Dominion: adjusted net income {y}", "$m", float(S["d_ni"][str(y)]), "Management forecast", PROXY)
add("d_real", "Share of its forecast Dominion delivers", "x", (0.95, 1, 1), "Assumption", "Cautious case as in the NextEra report")
add("d_ni_2027", "Dominion: adjusted net income 2027", "$m", float(S["d_ni"]["2027"]), "Management forecast", PROXY)
add("d_eps_2027", "Dominion: adjusted EPS 2027", "$", float(S["d_eps"]["2027"]), "Management forecast", PROXY)
add("ratio", "NextEra shares per Dominion share", "x", 0.8138, "Reported", PROXY)
add("cash", "Cash paid to Dominion holders, total", "$m", 360, "Reported", PROXY)
add("cash_ps", "Cash per Dominion share", "$", 0.4082, "Reported", PROXY + ", on shares at 14 May 2026")
add("new_sh_proxy", "New NextEra shares on the announcement date count", "m", 731.1, "Reported", PROXY + ", pro forma note 4N")
add("extra_sh", "Extra NextEra shares to fund Dominion's plan after closing", "m", 0, "Assumption", "Base assumes none; tested at Dominion's 2026 to 2027 pace")
add("costs", "Deal costs", "$m", 500, "Reported", PROXY + ", pro forma note 4F")
add("costs_tax", "Tax saved on deal costs", "$m", 88, "Reported", PROXY + ", pro forma note 4H")
add("credits", "Customer bill credits, total", "$m", 2250, "Reported", PROXY + ", pro forma note 4J")
add("credit_years", "Years the credits are spread over", "years", 2, "Reported", PROXY + ", pro forma note 4J")
add("savings", "Yearly cost savings kept by shareholders, before tax", "$m", 0, "Assumption", "The companies have published no figure")
add("tax", "Tax rate", "%", 0.25, "Reported", PROXY + ", pro forma note 4H")
add("rate", "Interest rate on cash the deal uses", "%", 0.056, "Assumption", f"{MODEL}, cost of new debt")
add("nee_price", "NextEra share price, 15 May 2026", "$", 93.36, "Market", PROXY)
add("d_price", "Dominion share price, 15 May 2026", "$", 61.73, "Market", PROXY)
add("nee_dps_2028", "NextEra dividend a share 2028", "$", R["base"]["dps"][2028], "Guidance", f"{MODEL}: 6% a year through 2028")
add("d_dps", "Dominion dividend a share", "$", 2.67, "Reported", "projects/equity-research/shared/data/database.csv, FY2025")
with open(os.path.join(HERE, "inputs.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["key", "description", "unit", "cautious", "base", "company", "label", "source"])
    w.writerows(rows)
print(len(rows), "inputs")

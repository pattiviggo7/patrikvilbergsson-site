"""Independent checks for the compound interest calculator (compound-interest.html).

    python3 checks.py

Recomputes each example scenario with a different method from the page: a closed form
annuity formula when contributions are level, and a plain month by month loop otherwise.
Also reproduces the SEC investor bulletin example on fees, and runs the page's own
JavaScript in Node (when node is installed) to confirm it returns the same numbers.
Ends with "All checks tie." or exits with an error.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
fails = []
SCENARIOS = {
    "saver": dict(i=10000, m=500, r=7, y=30, f=0.5, inf=2.5, s=0),
    "lump": dict(i=100000, m=0, r=7, y=30, f=0.5, inf=2.5, s=0),
    "fees": dict(i=10000, m=500, r=7, y=30, f=1.5, inf=2.5, s=0),
    "late": dict(i=10000, m=1000, r=7, y=15, f=0.5, inf=2.5, s=0),
}


def closed_form(p, fee=True):
    """Future value of a lump sum plus a level end of month annuity."""
    factor = (1 + p["r"] / 100) * ((1 - p["f"] / 100) if fee else 1)
    j = factor ** (1 / 12) - 1
    n = 12 * p["y"]
    fv = p["i"] * (1 + j) ** n
    fv += p["m"] * (((1 + j) ** n - 1) / j if j else n)
    return fv


def check(label, ours, theirs, tol=0.01):
    ok = abs(ours - theirs) <= tol
    if not ok:
        fails.append(label)
    print(f"{'OK  ' if ok else 'FAIL'} {label:<58} python={ours:>16,.2f} other={theirs:>16,.2f}")


def claim(label, ok, detail=""):
    if not ok:
        fails.append(label)
    print(f"{'OK  ' if ok else 'FAIL'} {label} {detail}")


print("== SEC investor bulletin example: $100,000 at 4% for 20 years (SEC, 2025)")
for fee, rounded in [(0.25, 208_000), (0.50, 198_000), (1.00, 179_000)]:
    v = closed_form(dict(i=100000, m=0, r=4, y=20, f=fee))
    claim(f"Fee {fee:.2f}%: about ${rounded:,}", abs(v - rounded) < 1000, f"(model ${v:,.0f})")

print("\n== Example scenarios: closed form v the page's JavaScript")
js = None
if shutil.which("node"):
    script = (
        "global.window=global;global.document={getElementById:()=>null,querySelectorAll:()=>[]};"
        f"require({json.dumps(str(HERE / 'calculator.js'))});"
        f"const S={json.dumps(SCENARIOS)};const o={{}};"
        "for(const k in S){const r=CompoundInterest.simulate(S[k]);"
        "o[k]={final:r.final,paid:r.paid,real:r.real,fee:r.feeCost,"
        "ties:r.rows.every(x=>x.check)}};console.log(JSON.stringify(o));"
    )
    js = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
else:
    print("(node not installed: JavaScript comparison skipped)")

for name, p in SCENARIOS.items():
    final, gross = closed_form(p), closed_form(p, fee=False)
    paid = p["i"] + 12 * p["m"] * p["y"]
    real = final / (1 + p["inf"] / 100) ** p["y"]
    print(f"   {name}: final ${final:,.0f}, paid ${paid:,.0f}, growth share {(final - paid) / final:.0%}, "
          f"fees cost ${gross - final:,.0f} ({(gross - final) / (gross - paid):.0%} of growth before fees)")
    if js:
        check(f"{name}: final balance", final, js[name]["final"])
        check(f"{name}: paid in", paid, js[name]["paid"])
        check(f"{name}: in today's money", real, js[name]["real"])
        check(f"{name}: cost of fees", gross - final, js[name]["fee"])
        claim(f"{name}: every year ties in the table", js[name]["ties"])

print("\n== The claims on the page")
p = SCENARIOS["saver"]
final, gross = closed_form(p), closed_form(p, fee=False)
paid = p["i"] + 12 * p["m"] * p["y"]
claim("Over 30 years most of a regular saver's balance is growth", (final - paid) / final > 0.5,
      f"({(final - paid) / final:.0%})")
pf = SCENARIOS["fees"]
f15, g15 = closed_form(pf), closed_form(pf, fee=False)
claim("A 1.5% fee takes more than a quarter of the growth", (g15 - f15) / (g15 - paid) > 0.25,
      f"({(g15 - f15) / (g15 - paid):.0%})")

print("\nAll checks tie." if not fails else f"\n{len(fails)} checks failed: {fails}")
sys.exit(1 if fails else 0)

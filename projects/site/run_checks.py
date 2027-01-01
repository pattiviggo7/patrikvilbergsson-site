"""Run every project's checks.py and the site checks, and summarise them.

    python3 projects/site/run_checks.py            # run all, print a table
    python3 projects/site/run_checks.py --write    # also update checks-summary.json and the Process page

Each checks.py recomputes its project's published numbers a second way and exits with an error
if anything fails to tie. This script only runs them and counts: a script's own "N checks" or
"N of N checks pass" line when it prints one, otherwise its OK, TIES and PASS lines.
The GitHub Actions workflow (.github/workflows/checks.yml) runs it on every pull request, and the
Process page reads its totals from checks-summary.json (checked by projects/site/checks.py).
Exits with an error if any script fails.
"""
import json, os, re, subprocess, sys, time
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.chdir(ROOT)

# Live projects and tools, in the order the Process page lists them. Hidden (noindex) projects
# still run, so an old page can never drift, but they are not listed on the page.
LIVE = [
    ("research-copilot", "Research Copilot", "research-copilot.html"),
    ("whoop", "WHOOP reverse valuation", "whoop.html"),
    ("hubspot-plan", "HubSpot 2026 budget", "hubspot-plan.html"),
    ("nextera-dominion", "NextEra and Dominion merger model", "nextera-dominion.html"),
    ("visa-mastercard", "Visa and Mastercard research", "visa-vs-mastercard.html"),
    ("big-banks", "Big US banks research", "big-banks.html"),
    ("oil-majors", "US oil majors research", "oil-majors.html"),
    ("equity-research", "NextEra and Duke research", "nee-vs-duk.html"),
    ("eversource", "Eversource research memo", "eversource.html"),
    ("client-portfolio", "Client portfolio review", "client-portfolio.html"),
    ("hubspot", "HubSpot deep dive", "hubspot.html"),
    ("explainer", "Financial Statement Explainer", "explainer.html"),
    ("dcf", "DCF valuation tool", "dcf.html"),
    ("portfolio-analyzer", "Portfolio analyzer and optimizer", "portfolio.html"),
    ("break-even", "Break even calculator", "break-even.html"),
    ("compound-interest", "Compound interest calculator", "compound-interest.html"),
    ("site", "The site itself", "index.html"),
]
live_slugs = {s for s, _, _ in LIVE}
others = sorted(d for d in os.listdir("projects")
                if os.path.exists(f"projects/{d}/checks.py") and d not in live_slugs)


def count(out):
    m = re.findall(r"(\d[\d,]*) of (\d[\d,]*) checks pass", out)
    if m: return int(m[-1][1].replace(",", ""))
    m = re.findall(r"^\s*(\d[\d,]*) checks\b", out, re.M)
    if m: return int(m[-1].replace(",", ""))
    return len(re.findall(r"^\s*(OK|TIES|PASS)\b", out, re.M))


rows, failed = [], []
for slug in [s for s, _, _ in LIVE] + others:
    t = time.time()
    p = subprocess.run([sys.executable, f"projects/{slug}/checks.py"], capture_output=True, text=True)
    out = p.stdout + p.stderr
    rows.append({"slug": slug, "checks": count(out), "passed": p.returncode == 0,
                 "live": slug in live_slugs, "seconds": round(time.time() - t, 1)})
    if p.returncode != 0:
        failed.append(slug)
        print(f"--- {slug} failed ---\n" + "\n".join(out.splitlines()[-30:]))

names = {s: (n, page) for s, n, page in LIVE}
print("| Project | Checks | Result |\n|---|---:|---|")
for r in rows:
    print(f"| {names.get(r['slug'], (r['slug'] + ' (hidden)',))[0]} | {r['checks']:,} | {'pass' if r['passed'] else 'FAIL'} |")
live_total = sum(r["checks"] for r in rows if r["live"])
print(f"\nLive projects and tools: {live_total:,} checks. All scripts: {sum(r['checks'] for r in rows):,} checks, "
      f"{len(rows) - len(failed)} of {len(rows)} scripts pass.")

# Warn (in CI, as a GitHub annotation) when the counts on the Process page are out of date.
try:
    saved = {r["slug"]: r["checks"] for r in json.load(open("projects/site/checks-summary.json"))["projects"]}
    stale = [r["slug"] for r in rows if r["live"] and saved.get(r["slug"]) != r["checks"]]
    if stale and "--write" not in sys.argv:
        print(f"::warning::Process page check counts are out of date for {', '.join(stale)}. "
              "Run python3 projects/site/run_checks.py --write and commit checks-summary.json and process.html.")
except FileNotFoundError:
    pass

if "--write" in sys.argv and not failed:
    summary = {"date": date.today().isoformat(), "live_total": live_total,
               "projects": [{"slug": r["slug"], "name": names[r["slug"]][0], "page": names[r["slug"]][1],
                             "checks": r["checks"]} for r in rows if r["live"]]}
    with open("projects/site/checks-summary.json", "w") as f:
        json.dump(summary, f, indent=2); f.write("\n")
    # Put the new counts on the Process page.
    months = ["January", "February", "March", "April", "May", "June", "July", "August",
              "September", "October", "November", "December"]
    d = date.today()
    html = open("process.html", encoding="utf-8").read()
    for r in summary["projects"]:
        html = re.sub(r'(data-checks="' + r["slug"] + r'">)[\d,]+<', lambda m: m.group(1) + f'{r["checks"]:,}<', html)
    html = re.sub(r"(data-checks-total>)[\d,]+ checks", lambda m: m.group(1) + f"{live_total:,} checks", html)
    html = re.sub(r"(data-checks-date>)[^<]+<", lambda m: m.group(1) + f"{d.day} {months[d.month - 1]} {d.year}<", html)
    open("process.html", "w", encoding="utf-8").write(html)
    print("Wrote projects/site/checks-summary.json and updated process.html")

sys.exit(1 if failed else 0)

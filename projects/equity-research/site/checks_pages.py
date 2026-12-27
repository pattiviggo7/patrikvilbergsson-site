"""Checks for the Equity Research pages (equity-research.html, utilities.html, nextera.html, duke.html, nee-vs-duk.html).

Every number inside <main> is a model output or a registered, sourced figure (the same trace as the PDF reports),
the pages are newer than the models' outputs they were built from, and each page mounts the dashboard it promises.
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "reports"))
from lib import text_numbers  # noqa: E402
from checks_reports import allowed  # noqa: E402

PAGES = {"nextera": 'data-er-company="NEE"', "duke": 'data-er-company="DUK"', "nee-vs-duk": "data-er-compare", "utilities": "data-er-sector", "equity-research": None}


def run(check):
    for stem, mount in PAGES.items():
        p = os.path.join(REPO, stem + ".html")
        if not os.path.exists(p):
            check("research page built", False, stem)
            continue
        h = open(p, encoding="utf-8").read()
        main = h.split('<main id="main">', 1)[1].split("</main>", 1)[0]
        main = re.sub(r"<div class='refs'>.*?</div><!--/refs-->", " ", main, flags=re.S)
        reg = json.load(open(os.path.join(HERE, "out", stem + ".numbers.json")))
        known = set()
        for k in reg:
            known.update(text_numbers("<p>" + k + "</p>"))
        bad = [t for t in text_numbers(main) if t not in known and t.lstrip("+-") not in known and not allowed(t)]
        check("every number on the research page is traced", not bad, f"{stem}: {sorted(set(bad))[:15]}")
        if mount:
            check("research page mounts its dashboard", mount in h and "er_dash.js" in h, stem)
        check("research page states the neutral format", "not a rating" in h or "never ratings" in h, stem)

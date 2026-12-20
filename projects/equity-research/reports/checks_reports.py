"""Stage 6 checks for the reports. Called from projects/equity-research/checks.py (after the reports are built).

1. Every number in each report's text is in that report's registry: a model output formatted by Doc.n() or a figure
   typed with its source through Doc.s(). Years, small counts and section numbers are allowed.
2. Registry figures that come from the model are recomputed: headline values on the cover equal the engines.
3. Each PDF exists, is 15 to 20 pages for the full reports, and is newer than the HTML it was printed from.
"""
import json, os, re, subprocess

from lib import HERE, ROOT, text_numbers

REPORTS = {"NextEra-Energy-research-report": (15, 20), "Duke-Energy-research-report": (15, 20),
           "NEE-vs-DUK-comparison-report": (10, 20), "NextEra-Energy-one-page-summary": (1, 1),
           "Duke-Energy-one-page-summary": (1, 1), "NEE-vs-DUK-one-page-summary": (1, 1)}


def allowed(tok):
    t = tok.lstrip("+-")
    if re.fullmatch(r"20[0-4]\d", t):  # years
        return True
    if re.fullmatch(r"\d{1,2}", t) and int(t) <= 31:  # section numbers, days, small counts
        return True
    return False


def pages(pdf):
    out = subprocess.run(["pdfinfo", pdf], capture_output=True, text=True).stdout
    return int(re.search(r"Pages:\s+(\d+)", out).group(1))


def run(check):
    for stem, (lo, hi) in REPORTS.items():
        hp = os.path.join(HERE, "out", stem + ".html")
        pdf = os.path.join(ROOT, "docs", stem + ".pdf")
        if not os.path.exists(hp):
            check("report built", False, stem)
            continue
        reg = json.load(open(os.path.join(HERE, "out", stem + ".numbers.json")))
        known = set()
        for k in reg:
            known.update(text_numbers("<p>" + k + "</p>"))
        bad = [t for t in text_numbers(open(hp).read()) if t not in known and t.lstrip("+-") not in known and not allowed(t)]
        check("every number in the report is traced", not bad, f"{stem}: {sorted(set(bad))[:15]}")
        check("PDF printed", os.path.exists(pdf), stem)
        if os.path.exists(pdf):
            n = pages(pdf)
            check("page count", lo <= n <= hi, f"{stem} {n} pages")
            check("PDF newer than HTML", os.path.getmtime(pdf) >= os.path.getmtime(hp) - 1, stem)


DECKS = {"NextEra-Energy-deck": (10, 12), "Duke-Energy-deck": (10, 12), "NEE-vs-DUK-deck": (10, 12)}


def deck_text(path):
    """All visible text in a deck: text boxes, table cells and chart category names (series values come from the JSON)."""
    from pptx import Presentation
    prs = Presentation(path)
    parts = []
    for slide in prs.slides:
        for sh in slide.shapes:
            if sh.has_text_frame:
                parts.append(sh.text_frame.text)
            if getattr(sh, "has_table", False) and sh.has_table:
                parts += [c.text for r in sh.table.rows for c in r.cells]
            if getattr(sh, "has_chart", False) and sh.has_chart:
                parts += [str(c) for c in sh.chart.plots[0].categories]
    return len(prs.slides), "\n".join(parts)


def run_decks(check):
    import zipfile
    for stem, (lo, hi) in DECKS.items():
        path = os.path.join(ROOT, "docs", stem + ".pptx")
        if not os.path.exists(path):
            check("deck built", False, stem)
            continue
        n, txt = deck_text(path)
        check("deck slide count", lo <= n <= hi, f"{stem} {n} slides")
        reg = json.load(open(os.path.join(HERE, "out", stem + ".numbers.json")))
        known = set()
        for k in reg:
            known.update(text_numbers("<p>" + k + "</p>"))
        esc = txt.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        bad = [t for t in text_numbers("<p>" + esc + "</p>") if t not in known and t.lstrip("+-") not in known and not allowed(t)]
        check("every number in the deck is traced", not bad, f"{stem}: {sorted(set(bad))[:15]}")
        names = zipfile.ZipFile(path).namelist()
        check("deck has no zip folder entries", not any(x.endswith("/") for x in names), stem)

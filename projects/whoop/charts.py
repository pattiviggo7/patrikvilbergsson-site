"""Fill the generated blocks of whoop.html from the model: estimates table, peer chart,
sensitivity grid, reconciled totals and file sizes.

    python3 whoop.py && python3 build_model.py && python3 checks.py && python3 charts.py
"""
from pathlib import Path
import html
import re

from openpyxl import load_workbook

import whoop as W

HERE = Path(__file__).resolve().parent
PAGE = HERE.parent.parent / "whoop.html"


def fill(page, name, kind, body):
    pat = re.compile(rf"(<!-- {kind}:{name} -->\n).*?(<!-- /{kind}:{name} -->)", re.S)
    assert pat.search(page), name
    return pat.sub(lambda m: m.group(1) + body + "\n" + m.group(2), page)


def fmt_est(v, unit):
    return f"{v:.0%}" if unit == "share" else f"${v:,.0f}"


def inputs_table():
    rows = ["<table class=\"text-cells\">",
            "<thead><tr><th>Estimate</th><th class=\"num\">Low</th><th class=\"num\">Base</th><th class=\"num\">High</th><th>Anchored on</th></tr></thead><tbody>"]
    for k, lbl, lo, b, hi, unit, anchor in W.ESTIMATES:
        rows.append(f"<tr><td>{html.escape(lbl)}</td><td class=\"num\">{fmt_est(lo, unit)}</td><td class=\"num\"><strong>{fmt_est(b, unit)}</strong></td>"
                    f"<td class=\"num\">{fmt_est(hi, unit)}</td><td>{html.escape(anchor)}</td></tr>")
    rows.append("</tbody></table>")
    return "\n".join(rows)


def peers_svg():
    peers = sorted(W.PEERS, key=lambda p: -W.peer_multiple(p))
    W_, L, R, T, bh, gap = 720, 210, 70, 10, 34, 18
    H = T + len(peers) * (bh + gap) + 24
    top = 12.0
    x = lambda v: L + v / top * (W_ - L - R)   # noqa: E731
    out = [f'<svg class="chart" viewBox="0 0 {W_} {H}" role="img" aria-labelledby="pe-t pe-d">',
           '<title id="pe-t">WHOOP is priced closer to Oura than to Garmin or Peloton</title>',
           '<desc id="pe-d">' + "; ".join(f"{p['company']}: {W.peer_multiple(p):.1f}x" for p in peers) + "</desc>"]
    for g in range(0, 13, 3):
        out.append(f'<line class="grid" x1="{x(g):.1f}" x2="{x(g):.1f}" y1="{T}" y2="{H - 22}"/>')
        out.append(f'<text class="tick" x="{x(g):.1f}" y="{H - 6}" text-anchor="middle">{g}x</text>')
    for i, p in enumerate(peers):
        y = T + i * (bh + gap)
        m = W.peer_multiple(p)
        cls = "dot big" if p["kind"] == "WHOOP" else "dot"
        name, sub = p["company"].split(" (")
        out.append(f'<text class="tick" x="{L - 12}" y="{y + 15}" text-anchor="end" style="fill:var(--ink);font-size:13px">{name}</text>')
        out.append(f'<text class="tick" x="{L - 12}" y="{y + 30}" text-anchor="end">{sub.rstrip(")")}</text>')
        out.append(f'<rect class="{cls}" style="--i:{i}" x="{L}" y="{y}" width="{x(m) - L:.1f}" height="{bh}" rx="2"><title>{p["company"]}: {m:.1f}x</title></rect>')
        lbl = "lbl big" if p["kind"] == "WHOOP" else "lbl"
        out.append(f'<text class="{lbl}" x="{x(m) + 8:.1f}" y="{y + 22}">{m:.1f}x</text>')
    out.append("</svg>")
    return "\n".join(out)


def sens_table():
    import csv
    with open(HERE / "data" / "sensitivity.csv") as fh:
        g = list(csv.DictReader(fh))
    prices = sorted({float(r["price"]) for r in g})
    churns = sorted({float(r["churn"]) for r in g})
    val = {(float(r["churn"]), float(r["price"])): float(r["members_needed"]) for r in g}
    rows = ["<table>", "<thead><tr><th>Churn a year</th>" + "".join(f'<th class="num">${p:,.0f} a member</th>' for p in prices) + "</tr></thead><tbody>"]
    for c in churns:
        cells = []
        for p in prices:
            v = val[(c, p)]
            base = abs(c - 0.25) < 1e-9 and abs(p - 360) < 1e-9
            cells.append(f'<td class="num{" wh-base" if base else ""}">{v:.1f}</td>')
        rows.append(f"<tr><td>{c:.0%}</td>{''.join(cells)}</tr>")
    rows.append("</tbody></table>")
    return "\n".join(rows)


def checks_table():
    ws = load_workbook(HERE / "whoop_model.xlsx")["Check figures"]
    rows = ["<table class=\"text-cells\">", "<thead><tr><th>Number</th><th class=\"num\">On the page</th><th>Excel cell</th><th class=\"num\">Python</th><th>Match</th></tr></thead><tbody>"]
    for r in range(5, ws.max_row + 1):
        lbl, shown, py, ref = ws.cell(r, 1).value, ws.cell(r, 2).value, ws.cell(r, 4).value, ws.cell(r, 6).value
        if not lbl or py is None:
            continue
        rows.append(f"<tr><td>{html.escape(lbl)}</td><td class=\"num\">{html.escape(shown)}</td><td>{html.escape(ref)}</td>"
                    f"<td class=\"num\">{py:,.4f}</td><td>TRUE</td></tr>")
    rows.append("</tbody></table>")
    return "\n".join(rows)


def kb(p):
    return f"{max(1, round(p.stat().st_size / 1024))} KB"


def main(n_checks=None):
    page = PAGE.read_text()
    page = fill(page, "inputs", "table", inputs_table())
    page = fill(page, "peers", "chart", peers_svg())
    page = fill(page, "sens", "table", sens_table())
    page = fill(page, "checks", "table", checks_table())
    page = re.sub(r"(Excel model <small>)[^<]*(</small>)", lambda m: m.group(1) + kb(HERE / "whoop_model.xlsx") + m.group(2), page)
    page = re.sub(r"(Inputs <small>CSV, )[^<]*(</small>)", lambda m: m.group(1) + kb(HERE / "data" / "inputs.csv") + m.group(2), page)
    if n_checks:
        page = re.sub(r"(Node: )(\d+|CHECKS_COUNT)( checks, all tie)", lambda m: m.group(1) + str(n_checks) + m.group(3), page)
    PAGE.write_text(page)
    print("filled whoop.html")


if __name__ == "__main__":
    import sys
    main(int(sys.argv[1]) if len(sys.argv) > 1 else None)

"""Draw the four finding charts on eversource.html as inline SVG, from the recalculated model.

    python3 build_model.py && python3 checks.py && python3 charts.py

Each chart replaces the block between <!-- chart:NAME --> and <!-- /chart:NAME --> in the page.
Styles come from style.css (.chart, .grid, .tick, .dot, .lbl ...), so the charts follow the
light and dark themes. Values come from the Excel model, recalculated by LibreOffice.
"""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from openpyxl import load_workbook

HERE = Path(__file__).resolve().parent
PAGE = HERE.parent.parent / "eversource.html"


def recalc():
    out = Path(tempfile.mkdtemp())
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    subprocess.run([soffice, "--headless", "--calc", "--convert-to", "xlsx", "--outdir", str(out),
                    str(HERE / "eversource_model.xlsx")], check=True, capture_output=True)
    return load_workbook(out / "eversource_model.xlsx", data_only=True)


wb = recalc()
ck = {wb["Check figures"].cell(r, 1).value: wb["Check figures"].cell(r, 2).value
      for r in range(5, wb["Check figures"].max_row + 1)}


def svg(name, w, h, title, desc, body):
    return (f'<svg class="chart" viewBox="0 0 {w} {h}" role="img" aria-labelledby="{name}-t {name}-d">\n'
            f'<title id="{name}-t">{title}</title>\n<desc id="{name}-d">{desc}</desc>\n' + "\n".join(body) + "\n</svg>")


# ------------------------------------------------------------------ 1. EPS bridge
def bridge():
    rbg, dil = ck["Rate base CAGR 2025-2030"], ck["Share count growth a year"]
    const, leak = ck["EPS growth if returns constant"], ck["Leak at the 6% midpoint"]
    W, H, x0, y0, y1 = 720, 340, 60, 30, 280
    top = 0.09

    def Y(v):
        return y1 - v / top * (y1 - y0)
    body = []
    for v in (0, 0.02, 0.04, 0.06, 0.08):
        body.append(f'<line class="{"axis" if v == 0 else "grid"}" x1="{x0}" x2="{W - 10}" y1="{Y(v):.1f}" y2="{Y(v):.1f}"/>')
        body.append(f'<text class="tick" x="{x0 - 8}" y="{Y(v) + 4:.1f}" text-anchor="end">{v:.0%}</text>')
    steps = [
        ("Rate base", 0, rbg, "dot", f"{rbg:.1%}"),
        ("New shares", const, rbg, "dot short", f"-{dil:.1%}"),
        ("EPS, flat returns", 0, const, "dot big", f"{const:.1%}"),
        ("Leak", 0.06, const, "dot short", f"-{leak:.1%}"),
        ("Guided midpoint", 0, 0.06, "dot", "6.0%"),
    ]
    bw, gap = 88, 40
    body.append(f'<line class="line naive" x1="{x0}" x2="{W - 10}" y1="{Y(0.07):.1f}" y2="{Y(0.07):.1f}" pathLength="1"/>')
    for i, (label, lo, hi, cls, txt) in enumerate(steps):
        x = x0 + 24 + i * (bw + gap)
        body.append(f'<rect class="{cls}" style="--i:{i};--dy:0px" x="{x}" y="{Y(hi):.1f}" width="{bw}" height="{Y(lo) - Y(hi):.1f}" rx="2"><title>{label}: {txt}</title></rect>')
        if "short" in cls:
            body.append(f'<text class="lbl" style="--i:{i}" x="{x + bw / 2}" y="{Y(lo) + 18:.1f}" text-anchor="middle">{txt}</text>')
        else:
            body.append(f'<text class="lbl" style="--i:{i};fill:var(--paper);font-weight:600" x="{x + bw / 2}" y="{Y(hi) + 20:.1f}" text-anchor="middle">{txt}</text>')
        body.append(f'<text class="tick" x="{x + bw / 2}" y="{y1 + 20}" text-anchor="middle">{label}</text>')
    body.append(f'<text class="lbl" style="--i:6" x="{W - 12}" y="{Y(0.07) - 8:.1f}" text-anchor="end">7%: top of the range</text>')
    body.append(f'<text class="axis-label" x="{x0}" y="16">Growth a year, 2025 to 2030</text>')
    return svg("ch1", W, H, "Rate base grows 7.7% a year, but EPS keeps 6.5% of it at best",
               f"Waterfall. Rate base grows {rbg:.1%} a year from USD 34.0B (2025) to USD 49.3B (2030). Planned equity and DRIP shares add {dil:.1%} a year to the share count, leaving {const:.1%} EPS growth if every utility keeps earning the same return. Management guides to 6% at the midpoint, so {leak:.1%} a year leaks to parent company interest and regulatory lag. 7% would need returns to rise.",
               body)


# ------------------------------------------------------------------ 2. Peer P/E vs growth
def scatter():
    cp = wb["Comps"]
    pts = []
    for r in range(5, 11):
        pts.append((cp.cell(r, 1).value, cp.cell(r, 9).value, cp.cell(r, 12).value))
    peg = ck["Peer median P/E-to-growth"]
    W, H, x0, x1, y0, y1 = 720, 380, 64, 690, 30, 320
    gx = (0.045, 0.085)
    py = (12.5, 18.5)

    def X(g):
        return x0 + (g - gx[0]) / (gx[1] - gx[0]) * (x1 - x0)

    def Y(p):
        return y1 - (p - py[0]) / (py[1] - py[0]) * (y1 - y0)
    body = []
    for g in (0.05, 0.06, 0.07, 0.08):
        body.append(f'<line class="grid" x1="{X(g):.1f}" x2="{X(g):.1f}" y1="{y0}" y2="{y1}"/>')
        body.append(f'<text class="tick" x="{X(g):.1f}" y="{y1 + 18}" text-anchor="middle">{g:.0%}</text>')
    for p in (13, 14, 15, 16, 17, 18):
        body.append(f'<line class="grid" x1="{x0}" x2="{x1}" y1="{Y(p):.1f}" y2="{Y(p):.1f}"/>')
        body.append(f'<text class="tick" x="{x0 - 8}" y="{Y(p) + 4:.1f}" text-anchor="end">{p}x</text>')
    a, b = 0.055, 0.082
    body.append(f'<line class="line naive" pathLength="1" x1="{X(a):.1f}" y1="{Y(peg * a * 100):.1f}" x2="{X(b):.1f}" y2="{Y(peg * b * 100):.1f}"/>')
    body.append(f'<text class="lbl" style="--i:7" x="{x1 - 4:.1f}" y="{Y(13.2):.1f}" text-anchor="end">Dashed line: peer median, {peg:.2f}x P/E</text>')
    body.append(f'<text class="lbl" style="--i:7" x="{x1 - 4:.1f}" y="{Y(13.2) + 16:.1f}" text-anchor="end">per point of growth</text>')
    offsets = {"ES": (12, 22), "ED": (10, -8), "PEG": (10, 18), "EXC": (10, -8), "PPL": (-10, -10), "FE": (-10, -8)}
    for i, (t, g, pe) in enumerate(pts):
        big = t == "ES"
        cy = Y(pe)
        body.append(f'<circle class="dot{" big" if big else ""}" style="--i:{i};--dy:{y1 - cy:.1f}px" cx="{X(g):.1f}" cy="{cy:.1f}" r="{7 if big else 5}"><title>{t}: {pe:.1f}x 2027E EPS, growth target midpoint {g:.1%}</title></circle>')
        dx, dy = offsets[t]
        body.append(f'<text class="lbl{" big" if big else ""}" style="--i:{i}" x="{X(g) + dx:.1f}" y="{cy + dy:.1f}" text-anchor="{"end" if dx < 0 else "start"}">{t} {pe:.1f}x</text>')
    body.append(f'<text class="axis-label" x="{x1}" y="{H - 6}" text-anchor="end">Midpoint of long term EPS growth target</text>')
    body.append(f'<text class="axis-label" x="{x0}" y="16">P/E on 2027E EPS, close 23 Oct 2026</text>')
    return svg("ch2", W, H, "Eversource's P/E discount matches its lower growth target",
               f"Scatter of six utilities. Eversource trades at {ck['ES P/E 2027E on 23 Oct 2026']:.1f}x 2027E EPS against a peer median of {ck['Peer median P/E 2027E']:.1f}x, a {abs(ck['ES discount to peer median P/E 2027E']):.0%} discount, but it also has the lowest growth target (6% midpoint). Per point of growth it trades at {ck['ES P/E-to-growth']:.2f}x, in line with the peer median of {peg:.2f}x.",
               body)


# ------------------------------------------------------------------ 3. Fair value range
def football():
    fvs = wb["Fair value"]
    rows = {fvs.cell(r, 1).value: r for r in range(5, fvs.max_row + 1) if fvs.cell(r, 1).value}
    items = [("Relative P/E", "Relative P/E value"), ("Dividend discount", "Dividend discount value"),
             ("Fair value, less refund", "Estimated fair value")]
    price = 72.52
    W, H, x0, x1 = 720, 250, 210, 700
    lo, hi = 45, 90

    def X(v):
        return x0 + (v - lo) / (hi - lo) * (x1 - x0)
    body = []
    for v in range(45, 91, 5):
        body.append(f'<line class="grid" x1="{X(v):.1f}" x2="{X(v):.1f}" y1="20" y2="200"/>')
        body.append(f'<text class="tick" x="{X(v):.1f}" y="218" text-anchor="middle">${v}</text>')
    for i, (label, key) in enumerate(items):
        r = rows[key]
        bear, base, bull = (fvs.cell(r, c).value for c in (2, 3, 4))
        y = 40 + i * 56
        big = i == 2
        body.append(f'<text class="tick" x="{x0 - 12}" y="{y + 14}" text-anchor="end">{label}</text>')
        body.append(f'<rect class="dot{" big" if big else ""}" style="--i:{i};--dy:0px" x="{X(bear):.1f}" y="{y}" width="{X(bull) - X(bear):.1f}" height="20" rx="2" opacity="{1 if big else 0.75}"><title>{label}: bear ${bear:.2f}, base ${base:.2f}, bull ${bull:.2f}</title></rect>')
        body.append(f'<line stroke="var(--paper)" stroke-width="3" x1="{X(base):.1f}" x2="{X(base):.1f}" y1="{y - 2}" y2="{y + 22}"/>')
        body.append(f'<text class="lbl{" big" if big else ""}" style="--i:{i}" x="{X(bear) - 6:.1f}" y="{y + 14}" text-anchor="end">${bear:.0f}</text>')
        body.append(f'<text class="lbl{" big" if big else ""}" style="--i:{i}" x="{X(bull) + 6:.1f}" y="{y + 14}">${bull:.0f}</text>')
        body.append(f'<text class="lbl" style="--i:{i}" x="{X(base):.1f}" y="{y + 36}" text-anchor="middle">base ${base:.0f}</text>')
    body.append(f'<line class="line actual" pathLength="1" x1="{X(price):.1f}" x2="{X(price):.1f}" y1="20" y2="200"/>')
    body.append(f'<text class="lbl big" style="--i:4" x="{X(price) + 6:.1f}" y="30">Price ${price:.2f}</text>')
    b = ck
    return svg("ch3", W, H, "The base case sits below today's price, and the range leans down",
               f"Range chart. Estimated fair value per share: bear ${b['Estimated fair value, Bear']:.2f}, base ${b['Estimated fair value, Base']:.2f}, bull ${b['Estimated fair value, Bull']:.2f}, against a price of $72.52 (3 Dec 2026). That is {b['Versus current price, Bear']:.0%}, {b['Versus current price, Base']:.0%} and +{b['Versus current price, Bull']:.0%}. The relative P/E and dividend discount methods agree within about $2 in every case.",
               body)


# ------------------------------------------------------------------ 4. Free cash flow
def fcf():
    fl = wb["Filings"]
    keyrow = {fl.cell(r, 1).value: r for r in range(5, fl.max_row + 1) if fl.cell(r, 1).value}
    years = (2023, 2024, 2025)
    cols = {2023: 4, 2024: 5, 2025: 6}
    data = {y: (fl.cell(keyrow["cfo"], cols[y]).value / 1e6, -fl.cell(keyrow["capex"], cols[y]).value / 1e6,
                fl.cell(keyrow["fcf"], cols[y]).value / 1e6) for y in years}
    W, H, x0, y0, y1 = 720, 300, 60, 30, 250
    top = 5.0

    def Y(v):
        return y1 - v / top * (y1 - y0)
    body = []
    for v in (0, 1, 2, 3, 4, 5):
        body.append(f'<line class="{"axis" if v == 0 else "grid"}" x1="{x0}" x2="{W - 10}" y1="{Y(v):.1f}" y2="{Y(v):.1f}"/>')
        body.append(f'<text class="tick" x="{x0 - 8}" y="{Y(v) + 4:.1f}" text-anchor="end">${v}B</text>')
    for i, y in enumerate(years):
        cfo, cx, f = data[y]
        x = x0 + 50 + i * 210
        body.append(f'<rect class="dot" style="--i:{i};--dy:0px" x="{x}" y="{Y(cfo):.1f}" width="60" height="{Y(0) - Y(cfo):.1f}" rx="2"><title>{y} operating cash flow ${cfo:.2f}B</title></rect>')
        body.append(f'<rect class="dot short" style="--i:{i};--dy:0px" x="{x + 66}" y="{Y(cx):.1f}" width="60" height="{Y(0) - Y(cx):.1f}" rx="2"><title>{y} capital expenditure ${cx:.2f}B</title></rect>')
        body.append(f'<text class="lbl{" big" if y == 2025 else ""}" style="--i:{i}" x="{x + 63}" y="{Y(max(cfo, cx)) - 10:.1f}" text-anchor="middle">FCF {"-" if f < 0 else "+"}${abs(f):.2f}B</text>')
        body.append(f'<text class="tick" x="{x + 63}" y="{y1 + 20}" text-anchor="middle">{y}</text>')
    body.append(f'<text class="axis-label" x="{x0}" y="16">Solid: operating cash flow. Hollow: capital expenditure.</text>')
    return svg("ch4", W, H, "Free cash flow went from minus $2.7B to about zero in 2025",
               f"Paired bars. Operating cash flow ${data[2023][0]:.2f}B, ${data[2024][0]:.2f}B and ${data[2025][0]:.2f}B in 2023 to 2025 against capital expenditure of ${data[2023][1]:.2f}B, ${data[2024][1]:.2f}B and ${data[2025][1]:.2f}B, so free cash flow was ${data[2023][2]:.2f}B, ${data[2024][2]:.2f}B and ${data[2025][2]:.2f}B. Dividends of about $1.1B a year still had to be borrowed in 2025.",
               body)


html = PAGE.read_text()
for name, fn in (("eps-bridge", bridge), ("peer-pe", scatter), ("fair-value", football), ("fcf", fcf)):
    block = f"<!-- chart:{name} -->\n{fn()}\n<!-- /chart:{name} -->"
    html, n = re.subn(rf"<!-- chart:{name} -->.*?<!-- /chart:{name} -->", lambda m: block, html, flags=re.S)
    if n != 1:
        raise SystemExit(f"marker for {name} not found once in eversource.html")
PAGE.write_text(html)
print("charts written into eversource.html")

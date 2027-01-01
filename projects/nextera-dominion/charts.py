"""Inline SVG charts for the NextEra and Dominion page, in the site's chart style. Shared parts come from the oil charts.
Every number drawn goes through Doc.n() or Doc.s(), so the number trace covers the charts too."""
import importlib.util, os

_s = importlib.util.spec_from_file_location("oil_charts", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "oil-majors", "charts.py"))
O = importlib.util.module_from_spec(_s)
_s.loader.exec_module(O)
esc, _t, _axis_x = O.esc, O._t, O._axis_x
W = 440   # narrow on purpose: the charts stay whole and readable on a phone


def svg_open(h, cid, title, desc):
    return O.svg_open(h, cid, title, desc).replace('class="chart"', 'class="chart fit md-fig"').replace(f'viewBox="0 0 {O.W} ', f'viewBox="0 0 {W} ')


def by_year(d, cid, title, desc, years, before, after, lo=-0.06, hi=0.04):
    """Change in EPS by year: left bar before the bill credits, right bar after."""
    L, R, T, B = 46, 436, 46, 270
    Y = lambda v: B - (v - lo) / (hi - lo) * (B - T)  # noqa: E731
    s = svg_open(300, cid, title, desc)
    for x, cls, lab in ((L, "", "Left: before credits"), (L + 200, " big", "Right: after credits")):
        s += f'<rect class="dot{cls}" style="--i:0;--dy:0px" x="{x}" y="5" width="12" height="12" rx="2"/>' + _t(x + 18, 16, lab)
    v = lo
    while v <= hi + 1e-9:
        z = abs(v) < 1e-9
        s += f'<line class="{"axis" if z else "grid"}" x1="{L}" x2="{R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}"/>\n' + _t(L - 8, Y(v) + 4, d.s("0%" if z else f"{v:+.0%}", "axis"), anchor="end")
        v += 0.02
    slot = (R - L) / len(years)
    for i, y in enumerate(years):
        x0 = L + i * slot + slot / 2
        for j, (val, cls) in enumerate(((before[y], ""), (after[y], " big"))):
            x, h = x0 - 54 + j * 56, abs(Y(val) - Y(0))
            s += f'<rect class="dot{cls}" style="--i:{i * 2 + j};--dy:{h if val > 0 else 0:.0f}px" x="{x:.1f}" y="{Y(max(val, 0)):.1f}" width="52" height="{h:.1f}" rx="2"><title>{y} {"after" if j else "before"} bill credits</title></rect>\n'
            s += _t(x + 26, Y(val) + (17 if val < 0 else -7), d.n(val, "spct"), "lbl" + cls, "middle", i * 2 + j)
        s += _t(x0, B + 24, str(y), anchor="middle")
    return s + "</svg>"


def ladder(d, cid, title, desc, rows, lo=12, hi=22):
    """rows: [(label, P/E, class)]: the axis is cut, so dots on a line are used, each under its own label."""
    L, R, T = 16, 420, 4
    B = T + len(rows) * 54
    X = lambda v: L + (v - lo) / (hi - lo) * (R - L)  # noqa: E731
    s = svg_open(B + 52, cid, title, desc) + _axis_x(d, X, lo, hi, 2, T, B, lambda v: f"{v:.0f}x")
    for i, (lab, v, cls) in enumerate(rows):
        y = T + 38 + i * 54
        s += _t(L, y - 18, esc(lab), "lbl halo") + f'<line class="grid" x1="{L}" x2="{X(v):.1f}" y1="{y}" y2="{y}"/>\n'
        s += f'<circle class="dot {cls}" style="--i:{i};--dy:0px" cx="{X(v):.1f}" cy="{y}" r="8"><title>{esc(lab)}</title></circle>\n' + _t(X(v) + 14, y + 5, d.n(v, "x1"), "lbl halo " + cls, "start", i)
    return s + _t((L + R) / 2, B + 42, "Share price / 2028 earnings per share", anchor="middle") + "</svg>"


def split(d, cid, title, desc, rows, lo=-12, hi=12):
    """rows: [(label, $ millions)]: who gains and who pays."""
    L, R, T = 28, 412, 4
    B = T + len(rows) * 60
    X = lambda v: L + (v - lo) / (hi - lo) * (R - L)  # noqa: E731
    s = svg_open(B + 30, cid, title, desc)
    for v in range(lo, hi + 1, 6):
        s += f'<line class="{"axis" if v == 0 else "grid"}" x1="{X(v):.1f}" x2="{X(v):.1f}" y1="{T}" y2="{B}"/>\n' + _t(X(v), B + 20, d.s("$0" if v == 0 else f"{'-' if v < 0 else '+'}${abs(v)}bn", "axis"), anchor="middle")
    for i, (lab, m) in enumerate(rows):
        y, v = T + 24 + i * 60, m / 1000
        a, b = sorted((X(0), X(v)))
        s += _t(L, y - 7, esc(lab), "lbl halo") + f'<rect class="dot{"" if v < 0 else " big"}" style="--i:{i};--dy:0px" x="{a:.1f}" y="{y}" width="{b - a:.1f}" height="26" rx="2"><title>{esc(lab)}</title></rect>\n'
        txt = ("-" if v < 0 else "+") + d.n(abs(m), "bn")
        s += _t(X(0) + (8 if v < 0 else -8), y + 18, txt, "lbl big", "start" if v < 0 else "end", i)
    return s + "</svg>"

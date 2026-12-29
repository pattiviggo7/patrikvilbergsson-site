"""Inline SVG charts for the Visa and Mastercard page, in the site's chart style. Shared parts come from the oil charts.
Every number drawn goes through Doc.n() or Doc.s(), so the number trace covers the charts too."""
import importlib.util, os

_s = importlib.util.spec_from_file_location("oil_charts", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "oil-majors", "charts.py"))
O = importlib.util.module_from_spec(_s)
_s.loader.exec_module(O)
esc, svg_open, _t, _axis_x = O.esc, O.svg_open, O._t, O._axis_x


def needs(d, cid, title, desc, rows):
    """rows: [(company, base case growth, last five years, needed)] on one growth axis."""
    L, R, T, lo, hi = 130, 690, 46, 0.09, 0.17
    B = T + len(rows) * 66
    X = lambda v: L + (v - lo) / (hi - lo) * (R - L)  # noqa: E731
    s = svg_open(B + 28, cid, title, desc)
    s += (f'<rect class="dot" style="--i:0;--dy:0px" x="{L}" y="6" width="12" height="12" rx="2"/>' + _t(L + 20, 16, "Base case, from guidance") +
          f'<circle class="dot big" style="--i:0;--dy:0px" cx="{L + 210}" cy="12" r="7"/>' + _t(L + 224, 16, "Needed by the price") +
          f'<circle class="dot short" style="--i:0;--dy:0px" cx="{L + 380}" cy="12" r="6"/>' + _t(L + 394, 16, "Last five years"))
    s += _axis_x(d, X, lo, hi, 0.01, T - 10, B, lambda v: f"{v:.0%}")
    for i, (nm, g, five, need) in enumerate(rows):
        y = T + 32 + i * 66
        s += _t(L - 14, y + 5, esc(nm), "lbl", "end") + f'<line class="line actual" pathLength="1" x1="{X(g):.1f}" x2="{X(need):.1f}" y1="{y}" y2="{y}"/>\n'
        s += f'<rect class="dot" style="--i:{i};--dy:0px" x="{X(g) - 7:.1f}" y="{y - 7}" width="14" height="14" rx="2"><title>{esc(nm)}: base case</title></rect>\n' + _t(X(g), y - 15, d.n(g, "pct0"), "lbl", "middle", i)
        s += f'<circle class="dot short" style="--i:{i};--dy:0px" cx="{X(five):.1f}" cy="{y}" r="6"><title>{esc(nm)}: last five years</title></circle>\n' + _t(X(five), y - 15, d.n(five, "pct"), "lbl", "middle", i)
        s += f'<circle class="dot big" style="--i:{i};--dy:0px" cx="{X(need):.1f}" cy="{y}" r="8"><title>{esc(nm)}: needed</title></circle>\n' + _t(X(need), y - 15, d.n(need, "pct"), "lbl big", "middle", i)
    return s + "</svg>"


def lead_bars(d, cid, title, desc, hist, need, lo=-1, hi=5):
    """Mastercard's growth lead at each quarter end as bars, the lead its price needs as a line."""
    L, R, T, B = 46, 604, 26, 282
    Y = lambda v: B - (v - lo) / (hi - lo) * (B - T)  # noqa: E731
    slot = (R - L) / len(hist)
    s = svg_open(320, cid, title, desc) + _t(L, 12, "Points of growth a year", "axis-label")
    for v in range(lo, hi + 1):
        s += f'<line class="{"axis" if v == 0 else "grid"}" x1="{L}" x2="{R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}"/>\n' + _t(L - 8, Y(v) + 4, d.s(f"{v:+d}" if v else "0", "axis"), anchor="end")
    for i, h in enumerate(hist):
        v, x, last = h["lead"] * 100, L + i * slot + slot * 0.14, i == len(hist) - 1
        top, ht = Y(max(v, 0)), max(1.5, abs(Y(v) - Y(0)))
        s += f'<rect class="dot{" big" if v / 100 > need else ""}" style="--i:{i};--dy:{ht:.0f}px" x="{x:.1f}" y="{top:.1f}" width="{slot * 0.72:.1f}" height="{ht:.1f}" rx="1.5"><title>{h["end"]}: {d.n(h["lead"], "pp")}</title></rect>\n'
        if h["end"][5:7] == "09":
            s += _t(x + slot * 0.36, B + 20, f"Sep {h['end'][2:4]}", anchor="middle")
        if last or v == max(q["lead"] * 100 for q in hist):
            s += _t(x + slot * 0.36, Y(0) + 16 if last else top - 7, d.n(v, "d1"), "lbl big", "middle", i)
    s += f'<line class="line naive" pathLength="1" x1="{L}" x2="{R}" y1="{Y(need * 100):.1f}" y2="{Y(need * 100):.1f}"/>\n'
    return s + _t(R + 8, Y(need * 100) - 2, "Price needs", "tick", "start") + _t(R + 8, Y(need * 100) + 14, d.n(need * 100, "d1"), "lbl big", "start", 8) + "</svg>"


def tests(d, cid, title, desc, rows, split, marks):
    """rows: [(test, lead)]; the first `split` change something both companies share. marks: [(label, value, class)]."""
    L, R, T, lo, hi = 254, 690, 44, -0.5, 2.0
    B = T + len(rows) * 28 + 24
    X = lambda v: L + (v * 100 - lo) / (hi - lo) * (R - L)  # noqa: E731
    s = svg_open(B + 44, cid, title, desc)
    v = lo
    while v <= hi + 1e-9:
        s += f'<line class="{"axis" if abs(v) < 1e-9 else "grid"}" x1="{X(v / 100):.1f}" x2="{X(v / 100):.1f}" y1="{T - 6}" y2="{B}"/>\n' + _t(X(v / 100), B + 18, d.s(f"{v:.1f}", "axis"), anchor="middle")
        v += 0.5
    s += _t(X(0.0075), B + 38, "Lead Mastercard's price needs, points of growth a year", anchor="middle")
    for lab, val, cls in marks:
        s += f'<line class="line {cls}" pathLength="1" x1="{X(val):.1f}" x2="{X(val):.1f}" y1="{T - 6}" y2="{B}"/>\n' + _t(X(val), T - 28, lab, "tick", "middle") + _t(X(val), T - 12, d.n(val * 100, "d1"), "lbl", "middle")
    for i, (lab, val) in enumerate(rows):
        y = T + 14 + i * 28 + (18 if i >= split else 0)
        s += _t(L - 12, y + 4, esc(lab), anchor="end") + f'<circle class="dot{" big" if i < split else " short"}" style="--i:{i};--dy:0px" cx="{X(val):.1f}" cy="{y}" r="7"><title>{esc(lab)}: {d.n(val, "pp")}</title></circle>\n'
    y = T + split * 28 + 9
    return s + f'<line class="grid" x1="0" x2="{R}" y1="{y}" y2="{y}"/>\n</svg>'

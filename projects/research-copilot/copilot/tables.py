"""Read financial tables: clean the grid, find the period of each column, parse the numbers.

SEC tables split one number over several cells ("$", "1,981", ")"), and put the period in two
header rows ("Three Months Ended September 30," over "2026  2025"). This module turns that into
rows of (label, value per period) so a figure can be cited by table, row and column.
"""
from __future__ import annotations

import re
from datetime import date

MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                         "september", "october", "november", "december"], start=1)}
MONTHS.update({k[:3]: v for k, v in list(MONTHS.items())})
DASHES = {"—", "–", "-", "−", "— ", "nm", "n/a", "*"}
NUM_RE = re.compile(r"^\(?-?\$?\s*\(?\d[\d,]*(\.\d+)?\)?\s*%?\)?$")
DUR_WORDS = {"three": 3, "six": 6, "nine": 9, "twelve": 12, "3": 3, "6": 6, "9": 9, "12": 12}


def has_number(s: str) -> bool:
    return bool(re.search(r"\d", s or ""))


def parse_number(s: str):
    """'1,981' -> (1981.0, False); '(12)' -> (-12.0, False); '26 %' -> (26.0, True); '—' -> (0.0, False)."""
    if s is None:
        return None
    t = s.strip().replace("\xa0", " ").replace("$", "").replace(" ", "")
    if t in DASHES or t in ("—", "–"):
        return (0.0, False)
    if not t or not NUM_RE.match(t.replace(" ", "")):
        return None
    pct = t.endswith("%") or t.endswith("%)")
    neg = t.startswith("(") or t.startswith("-") or t.startswith("−")
    digits = re.sub(r"[^\d.]", "", t)
    if not digits or digits == ".":
        return None
    v = float(digits)
    return (-v if neg else v, pct)


def is_year(s: str) -> bool:
    return bool(re.fullmatch(r"(19|20)\d\d", (s or "").strip()))


# --------------------------------------------------------------------------- grids

def clean_row(cells):
    """Merge '$', ')' and '%' fragments into their numbers. Returns (cells, index map)."""
    out, idx = [], []
    for i, c in enumerate(cells):
        c = re.sub(r"\s+", " ", (c or "")).strip()
        if not c or c in ("$", "€", "£"):
            continue
        if c in (")", "%", ")%", "%)", "pts", "bps") and out:
            out[-1] = out[-1] + c
            continue
        out.append(c)
        idx.append(i)
    return out, idx


def clean_grid(grid):
    rows = []
    for r in grid:
        cr, _ = clean_row(r)
        if cr:
            rows.append(cr)
    return rows


def html_table_grid(table):
    """Grid of cleaned cell text for an HTML table, plus where each inline XBRL fact sits."""
    grid, facts = [], {}
    for tr in table.find_all("tr"):
        tds = tr.find_all(["td", "th"], recursive=False) or tr.find_all(["td", "th"])
        texts = [td.get_text(" ", strip=True) for td in tds]
        cleaned, idx = clean_row(texts)
        if not cleaned:
            continue
        ri = len(grid)
        for ci, orig in enumerate(idx):
            for ix in tds[orig].find_all("ix:nonfraction"):
                if ix.get("id"):
                    facts[ix.get("id")] = (ri, ci)
        grid.append(cleaned)
    return grid, facts


def detect_unit(text: str) -> float:
    t = (text or "").lower()
    if re.search(r"in\s+(?:us\s*)?\$?\s*billions", t):
        return 1e9
    if re.search(r"in\s+(?:us\s*)?\$?\s*millions|\(\$?\s*millions\)|\$\s*in\s*millions|dollars in millions", t):
        return 1e6
    if re.search(r"in\s+(?:us\s*)?\$?\s*thousands|\(\$?\s*000s?\)|\$\s*in\s*thousands|dollars in thousands", t):
        return 1e3
    return 1.0


# --------------------------------------------------------------------------- periods

def _month_day(s: str):
    m = re.search(r"([A-Za-z]{3,9})\.?\s+(\d{1,2})", s or "")
    if m and m.group(1).lower() in MONTHS:
        return MONTHS[m.group(1).lower()], int(m.group(2))
    return None


def _iso(y, md):
    return date(int(y), md[0], md[1]).isoformat()


def parse_periods(grid, context: str = ""):
    """Return one {'end': 'YYYY-MM-DD', 'months': n} per value column, or None if unclear.

    months is 0 for a point in time (balance sheet)."""
    header, first_data = [], None
    for i, row in enumerate(grid):
        label_is_text = row and not parse_number(row[0]) and not is_year(row[0])
        nums = [c for c in row[1:] if parse_number(c) is not None and not is_year(c)]
        if label_is_text and nums:
            first_data = i
            break
        header.append(row)
    if first_data is None or not header:
        return _from_context(grid, context)
    htext = " ".join(" ".join(r) for r in header)

    # quarter labels such as Q3 2026, Q3'26, 3Q26
    qs = re.findall(r"\b(?:Q([1-4])\s*['’]?\s*((?:20)?\d\d)|([1-4])Q\s*((?:20)?\d\d))\b", htext)
    if len(qs) >= 2:
        out = []
        for a, b, c, d in qs:
            q, y = (a, b) if a else (c, d)
            y = int(y) + (2000 if len(y) == 2 else 0)
            end = [(3, 31), (6, 30), (9, 30), (12, 31)][int(q) - 1]
            out.append({"end": _iso(y, end), "months": 3})
        return out

    durs = []
    for m in re.finditer(r"(three|six|nine|twelve|3|6|9|12)[\s-]+months?\s+ended\s*([A-Za-z]+\.?\s+\d{1,2})?,?\s*((?:19|20)\d\d)?",
                         htext, re.I):
        durs.append((DUR_WORDS[m.group(1).lower()], _month_day(m.group(2) or ""), m.group(3)))
    for m in re.finditer(r"(?:fiscal\s+)?(?:years?|fy)\s+ended\s*([A-Za-z]+\.?\s+\d{1,2})?,?\s*((?:19|20)\d\d)?", htext, re.I):
        durs.append((12, _month_day(m.group(1) or ""), m.group(2)))
    for m in re.finditer(r"quarters?\s+ended\s*([A-Za-z]+\.?\s+\d{1,2})?,?\s*((?:19|20)\d\d)?", htext, re.I):
        durs.append((3, _month_day(m.group(1) or ""), m.group(2)))
    years = [c.strip() for r in header for c in r if is_year(c)]

    if durs and all(d[2] for d in durs) and not years:
        return [{"end": _iso(d[2], d[1] or (12, 31)), "months": d[0]} for d in durs]
    if durs and years and len(years) % len(durs) == 0:
        k = len(years) // len(durs)
        out = []
        for di, d in enumerate(durs):
            md = d[1] or _month_day(context) or (12, 31)
            for y in years[di * k:(di + 1) * k]:
                out.append({"end": _iso(y, md), "months": d[0]})
        return out
    if years and not durs:
        md = _month_day(htext)
        ctx_d = _context_duration(context)
        if md and re.search(r"\bas of\b|^\s*[A-Za-z]+ \d{1,2},", htext, re.I) or (md and not ctx_d):
            return [{"end": _iso(y, md), "months": 0} for y in years]
        if ctx_d:
            return [{"end": _iso(y, ctx_d[1] or md or (12, 31)), "months": ctx_d[0]} for y in years]
        if md:
            return [{"end": _iso(y, md), "months": 0} for y in years]
    # full dates in header, e.g. "September 30, 2026  December 31, 2025"
    dates = re.findall(r"([A-Za-z]{3,9}\.?\s+\d{1,2}),\s*((?:19|20)\d\d)", htext)
    if dates and not durs:
        out = []
        for md_s, y in dates:
            md = _month_day(md_s)
            if md:
                out.append({"end": _iso(y, md), "months": 0})
        return out or None
    return None


def _context_duration(context: str):
    m = re.search(r"(three|six|nine|twelve)\s+months\s+ended\s*([A-Za-z]+\s+\d{1,2})?", context or "", re.I)
    if m:
        return DUR_WORDS[m.group(1).lower()], _month_day(m.group(2) or "")
    m = re.search(r"(?:fiscal\s+)?years?\s+ended\s*([A-Za-z]+\s+\d{1,2})?", context or "", re.I)
    if m:
        return 12, _month_day(m.group(1) or "")
    return None


def _from_context(grid, context):
    return None


def row_values(row, n_periods):
    """(label, [(value, is_pct, cell_index), ...]) using the last n_periods numeric cells."""
    if not row or parse_number(row[0]) is not None:
        return None, []
    label = re.sub(r"\s*\(\d\)\s*$", "", row[0]).strip()  # drop footnote markers like "(1)"
    vals = []
    for ci, c in enumerate(row[1:], start=1):
        p = parse_number(c)
        if p is not None and not is_year(c):
            vals.append((p[0], p[1], ci))
    if n_periods and len(vals) > n_periods:
        # extra columns are usually "change" columns at the end, often in percent
        plain = [v for v in vals if not v[1]]
        vals = (plain if len(plain) >= n_periods else vals)[:n_periods]
    elif n_periods and len(vals) == n_periods:
        pass
    elif n_periods:
        return label, []
    return label, vals

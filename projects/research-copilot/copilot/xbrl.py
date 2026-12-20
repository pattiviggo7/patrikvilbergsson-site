"""Inline XBRL: the most exact source a filing has.

Every number in a 10-K or 10-Q table is tagged with a concept (us-gaap:Revenues), a period
context and a scale. Reading the tags gives values with no table guessing, and each tag has an
element id, so the citation can point at the exact cell in the original filing.
Only facts without dimensions are kept (company totals, not segment or product splits).
"""
from __future__ import annotations

from datetime import date


def _months(start: str, end: str) -> int:
    s, e = date.fromisoformat(start), date.fromisoformat(end)
    days = (e - s).days + 1
    return max(1, round(days / 30.44))


def contexts(soup):
    out = {}
    for c in soup.find_all("xbrli:context"):
        if c.find("xbrli:segment") is not None or c.find("xbrli:scenario") is not None:
            continue
        inst = c.find("xbrli:instant")
        if inst is not None:
            out[c.get("id")] = {"start": None, "end": inst.get_text(strip=True), "months": 0}
            continue
        s, e = c.find("xbrli:startdate"), c.find("xbrli:enddate")
        if s is not None and e is not None:
            s, e = s.get_text(strip=True), e.get_text(strip=True)
            out[c.get("id")] = {"start": s, "end": e, "months": _months(s, e)}
    return out


def extract_facts(soup, fact_cells=None):
    fact_cells = fact_cells or {}
    ctx = contexts(soup)
    facts, seen = [], set()
    for f in soup.find_all("ix:nonfraction"):
        c = ctx.get(f.get("contextref"))
        if c is None:
            continue
        raw = f.get_text("", strip=True)
        fmt = (f.get("format") or "").lower()
        try:
            if "zero" in fmt or raw in ("—", "-", "–", ""):
                v = 0.0
            else:
                v = float(raw.replace(",", "").replace(" ", ""))
        except ValueError:
            continue
        v *= 10 ** int(f.get("scale") or 0)
        if f.get("sign") == "-":
            v = -v
        key = (f.get("name"), f.get("contextref"), v)
        fid = f.get("id")
        if key in seen and fid not in fact_cells:
            continue
        seen.add(key)
        facts.append({
            "id": fid, "concept": f.get("name"), "value": v, "unit": f.get("unitref") or "",
            "start": c["start"], "end": c["end"], "months": c["months"],
            "decimals": f.get("decimals"), "cell": fact_cells.get(fid),
        })
    return facts

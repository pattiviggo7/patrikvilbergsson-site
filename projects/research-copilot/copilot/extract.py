"""Financial extraction: every figure with the exact cell it came from.

Two independent readers fill the figures table:
* inline XBRL tags (10-K, 10-Q), exact concept, period and scale
* table parsing (earnings releases, PDFs, and the same 10-K / 10-Q tables as a cross check)
When both readers find the same metric and period, metrics.py counts the agreement.
"""
from __future__ import annotations

import json
import re

from . import metrics as M
from . import tables as T

UNIT_MAP = {"usd": "USD", "shares": "shares", "usdpershare": "USD/share", "usd/share": "USD/share", "pure": "pct"}


def unit_of(ref: str) -> str:
    """unitRef is a filer chosen id ("usd", "U_USD", "iso4217_USD", "usdPerShare", "U_iso4217USD_xbrlishares")."""
    u = re.sub(r"[^a-z]", "", (ref or "").lower().replace("iso4217", "").replace("xbrli", ""))
    u = re.sub(r"^(unit|u)(?=usd|shares|pure)", "", u)
    if u in ("usd", "usdollars"):
        return "USD"
    if u.startswith("usd") and ("share" in u or u.endswith("shr")):
        return "USD/share"
    if u in ("shares", "share", "shr"):
        return "shares"
    if u == "pure":
        return "pct"
    return UNIT_MAP.get((ref or "").lower(), ref)


def from_xbrl(doc, doc_id, order_to_id):
    c2m = M.concept_to_metric()
    rows_by_order = {p.order: p for p in doc.passages}
    out = []
    for f in doc.ixbrl:
        local = f["concept"].split(":")[-1]
        metric, rank = c2m.get(local, (None, 9))
        cell = f.get("cell")
        label, pid, ri, ci = local, None, None, None
        if cell:
            p = rows_by_order.get(cell[0])
            pid = order_to_id.get(cell[0])
            ri, ci = cell[1], cell[2]
            if p and p.rows and ri < len(p.rows):
                label = p.rows[ri][0]
        if metric is None and cell is None:
            continue  # untagged-in-table text facts that map to no metric: skip to keep the DB small
        out.append({"doc_id": doc_id, "passage_id": pid, "method": "xbrl", "concept": local, "concept_rank": rank,
                    "metric": metric, "label": label, "period_start": f["start"], "period_end": f["end"],
                    "months": f["months"], "value": f["value"], "unit": unit_of(f["unit"]),
                    "row_idx": ri, "col_idx": ci, "anchor": f["id"]})
    return out


def from_tables(doc, doc_id, order_to_id, keep_all=None):
    """Parse every table with readable column periods. keep_all: keep unmatched rows too."""
    keep_all = doc.kind in ("earnings_release", "presentation", "other") if keep_all is None else keep_all
    out = []
    for p in doc.passages:
        if p.kind != "table" or not p.periods:
            continue
        n = len(p.periods)
        for ri, row in enumerate(p.rows):
            label, vals = T.row_values(row, n)
            if not label or not vals:
                continue
            metric = M.label_to_metric(label)
            if metric == "eps_diluted" and "per share" not in (p.text[:300].lower() + label.lower()):
                metric = None  # "Diluted" alone is only EPS inside a per share block
            if metric and M.METRICS[metric][3] == "point" and any(pp["months"] for pp in p.periods):
                metric = None  # a balance in a flow table (cash at end of period) is not the balance sheet figure
            if metric is None and not keep_all:
                continue
            for (v, pct, ci), per in zip(vals, p.periods):
                unit = "pct" if pct else ("USD/share" if metric == "eps_diluted" else "USD")
                value = v if pct or metric == "eps_diluted" else v * (p.unit or 1)
                if metric in ("capex", "cap_software"):
                    value = abs(value)  # outflows: stored positive, as XBRL tags them
                out.append({"doc_id": doc_id, "passage_id": order_to_id.get(p.order), "method": "table", "concept": "",
                            "concept_rank": 5, "metric": metric if not pct else None, "label": label,
                            "period_start": None, "period_end": per["end"], "months": per["months"], "value": value,
                            "unit": unit, "row_idx": ri, "col_idx": ci, "anchor": None})
    return out

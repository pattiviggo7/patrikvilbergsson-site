"""Test one statement typed on the page against a workspace's reported figures.

The page sends the sentence, the quarter it refers to and the metric series it already holds (the
same numbers it shows, each with its figure ids). The checker is the one that tests every statement in
the filings (claims.claims_in_sentence and claims.check), so a typed sentence gets the same verdict a
sentence in a release would. Nothing is stored.
"""
from __future__ import annotations

import json
import re

import pandas as pd

from . import claims as C
from .metrics import ALL_LABELS

DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SEQ = re.compile(r"\b(last|prior|previous|preceding) quarter\b|sequential|quarter[- ]over[- ]quarter", re.I)


def frame(metrics: list[dict]) -> pd.DataFrame:
    rows = []
    for m in metrics[:4000]:
        try:
            if m.get("mo") not in (3, 12) or not DATE.match(str(m.get("end"))) or m.get("v") is None:
                continue
            rows.append({"metric": str(m["k"])[:40], "period_end": m["end"], "months": int(m["mo"]), "value": float(m["v"]),
                         "unit": str(m.get("u") or "")[:12], "method": str(m.get("how") or "reported")[:12],
                         "figure_ids": ",".join(str(int(i)) for i in (m.get("ids") or [])[:8])})
        except (TypeError, ValueError, KeyError):
            continue
    return pd.DataFrame(rows, columns=["metric", "period_end", "months", "value", "unit", "method", "figure_ids"])


def test(statement: str, period_end: str, metrics: list[dict], fy: int = 12) -> dict:
    statement = re.sub(r"\s+", " ", statement or "").strip()[:400]
    if not statement:
        return {"results": [], "note": "Type a sentence management said."}
    if not DATE.match(period_end or ""):
        return {"results": [], "note": "Pick a quarter."}
    met = frame(metrics)
    found = C.claims_in_sentence(statement)
    if not found:
        return {"results": [], "note": "No metric with a direction or a figure in that sentence. Try for example "
                                         "\u201cOperating margin improved\u201d or \u201cRevenue was $1.9 billion\u201d."}
    out = []
    for c in found[:4]:
        c.update({"months": 3, "period_end": period_end, "quote": statement})
        if SEQ.search(statement):
            c["sequential"] = True  # "than last quarter": compare with the prior quarter, not a year earlier
        r = C.check(c, met, period_end, None, int(fy or 12))
        ev = [{"label": e.get("label"), "p": e.get("period"), "v": e.get("value"), "u": e.get("unit"),
               "cp": e.get("compare_period"), "cv": e.get("compare_value"),
               "ids": [int(x) for x in str(e.get("figure_ids") or "").split(",") if x.strip().isdigit()]}
              for e in json.loads(r.get("evidence_json") or "[]")[:3]]
        out.append({"metric": ALL_LABELS.get(c["metric"], c["metric"]), "verdict": r["verdict"], "why": r["explanation"], "ev": ev})
    return {"results": out}

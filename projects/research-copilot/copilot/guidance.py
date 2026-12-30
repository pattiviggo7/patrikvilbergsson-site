"""Guidance tracker: what management said it expects, how that changed, and what happened.

Rules read the standard outlook wording ("For the full year ending December 31, 2026, Toast
expects to report: Adjusted EBITDA in the range of $840 million to $850 million (up from ...)").
The LLM reader (llm.py) adds guidance phrased in looser language, for example in a call
transcript, and its output is only kept when the quoted text and both numbers are in the source.
"""
from __future__ import annotations

import json
import re
from datetime import date

import pandas as pd

from .metrics import period_label

ORD = {"first": 1, "second": 2, "third": 3, "fourth": 4}
MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                         "september", "october", "november", "december"], start=1)}
TARGET_Q = re.compile(r"for the (first|second|third|fourth) (?:fiscal )?quarter (?:of \d{4} )?(?:ending|ended|ends)\s+([A-Z][a-z]+ \d{1,2}, \d{4})", re.I)
TARGET_Y = re.compile(r"for the (?:full|fiscal|full fiscal) year(?: \d{4})? (?:ending|ended|ends)\s+([A-Z][a-z]+ \d{1,2}, \d{4})", re.I)
TARGET_SHORT = re.compile(r"\b(?:for )?(Q[1-4]|full[- ]year|fiscal year|FY)\s*['’]?((?:20)?\d\d)\b", re.I)
SCALE = {"thousand": 1e3, "million": 1e6, "billion": 1e9, "m": 1e6, "bn": 1e9, "b": 1e9}
NUM = r"\$\s?([\d,]+(?:\.\d+)?)\s*(million|billion|thousand|bn|m|b)?"
RANGE = re.compile(r"(?:in the range of|between|of|at|to be)\s+" + NUM + r"\s*(?:to|and|-|–)\s*" + NUM, re.I)
POINT = re.compile(r"(?:approximately|about|of|to be)\s+" + NUM, re.I)
# "Revenue is expected to be $78.0 billion, plus or minus 2%": a midpoint and a band, read as a range
PLUSMINUS = re.compile(r"(?:to be|of|approximately|about)\s+" + NUM + r",?\s*plus or minus\s+(\d+(?:\.\d+)?)\s?%", re.I)
# "outlook for the first quarter of fiscal 2027 is as follows": a target without a date
TARGET_QF = re.compile(r"\bfor the (first|second|third|fourth) quarter of fiscal (?:year )?((?:19|20)\d\d)\b", re.I)
PRIOR = re.compile(r"(?:up|down|raised|lowered|increased|decreased) from\s+" + NUM + r"\s*(?:to|and|-|–)\s*" + NUM, re.I)


def _date(s):
    m = re.match(r"([A-Za-z]+) (\d{1,2}), (\d{4})", s)
    return date(int(m.group(3)), MONTHS[m.group(1).lower()], int(m.group(2))).isoformat()


def _amt(num, unit, fallback_unit=None):
    v = float(num.replace(",", ""))
    u = (unit or fallback_unit or "").lower()
    return v * SCALE.get(u, 1)


def norm_label(s: str) -> str:
    """Comparable key for a metric name: 'Non-GAAP X and Non-GAAP Y (Non-GAAP)' == 'Non-GAAP X and Y'."""
    s = re.sub(r"[^a-z0-9 ]", " ", (s or "").lower())
    nongaap = bool(re.search(r"\bnon gaap\b|\badjusted\b", s))
    s = re.sub(r"\bnon gaap\b", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"^(?:total )?revenues?$", "revenue", s)  # "Total revenues" in the statements, "Revenue" in the guide
    return ("non-gaap " if nongaap and not s.startswith("adjusted") else "") + s


HEAD_Q = re.compile(r"^(?:for the )?(first|second|third|fourth) (?:fiscal )?quarter(?: of)?(?: fiscal)? ((?:19|20)\d\d)(?: outlook| guidance)?\s*:?$", re.I)
HEAD_Y = re.compile(r"^(?:for the )?(?:full|fiscal|full fiscal) year(?: of)?(?: fiscal)? ((?:19|20)\d\d)(?: outlook| guidance)?\s*:?$|^fiscal ((?:19|20)\d\d)(?: outlook| guidance)?\s*:?$", re.I)
# guidance tables: a header such as "Q1 FY27 Guidance" or "Full Year FY27 Guidance", then "Revenue | $11.03 - $11.08 billion"
TABLE_HEAD = re.compile(r"\b(?:(Q[1-4])|(full[- ]year|fiscal year))\s*(?:FY\s?)?'?((?:20)?\d\d)\b.*\b(guidance|outlook)\b|"
                        r"\b(guidance|outlook)\b.*\b(?:(Q[1-4])|(full[- ]year|fiscal year))\s*(?:FY\s?)?'?((?:20)?\d\d)\b", re.I)
CELL_RANGE = re.compile(r"^\$\s?([\d,]+(?:\.\d+)?)\s*(million|billion|m|b|bn)?\s*(?:-|–|to)\s*\$?\s?([\d,]+(?:\.\d+)?)\s*(million|billion|m|b|bn)?$", re.I)
HEAD_S = re.compile(r"^(Q[1-4]|FY)\s?'?((?:19|20)?\d\d)(?: guidance| outlook)?\s*:?$", re.I)


def _fiscal_end(q: int | None, y: int, fy_end_month: int):
    """Month end of fiscal quarter q (None for the full year) of fiscal year y."""
    import calendar
    if q is None:
        return date(y, fy_end_month, calendar.monthrange(y, fy_end_month)[1]).isoformat(), 12
    end_m = (fy_end_month + 3 * q - 1) % 12 + 1
    yy = y if end_m <= fy_end_month else y - 1
    return date(yy, end_m, calendar.monthrange(yy, end_m)[1]).isoformat(), 3


def _heading_target(t: str, fy_end_month: int):
    """Short outlook headings such as "Second Quarter 2026:", "Full Year 2026:" or "Q4 FY26"."""
    if len(t) > 40:
        return None
    m = HEAD_Q.match(t)
    if m:
        return _fiscal_end(ORD[m.group(1).lower()], int(m.group(2)), fy_end_month)
    m = HEAD_Y.match(t)
    if m:
        return _fiscal_end(None, int(m.group(1) or m.group(2)), fy_end_month)
    m = HEAD_S.match(t)
    if m:
        y = int(m.group(2)) if len(m.group(2)) == 4 else 2000 + int(m.group(2))
        return _fiscal_end(None if m.group(1).upper() == "FY" else int(m.group(1)[1]), y, fy_end_month)
    return None


def parse_doc(passages: pd.DataFrame, fy_end_month=12):
    """passages: rows of one document (id, kind, text, section). Returns guidance rows."""
    out, target, since, outlook_at = [], None, 0, -99
    for i, p in enumerate(passages.itertuples()):
        if p.kind == "table":
            out.extend(_table_guidance(p, fy_end_month))
            continue
        if p.kind != "text":
            continue
        t = p.text.strip(" •·◦▪-")
        mq, my = TARGET_Q.search(t), TARGET_Y.search(t)
        mf = TARGET_QF.search(t) if not (mq or my) else None
        expect = re.search(r"\b(expects?|expected|anticipates?|outlook|guidance|forecasts?|projects?)\b", t, re.I)
        if expect and re.search(r"\b(outlook|guidance)\b", t, re.I):
            outlook_at = i
        head = _heading_target(t, fy_end_month) if i - outlook_at <= 12 else None
        if (mq or my) and expect:
            target = (_date(mq.group(2)), 3) if mq else (_date(my.group(1)), 12)
            since = 0
        elif mf and expect and re.search(r"\b(outlook|guidance)\b", t, re.I) and len(t) < 200:
            target, since = _fiscal_end(ORD[mf.group(1).lower()], int(mf.group(2)), fy_end_month), 0
            continue
        elif head:
            target, since = head, 0
            continue
        since += 1
        if target is None or since > 8:
            target = None
            continue
        if re.match(r"^(the outlook provided|forward-looking statements)", t, re.I):
            target = None
            continue
        if re.match(r"^a reconciliation", t, re.I):
            continue  # a footnote that can sit between outlook bullets
        m = RANGE.search(t)
        pm = PLUSMINUS.search(t) if not m else None
        if pm and not re.search(r"margin|basis points|tax rate|per (?:common |diluted |basic )?share", t[:pm.start()], re.I):
            metric = re.sub(r"\s+(?:is|are)\s+(?:expected|projected|forecast|anticipated)\b.*$", "", t[:pm.start()], flags=re.I).strip(" :,-–•·")
            if metric and len(metric) <= 60 and not re.search(r"\band\b.*\brespectively\b", t, re.I):
                mid, band = _amt(pm.group(1), pm.group(2)), float(pm.group(3)) / 100
                out.append({"passage_id": int(p.id), "metric_label": metric, "metric_key": norm_label(metric),
                            "target_period": period_label(target[0], target[1], fy_end_month), "target_end": target[0],
                            "target_months": target[1], "low": round(mid * (1 - band)), "high": round(mid * (1 + band)), "unit": "USD",
                            "stated_prior_low": None, "stated_prior_high": None, "quote": t, "method": "rules"})
            continue
        if not m:
            continue
        metric = TARGET_Y.sub("", TARGET_Q.sub("", t[:m.start()])).strip(" :,-–•")
        metric = re.sub(r"^.*?\b(?:expects? to report|expects?|we see|guidance for|outlook for)[:\s]+", "", metric, flags=re.I).strip(" :,-–•·")
        metric = re.sub(r"\s+(?:is|are)\s+(?:expected|projected|forecast|anticipated)\b.*$", "", metric, flags=re.I).strip(" :,-–•·")
        if not metric or len(metric) > 140 or re.search(r"per (?:common |diluted |basic )?share|\beps\b", metric, re.I):
            continue
        lo = _amt(m.group(1), m.group(2), m.group(4))
        hi = _amt(m.group(3), m.group(4), m.group(2))
        pr = PRIOR.search(t[m.end():])
        plo = phi = None
        if pr:
            plo, phi = _amt(pr.group(1), pr.group(2), pr.group(4)), _amt(pr.group(3), pr.group(4), pr.group(2))
        out.append({"passage_id": int(p.id), "metric_label": metric, "metric_key": norm_label(metric),
                    "target_period": period_label(target[0], target[1], fy_end_month), "target_end": target[0],
                    "target_months": target[1], "low": lo, "high": hi, "unit": "USD",
                    "stated_prior_low": plo, "stated_prior_high": phi, "quote": t, "method": "rules"})
    return out


def _table_guidance(p, fy_end_month: int) -> list[dict]:
    """A guidance table: the target comes from its header, each row is one metric with a dollar range."""
    rows = json.loads(getattr(p, "rows_json", None) or "[]")
    if not rows:
        return []
    head = " ".join(" ".join(r) for r in rows[:2])
    m = TABLE_HEAD.search(head)
    if not m:
        return []
    q, fyw, yy = (m.group(1), m.group(2), m.group(3)) if m.group(3) else (m.group(6), m.group(7), m.group(8))
    y = int(yy) if len(yy) == 4 else 2000 + int(yy)
    target = _fiscal_end(int(q[1]) if q else None, y, fy_end_month)
    out = []
    for r in rows[1:40]:
        if len(r) < 2:
            continue
        label = r[0].strip(" :*")
        if not label or re.search(r"per (?:common |diluted |basic )?share|\beps\b|growth|margin|rate|%|shares", label, re.I):
            continue
        cell = next((c.strip() for c in r[1:] if CELL_RANGE.match(c.strip())), None)
        if not cell:
            continue
        cm = CELL_RANGE.match(cell)
        lo, hi = _amt(cm.group(1), cm.group(2), cm.group(4)), _amt(cm.group(3), cm.group(4), cm.group(2))
        if lo < 1e6 or hi < lo:
            continue  # unitless small numbers: not a dollar guide we can test
        out.append({"passage_id": int(p.id), "metric_label": label, "metric_key": norm_label(label),
                    "target_period": period_label(target[0], target[1], fy_end_month), "target_end": target[0],
                    "target_months": target[1], "low": lo, "high": hi, "unit": "USD", "stated_prior_low": None,
                    "stated_prior_high": None, "quote": f"{label}: {cell}", "method": "rules"})
    return out


def track(guid: pd.DataFrame, docs: pd.DataFrame, figures: pd.DataFrame) -> pd.DataFrame:
    """Add revision status (versus the previous guide for the same target) and the outcome."""
    if guid.empty:
        return guid
    g = guid.merge(docs[["id", "filed", "title"]].rename(columns={"id": "doc_id", "title": "doc_title"}), on="doc_id")
    g = g.sort_values(["metric_key", "target_end", "target_months", "filed"]).reset_index(drop=True)
    g["mid"] = (g["low"] + g["high"]) / 2
    status, change, prev_lo, prev_hi = [], [], [], []
    for (_, _, _), grp in g.groupby(["metric_key", "target_end", "target_months"], sort=False):
        last = None
        for r in grp.itertuples():
            if last is None:
                s, c = "Initiated", None
                pl = ph = None
            else:
                pl, ph = last.low, last.high
                if r.low > last.low and r.high > last.high:
                    s = "Raised"
                elif r.low < last.low and r.high < last.high:
                    s = "Lowered"
                elif r.low == last.low and r.high == last.high:
                    s = "Maintained"
                elif r.low >= last.low and r.high <= last.high:
                    s = "Narrowed"
                else:
                    s = "Widened"
                c = r.mid - last.mid
            status.append(s); change.append(c); prev_lo.append(pl); prev_hi.append(ph)
            last = r
    g["status"], g["mid_change"], g["prev_low"], g["prev_high"] = status, change, prev_lo, prev_hi

    # outcome: the reported actual for the target period, from a document filed after the guide
    act = figures[figures["method"].isin(["table", "xbrl"]) & (figures["unit"] == "USD")].copy()
    act["key"] = act["label"].map(norm_label)
    from .metrics import norm_end
    act["period_end"] = act["period_end"].map(norm_end)  # 52/53 week quarters (NVIDIA ends Apr 26) file under the month
    act = act.merge(docs[["id", "filed"]].rename(columns={"id": "doc_id", "filed": "act_filed"}), on="doc_id")
    outcome, actual, actual_fig = [], [], []
    for r in g.itertuples():
        a = act[(act["key"] == r.metric_key) & (act["period_end"] == r.target_end) & (act["months"] == r.target_months)
                & (act["act_filed"] > r.filed)]
        if a.empty:
            outcome.append("Pending"); actual.append(None); actual_fig.append(None)
            continue
        # A label can also head a segment column ("Revenue" in a segment note), so take the value most reads
        # agree on, an XBRL tag breaking a tie, then the earliest filing.
        a = a.assign(n=a.groupby("value")["value"].transform("size"), x=(a["method"] == "xbrl").astype(int))
        best = a.sort_values(["n", "x", "act_filed", "id"], ascending=[False, False, True, True]).iloc[0]
        v = float(best["value"])
        actual.append(v); actual_fig.append(int(best["id"]))
        outcome.append("Above range" if v > r.high else "Below range" if v < r.low else "Within range")
    g["actual"], g["outcome"], g["actual_figure_id"] = actual, outcome, actual_fig
    g["vs_mid_pct"] = [(a / m - 1) if a is not None and m else None for a, m in zip(g["actual"], g["mid"])]
    # only the newest guide for a target is judged against the outcome; older ones are history
    g["is_latest"] = ~g.duplicated(["metric_key", "target_end", "target_months"], keep="last")
    return g

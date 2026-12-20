"""Risk identification: formal risk factors, what changed between filings, and risks management talks about.

* Risk factors: the bold headings inside Item 1A of a 10-K (or a 10-Q that updates them), with the
  filing's own grouping ("Risks Related to Our Business") kept as the category.
* Year over year: headings matched across two annual reports by word similarity, so new and
  dropped risk factors stand out (the most useful part for an analyst; most of Item 1A repeats).
* Commentary: sentences in releases, MD&A or transcripts that name a headwind, with a theme tag.
"""
from __future__ import annotations

import re
from difflib import SequenceMatcher

import pandas as pd

THEMES = {
    "Tariffs and trade": r"tariff|trade (policy|war|measures)|import",
    "Macro and consumer": r"macroeconomic|inflation|recession|consumer (spending|demand)|interest rate|economic (conditions|downturn)",
    "Competition": r"competit",
    "Payments, credit and fraud": r"payment|credit|fraud|loss(es)? on|chargeback|interchange|card network|loan",
    "Technology, cyber and AI": r"cyber|security breach|outage|artificial intelligence|\bAI\b|data privacy|personal (data|information)",
    "Regulation and legal": r"regulat|law|litigation|legal|compliance|tax",
    "Growth and execution": r"growth|scale|new customers|retain|expansion|international|acquisition",
    "People": r"key personnel|employees|talent|management team|executive",
    "Capital and shares": r"stock price|dilution|share repurchase|capital|indebtedness|class a common stock",
    "Suppliers and partners": r"supplier|third[- ]part|partner|hardware|supply chain",
}
COMMENTARY = re.compile(r"\b(headwinds?|pressure[sd]?|uncertain(ty|ties)?|tariffs?|one-time|slowdown|softness|softer|"
                        r"challeng(e|es|ing)|macro(economic)?|volatil(e|ity)|weak(er|ness)?)\b", re.I)
BOILER = re.compile(r"forward-looking|safe harbor|cautionary|not historical facts|no assurance|could differ materially", re.I)


def theme(text: str) -> str:
    for name, pat in THEMES.items():
        if re.search(pat, text, re.I):
            return name
    return "Other"


def risk_factors(passages: pd.DataFrame) -> list[dict]:
    """passages of one filing, in order. Returns one row per risk factor heading."""
    out = []
    in_1a = False
    for p in passages.itertuples():
        sec = (p.section or "")
        if re.match(r"item\s*1a", sec, re.I):
            in_1a = True
        elif re.match(r"item\s*(1b|1c|2|3)\b", sec, re.I):
            in_1a = False
        if not in_1a or p.kind != "text":
            continue
        t = p.text.strip()
        if bool(p.bold) and 40 <= len(t) <= 600 and not re.match(r"^(item|risks? related|risk factors summary|summary)", t, re.I):
            group = sec.split(" > ", 1)[1] if " > " in sec else ""
            out.append({"passage_id": int(p.id), "heading": t, "category": group or theme(t),
                        "source_kind": "risk_factor", "method": "rules"})
    return out


def _norm(s):
    s = s.lower().replace("artificial intelligence", "ai").replace("machine learning", "ml")
    return re.sub(r"[^a-z ]", "", s)


def compare(old: list[str], new: list[str]):
    """Status for each new heading: Unchanged, Reworded or New; plus old headings that were dropped."""
    status = []
    used = set()
    for h in new:
        best, bi = 0.0, None
        nh = _norm(h)
        for i, o in enumerate(old):
            no = _norm(o)
            r = SequenceMatcher(None, nh, no, autojunk=False).ratio()
            wa, wb = nh.split(), no.split()
            if r < 0.6 and (SequenceMatcher(None, wa, wb, autojunk=False).ratio() >= 0.45 or wa[:6] == wb[:6]):
                r = 0.6  # same risk in new words
            if r > best:
                best, bi = r, i
        if best >= 0.93:
            status.append("Unchanged"); used.add(bi)
        elif best >= 0.6:
            status.append("Reworded"); used.add(bi)
        else:
            status.append("New")
    dropped = [o for i, o in enumerate(old) if i not in used]
    return status, dropped


def commentary(passages: pd.DataFrame, doc_kind: str) -> list[dict]:
    out = []
    for p in passages.itertuples():
        if p.kind != "text" or len(p.text) < 40:
            continue
        if doc_kind in ("10-K", "10-Q") and not re.match(r"item\s*(2|7)\b", p.section or "", re.I):
            continue  # in filings, only MD&A counts as management commentary
        if re.search(r"critical accounting|recent accounting|quantitative and qualitative", p.section or "", re.I):
            continue
        for s in split_sentences(p.text):
            if COMMENTARY.search(s) and not BOILER.search(s) and 40 <= len(s) <= 500 and theme(s) != "Other":
                out.append({"passage_id": int(p.id), "heading": s, "category": theme(s),
                            "source_kind": "commentary", "method": "rules"})
    return out


def split_sentences(text: str):
    parts = re.split(r"(?<=[.!?])[\"”]?\s+(?=[A-Z“\"(])", text)
    return [x.strip() for x in parts if x.strip()]

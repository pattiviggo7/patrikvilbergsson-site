"""Commentary versus numbers: find what management says about its results and test it.

A claim is a sentence where management attaches a direction or a figure to a metric
("GAAP operating income margin expanded to 26%", "margins are improving", "net income was $169
million"). Each claim is checked against the figures computed from the statements, using the
standard definition of the metric:

* Supported         the statements move the way the sentence says
* Contradicted      the statements move the other way (the case an analyst must see)
* Definition differs the direction holds, but the stated level does not match the standard
                     ratio, so the company is using its own definition (quoted when found)
* Matches filing / Differs from filing   a stated amount against the reported figure
* Not checkable     the needed figures are not in the workspace

Sentences come from rules (below) or from the LLM reader (llm.py); the checker is the same, so the
LLM can widen what is found but can never decide a verdict or invent a figure.
"""
from __future__ import annotations

import json
import re

import pandas as pd

from .metrics import ALL_LABELS, period_label
from .risks import BOILER, split_sentences

TERMS = [  # (metric key, pattern), most specific first
    ("adj_ebitda_margin", r"adjusted ebitda margins?"),
    ("operating_margin", r"(?:gaap )?operating (?:income )?margins?"),
    ("gross_margin", r"gross (?:profit )?margins?"),
    ("net_margin", r"net (?:income )?margins?"),
    ("ebitda_margin", r"ebitda margins?"),
    ("fcf_margin", r"free cash flow margins?"),
    ("margin", r"\bmargins?\b|\bprofitability\b"),
    ("adj_ebitda", r"adjusted ebitda"),
    ("fcf", r"free cash flow"),
    ("operating_income", r"(?:gaap )?operating income|income from operations"),
    ("net_income", r"net income"),
    ("revenue", r"(?<!costs of )(?<!cost of )\b(?:total )?revenues?\b|\bnet sales\b"),
    ("cfo", r"(?:net )?cash (?:provided by|from) operating activities|operating cash flow"),
]
UP = r"expand|improv|increas|grew|grow|rose|higher|accelerat|record|strengthen|up\b|gain"
DOWN = r"declin|decreas|compress|contract|fell|lower|down\b|deteriorat|shrank|narrow|weaken|pressure"
PCT = r"(-?\d+(?:\.\d+)?)\s?%"
AMT = r"\$\s?([\d,]+(?:\.\d+)?)\s*(million|billion)"
CHECK_MAP = {"margin": ["gross_margin", "operating_margin", "net_margin"]}
DEF_RE = r"(calculates|defines|defined as|we define|is calculated as|calculated by dividing)"


def commentary_passages(pas: pd.DataFrame, kind: str) -> pd.DataFrame:
    """The parts of a document that are management talking, not statements or legal text."""
    if pas.empty:
        return pas
    t = pas[pas["kind"] == "text"]
    if kind in ("10-K", "10-Q"):
        return t[t["section"].fillna("").str.match(r"(?i)item\s*(2|7)\b")]
    if kind == "earnings_release":
        first_table = pas[(pas["kind"] == "table") & pas["text"].str.contains(r"(?i)statements? of operations|revenue")]
        stop = first_table["ord"].min() if not first_table.empty else 10**9
        t = t[t["ord"] < stop]
        return t[~t["text"].str.contains(r"(?i)^(?:about |forward-looking|call information|toast has used)")]
    return t


GUIDANCE_WORDS = re.compile(r"in the range of|\bexpects?\b|\boutlook\b|\bguidance\b|\bwill be\b|\banticipate", re.I)
SEGMENT_WORDS = re.compile(r"(services|solutions|subscription|hardware|product|segment|payments?|professional|other)\s+$", re.I)


def period_hint(s: str, period_end: str, default_months: int, fy_end_month=12):
    """The period a sentence talks about: an explicit 'Q2 2025', 'nine months ended', 'full year 2025'."""
    from .metrics import _sub_months
    m = re.search(r"\bQ\s?([1-4])\s+((?:19|20)\d\d)\b", s)
    if m:
        q, y = int(m.group(1)), int(m.group(2))
        end_m = (fy_end_month + 3 * q - 1) % 12 + 1
        yy = y if end_m <= fy_end_month else y - 1
        import calendar
        return f"{yy}-{end_m:02d}-{calendar.monthrange(yy, end_m)[1]:02d}", 3
    m = re.search(r"\b(three|six|nine|twelve) months ended", s, re.I)
    if m:
        return period_end, {"three": 3, "six": 6, "nine": 9, "twelve": 12}[m.group(1).lower()]
    m = re.search(r"(?:full[- ]year|fiscal(?: year)?)\s+((?:19|20)\d\d)|year ended [A-Z][a-z]+ \d{1,2}, ((?:19|20)\d\d)", s, re.I)
    if m:
        y = int(m.group(1) or m.group(2))
        import calendar
        return f"{y}-{fy_end_month:02d}-{calendar.monthrange(y, fy_end_month)[1]:02d}", 12
    m = re.search(r"\b((?:19|20)\d\d) was an? \w+ year\b", s, re.I)
    if m:
        y = int(m.group(1))
        import calendar
        return f"{y}-{fy_end_month:02d}-{calendar.monthrange(y, fy_end_month)[1]:02d}", 12
    if re.search(r"\bfull[- ]year\b|\bfor the year\b", s, re.I):
        return period_end, 12
    return period_end, default_months


def find_claims(pas: pd.DataFrame, kind: str, period_end: str, fy_end_month=12) -> list[dict]:
    out = []
    for p in commentary_passages(pas, kind).itertuples():
        for s in split_sentences(p.text):
            if BOILER.search(s) or len(s) < 25 or len(s) > 600 or GUIDANCE_WORDS.search(s):
                continue  # forward looking sentences are guidance, tracked separately
            pe, months = period_hint(s, period_end, 12 if kind == "10-K" else 3, fy_end_month)
            for c in claims_in_sentence(s):
                c.update({"passage_id": int(p.id), "quote": s, "method": "rules", "months": months, "period_end": pe})
                out.append(c)
    return out


def claims_in_sentence(s: str) -> list[dict]:
    low = s.lower()
    found, taken = [], []
    for key, pat in TERMS:
        for m in re.finditer(pat, low):
            if any(a <= m.start() < b for a, b in taken):
                continue
            if key == "revenue" and SEGMENT_WORDS.search(low[max(0, m.start() - 30):m.start()]):
                continue  # segment revenue is not total revenue
            taken.append((m.start(), m.end()))
            window_after = low[m.end(): m.end() + 70]
            window_before = low[max(0, m.start() - 40): m.start()]
            # the direction word must belong to this metric: stop the window at the next metric or clause
            cut = re.search(r"[;]|, (and|while|but)\b|\band\b (?=[a-z ]{0,30}(margin|revenue|income|ebitda|cash))", window_after)
            wa = window_after[:cut.start()] if cut else window_after
            d = None
            if re.search(UP, wa) or re.search(r"(" + UP + r")\w*\s+(our\s+)?(gaap\s+)?$", window_before):
                d = "up"
            if re.search(DOWN, wa) or re.search(r"(" + DOWN + r")\w*\s+(our\s+)?$", window_before):
                d = "down" if d is None else d
            pct = re.search(PCT, wa)
            amt = re.search(AMT, wa)
            stated, unit = None, None
            if pct and key.endswith("margin"):
                stated, unit = float(pct.group(1)) / 100, "pct"
            elif amt and not key.endswith("margin") and key != "margin" and \
                    re.search(r"\b(was|were|of|to|totaled|reached|at)\s*$", wa[:amt.start()]) and \
                    not re.search(r"benefit|charge|impact|includ|offset|headwind|adjust", wa[:amt.start()]):
                stated = float(amt.group(1).replace(",", "")) * (1e9 if amt.group(2) == "billion" else 1e6)
                unit = "USD"
                # "grew 27% to $642 million" or "was $169 million": only the first amount is the level
            if d is None and stated is None:
                continue
            if key in ("revenue", "net_income", "operating_income", "cfo", "fcf", "adj_ebitda") and stated is None:
                if not re.search(r"\b(was|were|of|to|reached|grew|increased|declined|decreased)\b", wa):
                    continue
            basis = "non-GAAP" if re.search(r"non-gaap|adjusted", window_before + low[m.start():m.end()]) else \
                    "GAAP" if "gaap" in window_before + low[m.start():m.end()] else "unspecified"
            found.append({"metric": key, "direction": d or "level", "stated_value": stated, "stated_unit": unit,
                          "basis": basis, "sequential": bool(re.search(r"sequential|quarter[- ]over[- ]quarter", low))})
    return found


def _prev_q(end):
    from .metrics import _sub_months
    return _sub_months(end, 3)


def _yago(end):
    from .metrics import _sub_months
    return _sub_months(end, 12)


def check(claim: dict, met: pd.DataFrame, period_end: str, doc_passages: pd.DataFrame, fy_end_month=12,
          doc_figures: pd.DataFrame | None = None) -> dict:
    months = claim.get("months", 3)
    period_end = claim.get("period_end") or period_end
    idx = {(r.metric, r.period_end, r.months): r for r in met.itertuples()}

    def val(m, e):
        r = idx.get((m, e, months))
        return None if r is None else r

    metrics = CHECK_MAP.get(claim["metric"], [claim["metric"]])
    comp_end = _prev_q(period_end) if claim.get("sequential") and months == 3 else _yago(period_end)
    comp_name = "prior quarter" if claim.get("sequential") and months == 3 else "a year earlier"
    ev, moves = [], []
    for m in metrics:
        cur, prv = val(m, period_end), val(m, comp_end)
        if cur is None:
            continue
        e = {"metric": m, "label": ALL_LABELS.get(m, m), "period": period_label(period_end, months, fy_end_month),
             "value": cur.value, "unit": cur.unit, "figure_ids": cur.figure_ids, "method": cur.method}
        if prv is not None:
            e.update({"compare_period": period_label(comp_end, months, fy_end_month), "compare_value": prv.value})
            delta = cur.value - prv.value
            tol = 0.002 if cur.unit == "pct" else abs(prv.value) * 0.005
            moves.append(0 if abs(delta) <= tol else (1 if delta > 0 else -1))
        ev.append(e)
    res = {"evidence_json": json.dumps(ev)}
    if not ev:
        return {**res, "verdict": "Not checkable", "explanation": f"No {ALL_LABELS.get(metrics[0], metrics[0]).lower()} figures for this period in the workspace."}

    main = ev[0]
    fmt = lambda v, u: f"{v*100:.1f}%" if u == "pct" else f"${v/1e6:,.0f} million"
    # stated level first
    if claim.get("stated_value") is not None and claim["direction"] == "level" or (
            claim.get("stated_value") is not None and claim.get("stated_unit") == "USD"):
        sv, cv = claim["stated_value"], main["value"]
        if claim.get("stated_unit") == "USD":
            ok = abs(sv - cv) <= max(abs(cv) * 0.006, 0.6e6)
            if claim["direction"] == "level" or ok:
                expl = f"Stated {fmt(sv, 'USD')}; the statements show {fmt(cv, main['unit'])} for {main['period']}."
                basis = re.search(r"\((which )?(excludes?|excluding|net of|before)[^)]*\)|\b(excluding|which excludes)\b[^,.;]*",
                                  claim.get("quote", ""), re.I)
                if not ok and basis:
                    return {**res, "verdict": "Definition differs",
                            "explanation": expl + f" The sentence states its own basis: \u201c{basis.group(0).strip(' ()')}\u201d, "
                                                  "so the gap is a definition, not an error."}
                return {**res, "verdict": "Matches filing" if ok else "Differs from filing", "explanation": expl}
    if claim["direction"] in ("up", "down") and moves:
        want = 1 if claim["direction"] == "up" else -1
        word = "rose" if want == 1 else "fell"
        parts = [f"{e['label']} {fmt(e['compare_value'], e['unit'])} to {fmt(e['value'], e['unit'])}" for e in ev if "compare_value" in e]
        if all(mv == want for mv in moves):
            verdict = "Supported"
            expl = f"Versus {comp_name}: " + "; ".join(parts) + "."
        elif all(mv == -want for mv in moves):
            verdict = "Contradicted"
            expl = f"Management says it {word}, but versus {comp_name}: " + "; ".join(parts) + "."
        elif all(mv == 0 for mv in moves):
            verdict = "Contradicted"
            expl = f"Management says it {word}, but it was flat versus {comp_name}: " + "; ".join(parts) + "."
        else:
            verdict = "Mixed"
            expl = f"Measures disagree versus {comp_name}: " + "; ".join(parts) + "."
        # level check for margins: a stated % far from the standard ratio means a company definition
        if claim.get("stated_unit") == "pct" and main["unit"] == "pct" and abs(claim["stated_value"] - main["value"]) > 0.01:
            verdict = "Definition differs" if verdict == "Supported" else verdict
            expl += (f" The stated {claim['stated_value']*100:.0f}% does not match the standard "
                     f"{main['label']} of {fmt(main['value'], 'pct')}.")
            expl, res = _explain_definition(expl, res, claim, idx, period_end, months, doc_passages, doc_figures)
        return {**res, "verdict": verdict, "explanation": expl}
    if claim.get("stated_unit") == "pct":
        ok = abs(claim["stated_value"] - main["value"]) <= 0.01
        expl = f"Stated {claim['stated_value']*100:.1f}%; standard {main['label']} is {fmt(main['value'], 'pct')}."
        if not ok:
            expl, res = _explain_definition(expl, res, claim, idx, period_end, months, doc_passages, doc_figures)
        return {**res, "verdict": "Matches filing" if ok else "Definition differs", "explanation": expl}
    return {**res, "verdict": "Not checkable", "explanation": "No comparison period in the workspace."}


NUMERATOR = {"operating_margin": "operating_income", "gross_margin": "gross_profit", "net_margin": "net_income",
             "adj_ebitda_margin": "adj_ebitda", "ebitda_margin": "ebitda", "fcf_margin": "fcf"}
PHRASES = {"operating_margin": r"operating (income )?margin", "gross_margin": r"gross (profit )?margin",
           "net_margin": r"net (income )?margin", "adj_ebitda_margin": r"adjusted ebitda margin",
           "ebitda_margin": r"ebitda margin", "fcf_margin": r"free cash flow margin"}


def definition_quote(pas: pd.DataFrame, metric: str):
    """A sentence in the document that defines this margin, e.g. 'Toast calculates GAAP operating income margin by dividing ...'."""
    if pas is None or pas.empty or metric not in PHRASES:
        return None
    for p in pas[pas["kind"] == "text"].itertuples():
        for s in split_sentences(p.text):
            low = s.lower()
            if re.search(DEF_RE, low) and re.search(PHRASES[metric], low):
                return {"id": int(p.id), "text": s}
    return None


def implied_denominator(claim, idx, period_end, months, doc_figures):
    """Which reported line, used as the denominator, reproduces the stated margin?"""
    num_key = NUMERATOR.get(claim["metric"])
    num = idx.get((num_key, period_end, months)) if num_key else None
    if num is None or doc_figures is None or doc_figures.empty or not claim.get("stated_value"):
        return None
    f = doc_figures[(doc_figures["period_end"] == period_end) & (doc_figures["months"] == months) &
                    (doc_figures["unit"] == "USD") & (doc_figures["value"] > 0) &
                    ~doc_figures["label"].str.contains(r"(?i)^(?:basic|diluted)$|shares|per share|weighted")]
    cands = [(r.label, r.value, [int(r.id)]) for r in f.itertuples()]
    # two lines of the same table added together (e.g. two segments' gross profit)
    for _, grp in f.groupby("passage_id"):
        rows = list(grp.drop_duplicates("label").sort_values("row_idx").itertuples())[:60]
        for i in range(len(rows) - 1):
            a, b = rows[i], rows[i + 1]  # adjacent lines only, e.g. two segments' gross profit
            if b.row_idx == a.row_idx + 1 and not any("total" in x.lower() for x in (a.label, b.label)):
                cands.append((f"{a.label} + {b.label}", a.value + b.value, [int(a.id), int(b.id)]))
    best = None
    for label, value, ids in cands:
        err = abs(num.value / value - claim["stated_value"])
        # prefer a single line unless a pair is clearly closer
        score = err + (0.002 if len(ids) > 1 else 0)
        if err <= 0.005 and (best is None or score < best[0]):
            best = (score, label, value, ids)
    if not best:
        return None
    _, label, value, ids = best
    return {"label": label, "value": value, "figure_id": ids[0], "figure_ids": ids, "ratio": num.value / value,
            "numerator": ALL_LABELS.get(num_key, num_key), "numerator_value": num.value}


def _explain_definition(expl, res, claim, idx, period_end, months, doc_passages, doc_figures):
    d = definition_quote(doc_passages, claim["metric"])
    den = implied_denominator(claim, idx, period_end, months, doc_figures)
    if den:
        expl += (f" The closest reproduction from reported lines: {den['numerator']} divided by \u201c{den['label']}\u201d "
                 f"(${den['numerator_value']/1e6:,.0f} million / ${den['value']/1e6:,.0f} million = {den['ratio']*100:.1f}%).")
        res["denominator_figure_id"] = den["figure_id"]
    if d:
        expl += f" The company's definition: \u201c{d['text']}\u201d"
        res["definition_passage_id"] = d["id"]
    return expl, res

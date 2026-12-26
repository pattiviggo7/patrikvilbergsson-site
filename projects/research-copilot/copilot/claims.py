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


DEBT_WORDS = re.compile(r"\bSOFR\b|\bLIBOR\b|prime rate|federal funds|applicable margin|credit (facility|agreement)|"
                        r"interest rate|basis points|senior notes|convertible notes|term loan|revolving", re.I)
GUIDANCE_WORDS = re.compile(r"in the range of|\bexpects?\b|\boutlook\b|\bguidance\b|\bwill be\b|\banticipate|\btargets?\b|"
                            r"\braises?\b|trailing twelve months|\bttm\b|last twelve months", re.I)
# statements about a segment, a region or a plan are not company level results
NOT_COMPANY = re.compile(r"\bsegments?\b|\b(EMEA|APAC|Latin America|North America|Asia Pacific|Europe|International|"
                         r"Americas|Greater China|Japan)\b|^generally\b|\b(objective|strategy|strategic|we aim|we seek|"
                         r"focus(es)? on|prioritiz\w*|improve our|would|could|might|intend|goal)\b|\bimpacted by\b|"
                         r"\bresult(ed|s)? in an? (decrease|increase|reduction)|"
                         r"\b(to|path to) (improve|increase|expand|grow|drive|enhance|accelerate)\b", re.I)
SEGMENT_WORDS = re.compile(r"(services|solutions|subscription|hardware|product|segment|payments?|professional|other)\s+$", re.I)


MONTHS = {m: i + 1 for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                          "september", "october", "november", "december"])}


def _norm_day(y, m, d):
    from .metrics import norm_end
    import calendar
    return norm_end(f"{y}-{m:02d}-{min(d, calendar.monthrange(y, m)[1]):02d}")


def period_hint(s: str, period_end: str, default_months: int, fy_end_month=12):
    """The period a sentence talks about first: 'Q2 2025', 'second quarter of fiscal 2025', 'nine months ended
    September 30, 2025', 'fiscal year 2025'. The earliest mention wins, since later ones are usually comparisons."""
    import calendar

    def month_end(y, m):
        return f"{y}-{m:02d}-{calendar.monthrange(y, m)[1]:02d}"

    def quarter(q, y):
        end_m = (fy_end_month + 3 * q - 1) % 12 + 1
        return month_end(y if end_m <= fy_end_month else y - 1, end_m), 3

    fy = lambda y: (month_end(y, fy_end_month), 12)
    n = {"three": 3, "six": 6, "nine": 9, "twelve": 12}
    yr = lambda t: int(t) if len(t) == 4 else 2000 + int(t)
    rules = [
        (r"\bQ([1-4])\s?(?:FY\s?)?'?((?:19|20)?\d\d)\b", lambda m: quarter(int(m.group(1)), yr(m.group(2)))),
        (r"\bFY\s?'?((?:19|20)?\d\d)\b", lambda m: fy(yr(m.group(1)))),
        (r"\b(?:first|the) (12|13|24|26|36|39|52|53) weeks\b", lambda m: (period_end, round(int(m.group(1)) * 12 / 52 / 3) * 3)),
        (r"\b(first|second|third|fourth) (?:fiscal )?quarter of (?:fiscal )?(?:year )?((?:19|20)\d\d)\b",
         lambda m: quarter(["first", "second", "third", "fourth"].index(m.group(1).lower()) + 1, int(m.group(2)))),
        (r"\b(three|six|nine|twelve) months ended ([A-Z][a-z]+) (\d{1,2}),? ((?:19|20)\d\d)",
         lambda m: (_norm_day(int(m.group(4)), MONTHS.get(m.group(2).lower(), fy_end_month), int(m.group(3))), n[m.group(1).lower()])),
        (r"\b(three|six|nine|twelve) months ended\b", lambda m: (period_end, n[m.group(1).lower()])),
        (r"(?:full[- ]year|fiscal(?: year)?)\s+((?:19|20)\d\d)", lambda m: fy(int(m.group(1)))),
        (r"year ended [A-Z][a-z]+ \d{1,2}, ((?:19|20)\d\d)", lambda m: fy(int(m.group(1)))),
        (r"\b((?:19|20)\d\d) was an? \w+ year\b", lambda m: fy(int(m.group(1)))),
        (r"\bfull[- ]year\b|\bfor the year\b", lambda m: (period_end, 12)),
    ]
    best, base = None, None
    for pat, fn in rules:
        for m in re.finditer(pat, s, re.I if "A-Z" not in pat else 0):
            if re.search(r"\b(from|compared (to|with)|versus|vs\.?)\b[^;]{0,90}$", s[:m.start()]):
                base = base or fn(m)  # "from $136 million during the six months ended June 30, 2025": the comparison
                continue
            if best is None or m.start() < best[0]:
                best = (m.start(), fn(m))
            break
    if best:
        return best[1]
    return (period_end, base[1]) if base else (period_end, default_months)


def find_claims(pas: pd.DataFrame, kind: str, period_end: str, fy_end_month=12) -> list[dict]:
    out = []
    for p in commentary_passages(pas, kind).itertuples():
        for s in split_sentences(p.text):
            if BOILER.search(s) or len(s) < 25 or len(s) > 600 or GUIDANCE_WORDS.search(s) or DEBT_WORDS.search(s) \
                    or NOT_COMPANY.search(s):
                continue  # forward looking sentences are guidance, tracked separately
            pe, months = period_hint(s, period_end, 12 if kind == "10-K" else 3, fy_end_month)
            for c in claims_in_sentence(s):
                c.update({"passage_id": int(p.id), "quote": s, "method": "rules", "months": months, "period_end": pe})
                out.append(c)
    # one document saying a metric rose and fell for the same period is describing parts of the business
    groups = {}
    for c in out:
        if c["direction"] in ("up", "down") and c.get("stated_value") is None:
            groups.setdefault((c["metric"], c["period_end"], c["months"]), set()).add(c["direction"])
    mixed = {k for k, v in groups.items() if len(v) > 1}
    return [c for c in out if not (c["direction"] in ("up", "down") and c.get("stated_value") is None
                                   and (c["metric"], c["period_end"], c["months"]) in mixed)]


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
            if _qualified(s, m.start()) or (key == "revenue" and _product_revenue(low, m.start())):
                continue  # "Windows OEM and Devices revenue", "Piedmont's revenues": a part, not the company
            window_after = low[m.end(): m.end() + 70]
            window_before = low[max(0, m.start() - 40): m.start()]
            if re.match(r"\s+(in|from|of|for|at)\s+(the\s+|our\s+)?[A-Z]", s[m.end():m.end() + 40]):
                continue  # "Revenue in More Personal Computing", "Revenues of Launched and Acquired Products"
            if re.match(r"\s*(per (basic |diluted )?share|\(non-gaap\))", window_after):
                continue
            if not key.startswith("adj_") and (re.search(r"(non-|non-gaap\s+|comparable\s+|organic\s+|adjusted\s+|core\s+)$", window_before)
                                               or re.search(r"operationally|constant currency|\bcc\b", low)):
                continue  # a non-GAAP figure has no reported line to test against
            if re.search(r"\b(impact|effect|benefit)s? (on|to) (our )?$|percentage of (our )?(total )?$|% of (our )?(total )?$", window_before) \
                    or re.match(r",?\s*(excluding|before|adjusted for)\b", window_after):
                continue
            if re.search(r"(higher|lower|high|low)[- ]$", window_before) and not re.match(r",? which (increas|decreas|grew|rose|fell|declin)", window_after) or re.match(r"[- ]?(businesses|areas|products|mix|categories)\b", window_after):
                continue  # "higher margin businesses", "lower revenues as a result of": a description, not a result
            # the direction word must belong to this metric: stop the window at the next metric or clause
            cut = re.search(r"[;]|, (and|while|but)\b|\band\b (?=[a-z ]{0,30}(margin|revenue|income|ebitda|cash))|"
                            r"\b(driven|due to|primarily|as a result|offset|because|attributable|reflect|which(?! (increas|decreas|grew|rose|fell|declin))|to fund)\b|"
                            r"free cash flow|cash and investments|net income|operating income|gross margin|\bmargins?\b",
                            window_after)
            wa = window_after[:cut.start()] if cut else window_after
            first_num = re.search(r"\$|\d", wa)
            if re.search(r"\b(impact|effect|benefit|headwind|tailwind)\b", wa[:first_num.start()] if first_num else wa):
                continue  # "an unfavorable impact of 1.1% on gross margin" is a change, not the level
            d = None
            noun = re.search(r"\b(increases?|decreases?|growth|declines?|expansion|improvement|contraction|reduction)\s+in\s+(our\s+)?(gaap\s+|non-gaap\s+|total\s+|consolidated\s+)?$", window_before)
            if noun:
                d = "down" if re.match(r"decrease|decline|contraction|reduction", noun.group(1)) else "up"
            elif (re.search(UP, wa) or re.search(r"(" + UP + r")\w*\s+(our\s+)?(gaap\s+)?$", window_before)) and \
                    not (key == "margin" and not re.search(r"expand|improv|increas|grew|rose|higher", wa + window_before[-25:])):
                d = "up"
            if d is None and (re.search(DOWN, wa) or re.search(r"(" + DOWN + r")\w*\s+(our\s+)?$", window_before)):
                d = "down"
            pct = re.search(PCT, wa)
            amt = re.search(AMT, wa)
            stated, unit = None, None
            if pct and key.endswith("margin") and re.search(r"^[\s\w,]{0,40}?\b(was|were|of|to|at|reached)\s*$", wa[:pct.start()]):
                stated, unit = float(pct.group(1)) / 100, "pct"
            elif amt and not key.endswith("margin") and key != "margin" and "respectively" not in low and \
                    re.search(r"\b(was|were|of|to|totaled|reached|at)\s*$", wa[:amt.start()]) and \
                    not re.search(r"benefit|charge|impact|includ|offset|headwind|adjust", wa[:amt.start()]) and \
                    not re.match(r"\s*(related to|attributable to|associated with|from)\b", wa[amt.end():]):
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


FUNCTION_WORDS = {"total", "net", "our", "the", "its", "gaap", "consolidated", "quarterly", "annual", "record", "and", "in", "of",
                  "that", "with", "as", "which", "while", "where", "strong", "full", "year", "quarter", "company", "on", "to",
                  "for", "a", "an", "by", "reported", "recurring", "organic", "comparable"}


def _product_revenue(low: str, start: int) -> bool:
    """"windows oem and devices revenue", "search and news advertising revenue": a product line, not total revenue."""
    words = re.findall(r"[a-z0-9][\w&'-]*", low[max(0, start - 40):start])
    if not words:
        return False
    w = words[-1]
    return not (w in FUNCTION_WORDS or any(ch.isdigit() for ch in w) or w.endswith("ly"))


def _qualified(s: str, start: int) -> bool:
    """True when the words just before a metric name it as part of the company (a product, a region, a subsidiary)."""
    before = s[max(0, start - 60):start]
    if re.search(r"['\u2019]s\s+$", before) and not re.search(r"\b(company|our|its|toast)['\u2019]s\s+$", before, re.I):
        return True
    words = re.findall(r"[A-Za-z][\w&.-]*", before)
    if not words:
        return False
    w = words[-1]
    ok = {"GAAP", "Non-GAAP", "Total", "Net", "Our", "The", "Adjusted", "Consolidated", "Quarterly", "Annual", "Record", "Q1", "Q2",
          "Q3", "Q4", "Its", "In", "And", "Of", "With", "Strong", "Free"}
    return w[0].isupper() and w not in ok and not re.match(r"(?:FY|Q[1-4])\d*", w) and start > len(before.rstrip()) - len(before) + 0 and \
        not re.search(r"(^|[.!?]\s+)\S+\s*$", s[:start])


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
            sign = 0 if delta == 0 else (1 if delta > 0 else -1)
            want = 1 if claim["direction"] == "up" else -1 if claim["direction"] == "down" else 0
            # a small move in the stated direction supports it; only a clear move the other way contradicts
            moves.append(sign if sign == want else (0 if abs(delta) <= tol else sign))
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
            digits = re.search(r"\$\s?[\d,]+\.(\d+)\s*billion", claim.get("quote", ""))
            step = (10 ** -len(digits.group(1)) * 1e9 / 2) if digits else 0
            ok = abs(sv - cv) <= max(abs(cv) * 0.006, 0.6e6, step)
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

"""From raw figures to one cited value per metric and period, plus derived ratios.

Order of trust for a reported figure: inline XBRL tag in a 10-K or 10-Q, then a parsed table
row (earnings releases have no XBRL), and the most recent filing wins so restatements apply.
Quarters a filing never shows alone (Q4, or a quarterly cash flow) are derived from year to date
figures (Q4 = full year minus nine months), and every derived or computed value keeps the ids of
the figures it came from, so its citation chain reaches the source cells.
"""
from __future__ import annotations

import re
from datetime import date

import pandas as pd

# key: label, XBRL concepts (first match wins), table row patterns, kind (flow or point), gaap
METRICS = {
    "revenue": ("Revenue", ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet",
                            "RevenueFromContractWithCustomerIncludingAssessedTax"],
                [r"^total (net )?revenues?$", r"^(net )?revenues?$", r"^total net sales$", r"^net sales$"], "flow", True),
    "gross_profit": ("Gross profit", ["GrossProfit"], [r"^gross profit$", r"^total gross profit$", r"^gross margin$"], "flow", True),
    "operating_income": ("Operating income", ["OperatingIncomeLoss"],
                         [r"^operating income( \(loss\))?$", r"^(income|loss|income \(loss\)|\(loss\) income) from operations$",
                          r"^operating (loss|\(loss\) income)$"], "flow", True),
    "net_income": ("Net income", ["NetIncomeLoss", "ProfitLoss"],
                   [r"^net income( \(loss\))?$", r"^net (loss|\(loss\) income)$"], "flow", True),
    "d_and_a": ("Depreciation and amortization", ["DepreciationDepletionAndAmortization", "DepreciationAndAmortization",
                                                  "DepreciationAmortizationAndAccretionNet"],
                [r"^depreciation and amortization$"], "flow", True),
    "sbc": ("Stock based compensation", ["ShareBasedCompensation", "AllocatedShareBasedCompensationExpense"],
            [r"^stock-based compensation( expense)?$", r"^share-based compensation( expense)?$"], "flow", True),
    "cfo": ("Operating cash flow", ["NetCashProvidedByUsedInOperatingActivities"],
            [r"^net cash provided by( \(used in\))? operating activities$"], "flow", True),
    "capex": ("Capital expenditure", ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"],
              [r"^purchases? of property and equipment$", r"^capital expenditures$"], "flow", True),
    "cap_software": ("Capitalized software", ["PaymentsToDevelopSoftware", "PaymentsForSoftware"],
                     [r"^capitali[sz]ed software( development costs)?$"], "flow", True),
    "eps_diluted": ("Diluted EPS", ["EarningsPerShareDiluted"], [r"^diluted$"], "flow", True),
    "shares_diluted": ("Diluted shares", ["WeightedAverageNumberOfDilutedSharesOutstanding"], [], "flow", True),
    "cash": ("Cash and equivalents", ["CashAndCashEquivalentsAtCarryingValue"], [r"^cash and cash equivalents$"], "point", True),
    "adj_ebitda": ("Adjusted EBITDA (company)", [], [r"^adjusted ebitda$"], "flow", False),
    "fcf_company": ("Free cash flow (company)", [], [r"^free cash flow$"], "flow", False),
}
FLOW = {k for k, v in METRICS.items() if v[3] == "flow"}
PER_SHARE = {"eps_diluted", "shares_diluted"}
DOC_RANK = {"10-K": 3, "10-Q": 3, "earnings_release": 2, "presentation": 1, "transcript": 0, "other": 0}

# derived metrics: label, formula over metric keys, unit
RATIOS = {
    "gross_margin": ("Gross margin", ("gross_profit", "/", "revenue"), "pct"),
    "operating_margin": ("Operating margin (GAAP)", ("operating_income", "/", "revenue"), "pct"),
    "net_margin": ("Net margin", ("net_income", "/", "revenue"), "pct"),
    "ebitda": ("EBITDA (operating income + D&A)", ("operating_income", "+", "d_and_a"), "USD"),
    "ebitda_margin": ("EBITDA margin", ("ebitda", "/", "revenue"), "pct"),
    "adj_ebitda_margin": ("Adjusted EBITDA margin", ("adj_ebitda", "/", "revenue"), "pct"),
    "sbc_pct_revenue": ("Stock based pay as % of revenue", ("sbc", "/", "revenue"), "pct"),
    "fcf": ("Free cash flow (operating cash flow less capex)", ("cfo", "-", "capex", "-", "cap_software"), "USD"),
    "fcf_margin": ("Free cash flow margin", ("fcf", "/", "revenue"), "pct"),
    "adj_ebitda_less_sbc": ("Adjusted EBITDA after stock based pay", ("adj_ebitda", "-", "sbc"), "USD"),
}
ALL_LABELS = {**{k: v[0] for k, v in METRICS.items()}, **{k: v[0] for k, v in RATIOS.items()}}


def concept_to_metric():
    m = {}
    for key, (_, concepts, _, _, _) in METRICS.items():
        for i, c in enumerate(concepts):
            m.setdefault(c, (key, i))
    return m


def label_to_metric(label: str):
    l = re.sub(r"\s+", " ", (label or "").lower()).strip(" :")
    l = l.replace("’", "'")
    for key, (_, _, pats, _, _) in METRICS.items():
        for p in pats:
            if re.search(p, l):
                return key
    return None


def period_label(end: str, months: int, fy_end_month: int = 12) -> str:
    d = date.fromisoformat(end)
    # fiscal year is named for the calendar year it ends in
    fy = d.year if d.month <= fy_end_month else d.year + 1
    shift = (d.month - fy_end_month) % 12  # months after fiscal year end
    q = (shift - 1) // 3 + 1 if shift else 4
    if months == 3:
        return f"Q{q} {fy}"
    if months == 12:
        return f"FY {fy}"
    if months == 0:
        return d.strftime("%b %d, %Y").replace(" 0", " ")
    return f"{months}M {fy}"


def _sub_months(end: str, months: int) -> str:
    d = date.fromisoformat(end)
    y, m = d.year, d.month - months
    while m <= 0:
        m += 12; y -= 1
    import calendar
    return date(y, m, calendar.monthrange(y, m)[1]).isoformat()


def select_reported(fig: pd.DataFrame, docs: pd.DataFrame) -> pd.DataFrame:
    """One value per (metric, period_end, months): best source, newest filing."""
    if fig.empty:
        return fig
    f = fig[fig["metric"].notna()].merge(docs[["id", "kind", "filed"]].rename(columns={"id": "doc_id"}), on="doc_id")
    f["src_rank"] = f["method"].map({"xbrl": 2, "table": 1}).fillna(0)
    f["doc_rank"] = f["kind"].map(DOC_RANK).fillna(0)
    f = f.sort_values(["metric", "period_end", "months", "src_rank", "concept_rank", "doc_rank", "filed"],
                      ascending=[True, True, True, False, True, False, False])
    best = f.groupby(["metric", "period_end", "months"], as_index=False).first()
    # how many independent figures agree: shown as a confidence signal and used by checks.py
    agree = f.groupby(["metric", "period_end", "months"])["value"].agg(
        lambda s: int((abs(s - s.iloc[0]) <= max(abs(s.iloc[0]) * 0.006, 0.6e6 if abs(s.iloc[0]) > 1e5 else 0.006)).sum()))
    best = best.merge(agree.rename("n_agree").reset_index(), on=["metric", "period_end", "months"])
    best["n_sources"] = best.merge(f.groupby(["metric", "period_end", "months"]).size().rename("n").reset_index(),
                                   on=["metric", "period_end", "months"])["n"].values
    return best


def build(fig: pd.DataFrame, docs: pd.DataFrame, fy_end_month: int = 12) -> pd.DataFrame:
    """XBRL first (reported, then quarters derived from XBRL year to date), table values only fill gaps.

    A release table can define a line differently from the filing (Toast's Adjusted EBITDA
    reconciliation shows a different depreciation figure than its cash flow statement), so a
    parsed table never overrides a value the tagged filing provides or implies."""
    fig = _clean(fig)
    have = _layer(fig[fig["method"] == "xbrl"], fig, docs, {}, fy_end_month)
    have = _layer(fig, fig, docs, have, fy_end_month)
    return _ratios(have, fy_end_month)


def norm_end(end: str) -> str:
    """52/53 week filers end periods on a weekday ("2026-10-25"); file each period under its month end so
    quarters line up across years. A period ending in the first week of a month belongs to the month before."""
    import calendar
    d = date.fromisoformat(end)
    y, m = d.year, d.month
    if d.day <= 7:
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)
    return date(y, m, calendar.monthrange(y, m)[1]).isoformat()


def _clean(fig: pd.DataFrame) -> pd.DataFrame:
    """Normalise period ends, and keep a parsed table value only where the tagged filings know the period
    and the size is plausible: release tables from other layouts can carry a wrong period or a missing
    "(in millions)" note, and a wrong number is worse than a gap."""
    if fig.empty:
        return fig
    fig = fig.copy()
    fig["period_end"] = [norm_end(e) if isinstance(e, str) and len(e) == 10 else e for e in fig["period_end"]]
    x = fig[fig["method"] == "xbrl"]
    if x.empty:
        return fig
    known = set(x["period_end"])
    med = x[x["unit"] == "USD"].groupby("metric")["value"].apply(lambda v: v.abs().median()).to_dict()
    floor = x[x["unit"] == "USD"]["value"].abs().median()

    def ok(r):
        if r.method == "xbrl":
            return True
        if r.period_end not in known:
            return False
        if r.unit == "USD" and r.metric not in PER_SHARE:
            ref = med.get(r.metric) or floor
            if ref and r.value and not (1e-3 < abs(r.value) / ref < 1e3):
                return False
        return True
    return fig[[ok(r) for r in fig.itertuples()]]


def _layer(sub, fig, docs, have, fy_end_month):
    have = dict(have)
    rep = select_reported(sub, docs) if not sub.empty else sub
    allrep = select_reported(fig, docs)
    agree = {(r.metric, r.period_end, r.months): (int(r.n_agree), int(r.n_sources)) for r in allrep.itertuples()}
    rows = []
    for r in rep.itertuples():
        if (r.metric, r.period_end, int(r.months)) in have:
            continue
        na, ns = agree.get((r.metric, r.period_end, r.months), (1, 1))
        rows.append({"metric": r.metric, "period_end": r.period_end, "months": int(r.months), "value": r.value,
                     "unit": r.unit, "method": "reported", "figure_ids": str(int(r.id)), "formula": "",
                     "doc_id": int(r.doc_id), "passage_id": None if pd.isna(r.passage_id) else int(r.passage_id),
                     "n_agree": na, "n_sources": ns})
    have.update({(x["metric"], x["period_end"], x["months"]): x for x in rows})

    # quarters from year to date: Q = YTD(n) - YTD(n-3); Q4 = FY - 9M
    added = True
    while added:
        added = False
        for (m, end, months), x in list(have.items()):
            if m not in FLOW or months not in (6, 9, 12) or m in ("eps_diluted", "shares_diluted"):
                continue
            prev_end = _sub_months(end, 3)
            prev = have.get((m, prev_end, months - 3))
            if prev and (m, end, 3) not in have:
                v = x["value"] - prev["value"]
                d = {"metric": m, "period_end": end, "months": 3, "value": v, "unit": x["unit"], "method": "derived",
                     "figure_ids": f"{x['figure_ids']},{prev['figure_ids']}",
                     "formula": f"{period_label(end, months, fy_end_month)} minus {period_label(prev_end, months - 3, fy_end_month)}",
                     "doc_id": x["doc_id"], "passage_id": x["passage_id"], "n_agree": 1, "n_sources": 1}
                have[(m, end, 3)] = d
                added = True
    return have


def _ratios(have, fy_end_month):
    if not have:
        return pd.DataFrame()

    # ratios and combinations, quarterly and annual
    def get(m, end, months):
        return have.get((m, end, months))

    periods = sorted({(x["period_end"], x["months"]) for x in have.values() if x["months"] in (3, 12)})
    for key in ["gross_margin", "operating_margin", "net_margin", "ebitda", "ebitda_margin", "adj_ebitda_margin",
                "sbc_pct_revenue", "fcf", "fcf_margin", "adj_ebitda_less_sbc"]:
        label, formula, unit = RATIOS[key]
        for end, months in periods:
            parts = [get(t, end, months) if i % 2 == 0 else t for i, t in enumerate(formula)]
            operands = parts[0::2]
            if key == "fcf" and operands[2] is None:  # no capitalized software line: CFO less capex
                parts, operands = parts[:3], operands[:2]
            if any(o is None for o in operands):
                continue
            v = operands[0]["value"]
            for op, o in zip(parts[1::2], operands[1:]):
                if op == "/":
                    if o["value"] == 0:
                        v = None; break
                    v = v / o["value"]
                elif op == "+":
                    v = v + o["value"]
                elif op == "-":
                    v = v - abs(o["value"]) if o["metric"] in ("capex", "cap_software") else v - o["value"]
            if v is None:
                continue
            ids = ",".join(o["figure_ids"] for o in operands)
            text = " ".join(ALL_LABELS.get(t, t) if i % 2 == 0 else t for i, t in enumerate(formula[:len(parts)]))
            d = {"metric": key, "period_end": end, "months": months, "value": v, "unit": unit, "method": "computed",
                 "figure_ids": ids, "formula": text, "doc_id": operands[0]["doc_id"], "passage_id": operands[0]["passage_id"],
                 "n_agree": 1, "n_sources": 1}
            have[(key, end, months)] = d
    out = pd.DataFrame(list(have.values()))
    out["period"] = [period_label(e, m, fy_end_month) for e, m in zip(out["period_end"], out["months"])]
    out["label"] = out["metric"].map(ALL_LABELS)
    return out.sort_values(["metric", "months", "period_end"]).reset_index(drop=True)

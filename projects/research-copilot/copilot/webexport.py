"""Turn an analysed workspace into one JSON document for the in-page app on patrikvilbergsson.com.

The page never computes a number: everything it shows (tiles, comparison table, guidance, verdicts,
risk changes) comes from here, with the figure and passage ids that make each number clickable
back to its table cell or sentence. Only passages that something points to are included.
"""
from __future__ import annotations

import json
import re
from datetime import date

import pandas as pd

from . import changes as CH, db, guidance as G, report
from .metrics import ALL_LABELS, _sub_months, norm_end, period_label

TILES = [("revenue", "growth"), ("operating_margin", "pts"), ("adj_ebitda", "growth"), ("sbc_pct_revenue", "pts"), ("fcf", "growth")]
TABLE = ["revenue", "gross_profit", "gross_margin", "operating_income", "operating_margin", "net_income", "net_margin",
         "d_and_a", "ebitda", "ebitda_margin", "adj_ebitda", "adj_ebitda_margin", "sbc", "sbc_pct_revenue",
         "adj_ebitda_less_sbc", "cfo", "capex", "fcf", "fcf_margin", "eps_diluted"]
SHORT = {"revenue": "Revenue", "operating_margin": "GAAP operating margin", "adj_ebitda": "Adjusted EBITDA (company)",
         "sbc_pct_revenue": "Stock based pay, % of revenue", "fcf": "Free cash flow"}
FLAG = ["Contradicted", "Mixed", "Differs from filing", "Definition differs"]


def _num(v):
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    return float(v)


def _ids(s) -> list[int]:
    return [int(x) for x in str(s or "").split(",") if x.strip().isdigit()]


def fmt(v, unit):
    return report.fmt_value(v, unit)


def export(con, max_passage_chars=2400) -> dict:
    company = db.get_meta(con, "company", "") or "Company"
    fy = int(db.get_meta(con, "fy_end_month", 12) or 12)
    docs = db.df(con, "SELECT id, name, kind, title, filed, period_end, source_url FROM documents ORDER BY filed, id")
    met = db.df(con, "SELECT * FROM metrics")
    fig = db.df(con, "SELECT * FROM figures")
    claims = db.df(con, "SELECT c.*, d.title AS doc_title, d.filed FROM claims c JOIN documents d ON d.id = c.doc_id ORDER BY d.filed, c.id")
    risks = db.df(con, "SELECT r.*, d.title AS doc_title, d.filed FROM risks r JOIN documents d ON d.id = r.doc_id")
    gtrack = G.track(db.df(con, "SELECT * FROM guidance"), docs, fig)

    want_fig, want_pas = set(), set()

    def m(k, end, months=3):
        r = met[(met["metric"] == k) & (met["period_end"] == end) & (met["months"] == months)]
        return None if r.empty else r.iloc[0]

    # ---- metrics, both frequencies
    rows = []
    for r in met.itertuples():
        if r.metric not in ALL_LABELS or r.months not in (3, 12):
            continue
        ids = _ids(r.figure_ids)
        want_fig.update(ids)
        rows.append({"k": r.metric, "end": r.period_end, "mo": int(r.months), "p": period_label(r.period_end, int(r.months), fy),
                     "v": _num(r.value), "u": r.unit, "how": r.method, "f": r.formula or "", "ids": ids,
                     "agree": int(r.n_agree) if r.method == "reported" and pd.notna(r.n_agree) else None})
    labels = {k: ALL_LABELS[k] for k in ALL_LABELS}

    quarters = sorted(met[(met["months"] == 3) & (met["metric"] == "revenue")]["period_end"].unique())
    latest = quarters[-1] if quarters else None

    # ---- tiles
    tiles = []
    if latest:
        yago = _sub_months(latest, 12)
        for k, kind in TILES:
            a, b = m(k, latest), m(k, yago)
            if a is None:
                continue
            d = ""
            if b is not None and b.value:
                d = (f"{(round(a.value, 3) - round(b.value, 3)) * 100:+.1f} pts vs {period_label(yago, 3, fy)}" if a.unit == "pct"
                     else f"{(a.value / b.value - 1) * 100:+.0f}% vs {period_label(yago, 3, fy)}" if b.value > 0 else "")
            tiles.append({"k": k, "label": SHORT.get(k, ALL_LABELS[k]), "p": period_label(latest, 3, fy), "v": fmt(a.value, a.unit), "d": d,
                          "end": latest})

    # ---- guidance
    guid = []
    if not gtrack.empty:
        for r in gtrack.sort_values(["metric_label", "target_end", "filed"]).itertuples():
            want_pas.add(int(r.passage_id))
            if pd.notna(r.actual_figure_id):
                want_fig.add(int(r.actual_figure_id))
            guid.append({"metric": r.metric_label, "short": _short(con, r.metric_label), "target": r.target_period,
                         "tend": r.target_end, "tmo": int(r.target_months), "filed": r.filed, "doc": r.doc_title,
                         "lo": _num(r.low), "hi": _num(r.high), "status": r.status, "latest": bool(r.is_latest),
                         "actual": _num(r.actual), "outcome": r.outcome, "vs_mid": _num(r.vs_mid_pct),
                         "afig": int(r.actual_figure_id) if pd.notna(r.actual_figure_id) else None,
                         "pid": int(r.passage_id), "quote": r.quote})

    # ---- claims
    cl = []
    for r in claims.itertuples():
        ev = json.loads(r.evidence_json or "{}")
        evid = []
        for e in ev.get("evidence", [])[:3]:
            ids = _ids(e.get("figure_ids"))
            want_fig.update(ids)
            evid.append({"label": e.get("label"), "p": e.get("period"), "v": _num(e.get("value")), "u": e.get("unit"),
                         "cp": e.get("compare_period"), "cv": _num(e.get("compare_value")), "ids": ids})
        if ev.get("definition_passage_id"):
            want_pas.add(int(ev["definition_passage_id"]))
        if ev.get("denominator_figure_id"):
            want_fig.add(int(ev["denominator_figure_id"]))
        want_pas.add(int(r.passage_id))
        cl.append({"verdict": r.verdict, "metric": ALL_LABELS.get(r.metric, r.metric), "doc": r.doc_title, "filed": r.filed,
                   "quote": r.quote, "why": r.explanation, "pid": int(r.passage_id), "ev": evid,
                   "def": ev.get("definition_passage_id"), "den": ev.get("denominator_figure_id"), "by": r.method})

    # ---- risks
    rf = risks[risks["source_kind"] == "risk_factor"]
    changes = []
    for r in rf[rf["status"].isin(["New", "Reworded", "Dropped next year", "Added in quarterly update"])].sort_values("filed").itertuples():
        prev = None
        if r.status == "Reworded":
            from difflib import SequenceMatcher
            old = rf[(rf["filed"] < r.filed)]
            best = max(old.itertuples(), key=lambda o: SequenceMatcher(None, o.heading, r.heading).ratio(), default=None)
            prev = best.heading if best is not None else None
        changes.append({"status": r.status, "doc": r.doc_title, "cat": r.category, "h": r.heading, "prev": prev})
    com = risks[risks["source_kind"] == "commentary"].drop_duplicates("heading").sort_values("filed")
    headwinds = []
    for r in com.itertuples():
        want_pas.add(int(r.passage_id))
        headwinds.append({"cat": r.category, "doc": r.doc_title, "h": r.heading, "pid": int(r.passage_id)})
    latest_10k = docs[docs["kind"] == "10-K"]["id"].max() if (docs["kind"] == "10-K").any() else None
    rf_counts = rf["status"].value_counts().to_dict()
    all_rf = rf[rf["doc_id"] == latest_10k][["category", "heading", "status"]].to_dict("records") if latest_10k is not None else []

    # ---- insights (the same reading as the Streamlit overview)
    insights = []
    flags = claims[claims["verdict"].isin(FLAG)]
    contra = flags[flags["verdict"] != "Definition differs"]
    if len(contra):
        insights.append([f"{len(contra)} statement{'s' if len(contra) > 1 else ''} disagree{'' if len(contra) > 1 else 's'} with the reported figures.", "See Commentary check."])
    marg = flags[(flags["verdict"] == "Definition differs") & flags["metric"].str.endswith("margin")]
    if len(marg):
        r = marg.iloc[-1]
        ev = json.loads(r.evidence_json or "{}").get("evidence", [])
        std = f"{ev[0]['value'] * 100:.1f}%" if ev and ev[0].get("value") is not None else "different"
        insights.append([f"Management's \u201c{r.stated_value * 100:.0f}% {ALL_LABELS.get(r.metric, r.metric).split(' (')[0].lower()}\u201d uses its own definition.",
                         f"The standard measure was {std} in the same period" + (f"; {len(marg)} statements like it (see Commentary check)." if len(marg) > 1 else ".")])
    if not gtrack.empty:
        judged = gtrack[gtrack["is_latest"] & gtrack["outcome"].isin(["Above range", "Within range", "Below range"])]
        if len(judged):
            above = int((judged["outcome"] == "Above range").sum())
            avg = judged["vs_mid_pct"].mean() * 100
            insights.append([f"Results came in above the guided range {above} of {len(judged)} times,",
                             f"on average {avg:.0f}% {'above' if avg >= 0 else 'below'} the midpoint."])
        fyg = gtrack[gtrack["target_months"] == 12]
        if not fyg.empty:
            seq = fyg[fyg["target_end"] == fyg["target_end"].max()]
            for lab, grp in seq.groupby("metric_label", sort=False):
                n_r = int((grp["status"] == "Raised").sum())
                if n_r:
                    last = grp.iloc[-1]
                    insights.append([f"{_short(con, lab)}: {last.target_period} outlook raised at {n_r} of {len(grp) - 1} updates,",
                                     f"now {fmt(last.low, 'USD')} to {fmt(last.high, 'USD')}."])
    if latest:
        a, s, oi = m("adj_ebitda", latest), m("sbc", latest), m("operating_income", latest)
        if a is not None and s is not None and a.value and a.value > 0:
            insights.append([f"Stock based pay was {fmt(s.value, 'USD')} in {period_label(latest, 3, fy)},",
                             f"{s.value / a.value * 100:.0f}% of Adjusted EBITDA, which leaves it out"
                             + (f"; GAAP operating income, which counts it, was {fmt(oi.value, 'USD')}." if oi is not None else ".")])
        elif s is not None and oi is not None:
            insights.append([f"Stock based pay was {fmt(s.value, 'USD')} in {period_label(latest, 3, fy)},",
                             f"against GAAP operating income of {fmt(oi.value, 'USD')}."])
    n_ch = int(rf["status"].isin(["New", "Reworded", "Dropped next year"]).sum())
    if n_ch:
        insights.append([f"{n_ch} risk factor change{'s' if n_ch > 1 else ''}", "between the two latest annual reports (see Risks)."])
    if not insights:
        insights.append(["No statement disagrees with the reported figures.", "See the comparison table for the trend."])

    # ---- what changed since the last filing
    changed = CH.what_changed(con, docs, fy, guid, rows, changes, claims)
    if changed:
        for f in changed["filings"]:
            for grp in ("lead", "new", "removed", "reworded"):
                for x in f[grp]:
                    want_pas.add(x["pid"])
                    if x.get("was_pid"):
                        want_pas.add(x["was_pid"])
        for r in changed["figures"]:
            want_fig.update(r["ids"]); want_fig.update(r["prev_ids"])

    # ---- management track record: counts, not a grade
    track = track_record(gtrack, claims, con)
    for r in track["rows"]:
        want_pas.add(r["pid"]); want_pas.add(r["first_pid"])
        if r["afig"]:
            want_fig.add(r["afig"])

    # ---- figures and passages that anything points to
    figures = {}
    for r in fig[fig["id"].isin(want_fig)].itertuples():
        figures[int(r.id)] = {"l": r.label, "p": period_label(norm_end(r.period_end), int(r.months), fy) if r.months in (3, 6, 9, 12) else r.period_end,
                              "v": fmt(r.value, r.unit), "how": "inline XBRL tag " + (r.concept or "") if r.method == "xbrl" else "table parser",
                              "pid": int(r.passage_id) if pd.notna(r.passage_id) else None,
                              "cell": [int(r.row_idx), int(r.col_idx)] if pd.notna(r.row_idx) and pd.notna(r.col_idx) else None,
                              "a": r.anchor if isinstance(r.anchor, str) else None}
        if pd.notna(r.passage_id):
            want_pas.add(int(r.passage_id))
    passages = {}
    if want_pas:
        q = ",".join(str(int(x)) for x in want_pas)
        for r in db.df(con, f"SELECT id, doc_id, kind, section, page, text, rows_json FROM passages WHERE id IN ({q})").itertuples():
            item = {"d": int(r.doc_id), "k": r.kind, "s": (r.section or "").split(" > ")[-1][:90], "pg": int(r.page) if pd.notna(r.page) else None}
            if r.kind == "table" and r.rows_json:
                rows_ = json.loads(r.rows_json)
                item["rows"] = [[c[:60] for c in row[:9]] for row in rows_[:60]]
            else:
                item["t"] = r.text[:max_passage_chars]
            passages[int(r.id)] = item

    rep = report.build(con)
    return {
        "company": company, "fy": fy, "generated": date.today().isoformat(),
        "counts": {"documents": len(docs), "figures": len(fig), "statements": len(claims), "flagged": len(flags)},
        "docs": [{"id": int(r.id), "t": r.title, "k": r.kind, "filed": r.filed, "pe": r.period_end, "url": r.source_url or ""}
                 for r in docs.itertuples()],
        "tiles": tiles, "insights": insights, "labels": labels, "table": TABLE, "metrics": rows,
        "guidance": guid, "claims": cl, "track": track, "changed": changed,
        "risks": {"changes": changes, "headwinds": headwinds, "counts": rf_counts, "all": all_rf},
        "figures": figures, "passages": passages, "report": rep["html"], "report_md": rep["markdown"],
    }


def period_month(d: str) -> str:
    return ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][int(d[5:7]) - 1] + " " + d[:4]


def times(n: int) -> str:
    return "once" if n == 1 else "twice" if n == 2 else f"{n} times"


SMALL = 4  # fewer judged guides than this and the page says the record is too short to read much into


def track_record(gtrack: pd.DataFrame, claims: pd.DataFrame, con=None) -> dict:
    """How management's words compared with what it later reported, as counts with the rows behind them.

    Guidance: every target period with a reported result, judged on the last range given before the
    result (as the tracker does) and also on the first range given, since a range raised three times
    and then beaten says less than a first range beaten. Revisions: each update to an earlier range.
    Statements: the commentary check's verdicts, grouped. No score or grade: the counts are the record."""
    rows, pending = [], []
    if not gtrack.empty:
        g = gtrack.sort_values(["metric_key", "target_end", "target_months", "filed"])
        for _, grp in g.groupby(["metric_key", "target_end", "target_months"], sort=False):
            last, first = grp.iloc[-1], grp.iloc[0]
            if last["outcome"] not in ("Above range", "Within range", "Below range"):
                if len(grp) > 1:  # an open target that has already been revised: the path so far
                    pending.append({"metric": _short(con, last["metric_label"]) if con is not None else last["metric_label"],
                                    "target": last["target_period"], "tend": last["target_end"],
                                    "path": [{"lo": _num(r.low), "hi": _num(r.high), "filed": r.filed, "status": r.status,
                                              "pid": int(r.passage_id)} for r in grp.itertuples()]})
                continue
            act = float(last["actual"])
            fmid = (first["low"] + first["high"]) / 2
            rows.append({"metric": _short(con, last["metric_label"]) if con is not None else last["metric_label"],
                         "target": last["target_period"], "tend": last["target_end"], "tmo": int(last["target_months"]),
                         "lo": _num(last["low"]), "hi": _num(last["high"]), "filed": last["filed"],
                         "first_lo": _num(first["low"]), "first_hi": _num(first["high"]), "first_filed": first["filed"],
                         "updates": int(len(grp) - 1), "actual": act, "outcome": last["outcome"],
                         "vs_mid": _num(last["vs_mid_pct"]), "first_vs_mid": (act / fmid - 1) if fmid else None,
                         "first_outcome": "Above range" if act > first["high"] else "Below range" if act < first["low"] else "Within range",
                         "pid": int(last["passage_id"]), "first_pid": int(first["passage_id"]),
                         "afig": int(last["actual_figure_id"]) if pd.notna(last["actual_figure_id"]) else None})
    rows.sort(key=lambda r: (r["tend"], r["tmo"], r["metric"]))
    n = len(rows)
    outcomes = {k: sum(1 for r in rows if r["outcome"] == k) for k in ("Above range", "Within range", "Below range")}
    first = {k: sum(1 for r in rows if r["first_outcome"] == k) for k in ("Above range", "Within range", "Below range")}
    vs = [r["vs_mid"] for r in rows if r["vs_mid"] is not None]
    fvs = [r["first_vs_mid"] for r in rows if r["first_vs_mid"] is not None]
    rev = {}
    if not gtrack.empty:
        for s_ in gtrack["status"]:
            if s_ != "Initiated":
                rev[s_] = rev.get(s_, 0) + 1
    vc = claims["verdict"].value_counts().to_dict() if not claims.empty else {}
    stmts = {"checked": int(len(claims)),
             "consistent": int(vc.get("Supported", 0) + vc.get("Matches filing", 0)),
             "definition": int(vc.get("Definition differs", 0)),
             "disagree": int(vc.get("Contradicted", 0) + vc.get("Differs from filing", 0) + vc.get("Mixed", 0)),
             "unchecked": int(vc.get("Not checkable", 0))}

    lines = []
    if n:
        a, b = outcomes["Above range"], outcomes["Below range"]
        avg = sum(vs) / len(vs) * 100 if vs else 0
        lines.append(f"Results came in above the final guided range {a} of {n} times" +
                     (f" and below it {times(b)}" if b else ", never below it") +
                     f", on average {abs(avg):.1f}% {'above' if avg >= 0 else 'below'} the midpoint.")
        upd = [r for r in rows if r["updates"]]
        if upd and fvs:
            favg = sum(fvs) / len(fvs) * 100
            lines.append(f"Against the first range given for each period the gap is {abs(favg):.1f}% "
                         f"{'above' if favg >= 0 else 'below'} the midpoint; {first['Above range']} of {n} beat even that.")
    up, down = rev.get("Raised", 0), rev.get("Lowered", 0)
    if up or down or rev:
        held = rev.get("Maintained", 0) + rev.get("Narrowed", 0) + rev.get("Widened", 0)
        lines.append(f"Of {sum(rev.values())} updates to an earlier range, {up} raised it, {down} lowered it"
                     + (f" and {held} kept or reshaped it." if held else "."))
    rng = lambda x: fmt(x["lo"], "USD") + ("" if x["lo"] == x["hi"] else " to " + fmt(x["hi"], "USD"))
    for pnd in pending[:2]:
        pa = pnd["path"]
        cnt = {}
        for x in pa[1:]:
            cnt[x["status"]] = cnt.get(x["status"], 0) + 1
        if len(cnt) == 1:
            moved = f"{next(iter(cnt)).lower()} {times(len(pa) - 1)}"
        else:
            moved = f"updated {times(len(pa) - 1)} (" + ", ".join(f"{k.lower()} {times(v)}" for k, v in cnt.items()) + ")"
        lines.append(f"Still open: the {pnd['target']} {pnd['metric']} "
                     f"outlook, {moved} so far, from {rng(pa[0])} ({period_month(pa[0]['filed'])}) to {rng(pa[-1])} ({period_month(pa[-1]['filed'])}).")
    if stmts["checked"]:
        lines.append(f"Of {stmts['checked']} statements about results, {stmts['disagree']} disagree with the reported figures"
                     + (f" and {stmts['definition']} use the company's own definition of a standard measure." if stmts["definition"] else "."))
    return {"rows": rows, "pending": pending, "judged": n, "outcomes": outcomes, "first": first,
            "avg_vs_mid": (sum(vs) / len(vs)) if vs else None, "avg_first_vs_mid": (sum(fvs) / len(fvs)) if fvs else None,
            "revisions": rev, "statements": stmts, "small": n < SMALL, "lines": lines}


def export_docs(con, budget: int = 2_600_000) -> dict:
    """Every passage of every document, for the Documents tab (open a filing, search inside it).
    Sent separately and only when asked for, so the main answer stays small. Short documents keep
    everything; what they leave of the budget is shared among the long ones, and a document that
    still runs over is cut at a passage boundary and listed in "cut"."""
    docs = db.df(con, "SELECT id FROM documents ORDER BY filed, id")
    pas = db.df(con, "SELECT id, doc_id, kind, section, page, text, rows_json FROM passages ORDER BY doc_id, ord")
    built = {}
    for d in docs["id"]:
        items = []
        for r in pas[pas["doc_id"] == d].itertuples():
            item = {"id": int(r.id), "s": (r.section or "").split(" > ")[-1][:90], "pg": int(r.page) if pd.notna(r.page) else None}
            if r.kind == "table" and r.rows_json:
                item["rows"] = [[c[:60] for c in row[:9]] for row in json.loads(r.rows_json)[:60]]
                size = sum(len(c) + 3 for row in item["rows"] for c in row) + 40
            else:
                item["t"] = r.text
                size = len(r.text) + 40
            items.append((size, item))
        built[int(d)] = items
    need = {d: sum(s for s, _ in items) for d, items in built.items()}
    left, open_ = budget, sorted(need, key=need.get)
    cap = {}
    while open_:  # water filling: the smallest documents first, each up to an equal share of what is left
        share = left // len(open_)
        d = open_.pop(0)
        cap[d] = min(need[d], share)
        left -= cap[d]
    out, cut = {}, []
    for d, items in built.items():
        keep, used = [], 0
        for size, item in items:
            if used + size > cap[d]:
                cut.append(d)
                break
            used += size
            keep.append(item)
        out[d] = keep
    return {"passages": out, "cut": cut}

def _short(con, label: str) -> str:
    if len(label) <= 40:
        return label
    for p in db.df(con, "SELECT text FROM passages WHERE text LIKE '%considers%to be its%' LIMIT 20")["text"]:
        mm = re.search(r"considers (.+?) to be its ([A-Za-z \-]{3,50})", p)
        if mm and G.norm_label(mm.group(1)) == G.norm_label(label):
            return mm.group(2).strip().capitalize()
    return label[:38].rsplit(" ", 1)[0] + "\u2026"


if __name__ == "__main__":  # python -m copilot.webexport data/toast/demo.db web/toast.json
    import sys
    con = db.connect(sys.argv[1])
    out = export(con)
    out["ticker"] = "TOST"
    with open(sys.argv[2], "w") as f:
        json.dump(out, f, separators=(",", ":"))
    docs_path = sys.argv[2].replace(".json", "-docs.json")
    with open(docs_path, "w") as f:
        json.dump(export_docs(con), f, separators=(",", ":"))
    print(sys.argv[2], len(json.dumps(out)) // 1024, "KB;", docs_path)

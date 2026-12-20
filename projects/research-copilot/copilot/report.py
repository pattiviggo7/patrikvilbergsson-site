"""Draft research report: every figure carries a numbered citation to its source cell or passage.

The report is assembled from the database by code. If an API key is set, Claude may write the
opening summary, but only from the same computed facts, and the draft is rejected (and the rule
written summary used) if it contains any number that is not one of those facts.
Output: Markdown and standalone HTML, from the same blocks.
"""
from __future__ import annotations

import html
import json
from datetime import date

import pandas as pd

from . import db, guidance as G
from .metrics import ALL_LABELS, period_label


class Citations:
    def __init__(self, con):
        self.con = con
        self.order, self.items = {}, []
        self.fig = db.df(con, "SELECT f.id, f.doc_id, f.passage_id, f.label, f.row_idx, f.col_idx, f.anchor, f.method FROM figures f")
        self.fig = self.fig.set_index("id")
        self.pas = db.df(con, "SELECT id, doc_id, section, page FROM passages").set_index("id")
        self.docs = db.df(con, "SELECT id, title, source_url, filed FROM documents").set_index("id")

    def _key_for_fig(self, fid):
        r = self.fig.loc[fid]
        return ("p", int(r.passage_id)) if pd.notna(r.passage_id) else ("d", int(r.doc_id))

    def cite_figures(self, ids) -> str:
        nums = []
        for fid in [int(x) for x in str(ids).split(",") if x.strip()]:
            if fid not in self.fig.index:
                continue
            r = self.fig.loc[fid]
            key = ("f", int(r.doc_id), int(r.passage_id) if pd.notna(r.passage_id) else None, r.label)
            nums.append(self._register(key, doc_id=int(r.doc_id), passage_id=r.passage_id, row=r.label, anchor=r.anchor,
                                       method=r.method))
        nums = sorted(set(nums))
        return "[" + ",".join(str(n) for n in nums) + "]" if nums else ""

    def cite_passage(self, pid) -> str:
        if pid is None or pd.isna(pid) or int(pid) not in self.pas.index:
            return ""
        p = self.pas.loc[int(pid)]
        return "[" + str(self._register(("p", int(pid)), doc_id=int(p.doc_id), passage_id=pid)) + "]"

    def _register(self, key, doc_id, passage_id=None, row=None, anchor=None, method=None):
        if key in self.order:
            return self.order[key]
        n = len(self.items) + 1
        self.order[key] = n
        d = self.docs.loc[doc_id]
        loc = []
        if passage_id is not None and pd.notna(passage_id) and int(passage_id) in self.pas.index:
            p = self.pas.loc[int(passage_id)]
            if pd.notna(p.page):
                loc.append(f"p. {int(p.page)}")
            if p.section:
                loc.append(str(p.section).split(" > ")[-1][:80])
        if row:
            loc.append(f"row \u201c{row}\u201d")
        if method == "xbrl":
            loc.append("inline XBRL")
        url = d.source_url + (f"#{anchor}" if anchor and d.source_url else "")
        self.items.append({"n": n, "doc": d.title, "loc": ", ".join(loc), "url": url})
        return n


def fmt_value(v, unit):
    if v is None or pd.isna(v):
        return "n/a"
    if unit == "pct":
        return f"{v*100:.1f}%"
    if unit == "USD/share":
        return f"${v:.2f}"
    if unit == "USD":
        return f"-${abs(v)/1e6:,.0f}m" if v < 0 else f"${v/1e6:,.0f}m"
    return f"{v:,.0f}"


KEY_ROWS = ["revenue", "gross_margin", "operating_income", "operating_margin", "net_income", "adj_ebitda",
            "adj_ebitda_margin", "sbc", "adj_ebitda_less_sbc", "fcf", "fcf_margin"]


def build(con, use_llm=None) -> dict:
    company = db.get_meta(con, "company", "") or "Company"
    fy = db.get_meta(con, "fy_end_month", 12)
    met = db.df(con, "SELECT * FROM metrics")
    docs = db.df(con, "SELECT id, name, kind, title, filed, period_end, source_url FROM documents")
    fig = db.df(con, "SELECT * FROM figures")
    cites = Citations(con)
    blocks = []
    q = met[met["months"] == 3]
    if q.empty:
        return {"markdown": "No quarterly figures found yet.", "html": "<p>No quarterly figures found yet.</p>", "sources": []}
    latest = q[q["metric"] == "revenue"]["period_end"].max()
    yago = str(int(latest[:4]) - 1) + latest[4:]
    lp, yp = period_label(latest, 3, fy), period_label(yago, 3, fy)

    def m(metric, end, months=3):
        r = met[(met["metric"] == metric) & (met["period_end"] == end) & (met["months"] == months)]
        return None if r.empty else r.iloc[0]

    blocks.append(("h1", f"{company}: research draft, {lp}"))
    blocks.append(("meta", f"Generated {date.today().isoformat()} from {len(docs)} documents. "
                           "Draft for analyst review; every figure is cited to its source. Not investment advice."))

    # facts used by the summary, each pre-formatted so the LLM check can match them exactly
    facts, allowed = [], set()

    def fact(text, *vals):
        facts.append(text)
        for v in vals:
            for tok in __import__("re").findall(r"\d[\d,]*(?:\.\d+)?", v):
                allowed.add(tok.replace(",", ""))

    rev, rev0 = m("revenue", latest), m("revenue", yago)
    om, om0 = m("operating_margin", latest), m("operating_margin", yago)
    ae, sbc = m("adj_ebitda", latest), m("sbc", latest)
    fcf = m("fcf", latest)
    summary_bits = []
    if rev is not None and rev0 is not None:
        g = rev.value / rev0.value - 1
        s = f"Revenue was {fmt_value(rev.value, 'USD')} in {lp}, up {g*100:.0f}% on {yp}"
        summary_bits.append(s + " " + cites.cite_figures(rev.figure_ids) + "."); fact(s, fmt_value(rev.value, "USD"), f"{g*100:.0f}")
    if om is not None and om0 is not None:
        s = f"GAAP operating margin moved from {fmt_value(om0.value, 'pct')} to {fmt_value(om.value, 'pct')}"
        summary_bits.append(s + " " + cites.cite_figures(om.figure_ids) + "."); fact(s, fmt_value(om0.value, "pct"), fmt_value(om.value, "pct"))
    if ae is not None and sbc is not None:
        s = (f"Company defined Adjusted EBITDA was {fmt_value(ae.value, 'USD')}, which adds back stock based pay of "
             f"{fmt_value(sbc.value, 'USD')}")
        summary_bits.append(s + " " + cites.cite_figures(f"{ae.figure_ids},{sbc.figure_ids}") + ".")
        fact(s, fmt_value(ae.value, "USD"), fmt_value(sbc.value, "USD"))
    if fcf is not None:
        s = f"Free cash flow was {fmt_value(fcf.value, 'USD')}"
        summary_bits.append(s + " " + cites.cite_figures(fcf.figure_ids) + "."); fact(s, fmt_value(fcf.value, "USD"))

    gtrack = G.track(db.df(con, "SELECT * FROM guidance"), docs, fig)
    if not gtrack.empty:
        judged = gtrack[gtrack["outcome"].isin(["Above range", "Within range", "Below range"]) & gtrack["is_latest"]]
        if len(judged):
            above = int((judged["outcome"] == "Above range").sum())
            s = f"Reported results came in above the guided range {above} of {len(judged)} times"
            summary_bits.append(s + "."); fact(s, str(above), str(len(judged)))
    claims = db.df(con, "SELECT * FROM claims")
    flagged = claims[claims["verdict"].isin(["Contradicted", "Definition differs", "Mixed", "Differs from filing"])]
    s = f"The commentary check tested {len(claims)} management statements and flagged {len(flagged)} for review"
    summary_bits.append(s + "."); fact(s, str(len(claims)), str(len(flagged)))

    summary = " ".join(summary_bits)
    summary_source = "rules"
    if use_llm is not None and use_llm.available:
        text, err = use_llm.summary(facts, allowed, company)
        if text:
            summary, summary_source = text, "Claude (numbers checked against the computed figures)"
    blocks.append(("h2", "Summary"))
    blocks.append(("p", summary))
    blocks.append(("note", f"Summary written by {summary_source}."))

    # key figures
    blocks.append(("h2", f"Key figures, {lp} versus {yp}"))
    rows = []
    for k in KEY_ROWS:
        a, b = m(k, latest), m(k, yago)
        if a is None:
            continue
        chg = ""
        if b is not None:
            if a.unit == "pct":
                chg = f"{(round(a.value, 3) - round(b.value, 3))*100:+.1f} pts"
            elif b.value:
                chg = f"{(a.value / b.value - 1)*100:+.0f}%" if b.value > 0 else ""
        src = cites.cite_figures(a.figure_ids)
        note = "derived" if a.method == "derived" else ("computed" if a.method == "computed" else "reported")
        rows.append([ALL_LABELS.get(k, k), fmt_value(a.value, a.unit), fmt_value(b.value, b.unit) if b is not None else "n/a",
                     chg, f"{note} {src}"])
    blocks.append(("table", ["Metric", lp, yp, "Change", "Source"], rows))

    # trend
    qs = sorted(q[q["metric"] == "revenue"]["period_end"].unique())[-8:]
    trow = []
    for k in ["revenue", "gross_margin", "operating_margin", "adj_ebitda_margin", "sbc_pct_revenue", "fcf_margin"]:
        r = [ALL_LABELS.get(k, k)]
        for e in qs:
            x = m(k, e)
            r.append(fmt_value(x.value, x.unit) if x is not None else "")
        trow.append(r)
    blocks.append(("h2", "Eight quarter trend"))
    blocks.append(("table", ["Metric"] + [period_label(e, 3, fy) for e in qs], trow))

    # guidance
    if not gtrack.empty:
        blocks.append(("h2", "Guidance tracker"))
        rows = []
        for r in gtrack.sort_values(["metric_label", "target_end", "filed"]).itertuples():
            rng = f"{fmt_value(r.low, 'USD')} to {fmt_value(r.high, 'USD')}"
            out = r.outcome if r.is_latest else "superseded"
            act = fmt_value(r.actual, "USD") if r.actual is not None and not pd.isna(r.actual) else ""
            label = r.metric_label if len(r.metric_label) <= 48 else r.metric_label[:46].rsplit(" ", 1)[0] + "\u2026"
            rows.append([label, r.target_period, r.filed, rng, r.status, act, out, cites.cite_passage(r.passage_id)])
        blocks.append(("table", ["Metric", "For", "Given", "Range", "Revision", "Actual", "Outcome", "Source"], rows))

    # commentary check
    blocks.append(("h2", "Management commentary versus reported results"))
    if flagged.empty:
        blocks.append(("p", "No statement contradicted the reported figures."))
    for c in flagged.itertuples():
        blocks.append(("flag", c.verdict, f"\u201c{c.quote}\u201d {cites.cite_passage(c.passage_id)}", c.explanation))
    ok = claims[claims["verdict"].isin(["Supported", "Matches filing"])]
    blocks.append(("p", f"{len(ok)} further statements were confirmed by the figures (see the app for each one)."))

    # risks
    risks = db.df(con, "SELECT * FROM risks")
    if not risks.empty:
        blocks.append(("h2", "Risks"))
        ch = risks[risks["status"].isin(["New", "Reworded", "Dropped next year", "Added in quarterly update"])]
        rf = risks[risks["source_kind"] == "risk_factor"]
        latest_rf = rf[rf["status"].isin(["New", "Reworded", "Unchanged", "Baseline"])]
        blocks.append(("p", f"{len(latest_rf)} risk factor headings read from annual reports. Changes year over year:"))
        for r in ch.itertuples():
            blocks.append(("li", f"{r.status}: {r.heading} {cites.cite_passage(r.passage_id)}"))
        com = risks[risks["source_kind"] == "commentary"].drop_duplicates("heading")
        if not com.empty:
            blocks.append(("p", "Headwinds management raised in its own commentary:"))
            for r in com.head(8).itertuples():
                blocks.append(("li", f"{r.category}: {r.heading} {cites.cite_passage(r.passage_id)}"))

    blocks.append(("h2", "Sources"))
    for it in cites.items:
        blocks.append(("src", it))
    return {"markdown": to_markdown(blocks), "html": to_html(blocks, company), "sources": cites.items, "blocks": blocks}


def to_markdown(blocks):
    out = []
    for b in blocks:
        t = b[0]
        if t == "h1":
            out.append(f"# {b[1]}\n")
        elif t == "h2":
            out.append(f"\n## {b[1]}\n")
        elif t in ("p", "meta"):
            out.append(b[1] + "\n")
        elif t == "note":
            out.append(f"_{b[1]}_\n")
        elif t == "li":
            out.append(f"* {b[1]}")
        elif t == "flag":
            out.append(f"* **{b[1]}**: {b[2]}  \n  {b[3]}")
        elif t == "table":
            hdr, rows = b[1], b[2]
            out.append("| " + " | ".join(hdr) + " |")
            out.append("|" + "|".join("---" for _ in hdr) + "|")
            for r in rows:
                out.append("| " + " | ".join(str(x) for x in r) + " |")
            out.append("")
        elif t == "src":
            it = b[1]
            link = f" <{it['url']}>" if it["url"] else ""
            out.append(f"{it['n']}. {it['doc']}, {it['loc']}.{link}")
    return "\n".join(out)


def to_html(blocks, title):
    e = html.escape
    out = [f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><title>{e(title)} research draft</title>",
           "<meta name='viewport' content='width=device-width,initial-scale=1'>",
           "<style>body{font:15px/1.55 -apple-system,Segoe UI,Roboto,sans-serif;max-width:880px;margin:32px auto;padding:0 18px;color:#1b2430}"
           "h1{font-size:24px}h2{font-size:18px;margin-top:28px;border-bottom:1px solid #e2e6ec;padding-bottom:4px}"
           "table{border-collapse:collapse;width:100%;font-size:13px;margin:8px 0}th,td{border-bottom:1px solid #e9edf2;padding:5px 6px;text-align:right}"
           "th:first-child,td:first-child{text-align:left}.meta,.note{color:#5b6675;font-size:13px}.flag{margin:10px 0;padding:8px 10px;border-left:3px solid #d97706;background:#fff8eb}"
           ".flag b{color:#b45309}ol.src{font-size:12.5px;color:#3a4552}a{color:#1d5fd1}</style></head><body>"]
    in_list = False
    for b in blocks:
        t = b[0]
        if t != "li" and in_list:
            out.append("</ul>"); in_list = False
        if t == "h1":
            out.append(f"<h1>{e(b[1])}</h1>")
        elif t == "h2":
            out.append(f"<h2>{e(b[1])}</h2>")
            if b[1] == "Sources":
                out.append("<ol class='src'>")
        elif t == "p":
            out.append(f"<p>{e(b[1])}</p>")
        elif t in ("meta", "note"):
            out.append(f"<p class='{t}'>{e(b[1])}</p>")
        elif t == "li":
            if not in_list:
                out.append("<ul>"); in_list = True
            out.append(f"<li>{e(b[1])}</li>")
        elif t == "flag":
            out.append(f"<div class='flag'><b>{e(b[1])}</b>: {e(b[2])}<br>{e(b[3])}</div>")
        elif t == "table":
            out.append("<table><thead><tr>" + "".join(f"<th>{e(h)}</th>" for h in b[1]) + "</tr></thead><tbody>")
            for r in b[2]:
                out.append("<tr>" + "".join(f"<td>{e(str(x))}</td>" for x in r) + "</tr>")
            out.append("</tbody></table>")
        elif t == "src":
            it = b[1]
            link = f" <a href='{e(it['url'])}' rel='noopener'>source</a>" if it["url"].startswith("https://") else ""
            out.append(f"<li>{e(it['doc'])}, {e(it['loc'])}.{link}</li>")
    if in_list:
        out.append("</ul>")
    out.append("</ol></body></html>")
    return "".join(out)

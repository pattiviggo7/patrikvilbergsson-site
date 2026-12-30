"""Run the whole workflow: ingest documents, then rebuild every analysis table.

    python3 -m copilot.pipeline --demo                 # build data/toast/demo.db from the raw filings
    python3 -m copilot.pipeline file1.pdf file2.htm    # analyse your own documents into workspace.db
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import pandas as pd

from . import claims as C
from . import db, extract, guidance as G, ingest, metrics as M, risks as R

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def ingest_file(con, data: bytes, name: str, **meta) -> int:
    doc = ingest.load(data, name, **meta)
    doc_id, o2i = db.add_document(con, doc, keep_raw=doc.fmt == "pdf")
    fix_units(doc)
    figs = extract.from_xbrl(doc, doc_id, o2i) + extract.from_tables(doc, doc_id, o2i)
    db.insert_rows(con, "figures", figs)
    for p in doc.passages:
        if p.kind == "table":
            con.execute("UPDATE passages SET unit=? WHERE id=?", (p.unit, o2i[p.order]))
    con.commit()
    if not doc.period_end and figs:
        # most common quarter end the document reports, as its period
        f = pd.DataFrame(figs)
        f = f[f["months"].isin([3, 12])]
        if not f.empty:
            pe = f["period_end"].max()
            con.execute("UPDATE documents SET period_end=? WHERE id=?", (pe, doc_id)); con.commit()
    return doc_id


def fix_units(doc):
    """Tables whose '(in millions)' note sits too far above them: learn the scale from the XBRL tags in
    their cells, or else use the scale most other tables in the document state."""
    from collections import Counter
    from . import tables as T
    by_order = {p.order: p for p in doc.passages}
    learned = {}
    for f in doc.ixbrl:
        cell = f.get("cell")
        if not cell or f["unit"].lower() != "usd" or not f["value"]:
            continue
        p = by_order.get(cell[0])
        if p is None or not p.rows or cell[1] >= len(p.rows) or cell[2] >= len(p.rows[cell[1]]):
            continue
        shown = T.parse_number(p.rows[cell[1]][cell[2]])
        if shown and shown[0]:
            ratio = abs(f["value"] / shown[0])
            for scale in (1.0, 1e3, 1e6, 1e9):
                if abs(ratio / scale - 1) < 0.01:
                    learned.setdefault(cell[0], Counter())[scale] += 1
    stated = Counter(p.unit for p in doc.passages if p.kind == "table" and p.periods and p.unit and p.unit > 1)
    default = stated.most_common(1)[0][0] if stated else None
    for p in doc.passages:
        if p.kind != "table":
            continue
        if p.order in learned:
            p.unit = learned[p.order].most_common(1)[0][0]
        elif (p.unit or 1) == 1 and default and p.periods and "per share" not in p.text[:200].lower():
            p.unit = default


def analyze(con, fy_end_month: int = 12, llm=None, company: str = "") -> dict:
    db.reset_analysis(con)
    docs = db.df(con, "SELECT id, name, kind, title, filed, period_end, source_url, fmt FROM documents ORDER BY filed, id")
    pas = db.df(con, "SELECT id, doc_id, ord, kind, section, page, text, bold, rows_json FROM passages ORDER BY doc_id, ord")
    fig = db.df(con, "SELECT * FROM figures")
    stats = {"documents": len(docs), "passages": len(pas), "figures": len(fig), "llm_items": 0, "llm_dropped": 0}

    # 1. metrics
    met = M.build(fig, docs, fy_end_month)
    if not met.empty:
        cols = ["metric", "label", "period", "period_end", "months", "value", "unit", "method", "formula", "figure_ids",
                "doc_id", "passage_id", "n_agree", "n_sources"]
        db.insert_rows(con, "metrics", met[cols].astype(object).where(met[cols].notna(), None).to_dict("records"))
    stats["metrics"] = len(met)

    llm_items = {}
    if llm is not None and llm.available:
        for d in docs.itertuples():
            p = pas[pas["doc_id"] == d.id]
            com = C.commentary_passages(p, d.kind)
            if d.kind in ("earnings_release", "transcript", "presentation", "other"):
                com = p[p["kind"] == "text"]
            kept, dropped = llm.extract([(int(r.id), r.text) for r in com.itertuples()], company, d.title)
            llm_items[d.id] = kept
            stats["llm_items"] += len(kept); stats["llm_dropped"] += len(dropped)

    # 2. guidance
    grows = []
    for d in docs.itertuples():
        p = pas[pas["doc_id"] == d.id]
        for g in G.parse_doc(p, fy_end_month):
            grows.append({"doc_id": int(d.id), **g})
        for it in llm_items.get(d.id, []):
            if it["kind"] != "guidance" or not it.get("guidance_period"):
                continue
            tgt = _period_from_text(it["guidance_period"], fy_end_month)
            if not tgt:
                continue
            label = it.get("guidance_metric") or it["metric"]
            if any(x["doc_id"] == d.id and G.norm_label(x["metric_label"]) == G.norm_label(label) and x["target_end"] == tgt[0]
                   for x in grows):
                continue
            grows.append({"doc_id": int(d.id), "passage_id": it["passage_id"], "metric_label": label,
                          "metric_key": G.norm_label(label), "target_period": M.period_label(tgt[0], tgt[1], fy_end_month),
                          "target_end": tgt[0], "target_months": tgt[1], "low": it["guidance_low"],
                          "high": it.get("guidance_high") or it["guidance_low"], "unit": "USD", "stated_prior_low": None,
                          "stated_prior_high": None, "quote": it["quote"], "method": "llm"})
    db.insert_rows(con, "guidance", grows)
    stats["guidance"] = len(grows)

    # 3. risks: risk factor headings, compared across the two latest annual reports
    rrows = []
    annual = docs[docs["kind"] == "10-K"].sort_values("filed")
    by_doc = {}
    for d in docs.itertuples():
        p = pas[pas["doc_id"] == d.id]
        if d.kind in ("10-K", "10-Q"):
            by_doc[d.id] = R.risk_factors(p)
        for r in R.commentary(p, d.kind):
            rrows.append({"doc_id": int(d.id), **r, "status": None})
        for it in llm_items.get(d.id, []):
            if it["kind"] == "risk" and not any(x["heading"] == it["quote"] for x in rrows):
                rrows.append({"doc_id": int(d.id), "passage_id": it["passage_id"], "heading": it["quote"],
                              "category": it.get("risk_theme") or R.theme(it["quote"]), "source_kind": "commentary",
                              "status": None, "method": "llm"})
    prev = None
    for d in annual.itertuples():
        cur = by_doc.get(d.id, [])
        if prev is not None:
            status, dropped = R.compare([x["heading"] for x in by_doc.get(prev, [])], [x["heading"] for x in cur])
            for x, s in zip(cur, status):
                x["status"] = s
            for h in dropped:
                old = next(x for x in by_doc[prev] if x["heading"] == h)
                rrows.append({"doc_id": int(prev), **old, "status": "Dropped next year"})
        else:
            for x in cur:
                x["status"] = "Baseline"
        for x in cur:
            rrows.append({"doc_id": int(d.id), **x})
        prev = d.id
    for d in docs[docs["kind"] == "10-Q"].itertuples():
        for x in by_doc.get(d.id, []):
            rrows.append({"doc_id": int(d.id), **x, "status": "Added in quarterly update"})
    db.insert_rows(con, "risks", [{k: r.get(k) for k in ("doc_id", "passage_id", "heading", "category", "source_kind", "status", "method")} for r in rrows])
    stats["risks"] = len(rrows)

    # 4. claims: commentary versus the numbers
    met_df = db.df(con, "SELECT * FROM metrics")
    crows = []
    for d in docs.itertuples():
        if not d.period_end:
            continue
        p = pas[pas["doc_id"] == d.id]
        found = C.find_claims(p, d.kind, d.period_end, fy_end_month)
        for it in llm_items.get(d.id, []):
            if it["kind"] != "claim" or it["metric"] == "other" or it["direction"] == "none" and it["stated_value"] is None:
                continue
            if any(f["quote"] == it["quote"] and f["metric"] == it["metric"] for f in found):
                continue
            found.append({"passage_id": it["passage_id"], "quote": it["quote"], "metric": it["metric"],
                          "direction": "level" if it["direction"] == "none" else it["direction"],
                          "stated_value": it["stated_value"], "stated_unit": it["stated_unit"], "basis": "unspecified",
                          "sequential": "sequential" in it["quote"].lower(), "months": 3 if d.kind != "10-K" else 12,
                          "method": "llm"})
        seen = set()
        for c in found:
            k = (c["quote"], c["metric"])
            if k in seen:
                continue
            seen.add(k)
            res = C.check(c, met_df, d.period_end, p, fy_end_month, doc_figures=fig[fig["doc_id"] == d.id])
            crows.append({"doc_id": int(d.id), "passage_id": c["passage_id"], "quote": c["quote"], "metric": c["metric"],
                          "direction": c["direction"], "stated_value": c.get("stated_value"), "basis": c.get("basis"),
                          "verdict": res["verdict"], "explanation": res["explanation"],
                          "evidence_json": json.dumps({"evidence": json.loads(res["evidence_json"]),
                                                       "definition_passage_id": res.get("definition_passage_id"),
                                                       "denominator_figure_id": res.get("denominator_figure_id"),
                                                       "period_end": c.get("period_end") or d.period_end,
                                                       "months": c.get("months", 3)}),
                          "method": c["method"]})
    db.insert_rows(con, "claims", crows)
    stats["claims"] = len(crows)
    db.set_meta(con, "stats", stats)
    db.set_meta(con, "company", company)
    db.set_meta(con, "fy_end_month", fy_end_month)
    return stats


def _period_from_text(s: str, fy_end_month=12):
    import re
    m = re.search(r"Q([1-4])\s*['’]?\s*((?:20)?\d\d)", s or "", re.I)
    if m:
        y = int(m.group(2)) + (2000 if len(m.group(2)) == 2 else 0)
        q = int(m.group(1))
        end_m = (fy_end_month + 3 * q - 1) % 12 + 1
        yy = y if end_m <= fy_end_month else y - 1
        import calendar
        return f"{yy}-{end_m:02d}-{calendar.monthrange(yy, end_m)[1]:02d}", 3
    m = re.search(r"(?:FY|full year|fiscal year)\s*((?:20)?\d\d)", s or "", re.I)
    if m:
        y = int(m.group(1)) + (2000 if len(m.group(1)) == 2 else 0)
        import calendar
        return f"{y}-{fy_end_month:02d}-{calendar.monthrange(y, fy_end_month)[1]:02d}", 12
    return None


def build_demo(db_path: str | None = None, use_llm=False) -> dict:
    base = os.path.join(HERE, "data", "toast")
    man = json.load(open(os.path.join(base, "manifest.json")))
    db_path = db_path or os.path.join(base, "demo.db")
    if os.path.exists(db_path):
        os.remove(db_path)
    con = db.connect(db_path)
    for d in man["documents"]:
        path = os.path.join(base, "raw", d["name"])
        if not os.path.exists(path):
            raise SystemExit(f"missing {path}: run python3 fetch_demo.py first")
        acc = d["accession"].replace("-", "")
        url = f"https://www.sec.gov/Archives/edgar/data/{d['cik']}/{acc}/{d['file']}"
        ingest_file(con, open(path, "rb").read(), d["name"], kind=d["kind"], title=d["title"], filed=d["filed"],
                    period_end=d["period_end"], source_url=url)
    llm = None
    if use_llm:
        from .llm import LLM
        llm = LLM(con)
    stats = analyze(con, man.get("fiscal_year_end_month", 12), llm=llm, company=f"{man['company']} ({man['ticker']})")
    con.execute("VACUUM")
    con.close()
    return stats


def build_ticker(ticker: str, con=None):
    """Any US filer: download its recent releases, 10-Q and 10-Ks from SEC EDGAR and analyse them."""
    from . import sec
    company, files = sec.fetch(ticker)
    con = con or db.connect()
    for i, (data, meta) in enumerate(files):
        ingest_file(con, data, f"{meta['kind']}_{meta['filed']}_{i}.htm", **meta)
    stats = analyze(con, company["fy_end_month"], company=f"{company['name']} ({company['ticker']})")
    return con, company, stats


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="*")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--llm", action="store_true", help="also use Claude (needs ANTHROPIC_API_KEY)")
    ap.add_argument("--db", default=None)
    ap.add_argument("--company", default="")
    a = ap.parse_args(argv)
    if a.demo:
        print(json.dumps(build_demo(a.db, a.llm), indent=1))
        return
    path = a.db or "workspace.db"
    con = db.connect(path)
    for f in a.files:
        ingest_file(con, open(f, "rb").read(), os.path.basename(f))
    llm = None
    if a.llm:
        from .llm import LLM
        llm = LLM(con)
    print(json.dumps(analyze(con, llm=llm, company=a.company), indent=1))


if __name__ == "__main__":
    sys.exit(main())

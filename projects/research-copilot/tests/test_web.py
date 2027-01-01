"""Tests for the live version on patrikvilbergsson.com: the rules that keep other companies' filings
from producing false flags, the export the page reads, and the input checks of api/research.py.
Sentences are made up ("Example Co"), shaped like real filing language.

    python3 -m pytest projects/research-copilot/tests -q
"""
import importlib.util
import io
import json
import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from copilot import changes as CH, claims as C, db, extract as E, guidance as G, metrics as M, sec, webexport  # noqa: E402


def test_unit_ids_are_normalised():
    for ref, want in [("usd", "USD"), ("U_USD", "USD"), ("iso4217_USD", "USD"), ("usdPerShare", "USD/share"),
                      ("U_iso4217USD_xbrlishares", "USD/share"), ("shares", "shares"), ("pure", "pct")]:
        assert E.unit_of(ref) == want, ref


def test_52_week_period_ends_file_under_the_month():
    assert M.norm_end("2026-10-25") == "2026-10-31"
    assert M.norm_end("2026-07-03") == "2026-06-30"   # a quarter ending in the first days of July is June's
    assert M.norm_end("2026-09-30") == "2026-09-30"


def test_release_quarter_from_filing_date():
    assert sec.last_quarter_end("2026-02-25", 1) == "2026-01-31"
    assert sec.last_quarter_end("2026-11-05", 12) == "2026-09-30"


def test_period_hints():
    assert C.period_hint("FY26 GAAP operating margin of 20.1%", "2026-04-30", 3, 1) == ("2026-01-31", 12)
    assert C.period_hint("Revenue in the second quarter of fiscal year 2025 rose", "2026-03-31", 3, 6) == ("2024-12-31", 3)
    assert C.period_hint("Net income for the first 24 weeks was $4.0 billion", "2026-02-28", 3, 8) == ("2026-02-28", 6)
    # the earliest period wins, except one introduced by "from" or "compared to" (the comparison)
    s = "Net income increased from $136 million during the six months ended June 30, 2025, to $280 million."
    assert C.period_hint(s, "2026-06-30", 3) == ("2026-06-30", 6)


def test_statements_about_parts_of_the_business_are_skipped():
    for s in ["Revenue in More Personal Computing was $14.3 billion and decreased 3%.",
              "Windows OEM and devices revenue decreased 22%.",
              "The EMEA operating segment reported operating income of $4,125 million.",
              "Non-GAAP operating income was $156.8 million, compared to $100.3 million.",
              "GAAP diluted net income per share of $2.47, up 13%.",
              "The net effect on our gross margin was an unfavorable impact of 1.1%.",
              "We focus on higher margin businesses, such as advertising."]:
        pas = pd.DataFrame([{"id": 1, "kind": "text", "section": "Item 7. MD&A", "ord": 1, "text": s}])
        assert C.find_claims(pas, "10-K", "2025-12-31") == [], s


def test_company_level_statements_are_still_found():
    c = C.claims_in_sentence("Total revenue increased 21% to $1,981 million.")
    assert c and c[0]["metric"] == "revenue" and c[0]["direction"] == "up"
    c = C.claims_in_sentence("The decrease in operating income was primarily driven by higher commodity costs.")
    assert c and c[0]["direction"] == "down"   # the subject decides, not "higher" later in the sentence


def test_conflicting_directions_in_one_document_are_dropped():
    pas = pd.DataFrame([{"id": 1, "kind": "text", "section": "Item 7. MD&A", "ord": 1,
                         "text": "The increase in operating income was driven by volume. The decrease in operating income was driven by costs."}])
    assert C.find_claims(pas, "10-K", "2025-12-31") == []


def test_outlook_headings_set_the_target_period():
    pas = pd.DataFrame([
        {"id": 1, "kind": "text", "section": "", "text": "Business Outlook Example Co is issuing guidance for the second quarter and full year of 2026."},
        {"id": 2, "kind": "text", "section": "", "text": "Second Quarter 2026:"},
        {"id": 3, "kind": "text", "section": "", "text": "Total revenue is expected to be in the range of $897.0 million to $898.0 million."},
        {"id": 4, "kind": "text", "section": "", "text": "Non-GAAP net income per common share is expected to be in the range of $3.00 to $3.02."},
        {"id": 5, "kind": "text", "section": "", "text": "Full Year 2026:"},
        {"id": 6, "kind": "text", "section": "", "text": "Total revenue is expected to be in the range of $3,700 million to $3,708 million."},
    ])
    g = G.parse_doc(pas, 12)
    assert [(x["metric_label"], x["target_period"], x["low"]) for x in g] == [
        ("Total revenue", "Q2 2026", 897e6), ("Total revenue", "FY 2026", 3700e6)]   # per share guidance is left out


def test_toast_export_has_what_the_page_needs():
    con = db.connect(os.path.join(os.path.dirname(HERE), "data", "toast", "demo.db"))
    d = webexport.export(con)
    for k in ("company", "counts", "docs", "tiles", "insights", "metrics", "guidance", "claims", "risks", "figures", "passages", "report"):
        assert k in d
    assert d["counts"]["figures"] == 5460
    # every clickable number resolves to a figure, and every figure to its passage
    for m in d["metrics"]:
        for i in m["ids"]:
            assert str(i) in d["figures"] or i in d["figures"]
    for f in d["figures"].values():
        assert f["pid"] in d["passages"]
    json.dumps(d)


def _api():
    spec = importlib.util.spec_from_file_location("research", os.path.join(HERE, "..", "..", "..", "api", "research.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class _Fake:
    """Drive the handler without a socket."""
    def __init__(self, mod, path, method="GET", body=b"", headers=None):
        h = mod.handler.__new__(mod.handler)
        h.path, h.headers, h.client_address = path, {"content-length": str(len(body)), **(headers or {})}, ("1.2.3.4", 0)
        h.rfile, h.wfile = io.BytesIO(body), io.BytesIO()
        h.status = None
        h.send_response = lambda code: setattr(h, "status", code)
        h.send_header = lambda *a: None
        h.end_headers = lambda: None
        (h.do_GET if method == "GET" else h.do_POST)()
        self.status, self.body = h.status, json.loads(h.wfile.getvalue() or b"{}")


def test_api_rejects_bad_input_without_calling_the_sec():
    mod = _api()
    assert _Fake(mod, "/api/research?ticker=<script>").status == 400
    assert _Fake(mod, "/api/research").status == 400
    assert _Fake(mod, "/api/research", "POST", b"x" * 10, {"x-filename": "evil.exe"}).status == 400
    big = _Fake(mod, "/api/research", "POST", b"", {"content-length": str(5 * 1024 * 1024), "x-filename": "a.pdf"})
    assert big.status == 413


def test_api_rate_limit():
    mod = _api()
    assert not any(mod.limited("9.9.9.9") for _ in range(mod.LIMIT))
    assert mod.limited("9.9.9.9")


def _toast():
    with open(os.path.join(os.path.dirname(HERE), "web", "toast.json")) as f:
        return json.load(f)


def test_typed_statement_uses_the_filing_checker():
    from copilot import livecheck
    d = _toast()
    seq = livecheck.test("Operating margin improved compared to last quarter", "2026-09-30", d["metrics"], d["fy"])["results"][0]
    assert seq["verdict"] == "Supported" and "prior quarter" in seq["why"]
    assert livecheck.test("Net income declined", "2026-09-30", d["metrics"], d["fy"])["results"][0]["verdict"] == "Contradicted"
    assert livecheck.test("GAAP operating margin of 26%", "2026-09-30", d["metrics"], d["fy"])["results"][0]["verdict"] == "Definition differs"
    assert livecheck.test("hello there", "2026-09-30", d["metrics"], d["fy"])["results"] == []
    assert livecheck.test("Revenue grew", "not a date", d["metrics"], d["fy"])["results"] == []


def test_typed_statement_ignores_malformed_metrics():
    from copilot import livecheck
    bad = [{"k": "revenue", "end": "x"}, {"k": "revenue", "end": "2026-09-30", "mo": 3, "v": "abc"}, "junk", {}]
    assert livecheck.frame([m for m in bad if isinstance(m, dict)]).empty


def test_document_export_keeps_every_passage_within_budget():
    con = db.connect(os.path.join(os.path.dirname(HERE), "data", "toast", "demo.db"))
    full = webexport.export_docs(con)
    assert full["cut"] == [] and len(full["passages"]) == 11
    small = webexport.export_docs(con, budget=200_000)
    assert small["cut"] and len(json.dumps(small)) < 400_000


def _pas(rows):
    return pd.DataFrame([{"id": i + 1, "kind": k, "text": t, "section": "", "rows_json": r} for i, (k, t, r) in enumerate(rows)])


def test_guidance_plus_or_minus_and_fiscal_quarter_heading():
    g = G.parse_doc(_pas([("text", "Example Co's outlook for the first quarter of fiscal 2027 is as follows:", None),
                          ("text", "\u2022 Revenue is expected to be $78.0 billion, plus or minus 2%.", None),
                          ("text", "\u2022 GAAP and non-GAAP gross margins are expected to be 74.9% and 75.0%, respectively, plus or minus 50 basis points.", None)]), 1)
    assert len(g) == 1 and g[0]["target_period"] == "Q1 2027" and g[0]["low"] == 76.44e9 and g[0]["high"] == 79.56e9


def test_guidance_heading_with_outlook_word_and_sub_bullets():
    g = G.parse_doc(_pas([("text", "Example Co is providing the following guidance:", None),
                          ("text", "\u2022 First Quarter 2026 Outlook:", None),
                          ("text", "\u25e6 Revenue between $951 million and $961 million.", None),
                          ("text", "\u25e6 Non-GAAP net income per share between $0.49 and $0.51.", None)]), 12)
    assert [(x["metric_label"], x["target_period"], x["low"]) for x in g] == [("Revenue", "Q1 2026", 951e6)]


def test_guidance_table():
    rows = json.dumps([["Q1 FY27 Guidance"], ["GAAP", "Non-GAAP"], ["Revenue", "$11.03 - $11.08 billion", "N/A"],
                       ["Revenue growth", "12% - 13%", "10% - 11%"], ["Diluted net income per share", "$1.77 - $1.79", "$3.11 - $3.13"]])
    g = G.parse_doc(_pas([("table", "", rows)]), 1)
    assert [(x["metric_label"], x["target_period"], x["low"], x["high"]) for x in g] == [("Revenue", "Q1 2027", 11.03e9, 11.08e9)]
    assert G.norm_label("Total revenues") == G.norm_label("Revenue") == "revenue"


def test_track_record_counts_and_sentences():
    t = _toast()["track"]
    assert t["judged"] == 10 and t["outcomes"]["Above range"] == 10 and not t["small"]
    assert t["statements"]["checked"] == sum(v for k, v in t["statements"].items() if k != "checked")
    assert any(l.startswith("Still open: the FY 2026 Adjusted EBITDA outlook, raised 3 times") for l in t["lines"])
    assert not any(w in " ".join(t["lines"]).lower() for w in ("grade", "score", "rating"))


def _txt(*paras, section="Item 2. Management's Discussion and Analysis"):
    return pd.DataFrame([{"id": i + 1, "kind": "text", "section": section, "text": t} for i, t in enumerate(paras)])


def test_changes_mask_numbers_dates_and_period_words():
    a = "During the six months ended June 30, 2026, the Company repurchased $159 million of its Class A common stock."
    b = "During the nine months ended September 30, 2026, the Company repurchased $486 million of its Class A common stock."
    assert CH.key(a) == CH.key(b)
    assert CH.key("In the second quarter of 2026 revenue grew 23% to $1.9 billion for Example Co.") == \
        CH.key("In the third quarter of 2026 revenue grew 21% to $2.0 billion for Example Co.")


def test_changes_sort_sentences_and_lead_with_first_read_topics():
    old = _txt("Example Co sells software to restaurants across the United States and Canada. "
               "During the six months ended June 30, 2026, the Company repurchased $159 million of its common stock. "
               "The Company has one reportable segment and one operating segment for all periods. "
               "Example Co has been engaged in ongoing discussions with the FTC about its fee disclosures.",
               "Gross margin improved because of lower hardware costs and better pricing on payments.presentation.These changes had no impact on results.")
    new = _txt("Example Co sells software to restaurants across the United States and Canada. "
               "During the nine months ended September 30, 2026, the Company repurchased $486 million of its common stock. "
               "Example Co engaged in negotiations with the FTC, but these negotiations were unsuccessful after several months. "
               "On October 29, 2026, the FTC filed a complaint against Example Co in federal court seeking monetary relief.",
               "Gross margin improved because of lower hardware costs and stronger pricing on payments.")
    c = CH.compare_docs(old, new)
    n = c["counts"]
    assert n["same"] == 1 and n["numbers"] == 1 and n["reworded"] == 1 and n["new"] == 2
    assert any("one reportable segment" in x["s"] for x in c["removed"])
    rw = c["reworded"][0]
    assert ["-", "better "] in rw["diff"] and ["+", "stronger "] in rw["diff"]
    lead = CH.lead({**c, "_all": c["new"] + c["removed"] + c["reworded"]})
    assert lead[0]["topic"] == "Litigation or regulator" and "filed a complaint" in lead[0]["s"] and "negotiations" in lead[0]["s"]
    assert len(lead) == 1  # one item per topic: the removed FTC paragraph does not repeat the topic


def test_changes_skip_risk_factor_text_in_the_lead_and_pair_one_release_per_quarter():
    old = _txt("Stockholders have brought securities class action lawsuits against software companies like us before.",
               section="Item 1A. RI SK FACTORS > Risks Related to Our Common Stock")
    new = _txt("Stockholders have recently brought many new securities class action lawsuits against software companies like us.",
               "Stockholders may also bring derivative lawsuits in the Court of Chancery against our directors, which is costly.",
               section="Item 1A. RI SK FACTORS > Risks Related to Our Common Stock")
    c = CH.compare_docs(old, new)
    assert c["counts"]["new"] >= 1 and CH.lead({**c, "_all": c["new"] + c["removed"] + c["reworded"]}) == []
    docs = pd.DataFrame([
        {"id": 1, "kind": "earnings_release", "title": "Q2 release", "filed": "2026-08-04", "period_end": "2026-06-30"},
        {"id": 2, "kind": "earnings_release", "title": "Q3 release", "filed": "2026-11-03", "period_end": "2026-09-30"},
        {"id": 3, "kind": "earnings_release", "title": "Q3 letter to staff", "filed": "2026-11-03", "period_end": "2026-09-30"},
        {"id": 4, "kind": "10-Q", "title": "10-Q Q2", "filed": "2026-08-05", "period_end": "2026-06-30"},
        {"id": 5, "kind": "10-K", "title": "10-K FY25", "filed": "2026-02-18", "period_end": "2025-12-31"},
        {"id": 6, "kind": "10-Q", "title": "10-Q Q3", "filed": "2026-11-04", "period_end": "2026-09-30"}])
    prs = CH.pairs(docs, {1: 100, 2: 110, 3: 12})
    assert [(k, a["id"], b["id"]) for k, a, b in prs] == [("earnings_release", 1, 2), ("10-Q", 4, 6)]

"""Find and download a company's recent filings from SEC EDGAR, for the "any ticker" mode.

Picks what an analyst reads first: the last four earnings releases (8-K item 2.02, exhibit 99.1),
the last three 10-Qs and the two latest 10-Ks (so risk factors can be compared year over year).
Stays well inside the SEC's fair access rule (at most 10 requests a second, a descriptive
User-Agent). The default User-Agent is generic; set SEC_USER_AGENT to your own contact string.
"""
from __future__ import annotations

from .metrics import norm_end, period_label

import json
import os
import re
import time
import urllib.request

UA = os.environ.get("SEC_USER_AGENT") or "patrikvilbergsson.com research copilot (https://patrikvilbergsson.com/research-copilot)"
_last = [0.0]


def get(url: str, timeout=20) -> bytes:
    wait = 0.12 - (time.time() - _last[0])  # under 10 requests a second
    if wait > 0:
        time.sleep(wait)
    _last[0] = time.time()
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "identity"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


_tickers = {}


def cik_for(ticker: str):
    t = ticker.strip().upper().replace(".", "-")
    if not _tickers:
        data = json.loads(get("https://www.sec.gov/files/company_tickers.json"))
        for row in data.values():
            _tickers[row["ticker"].upper()] = (int(row["cik_str"]), row["title"])
    return _tickers.get(t)


def _exhibit_991(cik: int, acc: str, primary: str = ""):
    base = f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace('-', '')}/"
    items = json.loads(get(base + "index.json"))["directory"]["item"]
    names = [i["name"] for i in items if i["name"].lower().endswith((".htm", ".html"))]
    for n in names:
        if re.search(r"ex(hibit)?[-_ ]?99[-_.]?0?1\b|ex991|exhibit991|dex991", n.lower()):
            return base + n
    # some filers name the release freely (e.g. "q3fy27pr.htm"): take the largest document that is not
    # the 8-K cover itself or an index page
    sized = [(int(i.get("size") or 0), i["name"]) for i in items if i["name"].lower().endswith((".htm", ".html"))
             and "index" not in i["name"].lower() and i["name"] != primary]
    sized.sort(reverse=True)
    return base + sized[0][1] if sized and sized[0][0] > 20_000 else None


def plan(ticker: str, n_releases=4):
    """Return (company dict, list of document dicts with url, kind, title, filed, period_end)."""
    hit = cik_for(ticker)
    if not hit:
        raise LookupError(f"No SEC filer found for ticker {ticker.upper()}")
    cik, name = hit
    sub = json.loads(get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json"))
    r = sub["filings"]["recent"]
    fy_end = sub.get("fiscalYearEnd") or "1231"
    rows = [dict(form=r["form"][i], filed=r["filingDate"][i], period=r["reportDate"][i], items=r["items"][i] or "",
                 doc=r["primaryDocument"][i], acc=r["accessionNumber"][i]) for i in range(len(r["form"]))]
    # an 8-K's report date is the release day; the quarter it reports is the latest 10-Q or 10-K period before it
    periods = sorted({row["period"] for row in rows if row["form"] in ("10-Q", "10-K") and row["period"]})
    docs, n_er, n_k, n_q = [], 0, 0, 0
    for row in rows:  # newest first
        base = f"https://www.sec.gov/Archives/edgar/data/{cik}/{row['acc'].replace('-', '')}/"
        if row["form"] == "8-K" and "2.02" in row["items"] and n_er < n_releases:
            before = [p for p in periods if p < row["filed"]]
            docs.append(dict(kind="earnings_release", acc=row["acc"], doc=row["doc"], filed=row["filed"],
                             period=before[-1] if before else "", base=base))
            n_er += 1
        elif row["form"] == "10-Q" and n_q < 3:
            docs.append(dict(kind="10-Q", url=base + row["doc"], filed=row["filed"], period=row["period"]))
            n_q += 1
        elif row["form"] == "10-K" and n_k < 2:
            docs.append(dict(kind="10-K", url=base + row["doc"], filed=row["filed"], period=row["period"]))
            n_k += 1
        if n_er >= n_releases and n_q >= 3 and n_k >= 2:
            break
    company = {"name": pretty_name(sub.get("name") or name), "ticker": ticker.upper(), "cik": cik,
               "fy_end_month": int(fy_end[:2]) if fy_end[:2].isdigit() else 12}
    if not any(d["kind"] in ("10-K", "10-Q") for d in docs):
        raise LookupError(f"{company['name']} files no 10-K or 10-Q with the SEC (foreign companies file 20-F reports, "
                          "which this tool does not read yet).")
    return company, docs


def pretty_name(n: str) -> str:
    """EDGAR names are often upper case ("HUBSPOT INC"); show "Hubspot Inc" instead."""
    n = re.sub(r"\s*/(?:[A-Z]{2,3}/?)?$", "", n.strip())  # "TOYOTA MOTOR CORP/" and state suffixes like "/DE/"
    if n.upper() != n:
        return n
    keep = {"LLC", "LP", "NV", "SA", "AG", "PLC", "USA", "US", "II", "III", "REIT", "ETF"}
    return " ".join(w if w in keep else w.capitalize() for w in n.split())


def last_quarter_end(filed: str, fy_end_month: int) -> str:
    """The latest fiscal quarter end (a month end) before a filing date."""
    import calendar
    from datetime import date
    f = date.fromisoformat(filed)
    q_months = {(fy_end_month - 3 * k - 1) % 12 + 1 for k in range(4)}
    y, m = f.year, f.month
    for _ in range(14):
        m -= 1
        if m == 0:
            y, m = y - 1, 12
        if m in q_months:
            return date(y, m, calendar.monthrange(y, m)[1]).isoformat()
    return filed


def fetch(ticker: str, n_releases=4, max_bytes=40_000_000):
    """Download the planned documents. Returns (company, [(bytes, meta)])."""
    company, docs = plan(ticker, n_releases)
    out, total = [], 0
    for d in docs:
        url = d.get("url")
        if d["kind"] == "earnings_release":
            url = _exhibit_991(company["cik"], d["acc"], d.get("doc", ""))
            if not url:
                continue
        b = get(url, timeout=30)
        total += len(b)
        if total > max_bytes:
            break
        fy = company["fy_end_month"]
        if d["kind"] == "earnings_release":
            pe = norm_end(d["period"]) if d["period"] else last_quarter_end(d["filed"], fy)
            if pe < last_quarter_end(d["filed"], fy):  # the 10-Q for this quarter is not filed yet
                pe = last_quarter_end(d["filed"], fy)
            title = f"{period_label(pe, 3, fy)} earnings release (8-K Exhibit 99.1)"
        else:
            pe = norm_end(d["period"]) if d["period"] else last_quarter_end(d["filed"], fy)
            title = f"Form 10-K, fiscal year {period_label(pe, 12, fy)[3:]}" if d["kind"] == "10-K" else f"Form 10-Q, {period_label(pe, 3, fy)}"
        meta = dict(kind=d["kind"], title=title, filed=d["filed"], period_end=pe, source_url=url)
        out.append((b, meta))
    out.sort(key=lambda x: x[1]["filed"])
    return company, out

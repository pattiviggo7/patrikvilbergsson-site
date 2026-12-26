"""Research Copilot on patrikvilbergsson.com: analyse any US listed company's latest SEC filings.

GET  /api/research?ticker=HUBS  fetches the last four earnings releases, three 10-Qs and two 10-Ks from
     SEC EDGAR, runs the rules pipeline in projects/research-copilot/copilot and returns the page JSON.
GET  /api/research?ticker=HUBS&part=docs  every passage of those filings, for the Documents tab.
POST /api/research              (body: one PDF or HTML filing, at most 4 MB; header X-Filename) analyses
     that single document.
POST /api/research              (JSON: {"statement", "period", "metrics", "fy"}) tests one sentence typed on
     the page against the figures the page already holds, with the same checker the filings get.

No API key and no AI: every number comes from the filings by code. Answers for a ticker are cached by
the CDN for a day and in memory for the life of the instance. Uploads are analysed in memory only and
never stored. A light per visitor limit keeps the site well inside the SEC's fair access rule.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
import traceback
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "projects", "research-copilot"))

TICKER = re.compile(r"^[A-Z][A-Z0-9.\-]{0,9}$")
MAX_UPLOAD = 4 * 1024 * 1024
CACHE: dict[str, tuple[float, bytes]] = {}
DOCS: dict[str, bytes] = {}
CACHE_TTL = 6 * 3600
HITS: dict[str, list[float]] = {}
LIMIT, WINDOW = int(os.environ.get("RC_RATE_LIMIT", "12")), 600


def limited(ip: str) -> bool:
    now = time.time()
    h = [t for t in HITS.get(ip, []) if now - t < WINDOW]
    if len(h) >= LIMIT:
        HITS[ip] = h
        return True
    HITS[ip] = h + [now]
    if len(HITS) > 5000:
        HITS.clear()
    return False


def run_ticker(ticker: str) -> dict:
    from copilot import pipeline, webexport
    t0 = time.time()
    con, company, _ = pipeline.build_ticker(ticker)
    out = webexport.export(con)
    out["ticker"], out["seconds"] = company["ticker"], round(time.time() - t0, 1)
    DOCS[ticker] = json.dumps(webexport.export_docs(con), separators=(",", ":")).encode()
    if len(DOCS) > 12:
        DOCS.pop(next(iter(DOCS)))
    return out


def run_upload(data: bytes, name: str) -> dict:
    from copilot import db, pipeline, webexport
    t0 = time.time()
    con = db.connect()
    pipeline.ingest_file(con, data, name, source_url="")
    pipeline.analyze(con, 12, company=os.path.splitext(name)[0][:60])
    out = webexport.export(con)
    out["docs_full"] = webexport.export_docs(con, budget=1_500_000)
    out["upload"], out["seconds"] = True, round(time.time() - t0, 1)
    return out


class handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: bytes, cache: str = "no-store"):
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _err(self, code: int, msg: str):
        self._send(code, json.dumps({"error": msg}).encode())

    def _ip(self):
        return (self.headers.get("x-forwarded-for") or self.client_address[0] or "").split(",")[0].strip()

    def do_GET(self):
        q = parse_qs(urlparse(self.path).query)
        ticker = (q.get("ticker", [""])[0] or "").strip().upper()
        if not TICKER.match(ticker):
            return self._err(400, "Type a US stock ticker, for example HUBS or AAPL.")
        if q.get("part", [""])[0] == "docs":
            return self._docs(ticker)
        hit = CACHE.get(ticker)
        if hit and time.time() - hit[0] < CACHE_TTL:
            return self._send(200, hit[1], "public, s-maxage=86400, stale-while-revalidate=604800")
        if limited(self._ip()):
            return self._err(429, "That is a lot of companies in a few minutes. Please try again in ten minutes.")
        try:
            body = json.dumps(run_ticker(ticker), separators=(",", ":")).encode()
        except LookupError as e:
            return self._err(404, str(e) or f"No SEC filer found for {ticker}.")
        except Exception:
            traceback.print_exc()
            return self._err(502, f"The SEC filings for {ticker} could not be read just now. Try another ticker or the Toast example.")
        CACHE[ticker] = (time.time(), body)
        if len(CACHE) > 60:
            CACHE.pop(next(iter(CACHE)))
        self._send(200, body, "public, s-maxage=86400, stale-while-revalidate=604800")

    def _docs(self, ticker: str):
        body = DOCS.get(ticker)
        if body is None:  # a different instance answered the main request: read the filings again
            if limited(self._ip()):
                return self._err(429, "That is a lot of companies in a few minutes. Please try again in ten minutes.")
            try:
                run_ticker(ticker)
            except LookupError as e:
                return self._err(404, str(e) or f"No SEC filer found for {ticker}.")
            except Exception:
                traceback.print_exc()
                return self._err(502, f"The filings for {ticker} could not be read just now.")
            body = DOCS.get(ticker, b'{"passages":{},"cut":[]}')
        self._send(200, body, "public, s-maxage=86400, stale-while-revalidate=604800")

    def _statement(self, n: int):
        if n > 600_000:
            return self._err(413, "Too much data for one statement.")
        if limited(self._ip()):
            return self._err(429, "That is a lot of checks in a few minutes. Please try again in ten minutes.")
        try:
            req = json.loads(self.rfile.read(n) or b"{}")
            from copilot import livecheck
            res = livecheck.test(str(req.get("statement") or ""), str(req.get("period") or ""), list(req.get("metrics") or []),
                                 int(req.get("fy") or 12))
        except Exception:
            traceback.print_exc()
            return self._err(422, "That statement could not be checked.")
        self._send(200, json.dumps(res).encode())

    def do_POST(self):
        n = int(self.headers.get("content-length") or 0)
        if (self.headers.get("content-type") or "").startswith("application/json"):
            return self._statement(n)
        if n <= 0:
            return self._err(400, "Choose a PDF or HTML filing to upload.")
        if n > MAX_UPLOAD:
            return self._err(413, "That file is over 4 MB. Try the earnings release rather than the full annual report.")
        name = re.sub(r"[^A-Za-z0-9._ \-]", "", self.headers.get("x-filename") or "upload.pdf")[:80] or "upload.pdf"
        if not name.lower().endswith((".pdf", ".htm", ".html")):
            return self._err(400, "Upload a PDF or an HTML filing (.pdf, .htm, .html).")
        if limited(self._ip()):
            return self._err(429, "That is a lot of uploads in a few minutes. Please try again in ten minutes.")
        data = self.rfile.read(n)
        try:
            body = json.dumps(run_upload(data, name), separators=(",", ":")).encode()
        except Exception:
            traceback.print_exc()
            return self._err(422, "That file could not be read. Text based PDFs and SEC HTML filings work best.")
        self._send(200, body)

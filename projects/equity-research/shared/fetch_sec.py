"""Download the SEC XBRL instance documents the research database is built from.

Public SEC EDGAR data only. Files are cached outside the repo (default /tmp/sec_raw,
or the folder given as the first argument) and never committed.

For each company it finds, from the EDGAR submissions index:
  * the 10-K for fiscal 2025, 2024, 2023 and 2022 (together they cover FY2021 to FY2025, and the
    latest restated figure for each year)
  * the 10-Q for the quarter ended 30 September 2026 (9M 2026 and 9M 2025)
and writes filings.csv (ticker, form, period, accession, filed date, instance file).

    python3 fetch_sec.py [cache_dir]
"""
import csv, json, os, sys, time, urllib.request

UA = "PV-research-bot research@example.com"  # generic contact, as SEC asks for one
COMPANIES = {  # ticker: CIK (from https://www.sec.gov/files/company_tickers.json)
    "NEE": 753308, "DUK": 1326160, "SO": 92122, "AEP": 4904, "D": 715957,
    "ETR": 65984, "XEL": 72903, "ES": 72741, "CEG": 1868275, "VST": 1692819,
    "CWEN": 1567683,
}
WANT = [("10-K", "2025-12-31"), ("10-K", "2024-12-31"), ("10-K", "2023-12-31"), ("10-K", "2022-12-31"),
        ("10-Q", "2026-09-30")]
HERE = os.path.dirname(os.path.abspath(__file__))


def get(url, path=None):
    if path and os.path.exists(path) and os.path.getsize(path) > 0:
        return open(path, "rb").read()
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            data = urllib.request.urlopen(req, timeout=60).read()
            if path:
                open(path, "wb").write(data)
            time.sleep(0.15)  # stay well under SEC's 10 requests a second
            return data
        except Exception as e:  # network hiccup: back off and retry
            err = e
            time.sleep(2 ** attempt)
    raise RuntimeError(f"{url}: {err}")


def filings_for(cik, cache):
    sub = json.loads(get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json",
                         os.path.join(cache, f"sub_{cik}.json")))
    pages = [sub["filings"]["recent"]]
    for f in sub["filings"].get("files", []):
        pages.append(json.loads(get("https://data.sec.gov/submissions/" + f["name"],
                                    os.path.join(cache, f["name"]))))
    rows = []
    for p in pages:
        rows += zip(p["form"], p["reportDate"], p["accessionNumber"], p["filingDate"])
    return rows


def main():
    cache = sys.argv[1] if len(sys.argv) > 1 else "/tmp/sec_raw"
    os.makedirs(cache, exist_ok=True)
    out = []
    for t, cik in COMPANIES.items():
        # SEC's own de-duplicated XBRL "company facts": used by checks.py as a second source
        get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json", os.path.join(cache, f"cf_{t}.json"))
        rows = filings_for(cik, cache)
        for form, period in WANT:
            hits = sorted([r for r in rows if r[0] == form and r[1] == period], key=lambda r: r[3])
            if not hits:
                print(f"{t}: no {form} for {period}")
                continue
            _, _, accn, filed = hits[0]  # the original filing, not a later amendment
            folder = f"https://www.sec.gov/Archives/edgar/data/{cik}/{accn.replace('-', '')}"
            idx = json.loads(get(folder + "/index.json"))
            inst = [i["name"] for i in idx["directory"]["item"] if i["name"].endswith("_htm.xml")]
            if not inst:
                print(f"{t}: no XBRL instance in {accn}")
                continue
            local = os.path.join(cache, f"{t}_{form}_{period}.xml")
            get(f"{folder}/{inst[0]}", local)
            out.append([t, cik, form, period, accn, filed, f"{folder}/{inst[0]}"])
            print(t, form, period, accn, inst[0])
    with open(os.path.join(HERE, "filings.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ticker", "cik", "form", "period_end", "accession", "filed", "instance_url"])
        w.writerows(out)


if __name__ == "__main__":
    main()

"""Download the public Toast, Inc. filings used by the demo, straight from SEC EDGAR.

    python3 fetch_demo.py            # saves to data/toast/raw/ (not committed)
    SEC_USER_AGENT="Your Name you@example.com" python3 fetch_demo.py

The SEC asks automated clients to send a User-Agent with contact details; set SEC_USER_AGENT
to your own. Files are public filings (SEC EDGAR), cited in data/toast/SOURCES.md.
"""
import json, os, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
MANIFEST = os.path.join(HERE, "data", "toast", "manifest.json")
OUT = os.path.join(HERE, "data", "toast", "raw")
UA = os.environ.get("SEC_USER_AGENT", "research-copilot-demo admin@example.org")


def url_for(doc):
    acc = doc["accession"].replace("-", "")
    return f"https://www.sec.gov/Archives/edgar/data/{doc['cik']}/{acc}/{doc['file']}"


def main():
    docs = json.load(open(MANIFEST))["documents"]
    os.makedirs(OUT, exist_ok=True)
    for d in docs:
        path = os.path.join(OUT, d["name"])
        if os.path.exists(path) and os.path.getsize(path) > 1000:
            continue
        req = urllib.request.Request(url_for(d), headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=60) as r, open(path, "wb") as f:
            f.write(r.read())
        print("saved", d["name"])
        time.sleep(0.3)  # SEC fair access: well under 10 requests a second
    print(len(docs), "documents in", OUT)


if __name__ == "__main__":
    sys.exit(main())

"""Download SEC Form D data sets and keep Massachusetts issuers.

    python3 fetch_form_d.py            # 2019 Q1 to 2026 Q3, writes data/raw_ma_form_d_filings.csv

Source: U.S. Securities and Exchange Commission, Form D Data Sets
https://www.sec.gov/data-research/sec-markets-data/form-d-data-sets (public data).

Each quarterly zip holds FORMDSUBMISSION, ISSUERS and OFFERING tables keyed by
ACCESSIONNUMBER. A filing is kept when its primary issuer's address state is MA.
Street addresses, phone numbers and the RELATEDPERSONS table (names of people)
are deliberately not kept.

SEC asks automated clients to send a User-Agent with contact details and to stay
under 10 requests a second. Set SEC_USER_AGENT to "Your Name you@example.com".

The committed raw file was retrieved on 1 November 2026 with the same logic
running in a browser, because this repository's build machine cannot reach sec.gov.
"""
from pathlib import Path
import csv
import io
import os
import time
import urllib.request
import zipfile

HERE = Path(__file__).resolve().parent
OUT = HERE / "data" / "raw_ma_form_d_filings.csv"
BASE = "https://www.sec.gov/files/{folder}/data/form-d-data-sets/{q}_d.zip"
QUARTERS = [f"{y}q{q}" for y in range(2019, 2027) for q in range(1, 5)][: 4 * 7 + 3]  # to 2026q3
# SEC moved the newest files to a new folder in 2026.
FOLDER = {"2026q2": "datastandardsinnovation", "2026q3": "datastandardsinnovation"}

COLUMNS = ["q", "acc", "filed", "type", "live", "cik", "name", "city", "etype", "inc_choice", "inc_year",
           "industry", "fundtype", "rev", "exempt", "amend", "prev", "sale_date", "yet", "eq", "debt", "opt",
           "pooled", "other", "bizcomb", "minInv", "offAmt", "sold", "remaining", "nonacc", "investors"]


def read_tsv(z, suffix):
    name = next(n for n in z.namelist() if n.endswith(suffix))
    text = z.read(name).decode("utf-8", errors="replace")
    return list(csv.DictReader(io.StringIO(text), delimiter="\t"))


def main():
    agent = os.environ.get("SEC_USER_AGENT", "Patrik Vilbergsson portfolio research")
    rows = []
    for q in QUARTERS:
        url = BASE.format(folder=FOLDER.get(q, "structureddata"), q=q)
        req = urllib.request.Request(url, headers={"User-Agent": agent})
        with urllib.request.urlopen(req) as r:
            z = zipfile.ZipFile(io.BytesIO(r.read()))
        sub = {r["ACCESSIONNUMBER"]: r for r in read_tsv(z, "FORMDSUBMISSION.tsv")}
        iss = {r["ACCESSIONNUMBER"]: r for r in read_tsv(z, "ISSUERS.tsv")
               if r["IS_PRIMARYISSUER_FLAG"] == "YES" and r["STATEORCOUNTRY"] == "MA"}
        n = 0
        for o in read_tsv(z, "OFFERING.tsv"):
            i = iss.get(o["ACCESSIONNUMBER"])
            if not i:
                continue
            s = sub.get(o["ACCESSIONNUMBER"], {})
            g = lambda d, k: (d.get(k) or "").strip()
            rows.append([q, g(o, "ACCESSIONNUMBER"), g(s, "FILING_DATE"), g(s, "SUBMISSIONTYPE"), g(s, "TESTORLIVE"),
                         g(i, "CIK"), g(i, "ENTITYNAME"), g(i, "CITY"), g(i, "ENTITYTYPE"),
                         g(i, "YEAROFINC_TIMESPAN_CHOICE"), g(i, "YEAROFINC_VALUE_ENTERED"),
                         g(o, "INDUSTRYGROUPTYPE"), g(o, "INVESTMENTFUNDTYPE"), g(o, "REVENUERANGE"),
                         g(o, "FEDERALEXEMPTIONS_ITEMS_LIST"), g(o, "ISAMENDMENT"), g(o, "PREVIOUSACCESSIONNUMBER"),
                         g(o, "SALE_DATE"), g(o, "YETTOOCCUR"), g(o, "ISEQUITYTYPE"), g(o, "ISDEBTTYPE"),
                         g(o, "ISOPTIONTOACQUIRETYPE"), g(o, "ISPOOLEDINVESTMENTFUNDTYPE"), g(o, "ISOTHERTYPE"),
                         g(o, "ISBUSINESSCOMBINATIONTRANS"), g(o, "MINIMUMINVESTMENTACCEPTED"),
                         g(o, "TOTALOFFERINGAMOUNT"), g(o, "TOTALAMOUNTSOLD"), g(o, "TOTALREMAINING"),
                         g(o, "HASNONACCREDITEDINVESTORS"), g(o, "TOTALNUMBERALREADYINVESTED")])
            n += 1
        print(f"{q}: {n} Massachusetts filings")
        time.sleep(0.5)
    OUT.parent.mkdir(exist_ok=True)
    with open(OUT, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(COLUMNS)
        w.writerows(rows)
    print(f"Wrote {len(rows):,} rows to {OUT}")


if __name__ == "__main__":
    main()

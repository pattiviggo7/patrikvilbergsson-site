"""Independent checks for the Financial Statement Explainer (explainer.html).

    python3 checks.py

The site's figures are calculated in JavaScript (api/_lib/metrics.js). This script shares no
code with it. It:

1. Verifies the SEC fixture file is the one fetched from EDGAR (SHA-256).
2. Parses the fixture itself and recomputes every ratio for the ten test companies from the
   raw XBRL facts: margins, growth, free cash flow, net debt, EBITDA, leverage, interest
   cover, return on equity, current ratio, payout and the bank ratios. Tag choices here are
   written separately and kept simple; where the site deliberately does something smarter
   (see KNOWN), the difference is listed rather than hidden.
3. Ties the headline inputs to the figures printed in each company's 10-K statements,
   typed in by hand from the filings (in $ millions).
4. Checks every number in the Tools page card against the site's output.
Ends with "All checks tie." or exits with an error.
"""
from pathlib import Path
import hashlib
import json
import re
import shutil
import subprocess
import sys
from datetime import date

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
FACTS = HERE / "data" / "edgar-facts.txt"
EXTRA = HERE / "data" / "edgar-facts-extra.txt"
FACTS_SHA256 = "b7eee712d667a6a4c0a231988d7c7e55afceb225e0137b0465bf3b770856ac5c"
fails = []
count = 0


def check(label, ours, theirs, tol=1e-9):
    global count
    count += 1
    if ours is None or theirs is None:
        ok = ours is None and theirs is None
    else:
        ok = abs(ours - theirs) <= tol * max(1.0, abs(theirs))
    if not ok:
        fails.append(label)
        print(f"FAIL {label:<52} python={ours} site={theirs}")


# 1. Fixture integrity ------------------------------------------------------------------
digest = hashlib.sha256(FACTS.read_bytes()).hexdigest()
print(f"{'OK  ' if digest == FACTS_SHA256 else 'FAIL'} fixture SHA-256 {digest[:16]}...")
if digest != FACTS_SHA256:
    fails.append("fixture hash")

# 2. Parse the fixture independently ------------------------------------------------------
companies = {}
cur = None
for line in FACTS.read_text().splitlines():
    if not line.strip():
        continue
    if line.startswith("#"):
        t, cik, name, sic, sicd, fye, accn, form, filed, report_date, doc = line[1:].split("|")
        cur = companies[t] = {"sic": int(sic), "end": report_date, "facts": []}
        continue
    tag, val, start, end, fy, fp = line.split("|")
    cur["facts"].append((tag, float(val), start or None, end))
for line in EXTRA.read_text().splitlines():
    if not line.strip() or line.startswith("#"):
        continue
    t, tag, val, start, end, accn, form, filed = line.split("|")
    companies[t]["facts"].append((tag, float(val), start or None, end))


def days(a, b):
    return (date.fromisoformat(b) - date.fromisoformat(a)).days


def periods(c):
    """Current and prior fiscal year ends: the latest annual duration end, and the one before."""
    ends = sorted({e for _, _, s, e in c["facts"] if s and 300 <= days(s, e) <= 400})
    cur_end = ends[-1]
    prior = [e for e in ends if 330 <= days(e, cur_end) <= 400]
    return cur_end, prior[-1]


def val(c, tag, end, duration):
    for t, v, s, e in c["facts"]:
        if t != tag or abs(days(e, end)) > 10:
            continue
        if duration and s and 300 <= days(s, e) <= 400:
            return v
        if not duration and not s:
            return v
    return None


def first(c, tags, end, duration):
    for t in tags:
        v = val(c, t, end, duration)
        if v is not None:
            return v
    return None


REV = ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "RevenueFromContractWithCustomerIncludingAssessedTax", "RevenuesNetOfInterestExpense"]
NI = ["NetIncomeLoss", "NetIncomeLossAvailableToCommonStockholdersBasic", "ProfitLoss"]
OPI = ["OperatingIncomeLoss"]
CFO = ["NetCashProvidedByUsedInOperatingActivities"]
CAPEX = ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"]
EQ = ["StockholdersEquity"]
CASH = ["CashAndCashEquivalentsAtCarryingValue"]
STI = ["MarketableSecuritiesCurrent", "ShortTermInvestments", "AvailableForSaleSecuritiesDebtSecuritiesCurrent"]
INT = ["InterestExpense", "InterestExpenseNonoperating", "InterestExpenseDebt", "InterestExpenseOperating", "InterestExpenseNet", "InterestAndDebtExpense"]
DA = ["DepreciationDepletionAndAmortization", "DepreciationAndAmortization", "DepreciationAmortizationAndAccretionNet"]
DIV = ["PaymentsOfDividendsCommonStock", "PaymentsOfDividends"]
BUY = ["PaymentsForRepurchaseOfCommonStock"]

# Debt is where companies differ most, so the components are read from each balance sheet
# by hand (in $ millions) instead of by a tag rule. Leases excluded, as on the site.
DEBT = {
    "AAPL": (1997 + 9906 + 68208), "MSFT": 9227 + 31067, "NVDA": 999 + 7469, "ES": 1525.445 + 1392.948 + 26872.433,
    "MCD": 39973, "HUBS": 0, "BA": 53848, "WMT": 6596 + 3542 + 34624, "O": 25031.9 + 1701.6 + 37.8 + 516.8,
}
# Known gaps that both this script and the site share, because the filing uses custom tags
# the SEC's structured data leaves out. The site shows a warning or note for each.
KNOWN_GAPS = [
    "NVDA: marketable securities (51,951M) are custom tagged, so cash and investments count cash only; the site warns.",
    "MSFT: no total D&A tag; depreciation plus amortization of intangibles is used and the site notes EBITDA is approximate.",
    "ES, O, BA: rate reduction bonds, Realty Income's credit line and Boeing's finance leases are outside the debt total (see explainer.test.js).",
]
KNOWN = {}

node = shutil.which("node")
if not node:
    sys.exit("node is needed to run the site's JavaScript")
js = r"""
const {load}=require('./projects/explainer/fixtures.js');const m=require('./api/_lib/metrics.js');
const out={};for(const [t,d] of Object.entries(load())){const r=m.buildReport(d.companyfacts,d.submissions,{today:'2026-12-10'});
const ms={};for(const s of r.sections)for(const x of s.metrics)ms[x.key]={value:x.value,prior:x.prior,status:x.status};
out[t]={sector:r.company.sector,periodEnd:r.filing.periodEnd,priorEnd:r.filing.priorEnd,m:ms};}
console.log(JSON.stringify(out));"""
site = json.loads(subprocess.run([node, "-e", js], cwd=ROOT, capture_output=True, text=True, check=True).stdout)


def ratio(a, b):
    return None if a is None or b in (None, 0) else a / b


for t, c in companies.items():
    s = site[t]
    m = s["m"]
    end, prior = periods(c)
    check(f"{t} period end", float(end.replace("-", "")), float(s["periodEnd"].replace("-", "")), 0)
    check(f"{t} prior end", float(prior.replace("-", "")), float(s["priorEnd"].replace("-", "")), 0)
    rev, rev0 = first(c, REV, end, True), first(c, REV, prior, True)
    ni = first(c, NI, end, True)
    eq, eq0 = first(c, EQ, end, False), first(c, EQ, prior, False)
    ours = {"revenue": rev, "netIncome": ni, "revenueGrowth": ratio(rev - rev0, rev0) if rev and rev0 else None,
            "netMargin": ratio(ni, rev)}
    if eq and eq0 and eq > 0 and eq0 > 0:
        ours["roe"] = ni / ((eq + eq0) / 2)

    if s["sector"] == "bank":
        nie = val(c, "NoninterestExpense", end, True)
        prov = val(c, "ProvisionForLoanLeaseAndOtherLosses", end, True) or val(c, "ProvisionForLoanAndLeaseLosses", end, True)
        assets = val(c, "Assets", end, False)
        dep = val(c, "Deposits", end, False)
        loans = first(c, ["LoansAndLeasesReceivableNetReportedAmount", "LoansAndLeasesReceivableNetOfDeferredIncome", "FinancingReceivableExcludingAccruedInterestAfterAllowanceForCreditLoss"], end, False)
        ours.update({"efficiency": ratio(nie, rev), "provisionShare": ratio(prov, rev), "equityToAssets": ratio(eq, assets),
                     "loansToDeposits": ratio(loans, dep), "roa": ratio(ni, ((assets or 0) + (val(c, "Assets", prior, False) or 0)) / 2)})
    else:
        opi = first(c, OPI, end, True)
        cfo, capex = first(c, CFO, end, True), first(c, CAPEX, end, True)
        if t == "O":  # REIT: capital improvements plus development, as on the site
            capex = (val(c, "PaymentsForCapitalImprovements", end, True) or 0) + (val(c, "PaymentsToDevelopRealEstateAssets", end, True) or 0)
        fcf = cfo - capex if cfo is not None and capex is not None else None
        cash = first(c, CASH, end, False) or 0
        sti = first(c, STI, end, False) or 0
        liquid = cash + sti
        debt = DEBT.get(t)
        debt = debt * 1e6 if debt is not None else None
        # McDonald's tags 457M as DepreciationDepletionAndAmortization (a partial figure)
        # and 2,199M, the cash flow statement line, as DepreciationAndAmortization: take the largest.
        das = [v for v in (val(c, x, end, True) for x in DA) if v is not None]
        da = max(das) if das else None
        if da is None:  # Microsoft: depreciation plus amortization of intangibles
            parts = [val(c, "Depreciation", end, True), val(c, "AmortizationOfIntangibleAssets", end, True)]
            da = sum(parts) if all(p is not None for p in parts) else None
        interest = first(c, INT, end, True)
        if opi is None:  # no operating income line (REITs): pre-tax income plus interest
            pretax = val(c, "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest", end, True)
            ebit = pretax + interest if pretax is not None and interest is not None else None
        else:
            ebit = opi
        ebitda = ebit + da if ebit is not None and da is not None else None
        payout = (first(c, DIV, end, True) or 0) + (first(c, BUY, end, True) or 0)
        if opi is None:
            ours["pretaxMargin"] = ratio(val(c, "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest", end, True), rev)
        ours.update({"operatingMargin": ratio(opi, rev), "cfo": cfo, "capex": capex, "fcf": fcf, "fcfMargin": ratio(fcf, rev),
                     "liquid": liquid, "currentRatio": ratio(val(c, "AssetsCurrent", end, False), val(c, "LiabilitiesCurrent", end, False)),
                     "interestCoverage": ratio(ebit, interest), "payout": payout or None, "equity": eq})
        if debt is not None:
            nd = debt - liquid
            ours["debt"] = debt
            ours["netDebt"] = abs(nd)
            if nd > 0 and ebitda and ebitda > 0:
                ours["netDebtToEbitda"] = nd / ebitda
            if eq and eq > 0 and debt:
                ours["debtToEquity"] = debt / eq
        if ebitda is not None:
            ours["ebitda"] = ebitda
        if ni and ni > 0 and fcf and fcf > 0 and ni / rev >= 0.02:
            ours["fcfConversion"] = fcf / ni

    for k, v in ours.items():
        if (t, k) in KNOWN or k not in m:
            continue
        theirs = m[k]["value"] if m[k]["status"] == "ok" else None
        check(f"{t} {k}", v, theirs, 1e-6)

print(f"Recomputed {count} figures for {len(companies)} companies from the raw XBRL facts.")
for gap in KNOWN_GAPS:
    print(f"     known gap, {gap}")

# 3. Headline inputs against the printed statements ($ millions) --------------------------
STATEMENTS = {
    "AAPL": {"revenue": 478834, "netIncome": 132175, "cfo": 145097, "capex": 9041, "equity": 112093},
    "MSFT": {"revenue": 331839, "netIncome": 133749, "cfo": 182935, "capex": 115948, "equity": 442387},
    "NVDA": {"revenue": 215938, "netIncome": 120067, "cfo": 102718, "capex": 6042, "equity": 157293},
    "JPM": {"revenue": 182447, "netIncome": 57048},
    "ES": {"revenue": 13547.244, "netIncome": 1692.372, "cfo": 4113.572, "capex": 4158.669, "equity": 16197.271},
    "O": {"revenue": 5749.377, "netIncome": 1058.590, "cfo": 3994.754, "equity": 39438.695},
    "MCD": {"revenue": 26885, "netIncome": 8563, "cfo": 10551, "capex": 3365, "equity": -1791},
    "HUBS": {"revenue": 3131.266, "netIncome": 45.911, "cfo": 760.717, "capex": 53.165, "equity": 2066.244},
    "BA": {"revenue": 89463, "netIncome": 2235, "equity": 5454},
    "WMT": {"revenue": 713163, "cfo": 41565, "capex": 26642},
}
before = count
for t, rows in STATEMENTS.items():
    for k, v in rows.items():
        check(f"{t} {k} vs 10-K statement", v * 1e6, site[t]["m"][k]["value"], 1e-9)
print(f"Tied {count - before} headline inputs to the printed 10-K statements.")

# 4. The Tools page card ---------------------------------------------------------------
card = (ROOT / "tools.html").read_text()
card = card[card.index('data-tool="explainer"'):card.index('data-tool="dcf"')]
conv = round(site["AAPL"]["m"]["fcfConversion"]["value"] * 100, 1)
ok = f"{conv}%" in card and site["MCD"]["m"]["roe"]["status"] == "nm"
check("tools card: Apple conversion and McDonald's n/m", 1.0 if ok else 0.0, 1.0)
before = count

if fails:
    print(f"\n{len(fails)} of {count} checks failed: {', '.join(fails)}")
    sys.exit(1)
print(f"\n{count} checks. All checks tie.")

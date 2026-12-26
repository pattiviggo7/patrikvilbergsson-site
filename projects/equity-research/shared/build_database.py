"""Build the historical financial database for NEE, DUK and the peer set.

Reads the SEC XBRL instance documents that fetch_sec.py cached (public data), and writes:
  data/facts_long.csv   one row per company, period and line item, with the exact XBRL
                        concept(s) used, the accession number and the filing date
  data/database.csv     the same data wide (one row per company and period), plus the
                        derived lines (EBITDA, total debt, net debt, free cash flow)

Annual periods: FY2021 to FY2025, each taken from the latest 10-K that reports it (so a
restated year uses the restated figure). Year to date: 9M 2025 and 9M 2026 from the 10-Q
for the quarter ended 30 Sep 2026, and the balance sheet at 30 Sep 2026.
Only consolidated (parent) facts are used: facts with no XBRL dimensions.

    python3 build_database.py [cache_dir]
"""
import csv, os, sys
from collections import OrderedDict
import xml.etree.ElementTree as ET
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
XI = "{http://www.xbrl.org/2003/instance}"

# Line items. Each is a list of alternatives tried in order; an alternative is a tuple of
# concepts that are added together (all present concepts in the tuple are summed).
G = "us-gaap:"
COMMON = OrderedDict([
    ("revenue", [(G + "Revenues",), (G + "RegulatedAndUnregulatedOperatingRevenue",),
                 (G + "RevenueFromContractWithCustomerIncludingAssessedTax",),
                 (G + "RevenueFromContractWithCustomerExcludingAssessedTax",)]),
    ("operating_income", [(G + "OperatingIncomeLoss",)]),
    ("d_and_a", [(G + "DepreciationDepletionAndAmortization",), (G + "DepreciationAndAmortization",),
                 (G + "DepreciationAmortizationAndAccretionNet",), (G + "Depreciation",),
                 (G + "UtilitiesOperatingExpenseDepreciationAndAmortization",)]),
    ("interest_expense", [(G + "InterestExpense",), (G + "InterestExpenseNonoperating",),
                          (G + "InterestExpenseDebt",), (G + "InterestAndDebtExpense",),
                          ("custom:InterestExpenseAggregateExpenses",)]),
    ("interest_paid", [(G + "InterestPaidNet",), (G + "InterestPaid",), (G + "InterestPaidCapitalized",)]),
    ("net_income", [(G + "NetIncomeLoss",)]),
    ("ni_common", [(G + "NetIncomeLossAvailableToCommonStockholdersBasic",), (G + "NetIncomeLoss",)]),
    ("eps_diluted", [(G + "EarningsPerShareDiluted",)]),
    ("dps_declared", [(G + "CommonStockDividendsPerShareDeclared",), (G + "CommonStockDividendsPerShareCashPaid",)]),
    ("dividends_paid", [(G + "PaymentsOfDividendsCommonStock",), (G + "PaymentsOfDividends",),
                       (G + "PaymentsOfOrdinaryDividends",)]),
    ("diluted_shares", [(G + "WeightedAverageNumberOfDilutedSharesOutstanding",)]),
    ("shares_outstanding", [(G + "CommonStockSharesOutstanding",)]),
    ("total_assets", [(G + "Assets",)]),
    ("equity", [(G + "StockholdersEquity",)]),
    ("cash", [(G + "CashAndCashEquivalentsAtCarryingValue",), (G + "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",)]),
    ("cfo", [(G + "NetCashProvidedByUsedInOperatingActivities",)]),
    ("stock_issued", [(G + "ProceedsFromIssuanceOfCommonStock",)]),
])
# Company specific definitions where the standard tag means something else.
OVERRIDES = {
    # Dominion tags NetIncomeLossAvailableToCommonStockholdersBasic on a continuing operations basis;
    # its reported EPS is total net income less preferred dividends (and a 2024 deemed dividend).
    ("D", "ni_common"): [(G + "NetIncomeLoss", "-" + G + "PreferredStockDividendsIncomeStatementImpact", "-custom:PreferredStockDeemedDividends")],
}
# Stock splits: per share figures and share counts from filings made before the split date are
# restated to the post-split basis. Entergy 2-for-1, ratio tagged at 31 Oct 2024 in its FY2025 10-K.
SPLITS = {"ETR": ("2024-10-31", 2.0)}
PER_SHARE = {"eps_diluted", "dps_declared"}
SHARE_COUNTS = {"diluted_shares", "shares_outstanding"}
INSTANT = {"shares_outstanding", "total_assets", "equity", "cash", "total_debt"}

# Debt and capex are presented differently by each company, so their face-of-statement
# lines are listed per company (read from each 10-K's balance sheet and cash flow statement).
C = "custom:"
DEBT = {
    "NEE": [(G + "CommercialPaper", G + "OtherShortTermBorrowings", G + "LongTermDebtCurrent", G + "LongTermDebtNoncurrent")],
    "DUK": [(G + "ShortTermBorrowings", G + "LongTermDebtCurrent", G + "LongTermDebtNoncurrent")],
    "SO": [(G + "ShortTermBorrowings", G + "LongTermDebtAndCapitalLeaseObligationsCurrent", G + "LongTermDebtAndCapitalLeaseObligations")],
    "AEP": [(G + "ShortTermBorrowings", G + "LongTermDebtCurrent", G + "LongTermDebtNoncurrent")],
    "D": [(G + "ShortTermBorrowings", G + "LongTermDebtAndCapitalLeaseObligationsCurrent", G + "LongTermDebtAndCapitalLeaseObligations")],
    "ETR": [(G + "ShortTermBorrowings", G + "NotesPayableCurrent", G + "LongTermDebtCurrent", G + "LongTermDebtNoncurrent", G + "LongTermNotesPayable")],
    "XEL": [(G + "ShortTermBorrowings", G + "LongTermDebtAndCapitalLeaseObligationsCurrent", G + "LongTermDebt")],
    "ES": [(G + "NotesPayable", G + "LongTermDebtCurrent", G + "LongTermDebtNoncurrent", C + "RateReductionBondsCurrent", C + "RateReductionBonds")],
    "CEG": [(G + "ShortTermBorrowings", G + "LongTermDebtAndCapitalLeaseObligationsCurrent", G + "LongTermDebtNoncurrent")],
    "VST": [(G + "ShortTermBorrowings", G + "LongTermDebtAndCapitalLeaseObligationsCurrent", G + "LongTermDebtAndCapitalLeaseObligations")],
    "CWEN": [(G + "LongTermDebtAndCapitalLeaseObligationsCurrent", G + "LongTermDebtAndCapitalLeaseObligations")],
}
CAPEX = {
    "NEE": [(C + "CapitalExpendituresIndependentPowerInvestmentsAndNuclearFuelPurchases",),
            (C + "CapitalExpendituresOfFPL", C + "IndependentPowerInvestments", G + "PaymentsForProceedsFromNuclearFuel", C + "OtherCapitalExpenditures")],
    "DUK": [(G + "PaymentsToAcquirePropertyPlantAndEquipment",)],
    "SO": [(G + "PaymentsToAcquirePropertyPlantAndEquipment",)],
    "AEP": [(G + "PaymentsForConstructionInProcess", G + "PaymentsForNuclearFuel")],
    "D": [(C + "PaymentsToAcquirePropertyPlantAndEquipmentIncludingNuclearFuel",), (G + "PaymentsToAcquirePropertyPlantAndEquipment", G + "PaymentsForNuclearFuel")],
    "ETR": [(G + "PaymentsToAcquirePropertyPlantAndEquipment", G + "PaymentsForNuclearFuel")],
    "XEL": [(G + "PaymentsToAcquireProductiveAssets",)],
    "ES": [(G + "PaymentsToAcquirePropertyPlantAndEquipment",)],
    "CEG": [(G + "PaymentsToAcquirePropertyPlantAndEquipment",)],
    "VST": [(G + "PaymentsToAcquirePropertyPlantAndEquipment",)],
    "CWEN": [(G + "PaymentsToAcquirePropertyPlantAndEquipment",)],
}


# Segments and subsidiary registrants (NEE and DUK only). Key: (ticker, unit name, XBRL member).
SUB_ITEMS = OrderedDict([
    ("revenue", [(G + "Revenues",), (G + "RegulatedAndUnregulatedOperatingRevenue",),
                 (G + "RevenueFromContractWithCustomerIncludingAssessedTax",)]),
    ("operating_income", [(G + "OperatingIncomeLoss",)]),
    ("d_and_a", [(G + "DepreciationAndAmortization",), (G + "DepreciationDepletionAndAmortization",),
                 (G + "CostDepreciationAmortizationAndDepletion",), (C + "DepreciationAndAmortizationExcludingNuclearFuel",)]),
    ("interest_expense", [(G + "InterestExpense",), (C + "InterestExpenseAggregateExpenses",), (G + "InterestExpenseNonoperating",)]),
    ("net_income", [(G + "NetIncomeLoss",), (G + "IncomeLossFromContinuingOperations",), (G + "ProfitLoss",)]),
    ("dividends_paid", [(G + "PaymentsOfDividends",), (G + "PaymentsOfDividendsCommonStock",)]),
    ("total_assets", [(G + "Assets",)]),
    ("ppe_net", [(G + "PublicUtilitiesPropertyPlantAndEquipmentNet",), (G + "PropertyPlantAndEquipmentNet",)]),
    ("equity", [(G + "StockholdersEquity",), (G + "MembersEquity",),
                (G + "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",)]),
    ("long_term_debt", [(G + "LongTermDebtNoncurrent",), (G + "LongTermDebtAndCapitalLeaseObligations",)]),
    ("cfo", [(G + "NetCashProvidedByUsedInOperatingActivities",)]),
    ("planned_capex_total", [(C + "TotalPlannedCapitalExpenditures",)]),
    ("capex", [(C + "CapitalExpendituresIndependentPowerInvestmentsAndNuclearFuelPurchases",), (C + "CapitalExpendituresOfFPL",),
               (C + "CapitalExpendituresOfPublicUtility",), (G + "PaymentsToAcquirePropertyPlantAndEquipment",), (G + "NoncurrentAssetAdditions",)]),
])
UNITS = [
    ("NEE", "FPL", "LegalEntityAxis=FloridaPowerLightCompanyMember"),
    ("NEE", "FPL segment", "StatementBusinessSegmentsAxis=FloridaPowerLightCompanyMember"),
    ("NEE", "NEER segment", "StatementBusinessSegmentsAxis=NEERSegmentMember"),
    ("DUK", "Electric Utilities and Infrastructure", "StatementBusinessSegmentsAxis=ElectricUtilitiesandInfrastructureMember"),
    ("DUK", "Gas Utilities and Infrastructure", "StatementBusinessSegmentsAxis=GasUtilitiesandInfrastructureMember"),
    ("DUK", "Duke Energy Carolinas", "LegalEntityAxis=DukeEnergyCarolinasMember"),
    ("DUK", "Duke Energy Progress", "LegalEntityAxis=DukeEnergyProgressMember"),
    ("DUK", "Duke Energy Florida", "LegalEntityAxis=DukeEnergyFloridaMember"),
    ("DUK", "Duke Energy Ohio", "LegalEntityAxis=DukeEnergyOhioMember"),
    ("DUK", "Duke Energy Indiana", "LegalEntityAxis=DukeEnergyIndianaMember"),
    ("DUK", "Piedmont Natural Gas", "LegalEntityAxis=PiedmontNaturalGasMember"),
]


def parse_instance(path, dims=False):
    """Return {(concept, start, end): value} for facts with no dimensions. With dims=True,
    return {(concept, start, end, "Axis=Member"): value} for facts with exactly one dimension."""
    root = ET.parse(path).getroot()
    ctx = {}
    for c in root.findall(XI + "context"):
        seg = c.find(f"{XI}entity/{XI}segment")
        if dims:
            if seg is None:
                continue
            pairs = [(m.get("dimension").split(":")[-1], (m.text or "").strip().split(":")[-1]) for m in seg]
            pairs = [p for p in pairs if p != ("ConsolidationItemsAxis", "OperatingSegmentsMember")]
            if len(pairs) != 1:
                continue
            key = "=".join(pairs[0])
        elif seg is not None:
            continue  # dimensional (subsidiary or segment) fact: not consolidated
        else:
            key = None
        p = c.find(XI + "period")
        inst = p.find(XI + "instant")
        if inst is not None:
            per = (None, inst.text.strip())
        else:
            per = (p.find(XI + "startDate").text.strip(), p.find(XI + "endDate").text.strip())
        ctx[c.get("id")] = per + ((key,) if dims else ())
    facts = {}
    for el in root:
        cid = el.get("contextRef")
        if cid not in ctx or el.text is None:
            continue
        ns, name = el.tag[1:].split("}")
        prefix = "us-gaap" if "fasb.org/us-gaap" in ns else ("dei" if "/dei/" in ns else ("srt" if "/srt/" in ns else "custom"))
        try:
            v = float(el.text.strip())
        except ValueError:
            continue
        facts.setdefault((f"{prefix}:{name}",) + ctx[cid], v)
    return facts


def days(s, e):
    return (date.fromisoformat(e) - date.fromisoformat(s)).days


def pick(facts, alts, start, end):
    """First alternative whose first concept is present; adds the present concepts
    (a concept written with a leading "-" is subtracted)."""
    for alt in alts:
        if (alt[0].lstrip("-"), start, end) not in facts:
            continue
        got = [(c, facts[(c.lstrip("-"), start, end)] * (-1 if c.startswith("-") else 1))
               for c in alt if (c.lstrip("-"), start, end) in facts]
        return sum(v for _, v in got), "+".join(c for c, _ in got).replace("+-", "-")
    return None, None


def build_units(cache, filings, periods):
    rows = []
    for t in sorted({u[0] for u in UNITS}):
        fl = sorted([f for f in filings if f["ticker"] == t], key=lambda f: f["filed"], reverse=True)
        parsed = [(f, parse_instance(os.path.join(cache, f"{t}_{f['form']}_{f['period_end']}.xml"), dims=True)) for f in fl]
        for _, unit, member in [u for u in UNITS if u[0] == t]:
            for label, start, end in periods:
                for item, alts in SUB_ITEMS.items():
                    instant = item in ("total_assets", "ppe_net", "equity", "long_term_debt", "planned_capex_total")
                    if instant and label == "9M2025":
                        continue
                    s = None if instant else start
                    for f, facts in parsed:
                        if (label.startswith("9M") and f["form"] != "10-Q") or (label.startswith("FY") and f["form"] != "10-K"):
                            continue
                        got = None
                        for alt in alts:
                            hit = [(c, facts[(c, s, end, member)]) for c in alt if (c, s, end, member) in facts]
                            if hit:
                                got = (sum(v for _, v in hit), "+".join(c for c, _ in hit))
                                break
                        if got:
                            rows.append([t, unit, label, item, int(got[0]), got[1], member, f["accession"], f["filed"], s or "", end])
                            break
    with open(os.path.join(HERE, "data", "segments_long.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["ticker", "unit", "period", "item", "value", "xbrl_concepts", "xbrl_member", "accession", "filed", "period_start", "period_end"])
        w.writerows(rows)
    return rows


def build_crosscheck(cache):
    """Second, independent source for FY figures: SEC's company facts API, which keeps one
    de-duplicated value per calendar period (the "frame"). Written to data/crosscheck_sec_frames.csv."""
    import json
    concepts = ["Assets", "NetCashProvidedByUsedInOperatingActivities", "NetIncomeLoss", "EarningsPerShareDiluted",
                "OperatingIncomeLoss", "StockholdersEquity", "CashAndCashEquivalentsAtCarryingValue"]
    out = []
    for t in DEBT:
        path = os.path.join(cache, f"cf_{t}.json")
        if not os.path.exists(path):
            continue
        facts = json.load(open(path))["facts"].get("us-gaap", {})
        for c in concepts:
            for unit, vals in facts.get(c, {}).get("units", {}).items():
                for v in vals:
                    fr = v.get("frame", "")
                    for y in range(2021, 2026):
                        if fr in (f"CY{y}", f"CY{y}Q4I"):
                            out.append([t, f"FY{y}", c, v["val"], fr, v["accn"]])
    with open(os.path.join(HERE, "data", "crosscheck_sec_frames.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["ticker", "period", "concept", "value", "frame", "accession"])
        w.writerows(out)


def main():
    cache = sys.argv[1] if len(sys.argv) > 1 else "/tmp/sec_raw"
    filings = list(csv.DictReader(open(os.path.join(HERE, "filings.csv"))))
    periods = [(f"FY{y}", f"{y}-01-01", f"{y}-12-31") for y in range(2021, 2026)]
    periods += [("9M2025", "2025-01-01", "2025-09-30"), ("9M2026", "2026-01-01", "2026-09-30")]
    long_rows = []
    for t in DEBT:
        fl = sorted([f for f in filings if f["ticker"] == t], key=lambda f: f["filed"], reverse=True)
        parsed = [(f, parse_instance(os.path.join(cache, f"{t}_{f['form']}_{f['period_end']}.xml"))) for f in fl]
        items = OrderedDict(COMMON)
        for (ot, oi), alts in OVERRIDES.items():
            if ot == t:
                items[oi] = alts
        items["capex"] = CAPEX[t]
        items["total_debt"] = DEBT[t]
        for label, start, end in periods:
            for item, alts in items.items():
                s = None if item in INSTANT else start
                if item in INSTANT and label.startswith("9M2025"):
                    continue  # no 30 Sep 2025 balance sheet in the 2026 10-Q
                for f, facts in parsed:  # newest filing first
                    if label.startswith("9M") and f["form"] != "10-Q":
                        continue
                    if label.startswith("FY") and f["form"] != "10-K":
                        continue
                    v, used = pick(facts, alts, s, end)
                    if item in SHARE_COUNTS and v == 0:
                        v = None  # e.g. Constellation before its 2022 spin off: no shares
                    if v is not None and t in SPLITS and f["filed"] < SPLITS[t][0]:
                        if item in PER_SHARE:
                            v, used = v / SPLITS[t][1], used + f" (split-adjusted /{SPLITS[t][1]:g})"
                        elif item in SHARE_COUNTS:
                            v, used = v * SPLITS[t][1], used + f" (split-adjusted x{SPLITS[t][1]:g})"
                    if v is not None:
                        long_rows.append([t, label, item, v, used, f["form"], f["accession"], f["filed"], s or "", end])
                        break
    with open(os.path.join(HERE, "data", "facts_long.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["ticker", "period", "item", "value", "xbrl_concepts", "form", "accession", "filed", "period_start", "period_end"])
        for r in long_rows:
            w.writerow(r[:3] + [repr(r[3]) if isinstance(r[3], float) and r[3] != int(r[3]) else int(r[3])] + r[4:])
    # wide table with derived lines
    wide = OrderedDict()
    for t, p, item, v, *_ in long_rows:
        wide.setdefault((t, p), {})[item] = v
    cols = list(COMMON) + ["capex", "total_debt", "ebitda", "net_debt", "fcf"]
    with open(os.path.join(HERE, "data", "database.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["ticker", "period"] + cols)
        for (t, p), d in wide.items():
            if d.get("operating_income") is not None and d.get("d_and_a") is not None:
                d["ebitda"] = d["operating_income"] + d["d_and_a"]
            if d.get("total_debt") is not None and d.get("cash") is not None:
                d["net_debt"] = d["total_debt"] - d["cash"]
            if d.get("cfo") is not None and d.get("capex") is not None:
                d["fcf"] = d["cfo"] - d["capex"]
            w.writerow([t, p] + ["" if d.get(c) is None else (round(d[c], 4) if abs(d[c]) < 1000 else int(d[c])) for c in cols])
    units = build_units(cache, filings, periods)
    build_crosscheck(cache)
    print(f"{len(long_rows)} consolidated facts and {len(units)} segment and subsidiary facts written")


if __name__ == "__main__":
    main()

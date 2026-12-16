"""Write a ready Tableau workbook for the WHOOP reverse valuation.

    python3 whoop.py && python3 build_twb.py

Writes tableau/whoop.twbx: a packaged workbook (whoop.twb, the CSV files under Data/csv/
and the Hyper extracts Tableau Public requires under Data/Extracts/). Needs tableauhyperapi.
Same XML approach as projects/hubspot/build_twb.py. Five sheets, one dashboard sized Automatic,
the one big number on top.
"""
from pathlib import Path
from xml.sax.saxutils import quoteattr, escape
import uuid
import zipfile

HERE = Path(__file__).resolve().parent
OUT = HERE / "tableau"
VERSION = "18.1"  # Tableau 2026.2 still writes workbook format 18.1; a newer number fails to load
DATA_DIR = "Data/csv"

GOLD, SLATE, GREY, LIGHT = "#c5a46d", "#263b54", "#bab0ac", "#8fa9c6"
SERIES = ["Needed for $10.1B", "Today's pace held"]
KINDS = ["WHOOP", "Private round", "Listed"]
STATUS = ["Still paying back", "Payback month", "Paid back"]
PEERS = ["Oura", "WHOOP", "Garmin", "Peloton"]
COLOURS = {
    "paths": ("series", dict(zip(SERIES, [GOLD, SLATE]))),
    "payback": ("status", dict(zip(STATUS, [GREY, GOLD, SLATE]))),
    "peers": ("kind", dict(zip(KINDS, [GOLD, LIGHT, SLATE]))),
}
SOURCES = {
    "kpi": [
        ("kpi_order", "integer", "dimension", "ordinal"),
        ("kpi", "string", "dimension", "nominal"),
        ("display", "string", "dimension", "nominal"),
    ],
    "paths": [
        ("year", "integer", "dimension", "ordinal"),
        ("series", "string", "dimension", "nominal"),
        ("members", "real", "measure", "quantitative"),
    ],
    "payback": [
        ("month", "integer", "dimension", "ordinal"),
        ("status", "string", "dimension", "nominal"),
        ("cumulative_cash", "real", "measure", "quantitative"),
    ],
    "peers": [
        ("company", "string", "dimension", "nominal"),
        ("kind", "string", "dimension", "nominal"),
        ("multiple", "real", "measure", "quantitative"),
    ],
    "sensitivity": [
        ("churn", "string", "dimension", "nominal"),
        ("price", "string", "dimension", "nominal"),
        ("members_needed", "real", "measure", "quantitative"),
    ],
}
CAPTIONS = {"series": "Path", "status": "One new member", "kind": "Type", "year": "Year", "month": "Month",
            "churn": "Churn a year", "price": "Revenue per member", "company": "Company"}
REMOTE_TYPE = {"string": 129, "integer": 20, "real": 5, "date": 7}
DS_NAME = {k: f"federated.{uuid.uuid5(uuid.NAMESPACE_URL, 'whoop/' + k).hex[:28]}" for k in SOURCES}

CALCS = {
    "paths": [("Calculation_members", "Members (M)", "real", "measure", "quantitative", "SUM([members])", "n#,##0.0")],
    "payback": [("Calculation_cash", "Cumulative cash (USD)", "real", "measure", "quantitative", "SUM([cumulative_cash])", "c\"$\"#,##0;-\"$\"#,##0")],
    "peers": [("Calculation_multiple", "Value to sales", "real", "measure", "quantitative", "SUM([multiple])", "n#,##0.0\"x\"")],
    "sensitivity": [("Calculation_needed", "Members needed by 2030 (M)", "real", "measure", "quantitative", "SUM([members_needed])", "n#,##0.0")],
}


def inst(source, field, deriv, kind):
    """Fully qualified column instance, e.g. [federated.x].[none:era:nk]."""
    return f"[{DS_NAME[source]}].[{deriv}:{field}:{kind}]"


HYPER_DIR = "Data/Extracts"
HYPER_REMOTE = {"string": 129, "integer": 20, "real": 5, "date": 133}


def extract_xml(source):
    """Tableau Public only opens workbooks whose data sits in Hyper extracts."""
    out = ["<extract count='-1' enabled='true' object-id='' units='records' user-specific='false'>",
           f"<connection access_mode='readonly' author-locale='en_US' class='hyper' dbname='{HYPER_DIR}/{source}.hyper' "
           "default-settings='hyper' schema='Extract' sslmode='' tablename='Extract' "
           "update-time='11/01/2026 12:00:00 PM' username='tableau_internal_user'>",
           "<relation name='Extract' table='[Extract].[Extract]' type='table' />", "<metadata-records>"]
    for i, (f, dt, role, _) in enumerate(SOURCES[source]):
        out.append("<metadata-record class='column'>"
                   f"<remote-name>{f}</remote-name><remote-type>{HYPER_REMOTE[dt]}</remote-type>"
                   f"<local-name>[{f}]</local-name><parent-name>[Extract]</parent-name>"
                   f"<remote-alias>{f}</remote-alias><ordinal>{i}</ordinal><family>{source}.csv</family>"
                   f"<local-type>{dt}</local-type><aggregation>{'Sum' if role == 'measure' else 'Count'}</aggregation>"
                   "<contains-null>true</contains-null></metadata-record>")
    out += ["</metadata-records>", "</connection>", "</extract>"]
    return out


def build_hyper(source, path):
    """Write extracts/<source>.csv into a Hyper file, table Extract.Extract."""
    import csv
    from datetime import date
    from tableauhyperapi import (HyperProcess, Telemetry, Connection, CreateMode, TableDefinition,
                                 TableName, SqlType, Inserter, Nullability)
    sql = {"string": SqlType.text(), "integer": SqlType.big_int(), "real": SqlType.double(), "date": SqlType.date()}
    conv = {"string": str, "integer": lambda v: int(float(v)), "real": float, "date": date.fromisoformat}
    cols = SOURCES[source]
    table = TableDefinition(TableName("Extract", "Extract"),
                            [TableDefinition.Column(f, sql[dt], Nullability.NULLABLE) for f, dt, _, _ in cols])
    with HyperProcess(Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU) as hp:
        with Connection(hp.endpoint, str(path), CreateMode.CREATE_AND_REPLACE) as con:
            con.catalog.create_schema("Extract")
            con.catalog.create_table(table)
            with open(HERE / "extracts" / f"{source}.csv", newline="") as fh, Inserter(con, table) as ins:
                for row in csv.DictReader(fh):
                    ins.add_row([None if row[f] in ("", None) else conv[dt](row[f][:10] if dt == "date" else row[f])
                                 for f, dt, _, _ in cols])
                ins.execute()


def datasource_xml(source):
    ds, tc = DS_NAME[source], "textscan." + DS_NAME[source].split(".")[1]
    cols = SOURCES[source]
    out = [f"<datasource caption='{source}' inline='true' name='{ds}' version='{VERSION}'>",
           "<connection class='federated'>", "<named-connections>",
           f"<named-connection caption='{source}' name='{tc}'>",
           f"<connection class='textscan' directory='{DATA_DIR}' filename='{source}.csv' password='' server='' />",
           "</named-connection>", "</named-connections>",
           f"<relation connection='{tc}' name='{source}.csv' table='[{source}#csv]' type='table'>",
           "<columns character-set='UTF-8' header='yes' locale='en_US' separator=','>"]
    for i, (f, dt, _, _) in enumerate(cols):
        out.append(f"<column datatype='{dt}' name='{f}' ordinal='{i}' />")
    out += ["</columns>", "</relation>", "<metadata-records>"]
    for i, (f, dt, role, _) in enumerate(cols):
        out.append("<metadata-record class='column'>"
                   f"<remote-name>{f}</remote-name><remote-type>{REMOTE_TYPE[dt]}</remote-type>"
                   f"<local-name>[{f}]</local-name><parent-name>[{source}.csv]</parent-name>"
                   f"<remote-alias>{f}</remote-alias><ordinal>{i}</ordinal><local-type>{dt}</local-type>"
                   f"<aggregation>{'Sum' if role == 'measure' else 'Count'}</aggregation>"
                   "<contains-null>true</contains-null></metadata-record>")
    out += ["</metadata-records>", "</connection>", "<aliases enabled='yes' />"]
    for f, dt, role, typ in cols:
        cap = f" caption={quoteattr(CAPTIONS[f])}" if f in CAPTIONS else ""
        out.append(f"<column{cap} datatype='{dt}' name='[{f}]' role='{role}' type='{typ}' />")
    for internal, cap, dt, role, typ, formula, fmt in CALCS.get(source, []):
        f_attr = f" default-format='{fmt}'" if fmt else ""
        out.append(f"<column caption={quoteattr(cap)} datatype='{dt}'{f_attr} name='[{internal}]' "
                   f"role='{role}' type='{typ}'><calculation class='tableau' formula={quoteattr(formula)} />"
                   "</column>")
    out += extract_xml(source)
    out.append("<layout dim-ordering='alphabetic' measure-ordering='alphabetic' show-structure='true' />")
    if source in COLOURS:
        field, cmap = COLOURS[source]
        out += ["<style>", "<style-rule element='mark'>",
                f"<encoding attr='color' field='[none:{field}:nk]' palette='Patrik site' type='palette'>"]
        for val, col in cmap.items():
            out.append(f"<map to='{col}'><bucket>{escape(chr(34) + val + chr(34))}</bucket></map>")
        out += ["</encoding>", "</style-rule>", "</style>"]
    out.append("</datasource>")
    return "\n".join(out)


# ------------------------------------------------------------------- worksheets
def deps_xml(source, fields, calcs, instances):
    """datasource-dependencies: the columns and column instances a sheet uses."""
    ds = DS_NAME[source]
    meta = {f: (dt, role, typ) for f, dt, role, typ in SOURCES[source]}
    out = [f"<datasource-dependencies datasource='{ds}'>"]
    for internal, cap, dt, role, typ, formula, fmt in CALCS.get(source, []):
        if internal in calcs:
            f_attr = f" default-format='{fmt}'" if fmt else ""
            out.append(f"<column caption={quoteattr(cap)} datatype='{dt}'{f_attr} name='[{internal}]' "
                       f"role='{role}' type='{typ}'><calculation class='tableau' formula={quoteattr(formula)} />"
                       "</column>")
    for f in fields:
        dt, role, typ = meta[f]
        cap = f" caption={quoteattr(CAPTIONS[f])}" if f in CAPTIONS else ""
        out.append(f"<column{cap} datatype='{dt}' name='[{f}]' role='{role}' type='{typ}' />")
    for col, deriv, kind, typ in instances:
        out.append(f"<column-instance column='[{col}]' derivation='{deriv}' "
                   f"name='[{deriv.lower() if deriv != 'User' else 'usr'}:{col}:{kind}]' pivot='key' type='{typ}' />")
    out.append("</datasource-dependencies>")
    return "\n".join(out)


def title_xml(text):
    return ("<layout-options><title><formatted-text>"
            f"<run bold='true' fontsize='12'>{escape(text)}</run>"
            "</formatted-text></title></layout-options>")


def worksheet(name, title, source, fields, calcs, instances, rows, cols, mark,
              encodings=(), labels=False, sorts=(), filters=(), caption=None, ws_style=''):
    ds = DS_NAME[source]
    enc = "".join(f"<{kind} column='{col}' />" for kind, col in encodings)
    pane_style = ("<style><style-rule element='mark'><format attr='mark-labels-show' value='true' />"
                  + ("<format attr='mark-labels-line-first' value='false' /><format attr='mark-labels-line-last' value='true' />" if mark == "Line" else "")
                  + "</style-rule></style>") if labels else ""
    sort_xml = "".join(sorts)
    filt_xml = "".join(filters)
    if filters:
        import re
        cols_f = re.findall(r"<filter class='categorical' column='([^']+)'", filt_xml)
        sort_xml += "<slices>" + "".join(f"<column>{c}</column>" for c in cols_f) + "</slices>"
    cap = (f"<caption><formatted-text><run>{escape(caption)}</run></formatted-text></caption>"
           if caption else "")
    return f"""<worksheet name={quoteattr(name)}>
{title_xml(title)}
<table>
<view>
<datasources><datasource caption='{source}' name='{ds}' /></datasources>
{deps_xml(source, fields, calcs, instances)}
{filt_xml}
{sort_xml}
<aggregation value='true' />
</view>
<style>{ws_style}</style>
<panes>
<pane selection-relaxation-option='selection-relaxation-allow'>
<view><breakdown value='auto' /></view>
<mark class='{mark}' />
<encodings>{enc}</encodings>
{pane_style}
</pane>
</panes>
<rows>{rows}</rows>
<cols>{cols}</cols>
</table>
<simple-id uuid='{{{str(uuid.uuid5(uuid.NAMESPACE_URL, 'whoop/sheet/' + name)).upper()}}}' />
</worksheet>""".replace("\n\n", "\n"), cap


def manual_sort(source, field, kind, values):
    buckets = "".join(f"<bucket>{escape(chr(34) + v + chr(34))}</bucket>" for v in values)
    return (f"<manual-sort column='{inst(source, field, 'none', kind)}' direction='ASC'>"
            f"<dictionary>{buckets}</dictionary></manual-sort>")


KP, PA, PB, PE, SE = "kpi", "paths", "payback", "peers", "sensitivity"


def usr(source, calc, kind="qk"):
    return f"[{DS_NAME[source]}].[usr:{calc}:{kind}]"


KPIS = ["Members needed by 2030", "At today's pace by 2030", "Needed against today", "Needed a year", "Today's pace"]
SHEETS = [
    worksheet("Headline", "To be worth $10.1B, WHOOP needs about 17.0M members by 2030", KP, ["kpi", "kpi_order", "display"], [],
              [("kpi", "None", "nk", "nominal"), ("display", "None", "nk", "nominal")],
              rows="", cols=inst(KP, "kpi", "none", "nk"), mark="Text",
              encodings=[("text", inst(KP, "display", "none", "nk"))],
              sorts=[manual_sort(KP, "kpi", "nk", KPIS)],
              ws_style="<style-rule element='worksheet'><format attr='display-field-labels' scope='cols' "
                       "value='false' /></style-rule><style-rule element='cell'><format attr='font-size' value='22' />"
                       "<format attr='font-weight' value='bold' /><format attr='color' value='#7D5F2A' /></style-rule>"),
    worksheet("Path", "The path $10.1B needs (17.0M by 2030) climbs far faster than today's pace (10.4M)", PA,
              ["year", "series", "members"], ["Calculation_members"],
              [("year", "None", "ok", "ordinal"), ("series", "None", "nk", "nominal"),
               ("Calculation_members", "User", "qk", "quantitative")],
              rows=usr(PA, "Calculation_members"), cols=inst(PA, "year", "none", "ok"), mark="Line",
              encodings=[("color", inst(PA, "series", "none", "nk"))],
              sorts=[manual_sort(PA, "series", "nk", SERIES)],
              caption="Members at year end (millions). Today's pace: 2.5M in March to 3.5M in November 2026, 1.57M a year (WHOOP; Fierce Healthcare)."),
    worksheet("Payback", "A new member pays back their up front cost in month 13", PB,
              ["month", "status", "cumulative_cash"], ["Calculation_cash"],
              [("month", "None", "ok", "ordinal"), ("status", "None", "nk", "nominal"),
               ("Calculation_cash", "User", "qk", "quantitative")],
              rows=usr(PB, "Calculation_cash"), cols=inst(PB, "month", "none", "ok"), mark="Bar",
              encodings=[("color", inst(PB, "status", "none", "nk"))],
              sorts=[manual_sort(PB, "status", "nk", STATUS)],
              caption="Expected cumulative cash from one new member: $220 up front, then $19.50 gross profit a month, counting members who leave (estimates)."),
    worksheet("Peers", "WHOOP is priced closer to Oura than to Garmin or Peloton", PE,
              ["company", "kind", "multiple"], ["Calculation_multiple"],
              [("company", "None", "nk", "nominal"), ("kind", "None", "nk", "nominal"),
               ("Calculation_multiple", "User", "qk", "quantitative")],
              rows=inst(PE, "company", "none", "nk"), cols=usr(PE, "Calculation_multiple"), mark="Bar", labels=True,
              encodings=[("color", inst(PE, "kind", "none", "nk"))],
              sorts=[manual_sort(PE, "company", "nk", PEERS)],
              caption="Equity value to latest yearly sales; WHOOP on its $1.1B bookings run rate."),
    worksheet("Sensitivity", "Higher churn needs millions more members; a higher price needs millions fewer", SE,
              ["churn", "price", "members_needed"], ["Calculation_needed"],
              [("churn", "None", "nk", "nominal"), ("price", "None", "nk", "nominal"),
               ("Calculation_needed", "User", "qk", "quantitative")],
              rows=inst(SE, "churn", "none", "nk"), cols=inst(SE, "price", "none", "nk"), mark="Text",
              encodings=[("text", usr(SE, "Calculation_needed"))],
              caption="Members needed by 2030 (millions). Base case: 25% churn, $360 a member."),
]
SHEET_NAMES = ["Headline", "Path", "Payback", "Peers", "Sensitivity"]


def dashboard_xml():
    zones, zid = [], 10

    def z(name, x, y, w, h):
        nonlocal zid
        zid += 1
        return f"<zone h='{h}' id='{zid}' name={quoteattr(name)} show-title='true' w='{w}' x='{x}' y='{y}' />"

    def text(txt, x, y, w, h, size, bold):
        nonlocal zid
        zid += 1
        b = " bold='true'" if bold else ""
        return (f"<zone h='{h}' id='{zid}' type-v2='text' w='{w}' x='{x}' y='{y}'>"
                f"<formatted-text><run{b} fontsize='{size}'>{escape(txt)}</run></formatted-text></zone>")

    def legend(sheet, source, field, x, y, w, h):
        nonlocal zid
        zid += 1
        return (f"<zone h='{h}' id='{zid}' name={quoteattr(sheet)} pane-specification-id='0' "
                f"param='{inst(source, field, 'none', 'nk')}' type-v2='color' w='{w}' x='{x}' y='{y}' />")

    zones += [
        text("What Has to Be True for WHOOP to Be Worth $10.1 Billion?", 1000, 800, 98000, 4200, 18, True),
        text("Reverse valuation on public facts (WHOOP, Garmin and Peloton releases) and labelled estimates. Bookings run ahead of revenue, so the base case uses $360 a member, not $1.1B / 2.5M = $440.",
             1000, 5000, 98000, 4000, 10, False),
        z("Headline", 1000, 9200, 98000, 12500),
        z("Path", 1000, 22500, 62000, 36000),
        legend("Path", PA, "series", 64000, 22500, 35000, 7500),
        z("Peers", 64000, 30500, 35000, 28000),
        z("Payback", 1000, 59500, 62000, 35000),
        legend("Payback", PB, "status", 64000, 59500, 35000, 9000),
        text("Margins matter more than members: at a 58% gross margin WHOOP would need 27.5M members by 2030, "
             "at 72% only 12.2M. A discount rate 2 points lower or higher gives 11.9M or 23.1M.",
             64000, 69500, 35000, 25000, 11, False),
        text("Sources: WHOOP press releases (31 Mar and 8 Jul 2026), Fierce Healthcare (18 Nov 2026), Garmin and Peloton earnings releases and filings, "
             "TechCrunch on Oura. Estimates are labelled on patrikvilbergsson.com. Not investment advice. "
             "Built by Patrik Vilbergsson.", 1000, 95000, 98000, 4500, 9, False),
    ]
    return f"""<dashboard name='WHOOP'>
<style />
<size sizing-mode='automatic' />
<zones>
<zone h='100000' id='1' type-v2='layout-basic' w='100000' x='0' y='0'>
{chr(10).join(zones)}
</zone>
</zones>
<simple-id uuid='{{{str(uuid.uuid5(uuid.NAMESPACE_URL, 'whoop/dashboard')).upper()}}}' />
</dashboard>"""


def workbook_xml():
    sheets = "\n".join(s for s, _ in SHEETS)
    cards = ("<cards><edge name='left'><strip size='160'><card type='pages' /><card type='filters' />"
             "<card type='marks' /></strip></edge><edge name='top'><strip size='2147483647'>"
             "<card type='columns' /></strip><strip size='2147483647'><card type='rows' /></strip>"
             "<strip size='31'><card type='title' /></strip></edge></cards>")
    viewpoints = "".join(f"<viewpoint name={quoteattr(n)}><zoom type='entire-view' /></viewpoint>" for n in SHEET_NAMES)
    windows = "\n".join(f"<window class='worksheet' name={quoteattr(n)}>{cards}</window>" for n in SHEET_NAMES)
    return f"""<?xml version='1.0' encoding='utf-8' ?>
<workbook original-version='{VERSION}' source-build='2026.2.3 (20262.26.0912.1023)' source-platform='mac' locale='en_US' version='{VERSION}' xmlns:user='http://www.tableausoftware.com/xml/user'>
<document-format-change-manifest>
<AccessibleZoneTabOrder />
<AnimationOnByDefault />
<MarkAnimation />
<ObjectModelEncapsulateLegacy />
<ObjectModelExtractV2 />
<ObjectModelTableType />
<SchemaViewerObjectModel />
<SetMembershipControl />
<SheetIdentifierTracking />
<SortTagCleanup />
<VConnDownstreamExtractsWithWarnings />
</document-format-change-manifest>
<preferences><color-palette custom='true' name='Patrik site' type='regular'><color>#c5a46d</color><color>#263b54</color><color>#bab0ac</color><color>#8fa9c6</color><color>#101b2b</color></color-palette></preferences>
<datasources>
{chr(10).join(datasource_xml(s) for s in SOURCES)}
</datasources>
<worksheets>
{sheets}
</worksheets>
<dashboards>
{dashboard_xml()}
</dashboards>
<windows>
<window class='dashboard' maximized='true' name='WHOOP'><viewpoints>{viewpoints}</viewpoints><active id='-1' /></window>
{windows}
</windows>
</workbook>
"""


def prep_extracts():
    """Tableau ready CSVs in extracts/, built from data/."""
    import csv
    ex = HERE / "extracts"
    ex.mkdir(exist_ok=True)
    rd = lambda n: list(csv.DictReader(open(HERE / "data" / n)))   # noqa: E731
    h = rd("headline.csv")[0]
    kpi = [(1, "Members needed by 2030", f"{float(h['members_needed']):.1f}M"),
           (2, "At today's pace by 2030", f"{float(h['momentum_2030']):.1f}M"),
           (3, "Needed against today", f"{float(h['adds_needed']) / float(h['pace_adds']):.1f}x the pace"),
           (4, "Needed a year", f"{float(h['adds_needed']):.2f}M net new"),
           (5, "Today's pace", f"{float(h['pace_adds']):.2f}M a year")]
    def w(name, header, rows):
        with open(ex / f"{name}.csv", "w", newline="") as fh:
            cw = csv.writer(fh)
            cw.writerow(header)
            cw.writerows(rows)
    w("kpi", ["kpi_order", "kpi", "display"], kpi)
    w("paths", ["year", "series", "members"], [(r["year"], r["series"], r["members"]) for r in rd("paths.csv")])
    w("payback", ["month", "status", "cumulative_cash"], [(r["month"], r["status"], r["cumulative_cash"]) for r in rd("payback.csv")])
    w("peers", ["company", "kind", "multiple"], [(r["company"].split(" (")[0], r["kind"], r["multiple"]) for r in rd("peers.csv")])
    w("sensitivity", ["churn", "price", "members_needed"],
      [(f"{float(r['churn']):.0%}", f"${float(r['price']):,.0f}", r["members_needed"]) for r in rd("sensitivity.csv")])


def main():
    import tempfile
    prep_extracts()
    OUT.mkdir(exist_ok=True)
    twb = workbook_xml()
    with zipfile.ZipFile(OUT / "whoop.twbx", "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("whoop.twb", twb)
        with tempfile.TemporaryDirectory() as tmp:
            for s in SOURCES:
                z.write(HERE / "extracts" / f"{s}.csv", f"{DATA_DIR}/{s}.csv")
                build_hyper(s, Path(tmp) / f"{s}.hyper")
                z.write(Path(tmp) / f"{s}.hyper", f"{HYPER_DIR}/{s}.hyper")
    print(f"Wrote {OUT / 'whoop.twbx'} ({len(SHEETS)} sheets, 1 dashboard)")


if __name__ == "__main__":
    main()

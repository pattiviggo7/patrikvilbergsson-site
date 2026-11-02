"""Write a ready Tableau workbook for the HubSpot deep dive.

    python3 build.py && python3 build_twb.py

Writes tableau/hubspot.twbx: a packaged workbook (hubspot.twb, the CSV files under
Data/csv/ and the Hyper extracts Tableau Public requires under Data/Extracts/).
Needs the Tableau Hyper API: pip install tableauhyperapi
Patrik opens the .twbx in Tableau Public, signs in and saves to Tableau Public.

Five sheets and one dashboard sized Automatic. The margin sheet is driven by a
single value filter on basis ("Stock pay counted" or "Stock pay ignored"), shown on the
dashboard as a two button switch.
Same XML approach as projects/next-round/build_twb.py (format 18.1, Hyper extracts).
"""
from pathlib import Path
from xml.sax.saxutils import quoteattr, escape
import uuid
import zipfile

HERE = Path(__file__).resolve().parent
OUT = HERE / "tableau"
VERSION = "18.1"  # Tableau 2026.2 still writes workbook format 18.1; a newer number fails to load
DATA_DIR = "Data/csv"

# Tableau keeps a colour assignment only when the colour is in its default palette (Tableau 10),
# so the site blue and gold are approximated by Tableau 10 blue and orange.
BLUE, GOLD, GREY, TEAL, RED = "#4e79a7", "#f28e2b", "#bab0ac", "#76b7b2", "#e15759"
DRIVERS = ["Revenue", "Customers", "Revenue per customer"]
METRICS = ["Free cash flow margin", "Operating margin"]
COST_LINES = ["Sales and marketing", "Research and development", "General and administrative", "Stock based pay"]
KPIS = ["Revenue 2025", "Customers", "Revenue per customer", "Free cash flow margin", "FCF margin after stock pay"]
COLOURS = {
    "growth_drivers": ("driver", dict(zip(DRIVERS, [GREY, BLUE, GOLD]))),
    "margins": ("metric", dict(zip(METRICS, [BLUE, GOLD]))),
    "cost_lines": ("cost_line", dict(zip(COST_LINES, [BLUE, GREY, TEAL, RED]))),
}

SOURCES = {
    "kpi": [
        ("kpi_order", "integer", "dimension", "ordinal"),
        ("kpi", "string", "dimension", "nominal"),
        ("value", "real", "measure", "quantitative"),
        ("display", "string", "dimension", "nominal"),
        ("detail", "string", "dimension", "nominal"),
    ],
    "growth_drivers": [
        ("year", "integer", "dimension", "ordinal"),
        ("driver", "string", "dimension", "nominal"),
        ("driver_order", "integer", "dimension", "ordinal"),
        ("growth", "real", "measure", "quantitative"),
    ],
    "retention": [
        ("year", "integer", "dimension", "ordinal"),
        ("retention_metric", "string", "dimension", "nominal"),
        ("customers", "real", "measure", "quantitative"),
        ("avg_subscription_revenue_per_customer_usd", "real", "measure", "quantitative"),
        ("net_revenue_retention", "real", "measure", "quantitative"),
    ],
    "margins": [
        ("year", "integer", "dimension", "ordinal"),
        ("basis", "string", "dimension", "nominal"),
        ("metric", "string", "dimension", "nominal"),
        ("margin", "real", "measure", "quantitative"),
    ],
    "cost_lines": [
        ("year", "integer", "dimension", "ordinal"),
        ("cost_line", "string", "dimension", "nominal"),
        ("line_order", "integer", "dimension", "ordinal"),
        ("pct_of_revenue", "real", "measure", "quantitative"),
    ],
}
CAPTIONS = {"driver": "Growth in", "metric": "Margin", "cost_line": "Share of revenue", "basis": "Stock pay",
            "year": "Year"}
REMOTE_TYPE = {"string": 129, "integer": 20, "real": 5, "date": 7}
DS_NAME = {k: f"federated.{uuid.uuid5(uuid.NAMESPACE_URL, 'hubspot/' + k).hex[:28]}" for k in SOURCES}

# Calculated fields: (internal name, caption, datatype, role, type, formula, default format)
CALCS = {
    "growth_drivers": [
        ("Calculation_growth", "Growth", "real", "measure", "quantitative", "SUM([growth])", "p0.0%"),
    ],
    "retention": [
        ("Calculation_nrr", "Growth From Existing Customers", "real", "measure", "quantitative",
         "AVG([net_revenue_retention]) - 1", "p0.0%"),
    ],
    "margins": [
        ("Calculation_margin", "Margin", "real", "measure", "quantitative",
         "AVG([margin])", "p0.0%"),
    ],
    "cost_lines": [
        ("Calculation_share", "Share of Revenue", "real", "measure", "quantitative",
         "AVG([pct_of_revenue])", "p0.0%"),
    ],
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
                f"<encoding attr='color' field='[none:{field}:nk]' type='palette'>"]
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
                  "</style-rule></style>") if labels else ""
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
<simple-id uuid='{{{str(uuid.uuid5(uuid.NAMESPACE_URL, 'hubspot/sheet/' + name)).upper()}}}' />
</worksheet>""".replace("\n\n", "\n"), cap


def manual_sort(source, field, kind, values):
    buckets = "".join(f"<bucket>{escape(chr(34) + v + chr(34))}</bucket>" for v in values)
    return (f"<manual-sort column='{inst(source, field, 'none', kind)}' direction='ASC'>"
            f"<dictionary>{buckets}</dictionary></manual-sort>")


KP, GD, RT, MG, CL = "kpi", "growth_drivers", "retention", "margins", "cost_lines"
# Single value filter that works as the "count stock pay?" switch on the dashboard.
BASIS_FILTER = (f"<filter class='categorical' column='{inst(MG, 'basis', 'none', 'nk')}'>"
                "<groupfilter function='member' level='[none:basis:nk]' member='&quot;Stock pay counted&quot;' "
                "user:ui-domain='database' user:ui-enumeration='inclusive' user:ui-marker='enumerate' />"
                "</filter>")


def usr(source, calc, kind="qk"):
    return f"[{DS_NAME[source]}].[usr:{calc}:{kind}]"


YEAR = ("year", "None", "ok", "ordinal")
SHEETS = [
    worksheet("KPIs", "HubSpot in 2025", KP, ["kpi", "kpi_order", "display", "detail"], [],
              [("kpi", "None", "nk", "nominal"), ("display", "None", "nk", "nominal")],
              rows="", cols=inst(KP, "kpi", "none", "nk"), mark="Text",
              encodings=[("text", inst(KP, "display", "none", "nk"))],
              sorts=[manual_sort(KP, "kpi", "nk", KPIS)],
              ws_style="<style-rule element='worksheet'><format attr='display-field-labels' scope='cols' "
                       "value='false' /></style-rule>"),
    worksheet("Growth Drivers", "Since 2023 growth comes from new customers: revenue per customer is flat", GD,
              ["year", "driver", "growth"], ["Calculation_growth"],
              [YEAR, ("driver", "None", "nk", "nominal"), ("Calculation_growth", "User", "qk", "quantitative")],
              rows=usr(GD, "Calculation_growth"), cols=inst(GD, "year", "none", "ok"),
              mark="Line", encodings=[("color", inst(GD, "driver", "none", "nk"))],
              sorts=[manual_sort(GD, "driver", "nk", DRIVERS)],
              caption="Year on year growth. Customers at year end; revenue per customer is HubSpot's average "
                      "subscription revenue per customer. Source: Form 10-K filings."),
    worksheet("Retention", "Existing customers now add 2 to 4% a year, down from 15% in 2021", RT,
              ["year", "net_revenue_retention"], ["Calculation_nrr"],
              [YEAR, ("Calculation_nrr", "User", "qk", "quantitative")],
              rows=usr(RT, "Calculation_nrr"), cols=inst(RT, "year", "none", "ok"), mark="Line", labels=True,
              caption="Net revenue retention minus 100%: how much more last year's customers paid this year. "
                      "2017 and 2018 use the older Subscription Dollar Retention Rate."),
    worksheet("Margins", "Count stock pay and an 18% free cash flow margin becomes 2%", MG,
              ["year", "basis", "metric", "margin"], ["Calculation_margin"],
              [YEAR, ("basis", "None", "nk", "nominal"), ("metric", "None", "nk", "nominal"),
               ("Calculation_margin", "User", "qk", "quantitative")],
              rows=usr(MG, "Calculation_margin"), cols=inst(MG, "year", "none", "ok"), mark="Line",
              encodings=[("color", inst(MG, "metric", "none", "nk"))],
              sorts=[manual_sort(MG, "metric", "nk", METRICS)], filters=[BASIS_FILTER],
              caption="Free cash flow = cash from operations - capex - capitalised software. With stock pay counted, "
                      "operating margin is GAAP and free cash flow has stock pay subtracted."),
    worksheet("Cost Lines", "Sales and marketing fell from 51% to 44% of revenue: that is where break even came from", CL,
              ["year", "cost_line", "pct_of_revenue"], ["Calculation_share"],
              [YEAR, ("cost_line", "None", "nk", "nominal"), ("Calculation_share", "User", "qk", "quantitative")],
              rows=usr(CL, "Calculation_share"), cols=inst(CL, "year", "none", "ok"), mark="Line",
              encodings=[("color", inst(CL, "cost_line", "none", "nk"))],
              sorts=[manual_sort(CL, "cost_line", "nk", COST_LINES)],
              caption="Share of revenue. Stock based pay sits inside the other three lines; shown for scale."),
]
SHEET_NAMES = ["KPIs", "Growth Drivers", "Retention", "Margins", "Cost Lines"]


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

    def switch(x, y, w, h):
        nonlocal zid
        zid += 1
        return (f"<zone h='{h}' id='{zid}' mode='radiolist' name='Margins' param='{inst(MG, 'basis', 'none', 'nk')}' "
                f"type-v2='filter' w='{w}' x='{x}' y='{y}' />").replace("mode='radiolist'", "mode='dropdown'")

    zones += [
        text("HubSpot: Growing on New Customers, Breaking Even on Stock Pay", 1000, 1000, 74000, 4000, 18, True),
        text("Revenue grew 19% in 2025, almost all from adding customers. Free cash flow looks like 18% of "
             "revenue, but stock pay of $528M absorbs 92% of it. Public data: SEC 10-K and 10-Q filings.",
             1000, 5000, 74000, 5000, 11, False),
        switch(76000, 3000, 23000, 7000),
        z("KPIs", 1000, 11000, 98000, 12500),
        z("Growth Drivers", 1000, 24000, 35000, 35000),
        legend("Growth Drivers", GD, "driver", 36000, 30000, 13500, 12000),
        z("Retention", 50500, 24000, 48500, 35000),
        z("Margins", 1000, 60000, 35000, 35000),
        legend("Margins", MG, "metric", 36000, 66000, 13500, 10000),
        z("Cost Lines", 50500, 60000, 35000, 35000),
        legend("Cost Lines", CL, "cost_line", 85500, 66000, 13500, 15000),
        text("Source: U.S. Securities and Exchange Commission, EDGAR XBRL financial data and HubSpot, Inc. Form 10-K "
             "filings, fiscal years 2013 to 2025. Built by Patrik Vilbergsson.", 1000, 95500, 98000, 4000, 9, False),
    ]
    return f"""<dashboard name='HubSpot'>
<style />
<size sizing-mode='automatic' />
<zones>
<zone h='100000' id='1' type-v2='layout-basic' w='100000' x='0' y='0'>
{chr(10).join(zones)}
</zone>
</zones>
<simple-id uuid='{{{str(uuid.uuid5(uuid.NAMESPACE_URL, 'hubspot/dashboard')).upper()}}}' />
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
<workbook original-version='{VERSION}' source-build='2026.2.3 (20262.26.0912.1023)' source-platform='mac' version='{VERSION}' xmlns:user='http://www.tableausoftware.com/xml/user'>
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
<window class='dashboard' maximized='true' name='HubSpot'><viewpoints>{viewpoints}</viewpoints><active id='-1' /></window>
{windows}
</windows>
</workbook>
"""


def main():
    import tempfile
    OUT.mkdir(exist_ok=True)
    twb = workbook_xml()
    with zipfile.ZipFile(OUT / "hubspot.twbx", "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("hubspot.twb", twb)
        with tempfile.TemporaryDirectory() as tmp:
            for s in SOURCES:
                z.write(HERE / "extracts" / f"{s}.csv", f"{DATA_DIR}/{s}.csv")
                build_hyper(s, Path(tmp) / f"{s}.hyper")
                z.write(Path(tmp) / f"{s}.hyper", f"{HYPER_DIR}/{s}.hyper")
    print(f"Wrote {OUT / 'hubspot.twbx'} ({len(SHEETS)} sheets, 1 dashboard)")


if __name__ == "__main__":
    main()

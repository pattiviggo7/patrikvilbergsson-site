"""Write a ready Tableau workbook for the Massachusetts sports betting project.

    python3 build.py && python3 build_twb.py

Writes tableau/ma-sports-betting.twbx: a packaged workbook (the .twb, the CSV files under
Data/csv/ and the Hyper extracts Tableau Public requires under Data/Extracts/).
Needs the Tableau Hyper API: pip install tableauhyperapi
Same XML approach as projects/hubspot/build_twb.py (format 18.1, Hyper extracts, colours from
Tableau's default palette, which is the only palette Tableau keeps colour assignments for).
Patrik opens the .twbx in Tableau Public, signs in and saves to Tableau Public.
"""
from pathlib import Path
from xml.sax.saxutils import quoteattr, escape
import uuid
import zipfile

HERE = Path(__file__).resolve().parent
OUT = HERE / "tableau"
VERSION = "18.1"
DATA_DIR = "Data/csv"

BLUE, ORANGE, RED, TEAL, GREEN, GREY = "#4e79a7", "#f28e2b", "#e15759", "#76b7b2", "#59a14f", "#bab0ac"
GROUPS = ["DraftKings", "FanDuel", "Fanatics", "BetMGM", "Other online"]
GROUP_COLOURS = dict(zip(GROUPS, [GREEN, BLUE, RED, ORANGE, GREY]))
OPERATORS = ["Fanatics", "BetMGM", "Bally\u2019s", "Caesars", "DraftKings", "theScore Bet", "FanDuel"]
OP_COLOURS = {**{k: v for k, v in GROUP_COLOURS.items() if k != "Other online"},
              "Bally\u2019s": GREY, "Caesars": GREY, "theScore Bet": GREY}
YEARS = ["2026", "2025", "2024", "2023"]  # 2026 first, so it gets the strongest colour
KPIS = ["Online handle, Jan to Sep 2026", "Online revenue (win)", "DraftKings share of handle",
        "Fanatics share of handle", "State tax since launch"]
COLOURS = {
    "quarterly_share": ("group", GROUP_COLOURS),
    "share_change": ("group", GROUP_COLOURS),
    "hold_2026": ("group", GROUP_COLOURS),
    "monthly_market": ("year_label", dict(zip(YEARS, [GREY, TEAL, BLUE, RED]))),
}

SOURCES = {
    "kpi": [
        ("kpi_order", "integer", "dimension", "ordinal"),
        ("kpi", "string", "dimension", "nominal"),
        ("value", "real", "measure", "quantitative"),
        ("display", "string", "dimension", "nominal"),
        ("detail", "string", "dimension", "nominal"),
    ],
    "quarterly_share": [
        ("quarter", "string", "dimension", "ordinal"),
        ("group", "string", "dimension", "nominal"),
        ("handle", "real", "measure", "quantitative"),
        ("win", "real", "measure", "quantitative"),
        ("handle_share", "real", "measure", "quantitative"),
        ("win_share", "real", "measure", "quantitative"),
        ("group_order", "integer", "dimension", "ordinal"),
        ("quarter_start", "date", "dimension", "ordinal"),
    ],
    "share_change": [
        ("operator", "string", "dimension", "nominal"),
        ("share_change", "real", "measure", "quantitative"),
        ("share_2024", "real", "measure", "quantitative"),
        ("share_2026", "real", "measure", "quantitative"),
        ("group", "string", "dimension", "nominal"),
    ],
    "monthly_market": [
        ("year", "integer", "dimension", "ordinal"),
        ("month_num", "integer", "dimension", "ordinal"),
        ("handle", "real", "measure", "quantitative"),
        ("win", "real", "measure", "quantitative"),
        ("month_name", "string", "dimension", "nominal"),
        ("year_label", "string", "dimension", "nominal"),
    ],
    "hold_2026": [
        ("operator", "string", "dimension", "nominal"),
        ("handle", "real", "measure", "quantitative"),
        ("win", "real", "measure", "quantitative"),
        ("hold", "real", "measure", "quantitative"),
        ("handle_share", "real", "measure", "quantitative"),
        ("group", "string", "dimension", "nominal"),
    ],
}
CAPTIONS = {"group": "Operator", "operator": "Operator", "year_label": "Year", "quarter": "Quarter",
            "month_num": "Month"}
REMOTE_TYPE = {"string": 129, "integer": 20, "real": 5, "date": 7}
DS_NAME = {k: f"federated.{uuid.uuid5(uuid.NAMESPACE_URL, 'ma-sports-betting/' + k).hex[:28]}" for k in SOURCES}

# Calculated fields: (internal name, caption, datatype, role, type, formula, default format)
CALCS = {
    "quarterly_share": [("Calculation_share", "Share of Online Handle", "real", "measure", "quantitative",
                         "AVG([handle_share])", "p0%")],
    "share_change": [("Calculation_change", "Change in Share (points)", "real", "measure", "quantitative",
                      "SUM([share_change]) * 100", "n+0.0;-0.0")],
    "monthly_market": [("Calculation_handle", "Online Handle ($M)", "real", "measure", "quantitative",
                        "SUM([handle]) / 1000000", "n#,##0")],
    "hold_2026": [("Calculation_hold", "Hold, Jan to Sep 2026", "real", "measure", "quantitative",
                   "SUM([win]) / SUM([handle])", "p0.0%")],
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
<simple-id uuid='{{{str(uuid.uuid5(uuid.NAMESPACE_URL, 'ma-sports-betting/sheet/' + name)).upper()}}}' />
</worksheet>""".replace("\n\n", "\n"), cap


def manual_sort(source, field, kind, values):
    buckets = "".join(f"<bucket>{escape(chr(34) + v + chr(34))}</bucket>" for v in values)
    return (f"<manual-sort column='{inst(source, field, 'none', kind)}' direction='ASC'>"
            f"<dictionary>{buckets}</dictionary></manual-sort>")



KP, QS, SC, MM, HD = "kpi", "quarterly_share", "share_change", "monthly_market", "hold_2026"


def usr(source, calc, kind="qk"):
    return f"[{DS_NAME[source]}].[usr:{calc}:{kind}]"


SHEETS = [
    worksheet("KPIs", "Massachusetts online sports betting", KP, ["kpi", "kpi_order", "display"], [],
              [("kpi", "None", "nk", "nominal"), ("display", "None", "nk", "nominal")],
              rows="", cols=inst(KP, "kpi", "none", "nk"), mark="Text",
              encodings=[("text", inst(KP, "display", "none", "nk"))],
              sorts=[manual_sort(KP, "kpi", "nk", KPIS)],
              ws_style="<style-rule element='worksheet'><format attr='display-field-labels' scope='cols' "
                       "value='false' /></style-rule>"),
    worksheet("Share", "DraftKings has taken about half of every dollar bet online since launch", QS,
              ["quarter", "group", "handle_share"], ["Calculation_share"],
              [("quarter", "None", "ok", "ordinal"), ("group", "None", "nk", "nominal"),
               ("Calculation_share", "User", "qk", "quantitative")],
              rows=usr(QS, "Calculation_share"), cols=inst(QS, "quarter", "none", "ok"), mark="Line",
              encodings=[("color", inst(QS, "group", "none", "nk"))],
              sorts=[manual_sort(QS, "group", "nk", GROUPS)],
              caption="Share of online handle (money bet) by quarter. Other online: Caesars, theScore Bet, Bally's."),
    worksheet("Share Change", "Fanatics' gain came mostly out of FanDuel, not DraftKings", SC,
              ["operator", "group", "share_change"], ["Calculation_change"],
              [("operator", "None", "nk", "nominal"), ("group", "None", "nk", "nominal"),
               ("Calculation_change", "User", "qk", "quantitative")],
              rows=inst(SC, "operator", "none", "nk"), cols=usr(SC, "Calculation_change"), mark="Bar", labels=True,
              encodings=[("color", inst(SC, "group", "none", "nk"))],
              sorts=[manual_sort(SC, "group", "nk", GROUPS), manual_sort(SC, "operator", "nk", OPERATORS)],
              caption="Change in share of online handle, January to September 2024 against the same months of 2026."),
    worksheet("Market", "Betting stopped growing: 2026 is tracking 2025 month by month", MM,
              ["month_num", "year_label", "handle"], ["Calculation_handle"],
              [("month_num", "None", "ok", "ordinal"), ("year_label", "None", "nk", "nominal"),
               ("Calculation_handle", "User", "qk", "quantitative")],
              rows=usr(MM, "Calculation_handle"), cols=inst(MM, "month_num", "none", "ok"), mark="Line",
              encodings=[("color", inst(MM, "year_label", "none", "nk"))],
              sorts=[manual_sort(MM, "year_label", "nk", YEARS)],
              caption="Online handle by calendar month. January to September: +16.4% in 2025, +2.2% in 2026. "
                      "Online betting started in March 2023."),
    worksheet("Hold", "FanDuel and DraftKings keep the most of each dollar bet", HD,
              ["operator", "group", "win", "handle"], ["Calculation_hold"],
              [("operator", "None", "nk", "nominal"), ("group", "None", "nk", "nominal"),
               ("Calculation_hold", "User", "qk", "quantitative")],
              rows=inst(HD, "operator", "none", "nk"), cols=usr(HD, "Calculation_hold"), mark="Bar", labels=True,
              encodings=[("color", inst(HD, "group", "none", "nk"))],
              sorts=[manual_sort(HD, "group", "nk", GROUPS), manual_sort(HD, "operator", "nk",
                                 ["FanDuel", "DraftKings", "BetMGM", "Bally\u2019s", "theScore Bet", "Fanatics", "Caesars"])],
              caption="Hold: revenue (win) as a share of handle, January to September 2026."),
]
SHEET_NAMES = ["KPIs", "Share", "Share Change", "Market", "Hold"]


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
        text("DraftKings Still Owns Half of Massachusetts. Fanatics Is Growing at FanDuel's Expense", 1000, 1000, 98000,
             4000, 18, True),
        text("Online betting has almost stopped growing (+2% in 2026), so every share point is won from a rival. "
             "Public data: Massachusetts Gaming Commission, March 2023 to September 2026.",
             1000, 5000, 98000, 5000, 11, False),
        z("KPIs", 1000, 11000, 98000, 12500),
        z("Share", 1000, 24000, 35000, 35000),
        legend("Share", QS, "group", 36000, 30000, 13500, 15000),
        z("Share Change", 50500, 24000, 48500, 35000),
        z("Market", 1000, 60000, 35000, 35000),
        legend("Market", MM, "year_label", 36000, 66000, 13500, 13000),
        z("Hold", 50500, 60000, 48500, 35000),
        text("Source: Massachusetts Gaming Commission, Sports Wagering Revenue Reports by licensee, updated "
             "20 October 2026. Online (Category 3) operators. Built by Patrik Vilbergsson.",
             1000, 95500, 98000, 4000, 9, False),
    ]
    return f"""<dashboard name='Massachusetts Betting'>
<style />
<size sizing-mode='automatic' />
<zones>
<zone h='100000' id='1' type-v2='layout-basic' w='100000' x='0' y='0'>
{chr(10).join(zones)}
</zone>
</zones>
<simple-id uuid='{{{str(uuid.uuid5(uuid.NAMESPACE_URL, 'ma-sports-betting/dashboard')).upper()}}}' />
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
<window class='dashboard' maximized='true' name='Massachusetts Betting'><viewpoints>{viewpoints}</viewpoints><active id='-1' /></window>
{windows}
</windows>
</workbook>
"""


def main():
    import tempfile
    OUT.mkdir(exist_ok=True)
    twb = workbook_xml()
    with zipfile.ZipFile(OUT / "ma-sports-betting.twbx", "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("ma-sports-betting.twb", twb)
        with tempfile.TemporaryDirectory() as tmp:
            for s in SOURCES:
                z.write(HERE / "extracts" / f"{s}.csv", f"{DATA_DIR}/{s}.csv")
                build_hyper(s, Path(tmp) / f"{s}.hyper")
                z.write(Path(tmp) / f"{s}.hyper", f"{HYPER_DIR}/{s}.hyper")
    print(f"Wrote {OUT / 'ma-sports-betting.twbx'} ({len(SHEETS)} sheets, 1 dashboard)")


if __name__ == "__main__":
    main()

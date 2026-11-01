"""Write a ready Tableau workbook for the "next round" project.

    python3 build_twb.py

Writes tableau/next-round.twbx: a packaged workbook (next-round.twb, the CSV files under
Data/csv/ and the Hyper extracts Tableau Public requires under Data/Extracts/).
Needs the Tableau Hyper API: pip install tableauhyperapi
Patrik opens the .twbx in Tableau Public, signs in and saves to Tableau Public.

The workbook follows build-spec.md: six sheets and one dashboard sized Automatic.
It is checked against Tableau's official TWB schema (tableau-document-schemas,
2026.1) by validate_twb.py when that schema is available locally.
"""
from pathlib import Path
from xml.sax.saxutils import quoteattr, escape
import uuid
import zipfile

HERE = Path(__file__).resolve().parent
OUT = HERE / "tableau"
VERSION = "18.1"  # Tableau 2026.2 still writes workbook format 18.1; a newer number fails to load
DATA_DIR = "Data/csv"

BLUE, GOLD, RED = "#3f6c9b", "#c9a227", "#b5524a"
ERAS = ["Pre boom (2014 to 2019)", "Boom (2020 to 2021)", "Reset (2022 onward)"]
ERA_COLOURS = dict(zip(ERAS, [BLUE, GOLD, RED]))
TRANSITIONS = ["Seed to Series A", "Series A to Series B", "Series B to Series C", "Series C to Series D+"]
STAGES = ["Seed", "Series A", "Series B", "Series C", "Series D+"]

# ---------------------------------------------------------------- data sources
# (field, Tableau datatype, role, type)
SOURCES = {
    "stage_cohorts": [
        ("company_id", "string", "dimension", "nominal"),
        ("stage_id", "integer", "dimension", "ordinal"),
        ("stage_name", "string", "dimension", "nominal"),
        ("reached_date", "date", "dimension", "ordinal"),
        ("vintage", "integer", "dimension", "ordinal"),
        ("era", "string", "dimension", "nominal"),
        ("next_stage_date", "date", "dimension", "ordinal"),
        ("months_to_next", "real", "measure", "quantitative"),
        ("observed_24m", "integer", "measure", "quantitative"),
        ("graduated_24m", "integer", "measure", "quantitative"),
        ("sector", "string", "dimension", "nominal"),
        ("hq_region", "string", "dimension", "nominal"),
        ("status", "string", "dimension", "nominal"),
    ],
    "seed_curve": [
        ("era", "string", "dimension", "nominal"),
        ("months_since_seed", "integer", "dimension", "quantitative"),
        ("companies_at_risk", "integer", "measure", "quantitative"),
        ("reached_series_a", "integer", "measure", "quantitative"),
        ("cumulative_share", "real", "measure", "quantitative"),
    ],
    "months_between_rounds": [
        ("transition", "string", "dimension", "nominal"),
        ("to_stage_id", "integer", "dimension", "ordinal"),
        ("round_year", "integer", "dimension", "ordinal"),
        ("rounds", "integer", "measure", "quantitative"),
        ("median_months", "real", "measure", "quantitative"),
        ("sample_flag", "string", "dimension", "nominal"),
    ],
    "capital_by_year": [
        ("round_year", "integer", "dimension", "ordinal"),
        ("stage_name", "string", "dimension", "nominal"),
        ("stage_order", "integer", "dimension", "ordinal"),
        ("rounds", "integer", "measure", "quantitative"),
        ("capital_usd_m", "real", "measure", "quantitative"),
    ],
}
REMOTE_TYPE = {"string": 129, "integer": 20, "real": 5, "date": 7}
DS_NAME = {k: f"federated.{uuid.uuid5(uuid.NAMESPACE_URL, 'next-round/' + k).hex[:28]}" for k in SOURCES}

# Calculated fields: (internal name, caption, datatype, role, type, formula, default format)
CALCS = {
    "stage_cohorts": [
        ("Calculation_transition", "Transition", "string", "dimension", "nominal",
         'CASE [stage_id] WHEN 1 THEN "Seed to Series A" WHEN 2 THEN "Series A to Series B" '
         'WHEN 3 THEN "Series B to Series C" WHEN 4 THEN "Series C to Series D+" END', None),
        ("Calculation_observed", "Observed Cohort", "integer", "measure", "quantitative",
         "SUM([observed_24m])", "n#,##0"),
        ("Calculation_graduated", "Graduated in 24 Months", "integer", "measure", "quantitative",
         "SUM(IF [observed_24m] = 1 THEN [graduated_24m] END)", "n#,##0"),
        ("Calculation_rate", "Graduation Rate 24m", "real", "measure", "quantitative",
         "SUM(IF [observed_24m] = 1 THEN [graduated_24m] END) / SUM([observed_24m])", "p0%"),
        ("Calculation_seedrate", "Seed to Series A in 24m", "real", "measure", "quantitative",
         "SUM(IF [stage_id] = 1 AND [observed_24m] = 1 THEN [graduated_24m] END)"
         " / SUM(IF [stage_id] = 1 THEN [observed_24m] END)", "p0%"),
        ("Calculation_seedn", "Seed Companies Observed", "integer", "measure", "quantitative",
         "SUM(IF [stage_id] = 1 THEN [observed_24m] END)", "n#,##0"),
        ("Calculation_flag", "Sample Flag", "string", "measure", "nominal",
         'IF SUM([observed_24m]) < 10 THEN "Small sample (n < 10)" ELSE "OK" END', None),
    ],
    "months_between_rounds": [
        ("Calculation_reliable", "Median Months (reliable years)", "real", "measure", "quantitative",
         "IF [round_year] >= 2016 AND [rounds] >= 10 THEN [median_months] END", "n#,##0.0"),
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
        out.append(f"<column datatype='{dt}' name='[{f}]' role='{role}' type='{typ}' />")
    for internal, cap, dt, role, typ, formula, fmt in CALCS.get(source, []):
        f_attr = f" default-format='{fmt}'" if fmt else ""
        out.append(f"<column caption={quoteattr(cap)} datatype='{dt}'{f_attr} name='[{internal}]' "
                   f"role='{role}' type='{typ}'><calculation class='tableau' formula={quoteattr(formula)} />"
                   "</column>")
    out += extract_xml(source)
    out.append("<layout dim-ordering='alphabetic' measure-ordering='alphabetic' show-structure='true' />")
    # Era colours shared by every sheet that colours by era.
    if source in ("stage_cohorts", "seed_curve"):
        out += ["<style>", "<style-rule element='mark'>",
                f"<encoding attr='color' field='[none:era:nk]' type='palette'>"]
        for era, col in ERA_COLOURS.items():
            out.append(f"<map to='{col}'><bucket>{escape(chr(34) + era + chr(34))}</bucket></map>")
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
        out.append(f"<column datatype='{dt}' name='[{f}]' role='{role}' type='{typ}' />")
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
              encodings=(), labels=False, sorts=(), filters=(), caption=None):
    ds = DS_NAME[source]
    enc = "".join(f"<{kind} column='{col}' />" for kind, col in encodings)
    pane_style = ("<style><style-rule element='mark'><format attr='mark-labels-show' value='true' />"
                  "</style-rule></style>") if labels else ""
    sort_xml = "".join(sorts)
    filt_xml = "".join(filters)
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
<style />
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
<simple-id uuid='{{{str(uuid.uuid5(uuid.NAMESPACE_URL, 'next-round/sheet/' + name)).upper()}}}' />
</worksheet>""".replace("\n\n", "\n"), cap


def manual_sort(source, field, kind, values):
    buckets = "".join(f"<bucket>{escape(chr(34) + v + chr(34))}</bucket>" for v in values)
    return (f"<manual-sort column='{inst(source, field, 'none', kind)}' direction='ASC'>"
            f"<dictionary>{buckets}</dictionary></manual-sort>")


def sector_region_filters(source):
    out = []
    for f in ("sector", "hq_region"):
        out.append(f"<filter class='categorical' column='{inst(source, f, 'none', 'nk')}'>"
                   f"<groupfilter function='level-members' level='[none:{f}:nk]' "
                   "user:ui-enumeration='all' user:ui-marker='enumerate' /></filter>")
    return out


SC, CV, MB, CY = "stage_cohorts", "seed_curve", "months_between_rounds", "capital_by_year"
ERA_INST = ("era", "None", "nk", "nominal")
SHEETS = [
    worksheet("KPI Seed Graduation", "Seed to Series A within 24 months", SC,
              ["era", "sector", "hq_region", "stage_id", "observed_24m", "graduated_24m"], ["Calculation_seedrate", "Calculation_seedn"],
              [ERA_INST, ("sector", "None", "nk", "nominal"), ("hq_region", "None", "nk", "nominal"),
               ("Calculation_seedrate", "User", "qk", "quantitative"),
               ("Calculation_seedn", "User", "qk", "quantitative")],
              rows="", cols=inst(SC, "era", "none", "nk"), mark="Text",
              encodings=[("text", f"[{DS_NAME[SC]}].[usr:Calculation_seedrate:qk]"),
                         ("text", f"[{DS_NAME[SC]}].[usr:Calculation_seedn:qk]"),
                         ("color", inst(SC, "era", "none", "nk"))],
              sorts=[manual_sort(SC, "era", "nk", ERAS)], filters=sector_region_filters(SC)),
    worksheet("Seed Curve", "How fast Seed companies reach Series A", CV,
              ["era", "months_since_seed", "cumulative_share", "companies_at_risk"], [],
              [ERA_INST, ("months_since_seed", "None", "qk", "quantitative"),
               ("cumulative_share", "Sum", "qk", "quantitative"),
               ("companies_at_risk", "Sum", "qk", "quantitative")],
              rows=inst(CV, "cumulative_share", "sum", "qk"),
              cols=inst(CV, "months_since_seed", "none", "qk"), mark="Line",
              encodings=[("color", inst(CV, "era", "none", "nk")),
                         ("tooltip", inst(CV, "companies_at_risk", "sum", "qk"))],
              sorts=[manual_sort(CV, "era", "nk", ERAS)],
              caption="Each point counts only companies with at least that many months of history, "
                      "so the Reset line stops early."),
    worksheet("Seed Graduation by Vintage", "Seed to Series A within 24 months, by Seed vintage", SC,
              ["era", "vintage", "sector", "hq_region", "stage_id", "observed_24m", "graduated_24m"], ["Calculation_seedrate", "Calculation_seedn"],
              [ERA_INST, ("vintage", "None", "ok", "ordinal"), ("sector", "None", "nk", "nominal"),
               ("hq_region", "None", "nk", "nominal"),
               ("Calculation_seedrate", "User", "qk", "quantitative"),
               ("Calculation_seedn", "User", "qk", "quantitative")],
              rows=f"[{DS_NAME[SC]}].[usr:Calculation_seedrate:qk]", cols=inst(SC, "vintage", "none", "ok"),
              mark="Bar", labels=True,
              encodings=[("color", inst(SC, "era", "none", "nk")),
                         ("tooltip", f"[{DS_NAME[SC]}].[usr:Calculation_seedn:qk]")],
              sorts=[manual_sort(SC, "era", "nk", ERAS)], filters=sector_region_filters(SC),
              caption="2024 covers Seed rounds from January to September 2024 only, the latest with "
                      "24 months of history. Later vintages are left out."),
    worksheet("Graduation by Stage", "Where the squeeze is: 24 month graduation by stage", SC,
              ["era", "stage_id", "sector", "hq_region", "observed_24m", "graduated_24m"],
              ["Calculation_transition", "Calculation_rate", "Calculation_observed", "Calculation_flag"],
              [ERA_INST, ("Calculation_transition", "None", "nk", "nominal"),
               ("sector", "None", "nk", "nominal"), ("hq_region", "None", "nk", "nominal"),
               ("Calculation_rate", "User", "qk", "quantitative"),
               ("Calculation_observed", "User", "qk", "quantitative"),
               ("Calculation_flag", "User", "nk", "nominal")],
              rows=f"[{DS_NAME[SC]}].[usr:Calculation_rate:qk]",
              cols=f"({inst(SC, 'Calculation_transition', 'none', 'nk')} / {inst(SC, 'era', 'none', 'nk')})",
              mark="Bar", labels=True,
              encodings=[("color", inst(SC, "era", "none", "nk")),
                         ("tooltip", f"[{DS_NAME[SC]}].[usr:Calculation_observed:qk]"),
                         ("tooltip", f"[{DS_NAME[SC]}].[usr:Calculation_flag:nk]")],
              sorts=[manual_sort(SC, "era", "nk", ERAS),
                     manual_sort(SC, "Calculation_transition", "nk", TRANSITIONS)],
              filters=sector_region_filters(SC)),
    worksheet("Months Between Rounds", "Median months between rounds, by year of the later round", MB,
              ["transition", "round_year", "rounds", "median_months"], ["Calculation_reliable"],
              [("transition", "None", "nk", "nominal"), ("round_year", "None", "ok", "ordinal"),
               ("Calculation_reliable", "Avg", "qk", "quantitative"),
               ("rounds", "Sum", "qk", "quantitative")],
              rows=inst(MB, "Calculation_reliable", "avg", "qk"), cols=inst(MB, "round_year", "none", "ok"),
              mark="Line",
              encodings=[("color", inst(MB, "transition", "none", "nk")),
                         ("tooltip", inst(MB, "rounds", "sum", "qk"))],
              sorts=[manual_sort(MB, "transition", "nk", TRANSITIONS)],
              caption="Years with fewer than 10 rounds, and 2014 to 2015 (the data starts in 2014), are blank."),
    worksheet("Capital by Year", "Capital raised by year and stage ($M)", CY,
              ["round_year", "stage_name", "capital_usd_m"], [],
              [("round_year", "None", "ok", "ordinal"), ("stage_name", "None", "nk", "nominal"),
               ("capital_usd_m", "Sum", "qk", "quantitative")],
              rows=inst(CY, "capital_usd_m", "sum", "qk"), cols=inst(CY, "round_year", "none", "ok"),
              mark="Bar", encodings=[("color", inst(CY, "stage_name", "none", "nk"))],
              sorts=[manual_sort(CY, "stage_name", "nk", STAGES)]),
]


SHEET_NAMES = ["KPI Seed Graduation", "Seed Curve", "Seed Graduation by Vintage",
               "Graduation by Stage", "Months Between Rounds", "Capital by Year"]


# -------------------------------------------------------------------- dashboard
def dashboard_xml():
    # Positions in Tableau's 0 to 100000 coordinate space.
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

    def filt(sheet, field, x, y, w, h):
        nonlocal zid
        zid += 1
        return (f"<zone h='{h}' id='{zid}' mode='checkdropdown' name={quoteattr(sheet)} "
                f"param='{inst(SC, field, 'none', 'nk')}' type-v2='filter' w='{w}' x='{x}' y='{y}' />")

    zones += [
        text("Is It Harder to Raise the Next Round?", 1000, 1000, 98000, 4000, 20, True),
        text("Seed companies from 2022 onward reached Series A within two years about half as often as "
             "earlier cohorts. Fictional dataset of 1,235 companies, modelled in SQL.", 1000, 5000, 72000, 4000, 11, False),
        filt("Seed Graduation by Vintage", "sector", 74000, 5000, 12000, 5000),
        filt("Seed Graduation by Vintage", "hq_region", 87000, 5000, 12000, 5000),
        z("KPI Seed Graduation", 1000, 11000, 98000, 11000),
        z("Seed Curve", 1000, 23000, 48500, 24000),
        z("Seed Graduation by Vintage", 50500, 23000, 48500, 24000),
        z("Graduation by Stage", 1000, 48000, 48500, 24000),
        z("Months Between Rounds", 50500, 48000, 48500, 24000),
        z("Capital by Year", 1000, 73000, 98000, 21000),
        text("Fictional data generated with a fixed seed. Snapshot 30 September 2026. "
             "Built by Patrik Vilbergsson.", 1000, 95000, 98000, 4000, 9, False),
    ]
    return f"""<dashboard name='Next Round'>
<style />
<size sizing-mode='automatic' />
<zones>
<zone h='100000' id='1' type-v2='layout-basic' w='100000' x='0' y='0'>
{chr(10).join(zones)}
</zone>
</zones>
<simple-id uuid='{{{str(uuid.uuid5(uuid.NAMESPACE_URL, 'next-round/dashboard')).upper()}}}' />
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
<window class='dashboard' maximized='true' name='Next Round'><viewpoints>{viewpoints}</viewpoints><active id='-1' /></window>
{windows}
</windows>
</workbook>
"""


def main():
    OUT.mkdir(exist_ok=True)
    twb = workbook_xml()
    with zipfile.ZipFile(OUT / "next-round.twbx", "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("next-round.twb", twb)
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            for s in SOURCES:
                z.write(HERE / "extracts" / f"{s}.csv", f"{DATA_DIR}/{s}.csv")
                build_hyper(s, Path(tmp) / f"{s}.hyper")
                z.write(Path(tmp) / f"{s}.hyper", f"{HYPER_DIR}/{s}.hyper")
    print(f"Wrote {OUT / 'next-round.twbx'} ({len(SHEETS)} sheets, 1 dashboard)")


if __name__ == "__main__":
    main()

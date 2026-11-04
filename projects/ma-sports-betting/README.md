# DraftKings at Home: Who Is Winning Massachusetts Sports Betting?

Market study on public state regulator data, built in Tableau Public. Page: `ma-sports-betting.html`.

## Run it

    python3 build.py        # data/monthly.csv, data/corrections.csv, extracts/*.csv
    python3 checks.py       # reconciles to each report's TOTAL line and rebuilds every figure; ends "All checks tie."
    python3 build_twb.py    # tableau/ma-sports-betting.twbx (needs tableauhyperapi)

## Data (public)

Massachusetts Gaming Commission, Sports Wagering Revenue Report for each licensee, updated
20 October 2026 (https://massgaming.com/regulations/revenue/). One PDF per operator, each with
every month since launch and a TOTAL line. Text was extracted with pdf.js in a browser on
3 November 2026 (the build machine cannot reach massgaming.com) and parsed into
`data/raw_mgc_sports_wagering.csv`, figures exactly as printed. The TOTAL lines are in
`data/mgc_report_totals.psv`. Ticket write and federal excise columns were not kept.

Report typos and how they are handled: `data/corrections.csv`.

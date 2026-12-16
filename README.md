# patrikvilbergsson.com

My finance portfolio: equity research, FP&A and portfolio analysis built on public SEC, FRED and Fama French data, with Excel models, Tableau and Power BI dashboards and finance tools written in plain JavaScript.

**Live site: [patrikvilbergsson.com](https://patrikvilbergsson.com)** · [The 60 second version](https://patrikvilbergsson.com/recruiter) · [LinkedIn](https://www.linkedin.com/in/patrikvilbergsson/)

I am an MFin student at Hult International Business School in Boston, after two years in corporate accounting at Reykjavík Energy. Every project starts from one question an investor or a finance team would ask, and every headline number is recomputed independently in Python before it goes on the page.

## Projects

| Project | Question | Built with | Data |
|---|---|---|---|
| [HubSpot's 2026 budget](https://patrikvilbergsson.com/hubspot-plan) | Which assumption matters most for profit, and where did the plan miss once three quarters were reported? | Excel driver model, JavaScript scenario engine | Public: SEC filings, earnings releases |
| [Eversource](https://patrikvilbergsson.com/eversource) | Is the discount to peer utilities a bargain or a fair price for slower growth? | Excel model, research memo | Public: 10-K, company filings |
| [One client, four stocks](https://patrikvilbergsson.com/client-portfolio) | Has a $1.23M portfolio been paid for its risk, and which change would help most? | SQL (window functions), Excel, Tableau | Teaching database from my Hult data course, real market prices |
| [HubSpot growth and stock pay](https://patrikvilbergsson.com/hubspot) | Is growth still coming from customers spending more, and is free cash flow real once stock pay is counted? | SEC XBRL API, Python, Tableau | Public: SEC XBRL |

## Tools

| Tool | What it does |
|---|---|
| [Financial Statement Explainer](https://patrikvilbergsson.com/explainer) | Reads any US listed company's latest 10-K from SEC XBRL data and explains margins, cash and debt in plain English. Code computes every figure; a language model writes the words, and a checker rejects any sentence with a number that is not in the computed figures. |
| [DCF valuation](https://patrikvilbergsson.com/dcf) | Five year free cash flow forecast with stock pay as a cost, two terminal value methods cross checked, WACC sensitivity. |
| [Portfolio analyzer](https://patrikvilbergsson.com/portfolio) | Return, volatility, Sharpe, beta, drawdowns and risk contribution across 22 public return series since 1990. |
| [Break even and leverage](https://patrikvilbergsson.com/break-even) | Cost volume profit and operating, financial and total leverage. |
| [Compound interest](https://patrikvilbergsson.com/compound-interest) | Growth, fees and inflation, with a year by year table that reconciles every row. |

## How the numbers are checked

Each project folder in `projects/<name>/` holds its data, the scripts that build it and a `checks.py` that recalculates the published figures from the raw data a second way. A project is not published until the checks pass.

```bash
python3 projects/hubspot-plan/checks.py   # any project
python3 projects/site/run_checks.py       # every project, with a summary table
npm test                                  # Explainer unit tests
```

## How the site is built

* Static HTML, CSS and vanilla JavaScript. No framework and no build step, so pages load fast and every line is readable.
* Hosted on Vercel. Every change goes through a pull request with its own preview link before it reaches the live site.
* A few small serverless functions in `api/`: SEC financial data and company search for the Explainer, a cached share price, and company logos. The one that calls a language model has a daily cap, a per visitor rate limit and a rule based fallback, and its API key lives only in Vercel's settings.
* Responsive and checked at phone (375px) and laptop (1280px) widths, with a light and dark theme.

I build the site with Claude Code as an AI pair programmer. I choose the questions, set the data rules and the quality bar in [`CLAUDE.md`](CLAUDE.md), and review, test and approve every change before it goes live.

## Data

Only public or fictional data is published. Public sources are cited on each project page (SEC EDGAR and XBRL, FRED, Kenneth French Data Library, company filings). Fictional datasets are generated with a fixed seed and labelled as fictional on their pages. No licensed or confidential data is stored in this repository.

## Repository layout

```
*.html            one file per page
style.css         all styles
main.js           shared behaviour (theme, search, charts on scroll)
api/              Vercel serverless functions
projects/<name>/  data, build scripts and checks.py for each project
img/              thumbnails and images
```

Run it locally with any static server, for example `python3 -m http.server`, then open http://localhost:8000.

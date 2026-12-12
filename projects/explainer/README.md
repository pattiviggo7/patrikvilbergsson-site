# Financial Statement Explainer

Page: `explainer.html`. Functions: `api/financials.js` (figures only, no key) and `api/explain.js` (figures plus a read written by Claude). Shared code in `api/_lib/`.

## Data

Public data only: SEC EDGAR XBRL company facts and filing history (`data.sec.gov`), fetched live per ticker and cached (6 hours in the function, a day at Vercel's edge). Nothing licensed is used.

`data/edgar-facts.txt` holds the latest 10-K facts for ten test companies (AAPL, MSFT, NVDA, JPM, ES, O, MCD, HUBS, BA, WMT), fetched from EDGAR on 10 December 2026. SHA-256 `b7eee712d667a6a4c0a231988d7c7e55afceb225e0137b0465bf3b770856ac5c`. `data/edgar-facts-extra.txt` adds a few facts from other filings used by specific tests.

## How the numbers stay right

1. Code picks the latest original 10-K and uses only the facts from that filing.
2. `api/_lib/metrics.js` calculates every figure; each keeps its formula and SEC tags.
3. Claude gets only the formatted figures. `api/_lib/narrative.js` rejects any text with a number not in the figures, or advice wording, and the rule-based read is used instead.

## Checks

    npm test                                # 36 tests against the ten filings
    python3 projects/explainer/checks.py    # independent recalculation, 252 checks
    node projects/explainer/dev-server.js   # local preview on the fixtures, no network

## Settings (Vercel environment variables)

* `ANTHROPIC_API_KEY`: needed for the AI read. Without it the page uses the rule-based read. Paste only the key itself (one unbroken string starting `sk-ant-`), tick Production and Preview, then redeploy: Vercel only reads environment variables when a deployment is built. If the read falls back, the function logs the stored value's length and whether it starts with `sk-ant-` (never its characters) in Vercel's runtime logs.
* `EXPLAINER_MODEL`: optional, defaults to `claude-opus-5-5`.
* `EXPLAINER_DAILY_CAP`: AI reads per function instance per day, default 150. Each IP gets 6 per 10 minutes.
* `EXPLAINER_AI=off`: switches the AI read off without a deploy.
* `SEC_USER_AGENT`: optional. The SEC asks automated clients to identify themselves; the default names the site. Add a contact email here if you want one.

## Known gaps

Lines tagged with company specific (custom) tags are not in the SEC's structured data: Eversource's rate reduction bonds, Realty Income's credit line balance, Nvidia's marketable securities in its FY2026 10-K. Leases are excluded from debt by design. Foreign filers (20-F, 40-F) are not covered.

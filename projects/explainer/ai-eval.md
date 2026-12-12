# AI read: live test on 30 companies (12 December 2026)

Claude (`claude-opus-5-5`) wrote the read for 30 companies on the preview deployment: big tech, software (HubSpot, Toast), DraftKings, banks and card networks (JPMorgan, Bank of America, Goldman Sachs, Visa, American Express), an insurer (Progressive), healthcare, energy, retail, consumer, industrials, utilities (NextEra, Eversource) and REITs (Realty Income, Prologis). Every read goes through the number check in `api/_lib/narrative.js` before it is shown.

| Round | Passed the check | Shown as rule-based read instead |
| :--- | :--- | :--- |
| 1 | 24 of 30 | JPM, BAC, GS, AXP (the "1" in CET1 read as a number), WMT ("sell stock", meaning inventory, read as advice), MCD ("46 cents of every revenue dollar", a restated percentage: a correct rejection) |
| 2, after fixes | 30 of 30 | none |

Fixes between rounds: the checker ignores digits inside names (CET1, Tier 1); the advice check needs "the/this/its stock"; the prompt tells Claude to call goods "inventory" and never to restate a percentage another way ("46 cents of every dollar", "nearly half", "nearly doubled"). Each fix has a test in `explainer.test.js`.

Manual read of all 30 headlines and watch lists: no advice, no dashes, no form numbers. One residual wording ("more than doubling" for Meta's debt) is a paraphrase the checker cannot see; the figure next to it is exact.

How to rerun: open the preview's explainer page while signed in to Vercel and fetch `/api/explain?ticker=XXX&run=<new tag>` for each ticker (a new tag skips the day long cache). On preview deployments only, the per visitor limit is off and rejected reads are returned in `narrative.rejected` for diagnosis. Cost: about $1 to $2 per 30 company round.

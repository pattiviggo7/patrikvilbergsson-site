# US oil majors: method

**Question.** Which long run oil price is each share price of ExxonMobil, Chevron and ConocoPhillips paying for?

Neutral format: estimated fair value ranges, never ratings or price targets. Pricing date 18 December 2026. Public data only.

## The model

1. **Plan.** Each company publishes a cash flow plan to 2030 at its own planning price ($65 real Brent for ExxonMobil, $70 Brent for Chevron, $70 WTI for ConocoPhillips). The model starts there.
2. **Haircut.** 85% of the *growth* in the plan is counted (70% bear, 100% bull).
3. **Oil.** Cash flow moves away from the planning price by the company's sensitivity to $1 of Brent: guidance for ExxonMobil and Chevron, a regression on seven quarters for ConocoPhillips, which publishes none in its filings.
4. **Price path.** Futures for 2027 and 2028, then a long run price of $68 in 2026 dollars (the December 2028 future of $71.03 taken back two years at 2.25%).
5. **Refining.** Half of the 2026 refining gain carries into 2027, none after.
6. **Value.** Free cash flow to the firm, 2.5% growth from 2031 to 2035 and 2% after, discounted at each company's cost of capital, less net debt and other owners' shares.
7. **Solve backwards.** Cash flow is linear in the oil price, so the price that makes fair value equal the share price has an exact formula.

## What was tested

* Eleven versions of the assumptions: Chevron needs the highest price in all of them. ExxonMobil and ConocoPhillips swap places, so no ranking is claimed between them.
* The method run on 2026 with the actual oil price: within 4% for Chevron and ConocoPhillips, 13% too high for ExxonMobil. One year is a weak test. For Chevron and ConocoPhillips 2025 is the base year of the plan, so 2025 proves nothing for them.
* Cross checks with no weight in the range: the other two companies' multiple of 2028 cash flow, and the standardized measure of proved reserves.

## Known limits

* No separate forecast for refining, chemicals or natural gas prices.
* Capital spending is taken from guidance.
* Tengiz: $6 billion a year is management's 2026 figure at $70 Brent and includes loan repayments, so the value after 2033 is an upper estimate. ExxonMobil's share is taken as half of Chevron's.
* Willow: $4 billion a year is management's figure; its unspent capital is inside the company's guidance and is not taken off separately, so $37 a share is the value of the cash flow, not the project's net present value.
* Buybacks are not modelled: the share count is today's.

## Labels

Reported (a filing), Reported (non-GAAP), Guidance (management), Market (a price or yield), Assumption (my judgement). Every input in `data/inputs.csv` has a bear, base and bull value, a label and a source.

## Rebuild

    python3 build_model.py && python3 site/build_pages.py && python3 build_reports.py && python3 site/build_pages.py
    python3 ../equity-research/site/build_pages.py    # the hub reads data/coverage.json
    python3 checks.py

The pages are built twice because they print the size of the PDFs.

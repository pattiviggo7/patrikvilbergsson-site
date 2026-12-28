# Big US banks: method

**Question.** Which return on tangible common equity (ROTCE) is each share price of JPMorgan, Bank of America, Wells Fargo and Citigroup paying for?

Neutral format: estimated fair value ranges, never ratings or price targets. Pricing date 24 December 2026. Public data only.

## Why not free cash flow

Lending is a bank's investment and deposits are its raw material, so free cash flow says little. A bank is worth the equity its shareholders own, plus the value today of profit above what that equity costs. This is a residual income model. It gives the same value as discounting dividends, and `checks.py` proves that with a separate dividend model.

## The model

1. **2027.** Net interest income, fees, expenses, provisions, tax and preferred dividends, from guidance where a bank gives it and from the first nine months of 2026 where it does not. One time gains and fines are taken out.
2. **Long run.** ROTCE moves in a straight line to its long run level in 2031: halfway between the bank's own average for 2016 to 2025 and the middle of its target. The same rule for all four, so none is favoured. The bear and bull cases are two points lower and higher.
3. **Growth.** Equity and profit grow 4% a year (3.5% bear, 4.5% bull), about one point below the Treasury yield.
4. **Cost of equity.** 10.11%: a 5.03% Treasury yield plus a beta of 1.10 times a 4.62% equity risk premium. One beta for all four, because published betas differ from source to source.
5. **Value.** Tangible equity today, plus excess profit for 2027 to 2031, plus a growing perpetuity of excess profit after.
6. **Solve backwards.** Value is a straight line in the long run ROTCE, so the return that makes value equal the share price has an exact formula.

## What was tested

* Eleven versions of the assumptions. JPMorgan's price asks the most against its target in all of them, and more than the target in ten. The other three need less than their target in all eleven. With the industry beta of 0.76 even JPMorgan's price needs less than its target, so the level depends on the cost of equity.
* Past year end prices of JPMorgan and Bank of America from 2016, with each year's Treasury yield and risk premium. JPMorgan earned more than its price needed 9 times out of 9, Bank of America 8 out of 9. This is evidence against the caution in the model. The three year windows overlap and share one long recovery. Wells Fargo and Citigroup are left out: their annual reports were not collected with a comparable market value table.
* A line through nine banks of price to tangible book against 2026 ROTCE. It has no weight in the value. It still explains more than 90% of the differences when any one bank is removed.
* The Federal Reserve's 2026 severe scenario, as a one time cost: nine quarters of 2027 profit before tax less the Fed's result, after 21% tax.

## Known limits

* Provisions are one line, not built from each loan book.
* Buybacks are not modelled: the share count is today's. That is neutral at fair value and understates the gain when shares trade below it.
* Spare capital stays in the bank in the base case. The new capital rules of December 2026 are not in the model.
* ROTCE is a non-GAAP figure and is reported by each bank. Bank of America, Wells Fargo and Citigroup are aiming at targets for different years.
* Interest rate moves use each bank's own 12 month sensitivity and hold it for good.
* PNC's 2026 ROTCE is the average of two quarters. Truist's leaves out the cost of selling loans.

## Labels

Reported (a filing), Reported (non-GAAP), Guidance (management), Market (a price or yield), Assumption (my judgement). Every input in `data/inputs.csv` has a bear, base and bull value, a label and a source.

## Rebuild

    python3 build_model.py && python3 build_reports.py && python3 site/build_pages.py
    python3 ../equity-research/site/build_pages.py    # the hub reads data/coverage.json
    python3 checks.py

The PDFs come before the pages because the pages print their size.

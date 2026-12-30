# Visa and Mastercard: method

**Question.** Visa and Mastercard run the same business. How much faster does Mastercard have to grow to be worth its price as much as Visa is?

Neutral format: estimated fair value ranges, never ratings or price targets. Pricing date 24 December 2026. Public data only.

## The model

1. **Starting point.** Net revenue and adjusted operating expenses for the twelve months to September 2026, for both. That is Visa's fiscal year. For Mastercard it is 2025, less the first nine months of 2025, plus the first nine months of 2026.
2. **Growth.** One rate for five years, then a straight line down to 4% in year ten. The base case follows guidance: 11% for Visa (low double digits for fiscal 2027) and 12% for Mastercard (high end of low double digits for 2025 to 2027). The exact figures are my reading of those words.
3. **Cash.** Today's adjusted operating margin, after tax, times 90%. The three year record is 87% for Visa and 93% for Mastercard, with stock pay counted as a cost.
4. **Discount rate.** 8.91%: a 5.03% Treasury yield plus a beta of 0.84 times a 4.62% equity risk premium. The beta is the average of the two published betas (0.77 and 0.75) moved a third of the way to 1.
5. **Value.** Ten years of cash plus a growing perpetuity, moved from 30 September to the price date, less debt plus cash.
6. **Solve backwards.** The growth at which value equals the price, for each company. The difference is the lead Mastercard's price needs.

## What was tested

* Six versions of the assumptions both companies share. The lead stays between 0.7 and 1.0 points.
* Six that change one company, or differ by company. The lead moves between -0.2 and 1.6 points. This is why the page does not call either share cheaper.
* The lead was compared with what Mastercard achieved: 1.6 points a year over five years, 0.5 in the last year.

## Known limits

* The growth history is as reported. Currency moves and acquisitions are in it. Mastercard says acquisitions added 1 point to its 2025 growth.
* The last five years start in the rebound after the pandemic, so they flatter both.
* The level of the needed growth depends on the discount rate: one point lower cuts it by about four points.
* Legal costs are left out of both adjusted figures and out of the base case. Visa's US cases are largely carried by holders of its class B shares. They are tested at the five year average.
* Buybacks are not modelled: the share count is today's.
* The two companies define services differently. Mastercard's services growth is for nine months, Visa's for its fiscal year.
* Visa's as converted share count (1,867m) and services revenue ($14.2bn, against $10.9bn a year earlier) were read from the 10-K's own data tables: Schedule of Common Stock as Converted, and Revenue, Additional Information. Visa rounds services revenue to $0.1bn, so its growth is good to about one point either way.

## Labels

Reported (a filing or release), Guidance (management), Market (a price or yield), Assumption (my judgement), Calculated. Every input in `data/inputs.csv` has a bear, base and bull value, a label and a source.

## Rebuild

    python3 build_model.py && python3 site/build_page.py
    python3 ../equity-research/site/build_pages.py    # the hub reads data/coverage.json
    python3 checks.py

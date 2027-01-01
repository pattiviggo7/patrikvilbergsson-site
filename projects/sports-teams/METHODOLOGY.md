# Listed sports teams: method

**Question.** What does each share price say the team is worth, and what would explain the gap to published values?

Neutral format: estimated fair value ranges, never ratings or price targets. Prices of 31 December 2026. Public data only.

## The model

1. **Team value inside the price.** Market value of every share class, plus debt and minority interests, less cash, less property. Only the Braves have separate property: The Battery Atlanta and nearby offices, at the middle of the company's own range ($1.25bn).
2. **Published value.** The middle of the values from Forbes, CNBC and Sportico. They are estimates of what a whole team might fetch. For the Braves it is the average of Forbes and CNBC, because I could not confirm whether Sportico's figure includes property.
3. **The wait.** A holder cannot sell the team. The published value grows 5% a year until an assumed sale and is discounted at 8.95%: a 5.21% Treasury yield plus a beta of 0.81 times a 4.62% equity risk premium. The beta is the average of three published betas moved a third of the way to 1.
4. **Solve backwards.** Wait = ln(implied value / published value) / ln(1.05 / 1.0895).
5. **Fair value.** Bear: 15 years and the lowest published value. Base: 10 years and the middle. Bull: 3 years and the highest. Property, cash and debt count at today's value.

Ten years is about what explains the discount on the two New York teams together in 2026 (9 years in June, 10 in December). It is calibrated to the market, so the Knicks and Rangers base cases are not an independent view that the shares are right. They show how the market's habit treats each team.

## What was tested

Twelve versions: discount rate, growth, each publisher, lowest and highest values, the Braves' property range, and Manchester United's unpaid transfer fees counted as debt. The Braves have the shortest wait in all twelve. The Knicks have the longest except with CNBC's February value, which is also their lowest.

## Team sales

Ten sales of control agreed since October 2024 in the NBA, NHL and MLB that I could find, against Forbes's latest value before each. It is not an official record. Ten is a small sample, team values were rising between list and sale, some prices include other assets, and three sales were awaiting approval. Older sales can look different.

## Known limits

* The wait absorbs every reason for a discount: head office costs, family control, tax on a sale, thin profits. They are not separated.
* Profits before a sale are left out. They have been small.
* Published values differ in date by up to ten months between publishers.
* June market values of MSG Sports are compared with Forbes lists that were up to eight months old.
* The Rangers company has traded only since October 2026.

## Labels

Reported (a filing), Company estimate, Estimate (a publisher), Market (a price or yield), Assumption (my judgement). Every input in `data/inputs.csv` has a bear, base and bull value, a label and a source.

## Rebuild

    python3 build_model.py && python3 site/build_page.py
    python3 ../equity-research/site/build_pages.py    # the hub reads data/coverage.json
    python3 checks.py

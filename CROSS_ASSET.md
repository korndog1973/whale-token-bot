# Cross-asset paper risk

Run python community_scan.py and then python paper_runner.py as in the scheduled scan.
The paper portfolio dashboard and scheduled Telegram summary read the same snapshot.
This experimental proxy has no order connection and no validated predictive track record.

## Calculation

Use completed UTC dates only. FRED supplies Fed assets, two-year yields and two credit spreads.
Farside supplies US spot bitcoin ETF totals in millions of dollars. Yahoo supplies other daily prices.
The policy basket approximates funding conditions. The remaining baskets estimate broad risk
appetite, which can change for many reasons besides AI news.

Use 20 observations for policy (four for weekly Fed assets) and five elsewhere.
Use differences for FRED, sums for signed ETF flows and percentage moves otherwise.
Divide by the mean absolute size of the preceding 60 moves, clipping to ±2.
Zero scale is neutral. Each unit moves the reading 25 points from 50.
Invert defensive series as marked in GROUPS. Average valid readings within each group.
Weights are policy 25%, volatility 20%, credit 15%, technology 15%, crypto 15%,
dollar and commodities 10%. Cycle arrows compare each weighted component to neutral 50.
Reject readings older than five calendar days (12 weekly). Require 21 of 27 and two per group.
Partial coverage changes the composition. Data can be delayed or revised.

## Paper decisions

Keep the separate LONG or SHORT score strictly above 76. For either side, appetite
below 30 or unavailable pauses new admissions. Starting at 30, 50, 70 and 85,
use 0.25%, 0.5%, 0.75% and 1% of realized paper cash at fill, capped at 2, 3, 4
and 5 total open plus pending commitments. Limit crypto, major US tech, precious metals
and oil to two each across directions. These fixed groups approximate shared exposure.
The dashboard shows counts for the latest admission decisions.

Lock terms at signal time to avoid applying later observations to past candles.
Existing signals can still fill during a pause. Legacy signals keep 1%.
Exits continue normally. Gaps can exceed the budget. The separate slot study retains
its original sizing rules. Compare forward results before relying on the overlay.

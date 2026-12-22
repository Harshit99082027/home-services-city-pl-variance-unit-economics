# Home-Services City P&L Variance and Unit-Economics Engine

Budget vs actual P&L management for a home-services marketplace: contribution
by city and category, contribution per order, and an exact variance bridge
that separates volume, price, take-rate, discount and cost effects. Built for
Business Finance / FP&A work: P&L management, budget vs actual analysis,
variance analysis, pricing and cost-saving decisions.

**Data: simulated and labelled as such.** 8 cities x 6 categories x 12 months,
budget and actual (1,152 rows), generated with a fixed seed in `analysis.py`.
No company data are used and no production result is claimed. Deviations are
planted (for example heavier discounting in one city, higher partner payout in
another) so the bridge has interpretable signal to find.

## Method
- P&L per city-category-month: GMV, revenue at realised take rate, discounts,
  marketing and ops cost per order, contribution and contribution per order.
  Partner payout is tracked as a memo line because contribution here is
  defined after platform-funded discounts, marketing and ops.
- SQL aggregation (SQLite in the script, `queries.sql` for a warehouse) rolls
  the fact table up to city P&L.
- Variance bridge on contribution, exact by construction (residual Rs 0.00):
  volume effect at budget unit contribution, then price, take-rate, discount
  and cost-per-order effects at actual volume.

## Findings (simulated data, real arithmetic)
- Contribution Rs 46.98 cr vs budget Rs 48.44 cr, a 3.0% shortfall, even
  though orders beat budget (2.42M vs 2.40M). Volume (+Rs 0.70 cr) and price
  (+Rs 0.68 cr) gains were more than eaten by discounts (-Rs 1.18 cr),
  cost per order (-Rs 1.01 cr) and take rate (-Rs 0.64 cr). The headline
  variance alone would have hidden that growth was bought, not earned.
- Contribution per order fell to Rs 194 from a budgeted Rs 202.
- Kolkata is the outlier city: contribution per order Rs 104 vs Rs 162
  budgeted (-35.7%), driven by discount depth and volume shortfall; Pune
  (-9.1%) is a take-rate and payout story, Chennai (-6.7%) a marketing-cost
  story. Same P&L miss, three different fixes.
- Worst single cell: Kolkata Painting, Rs 48.6 lakh below budget, of which
  Rs 31.4 lakh is discount effect. Only 1 of 48 city-category cells is
  contribution-negative on actuals, so the problem is margin erosion, not
  structurally loss-making categories.

## Decision use
Cap or re-target discounts where the discount effect dominates, renegotiate
take rate / payout where those effects dominate, and hold marketing to a
cost-per-order guardrail where cost dominates. The bridge turns a monthly
budget vs actual review into an owner-and-action list by city.

## Limitations
Simulated data with planted effects; category mix is fixed across cities;
partner payout, refunds, taxes and fixed overheads are outside contribution;
bridge ordering (volume first) is a convention and interaction terms sit in
the later effects.

## Run
```bash
pip install pandas numpy
python3 analysis.py
```
Outputs in `data/`: budget vs actual fact table, city P&L summary, variance
bridge by city and category.

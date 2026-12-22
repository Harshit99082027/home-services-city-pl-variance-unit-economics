"""City P&L variance and unit-economics engine for a home-services marketplace.

Data are SIMULATED (seeded, labelled as such) to demonstrate a Business
Finance workflow: budget vs actual P&L by city and category, contribution
per order, and a variance bridge that separates volume, price, take-rate,
discount and cost effects. No company data are used.
Run: python3 analysis.py
"""
import sqlite3
from pathlib import Path
import numpy as np
import pandas as pd

rng = np.random.default_rng(42)
ROOT = Path(__file__).parent
CITIES = {  # city: (base monthly orders, order scale vs budget drift)
    "Delhi NCR": (42000, 0.03), "Mumbai": (31000, 0.01), "Bengaluru": (34000, 0.06),
    "Hyderabad": (22000, -0.02), "Pune": (18000, 0.04), "Chennai": (17000, -0.04),
    "Kolkata": (13000, -0.07), "Ahmedabad": (11000, 0.02),
}
CATS = {  # category: (share, AOV Rs, budget take rate, partner payout % of GMV)
    "Cleaning": (0.30, 899, 0.22, 0.62), "Salon": (0.22, 1299, 0.25, 0.58),
    "AC Repair": (0.16, 1499, 0.24, 0.60), "Plumbing": (0.12, 799, 0.20, 0.64),
    "Painting": (0.08, 8999, 0.18, 0.68), "Pest Control": (0.12, 1199, 0.23, 0.59),
}
MONTHS = pd.period_range("2025-04", periods=12, freq="M")

rows = []
for city, (base_orders, drift) in CITIES.items():
    for cat, (share, aov, take_b, payout_b) in CATS.items():
        for i, m in enumerate(MONTHS):
            season = 1 + 0.18 * np.sin(2 * np.pi * (i - 1) / 12) * (1.6 if cat == "AC Repair" else 0.6)
            orders_b = base_orders * share * season * (1 + 0.012 * i)
            # Planted, interpretable deviations so the bridge has signal:
            vol_shock = drift + rng.normal(0, 0.03)
            if city == "Kolkata":
                vol_shock -= 0.05
            orders_a = orders_b * (1 + vol_shock)
            city_price = {"Delhi NCR":1.06,"Mumbai":1.12,"Bengaluru":1.08,"Hyderabad":1.0,"Pune":1.02,"Chennai":0.97,"Kolkata":0.90,"Ahmedabad":0.94}[city]
            aov_b = aov * city_price
            aov_a = aov_b * (1 + rng.normal(0.01, 0.02))
            take_a = take_b + rng.normal(0, 0.006) - (0.018 if city == "Pune" and cat == "Painting" else 0)
            disc_b_rate = 0.045
            disc_a_rate = disc_b_rate + rng.normal(0, 0.008) + (0.035 if city == "Kolkata" else 0) \
                + (0.02 if cat == "Salon" and i >= 8 else 0)
            payout_a = payout_b + rng.normal(0, 0.008) + (0.025 if city == "Pune" else 0)
            mkt_b_per_order, ops_b_per_order = 58, 42
            mkt_a_per_order = mkt_b_per_order * (1 + rng.normal(0.05, 0.08) + (0.25 if city == "Chennai" else 0))
            ops_a_per_order = ops_b_per_order * (1 + rng.normal(0, 0.05))
            for tag, orders, a, take, disc, payout, mkt, ops in [
                ("budget", orders_b, aov_b, take_b, disc_b_rate, payout_b, mkt_b_per_order, ops_b_per_order),
                ("actual", orders_a, aov_a, take_a, disc_a_rate, payout_a, mkt_a_per_order, ops_a_per_order),
            ]:
                gmv = orders * a
                revenue = gmv * take
                contribution = revenue - gmv * disc - orders * mkt - orders * ops
                rows.append(dict(month=str(m), city=city, category=cat, scenario=tag,
                                 orders=round(orders), aov=a, gmv=gmv, take_rate=take,
                                 revenue=revenue, discounts=gmv * disc,
                                 partner_payout=gmv * payout, marketing=orders * mkt,
                                 ops_cost=orders * ops, contribution=contribution))
df = pd.DataFrame(rows)
df.to_csv(ROOT / "data" / "city_category_pl_budget_actual.csv", index=False)

# SQL layer: the same aggregation a finance analyst would run on a warehouse.
con = sqlite3.connect(":memory:")
df.to_sql("pl", con, index=False)
city_pl = pd.read_sql("""
SELECT city, scenario, SUM(orders) AS orders, SUM(gmv) AS gmv,
       SUM(revenue) AS revenue, SUM(discounts) AS discounts,
       SUM(marketing) AS marketing, SUM(ops_cost) AS ops_cost,
       SUM(contribution) AS contribution,
       SUM(contribution)/SUM(orders) AS contribution_per_order,
       SUM(revenue)/SUM(gmv) AS realised_take_rate
FROM pl GROUP BY city, scenario ORDER BY city, scenario""", con)
city_pl.to_csv(ROOT / "data" / "city_pl_summary.csv", index=False)

piv = df.pivot_table(index=["city", "category"], columns="scenario",
                     values=["orders", "aov", "gmv", "revenue", "discounts",
                             "marketing", "ops_cost", "contribution"], aggfunc="sum")
# Variance bridge on contribution: volume / price / take-rate / discount / cost.
# Contribution = orders * (aov*(take - disc_rate) - mkt_per_order - ops_per_order)
g = df.groupby(["city", "category", "scenario"]).agg(
    orders=("orders", "sum"), gmv=("gmv", "sum"), revenue=("revenue", "sum"),
    discounts=("discounts", "sum"), marketing=("marketing", "sum"),
    ops=("ops_cost", "sum"), contribution=("contribution", "sum")).reset_index()
g["aov"] = g.gmv / g.orders
g["take"] = g.revenue / g.gmv
g["disc_rate"] = g.discounts / g.gmv
g["cost_per_order"] = (g.marketing + g.ops) / g.orders
b = g[g.scenario == "budget"].set_index(["city", "category"])
a = g[g.scenario == "actual"].set_index(["city", "category"])
unit_b = b.aov * (b['take'] - b.disc_rate) - b.cost_per_order
bridge = pd.DataFrame(index=b.index)
bridge["budget_contribution"] = b.contribution
bridge["volume_effect"] = (a.orders - b.orders) * unit_b
bridge["price_effect"] = a.orders * (a.aov - b.aov) * (b['take'] - b.disc_rate)
bridge["take_rate_effect"] = a.orders * a.aov * (a['take'] - b['take'])
bridge["discount_effect"] = -a.orders * a.aov * (a.disc_rate - b.disc_rate)
bridge["cost_effect"] = -a.orders * (a.cost_per_order - b.cost_per_order)
bridge["actual_contribution"] = a.contribution
bridge["check_residual"] = (bridge.budget_contribution + bridge.volume_effect + bridge.price_effect
                            + bridge.take_rate_effect + bridge.discount_effect + bridge.cost_effect
                            - bridge.actual_contribution)
bridge = bridge.reset_index()
bridge.to_csv(ROOT / "data" / "variance_bridge_by_city_category.csv", index=False)

tot_b, tot_a = b.contribution.sum(), a.contribution.sum()
print(f"Rows: {len(df)} city-category-month-scenario")
print(f"Budget contribution Rs {tot_b/1e7:.2f} cr | Actual Rs {tot_a/1e7:.2f} cr | "
      f"Variance Rs {(tot_a-tot_b)/1e7:.2f} cr ({(tot_a/tot_b-1)*100:.1f}%)")
for c in ["volume_effect", "price_effect", "take_rate_effect", "discount_effect", "cost_effect"]:
    print(f"  {c}: Rs {bridge[c].sum()/1e7:+.2f} cr")
print(f"Bridge residual (should be ~0): Rs {bridge.check_residual.abs().max():.2f}")
print(f"Actual orders {a.orders.sum():,.0f} vs budget {b.orders.sum():,.0f}; "
      f"contribution/order Rs {tot_a/a.orders.sum():.0f} vs budget Rs {tot_b/b.orders.sum():.0f}")
worst = bridge.assign(var=bridge.actual_contribution - bridge.budget_contribution).nsmallest(5, "var")
print("\nWorst city-category variances (Rs lakh):")
print(worst.assign(var_lakh=(worst.actual_contribution - worst.budget_contribution) / 1e5)
      [["city", "category", "var_lakh", "discount_effect", "cost_effect", "volume_effect"]].to_string(index=False))
cp = city_pl.pivot(index="city", columns="scenario", values="contribution_per_order")
print("\nContribution per order by city (Rs):")
print(cp.assign(var_pct=(cp.actual / cp.budget - 1) * 100).round(1).to_string())
neg = bridge[bridge.actual_contribution < 0]
print(f"\nCity-category cells contribution-negative on actuals: {len(neg)} of {len(bridge)}")

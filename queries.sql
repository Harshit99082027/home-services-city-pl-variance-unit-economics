-- City P&L, budget vs actual (warehouse version of the SQLite step)
SELECT city, scenario, SUM(orders) AS orders, SUM(gmv) AS gmv,
       SUM(revenue) AS revenue, SUM(discounts) AS discounts,
       SUM(contribution) AS contribution,
       SUM(contribution) / SUM(orders) AS contribution_per_order,
       SUM(revenue) / SUM(gmv) AS realised_take_rate
FROM city_category_pl
GROUP BY city, scenario
ORDER BY city, scenario;

-- Discount rate by city vs budget, the first variance suspect
SELECT city,
       SUM(CASE WHEN scenario = 'actual' THEN discounts END) /
         SUM(CASE WHEN scenario = 'actual' THEN gmv END) AS actual_discount_rate,
       SUM(CASE WHEN scenario = 'budget' THEN discounts END) /
         SUM(CASE WHEN scenario = 'budget' THEN gmv END) AS budget_discount_rate
FROM city_category_pl
GROUP BY city
ORDER BY actual_discount_rate DESC;

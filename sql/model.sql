-- Purchase cohorts: 2017-01 through 2018-06, inclusive.
-- Use a 31-day follow-up after the latest admitted promise date (2018-07-31).
CREATE TEMP TABLE classified AS
WITH order_sellers AS (
    SELECT order_id, COUNT(DISTINCT seller_id) AS seller_count, MIN(seller_id) AS seller_id
    FROM items GROUP BY order_id
)
SELECT o.order_id, o.purchase_day, o.actual_day, o.promise_day, x.seller_id,
       s.state AS origin, c.state AS destination,
       CASE
         WHEN o.purchase_day IS NULL THEN 'missing_purchase'
         WHEN o.purchase_day < '2017-01-01' OR o.purchase_day >= '2018-07-01' THEN 'outside_window'
         WHEN o.status <> 'delivered' THEN 'not_delivered'
         WHEN o.actual_day IS NULL OR o.promise_day IS NULL THEN 'missing_date'
         WHEN o.actual_day < o.purchase_day OR o.promise_day < o.purchase_day THEN 'chronology'
         WHEN o.promise_day >= '2018-08-01' THEN 'immature_promise'
         WHEN o.actual_day >= '2018-09-01' THEN 'after_snapshot'
         WHEN x.seller_count IS NULL THEN 'no_items'
         WHEN x.seller_count <> 1 THEN 'multi_seller'
         ELSE 'eligible'
       END AS bucket
FROM orders o JOIN customers c USING (customer_id)
LEFT JOIN order_sellers x USING (order_id)
LEFT JOIN sellers s ON s.seller_id = x.seller_id;

CREATE TEMP TABLE fact AS
SELECT order_id, substr(purchase_day,1,7) AS month, origin, destination, seller_id,
       CAST(julianday(actual_day) - julianday(promise_day) AS INTEGER) AS delta,
       CAST(julianday(actual_day) - julianday(purchase_day) AS INTEGER) AS delivery_days,
       CAST(julianday(promise_day) - julianday(purchase_day) AS INTEGER) AS promise_days
FROM classified WHERE bucket = 'eligible';

CREATE TEMP TABLE route_cube AS
SELECT month, origin, destination, COUNT(*) AS orders,
       SUM(delta > 0) AS late, SUM(delta >= 7) AS severe,
       SUM(MAX(0,delta)) AS late_days, SUM(delivery_days) AS delivery_days,
       SUM(promise_days) AS promise_days
FROM fact GROUP BY month, origin, destination;

-- For each seller cell, subtract its own counts from the matching route/month total.
-- Form a pooled expectation using the exact mix of the seller's comparable orders.
CREATE TEMP TABLE seller_scores AS
WITH seller_cells AS (
    SELECT month, origin, destination, seller_id, COUNT(*) AS orders, SUM(delta > 0) AS late
    FROM fact GROUP BY month, origin, destination, seller_id
), peers AS (
    SELECT sc.*, rc.orders - sc.orders AS peers, rc.late - sc.late AS peer_late
    FROM seller_cells sc JOIN route_cube rc USING (month,origin,destination)
)
SELECT seller_id, MIN(origin) AS origin, SUM(orders) AS orders, SUM(late) AS late,
       SUM(CASE WHEN peers >= 30 THEN orders ELSE 0 END) AS comparable_orders,
       SUM(CASE WHEN peers >= 30 THEN late ELSE 0 END) AS comparable_late,
       SUM(CASE WHEN peers >= 30 THEN orders * (1.0 * peer_late / peers) ELSE 0.0 END) AS expected_late
FROM peers GROUP BY seller_id;

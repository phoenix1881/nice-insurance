-- ============================================================
-- Baseline measurement — BEFORE adding indexes
-- 5 high-frequency queries that have NO useful index today.
--
-- Run with:
--   mysql -uroot -p nice_insurance < docs/explain/baseline.sql > docs/explain/baseline.out
-- ============================================================
USE nice_insurance;

-- Force a clean buffer pool so cold-cache and warm-cache numbers
-- aren't mixed (works on InnoDB; flushes only that table's pages).
ANALYZE TABLE NTV_CUSTOMER, NTV_HOME_POLICY, NTV_AUTO_POLICY,
              NTV_HOME_PAYMENT, NTV_AUTO_PAYMENT;

SELECT '=== Q1: Q3-style correlated subquery (NTV_CUSTOMER.STATE filter) ===' AS marker;
EXPLAIN ANALYZE
SELECT hp.HOME_POLICY_ID, hp.PREMIUM_AMOUNT, c.STATE,
       (SELECT AVG(hp2.PREMIUM_AMOUNT)
          FROM NTV_HOME_POLICY hp2
          JOIN NTV_CUSTOMER c2 ON c2.CUSTOMER_ID = hp2.CUSTOMER_ID
         WHERE c2.STATE = c.STATE) AS STATE_AVG
  FROM NTV_HOME_POLICY hp
  JOIN NTV_CUSTOMER c ON c.CUSTOMER_ID = hp.CUSTOMER_ID
 WHERE hp.PREMIUM_AMOUNT > (
       SELECT AVG(hp2.PREMIUM_AMOUNT)
         FROM NTV_HOME_POLICY hp2
         JOIN NTV_CUSTOMER c2 ON c2.CUSTOMER_ID = hp2.CUSTOMER_ID
        WHERE c2.STATE = c.STATE);

SELECT '=== Q2: Dashboard "expiring home policies in next 60d" (END_DATE range) ===' AS marker;
EXPLAIN ANALYZE
SELECT HOME_POLICY_ID, CUSTOMER_ID, END_DATE, PREMIUM_AMOUNT
  FROM NTV_HOME_POLICY
 WHERE END_DATE BETWEEN CURDATE() AND DATE_ADD(CURDATE(), INTERVAL 60 DAY);

SELECT '=== Q3: Dashboard "expiring auto policies in next 60d" (END_DATE range) ===' AS marker;
EXPLAIN ANALYZE
SELECT AUTO_POLICY_ID, CUSTOMER_ID, END_DATE, AUTO_PREMIUM
  FROM NTV_AUTO_POLICY
 WHERE END_DATE BETWEEN CURDATE() AND DATE_ADD(CURDATE(), INTERVAL 60 DAY);

SELECT '=== Q4: Monthly home revenue (GROUP BY DATE_FORMAT(PAYMENT_DATE)) ===' AS marker;
EXPLAIN ANALYZE
SELECT DATE_FORMAT(PAYMENT_DATE, '%Y-%m') AS MONTH,
       SUM(PAYMENT_AMOUNT) AS REVENUE
  FROM NTV_HOME_PAYMENT
 GROUP BY DATE_FORMAT(PAYMENT_DATE, '%Y-%m')
 ORDER BY MONTH DESC
 LIMIT 12;

SELECT '=== Q5: Monthly auto revenue (GROUP BY DATE_FORMAT(PAYMENT_DATE)) ===' AS marker;
EXPLAIN ANALYZE
SELECT DATE_FORMAT(PAYMENT_DATE, '%Y-%m') AS MONTH,
       SUM(PAYMENT_AMOUNT) AS REVENUE
  FROM NTV_AUTO_PAYMENT
 GROUP BY DATE_FORMAT(PAYMENT_DATE, '%Y-%m')
 ORDER BY MONTH DESC
 LIMIT 12;

-- ============================================================
-- 7 measurement queries used for the index experiment.
-- Each is run twice — second (warm-cache) run is what we report.
-- ============================================================
USE nice_insurance;

-- ── Q1: Direct STATE filter ──────────────────────────────────
-- Targets: idx_customer_state
SELECT '═══ Q1: SELECT COUNT(*) FROM NTV_CUSTOMER WHERE STATE = NY ═══' AS marker;
EXPLAIN ANALYZE SELECT COUNT(*) FROM NTV_CUSTOMER WHERE STATE='NY';
EXPLAIN ANALYZE SELECT COUNT(*) FROM NTV_CUSTOMER WHERE STATE='NY';

-- ── Q2: Correlated subquery — state-average premium ──────────
-- Targets: idx_customer_state (used for inner state-bucket lookup)
SELECT '═══ Q2: home policies above state average premium ═══' AS marker;
EXPLAIN ANALYZE
SELECT hp.HOME_POLICY_ID, hp.PREMIUM_AMOUNT, c.STATE,
       (SELECT AVG(hp2.PREMIUM_AMOUNT)
          FROM NTV_HOME_POLICY hp2
          JOIN NTV_CUSTOMER    c2 ON c2.CUSTOMER_ID = hp2.CUSTOMER_ID
         WHERE c2.STATE = c.STATE) AS STATE_AVG
  FROM NTV_HOME_POLICY hp
  JOIN NTV_CUSTOMER    c ON c.CUSTOMER_ID = hp.CUSTOMER_ID
 WHERE hp.PREMIUM_AMOUNT > (
       SELECT AVG(hp2.PREMIUM_AMOUNT)
         FROM NTV_HOME_POLICY hp2
         JOIN NTV_CUSTOMER    c2 ON c2.CUSTOMER_ID = hp2.CUSTOMER_ID
        WHERE c2.STATE = c.STATE);

-- ── Q3: Expiring HOME policies in next 60 days ───────────────
-- Targets: idx_home_policy_end_date
SELECT '═══ Q3: HOME policies expiring next 60d ═══' AS marker;
EXPLAIN ANALYZE
SELECT HOME_POLICY_ID, CUSTOMER_ID, END_DATE, PREMIUM_AMOUNT
  FROM NTV_HOME_POLICY
 WHERE END_DATE BETWEEN CURDATE() AND DATE_ADD(CURDATE(), INTERVAL 60 DAY);
EXPLAIN ANALYZE
SELECT HOME_POLICY_ID, CUSTOMER_ID, END_DATE, PREMIUM_AMOUNT
  FROM NTV_HOME_POLICY
 WHERE END_DATE BETWEEN CURDATE() AND DATE_ADD(CURDATE(), INTERVAL 60 DAY);

-- ── Q4: Expiring AUTO policies in next 60 days ───────────────
-- Targets: idx_auto_policy_end_date
SELECT '═══ Q4: AUTO policies expiring next 60d ═══' AS marker;
EXPLAIN ANALYZE
SELECT AUTO_POLICY_ID, CUSTOMER_ID, END_DATE, AUTO_PREMIUM
  FROM NTV_AUTO_POLICY
 WHERE END_DATE BETWEEN CURDATE() AND DATE_ADD(CURDATE(), INTERVAL 60 DAY);
EXPLAIN ANALYZE
SELECT AUTO_POLICY_ID, CUSTOMER_ID, END_DATE, AUTO_PREMIUM
  FROM NTV_AUTO_POLICY
 WHERE END_DATE BETWEEN CURDATE() AND DATE_ADD(CURDATE(), INTERVAL 60 DAY);

-- ── Q5: Date-range payment sum (HOME) ────────────────────────
-- Targets: idx_home_payment_date_amount (covering)
SELECT '═══ Q5: HOME payments in date range (sum amount) ═══' AS marker;
EXPLAIN ANALYZE
SELECT SUM(PAYMENT_AMOUNT)
  FROM NTV_HOME_PAYMENT
 WHERE PAYMENT_DATE BETWEEN '2026-01-01' AND '2026-04-30';
EXPLAIN ANALYZE
SELECT SUM(PAYMENT_AMOUNT)
  FROM NTV_HOME_PAYMENT
 WHERE PAYMENT_DATE BETWEEN '2026-01-01' AND '2026-04-30';

-- ── Q6: Date-range payment sum (AUTO) ────────────────────────
-- Targets: idx_auto_payment_date_amount (covering)
SELECT '═══ Q6: AUTO payments in date range (sum amount) ═══' AS marker;
EXPLAIN ANALYZE
SELECT SUM(PAYMENT_AMOUNT)
  FROM NTV_AUTO_PAYMENT
 WHERE PAYMENT_DATE BETWEEN '2026-01-01' AND '2026-04-30';
EXPLAIN ANALYZE
SELECT SUM(PAYMENT_AMOUNT)
  FROM NTV_AUTO_PAYMENT
 WHERE PAYMENT_DATE BETWEEN '2026-01-01' AND '2026-04-30';

-- ── Q7: Monthly revenue grouped by month (HOME) ──────────────
-- Targets: idx_home_payment_date_amount (covering scan, but
-- DATE_FORMAT() blocks the index from skipping the temp-table
-- aggregation. Honest result: small win on heap reads only.)
SELECT '═══ Q7: monthly HOME revenue (DATE_FORMAT group) ═══' AS marker;
EXPLAIN ANALYZE
SELECT DATE_FORMAT(PAYMENT_DATE, '%Y-%m') AS MONTH,
       SUM(PAYMENT_AMOUNT) AS REVENUE
  FROM NTV_HOME_PAYMENT
 GROUP BY DATE_FORMAT(PAYMENT_DATE, '%Y-%m')
 ORDER BY MONTH DESC LIMIT 12;

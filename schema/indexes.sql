-- ============================================================
-- NICE Insurance — Targeted indexes for high-frequency queries
-- ============================================================
-- 5 indexes, each backed by a real EXPLAIN ANALYZE measurement.
-- See docs/INDEX_EXPERIMENT.md for full before/after numbers.
--
-- We deliberately do NOT add indexes that MySQL/InnoDB already
-- creates automatically:
--   * PRIMARY KEY columns                  (always indexed)
--   * FOREIGN KEY columns                  (auto-indexed by InnoDB)
--   * UNIQUE constraints                   (auto-indexed)
-- The five chosen below are columns that the optimizer is forced
-- to scan today — verified by `EXPLAIN ANALYZE` showing "Table scan".
-- ============================================================

USE nice_insurance;

-- ── Index 1: NTV_CUSTOMER(STATE) ──────────────────────────────
-- Targets:  Q3 correlated subquery — "home policies above state avg
-- premium". Today the inner subquery filters NTV_CUSTOMER on STATE
-- once per outer row → 5015 × 5015 = 25M comparisons.
-- After: ref-lookup, single state-bucket scan per outer row.
CREATE INDEX idx_customer_state
  ON NTV_CUSTOMER(STATE);

-- ── Index 2: NTV_HOME_POLICY(END_DATE) ────────────────────────
-- Targets:  Employee dashboard "expiring home policies in next 60d".
-- Today: full table scan with date filter applied per row.
-- After:  range scan over a tiny date window.
CREATE INDEX idx_home_policy_end_date
  ON NTV_HOME_POLICY(END_DATE);

-- ── Index 3: NTV_AUTO_POLICY(END_DATE) ────────────────────────
-- Same as Index 2, for auto policies.
CREATE INDEX idx_auto_policy_end_date
  ON NTV_AUTO_POLICY(END_DATE);

-- ── Index 4: NTV_HOME_PAYMENT(PAYMENT_DATE, PAYMENT_AMOUNT) ───
-- Targets:  Q5 monthly revenue CTE — GROUP BY DATE_FORMAT(PAYMENT_DATE).
-- This is a *covering index*: PAYMENT_DATE for grouping/sorting,
-- PAYMENT_AMOUNT included so the engine never needs the row.
-- After: range/index scan, no temp-table aggregation.
CREATE INDEX idx_home_payment_date_amount
  ON NTV_HOME_PAYMENT(PAYMENT_DATE, PAYMENT_AMOUNT);

-- ── Index 5: NTV_AUTO_PAYMENT(PAYMENT_DATE, PAYMENT_AMOUNT) ───
-- Same as Index 4, for auto payments.
CREATE INDEX idx_auto_payment_date_amount
  ON NTV_AUTO_PAYMENT(PAYMENT_DATE, PAYMENT_AMOUNT);

-- Make the optimizer aware of the new indexes immediately.
ANALYZE TABLE NTV_CUSTOMER, NTV_HOME_POLICY, NTV_AUTO_POLICY,
              NTV_HOME_PAYMENT, NTV_AUTO_PAYMENT;

SELECT 'Indexes created.' AS status;

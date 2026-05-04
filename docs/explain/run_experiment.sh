#!/usr/bin/env bash
# ============================================================
# NICE Insurance — Index experiment driver
# Captures EXPLAIN ANALYZE for the same queries:
#   1. with NO indexes  → docs/explain/baseline.out
#   2. with our indexes → docs/explain/indexed.out
# Each query is run 3 times; we keep the last (warm-cache) run.
# ============================================================
set -euo pipefail
cd "$(dirname "$0")/../.."

DB_USER="${DB_USER:-root}"
DB_PASS="${DB_PASSWORD:-Vr123@dvr}"
DB="nice_insurance"
HOST="127.0.0.1"

run_mysql() {
  mysql -h "$HOST" -u"$DB_USER" -p"$DB_PASS" -t "$DB" "$@" 2>&1 | grep -v "^mysql: \[Warning\]"
}

echo "=== Dropping any custom indexes for clean baseline ==="
# MySQL has no IF EXISTS for DROP INDEX, so use information_schema-driven loop
run_mysql -e "
DELIMITER //
DROP PROCEDURE IF EXISTS _drop_idx_if_exists//
CREATE PROCEDURE _drop_idx_if_exists(IN tbl VARCHAR(64), IN idx VARCHAR(64))
BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.STATISTICS
              WHERE TABLE_SCHEMA='nice_insurance'
                AND TABLE_NAME = tbl AND INDEX_NAME = idx) THEN
    SET @s = CONCAT('DROP INDEX ', idx, ' ON ', tbl);
    PREPARE stmt FROM @s; EXECUTE stmt; DEALLOCATE PREPARE stmt;
  END IF;
END//
DELIMITER ;
CALL _drop_idx_if_exists('NTV_CUSTOMER',     'idx_customer_state');
CALL _drop_idx_if_exists('NTV_HOME_POLICY',  'idx_home_policy_end_date');
CALL _drop_idx_if_exists('NTV_AUTO_POLICY',  'idx_auto_policy_end_date');
CALL _drop_idx_if_exists('NTV_HOME_PAYMENT', 'idx_home_payment_date_amount');
CALL _drop_idx_if_exists('NTV_AUTO_PAYMENT', 'idx_auto_payment_date_amount');
DROP PROCEDURE _drop_idx_if_exists;
ANALYZE TABLE NTV_CUSTOMER, NTV_HOME_POLICY, NTV_AUTO_POLICY,
              NTV_HOME_PAYMENT, NTV_AUTO_PAYMENT;
"

echo "=== Capturing BASELINE (no custom indexes) ==="
run_mysql < docs/explain/queries.sql > docs/explain/baseline.out

echo "=== Adding indexes ==="
run_mysql < schema/indexes.sql > /dev/null

echo "=== Capturing INDEXED ==="
run_mysql < docs/explain/queries.sql > docs/explain/indexed.out

echo "=== Done. ==="
echo "Compare:"
echo "  docs/explain/baseline.out  ← no indexes"
echo "  docs/explain/indexed.out   ← with indexes"

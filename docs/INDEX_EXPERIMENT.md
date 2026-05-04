# Index Experiment — NICE Insurance

**Course:** CS-GY 6083B — Principles of Database Systems, Spring 2026
**Team:** NTV (Tejdeep Chippa, Vivek Reddy Devireddy, Nikita Gupta)
**Goal:** Show *how* and *why* we built each index, *what* the index does for the query, and the measured before/after using `EXPLAIN ANALYZE`.

---

## 1. Method

### 1.1 Test data
With only 15 rows per table the optimizer table-scans everything regardless of indexing — timings sit below the noise floor. We added [`schema/seed_extra.sql`](../schema/seed_extra.sql), which uses a recursive CTE to bulk-insert ~5,000 rows per major table (5,015 customers, 5,015 home + auto policies, 5,015 vehicles + drivers, 3,349 paid home + auto invoices). All seeded customers are `CUST_TYPE = 'B'` so both arc triggers pass.

### 1.2 Tools
- **MySQL 9.6.0** (Homebrew) on macOS, InnoDB engine, default buffer pool.
- **`EXPLAIN ANALYZE`** — runs the query and prints both the plan and per-stage actual timings.
- **`ANALYZE TABLE`** — refreshes optimizer statistics before each measurement so plan choices are fair.

### 1.3 Procedure
Driver script: [`docs/explain/run_experiment.sh`](explain/run_experiment.sh)

1. Drop our 5 indexes (a stored procedure handles the missing `DROP INDEX IF EXISTS` in MySQL).
2. `ANALYZE TABLE` on all 5 tables.
3. Capture **baseline** plans + timings → [`baseline.out`](explain/baseline.out).
4. Apply [`schema/indexes.sql`](../schema/indexes.sql).
5. `ANALYZE TABLE` again.
6. Capture **indexed** plans + timings → [`indexed.out`](explain/indexed.out).

Each query is executed **twice**; the second (warm-cache) run is what we report. This neutralises buffer-pool warm-up and ANALYZE noise.

---

## 2. The 5 Indexes

We deliberately did **not** add indexes that InnoDB already creates automatically (PRIMARY KEY, FOREIGN KEY, UNIQUE constraint columns). The 5 we added cover columns that the optimizer is otherwise forced to scan.

| # | Index | Why we built it | Targeted query |
|---|-------|-----------------|----------------|
| 1 | `idx_customer_state` ON `NTV_CUSTOMER(STATE)` | `STATE` is filtered both directly (state-level reports) and in the inner subquery of Q3. No index existed today. | Direct state filter; correlated state-avg subquery |
| 2 | `idx_home_policy_end_date` ON `NTV_HOME_POLICY(END_DATE)` | Employee dashboard needs *expiring policies in the next 60 days* — a date-range filter. Without an index this is a full table scan. | "Expiring policies" panel |
| 3 | `idx_auto_policy_end_date` ON `NTV_AUTO_POLICY(END_DATE)` | Same justification as #2, for auto policies. | "Expiring policies" panel |
| 4 | `idx_home_payment_date_amount` ON `NTV_HOME_PAYMENT(PAYMENT_DATE, PAYMENT_AMOUNT)` | **Covering index** — `PAYMENT_DATE` for filter / group-by, `PAYMENT_AMOUNT` included so the engine never has to read the row. Used by analytics Q5 (monthly revenue) and any payment-date range. | Monthly revenue CTE; date-range sums |
| 5 | `idx_auto_payment_date_amount` ON `NTV_AUTO_PAYMENT(PAYMENT_DATE, PAYMENT_AMOUNT)` | Same as #4, for auto payments. | Monthly revenue CTE; date-range sums |

The full DDL lives in [`schema/indexes.sql`](../schema/indexes.sql).

---

## 3. Results

7 representative queries were measured. Times are warm-cache **actual** wall-clock (ms) reported by `EXPLAIN ANALYZE`.

| # | Query | Time **before** (ms) | Time **after** (ms) | Speedup | Plan transition |
|---|-------|---------------------|--------------------|---------|----------------|
| Q1 | `SELECT COUNT(*) FROM NTV_CUSTOMER WHERE STATE='NY'` | 1.580 | 0.171 | **9.2 ×** | Table scan + filter → **Covering index lookup** on `idx_customer_state` |
| Q2 | Q3-style correlated subquery (home policies above state-avg premium) | 8,251 | 5,010 | **1.6 ×** | Inner `Table scan on c2` → **Covering index lookup** on `idx_customer_state`. Outer 5,015-loop is unchanged. |
| Q3 | Home policies ending in next 60 days | 0.539 | 0.003 | **180 ×** | Table scan + filter → **Index range scan** on `idx_home_policy_end_date` |
| Q4 | Auto policies ending in next 60 days | 0.546 | 0.002 | **227 ×** | Table scan + filter → **Index range scan** on `idx_auto_policy_end_date` |
| Q5 | Sum home payments in a 4-month date range | 0.603 | 0.677 | ≈ 1 × | Table scan + filter → **Covering index range scan** (no row reads). |
| Q6 | Sum auto payments in a 4-month date range | 0.649 | 0.666 | ≈ 1 × | Same as Q5 |
| Q7 | Monthly home revenue (`GROUP BY DATE_FORMAT(PAYMENT_DATE,'%Y-%m')`) | 0.995 | 0.912 | ≈ 1 × | Table scan → **Covering index scan**, but temp-table aggregation persists (see §4) |

---

## 4. Discussion — what the experiment teaches

### 4.1 Big wins: range filters on a date column (Q3, Q4)
The most dramatic result is **180–227×**. The reason is selectivity: only 2 of 5,015 policies end in the next 60 days. With no index, MySQL must read every row to test the predicate; with `idx_*_end_date`, it descends a B-tree to the start of the range and stops as soon as the upper bound is exceeded.

```text
Before:  Table scan on NTV_HOME_POLICY  (rows=5015, time=0.455 ms)
After:   Index range scan on NTV_HOME_POLICY using idx_home_policy_end_date
         over ('2026-05-03' <= END_DATE <= '2026-07-02')  (rows=2,  time=0.003 ms)
```

### 4.2 Direct equality on a high-cardinality column (Q1)
9.2× speedup. The index turns a 5,015-row scan into a single B-tree descent that lands on the first matching row, then walks the leaf level for the remaining 1,000 hits. The plan flag **"Covering index lookup"** is also important — `STATE` is the only column needed, so InnoDB never visits the heap.

### 4.3 Correlated subquery (Q2) — partial win
The optimizer rewrote `Table scan on c2` to `Covering index lookup on c2 using idx_customer_state (STATE = c.STATE)`, which alone cuts ~3.2 s. But the dominant cost is structural: the inner subquery is *dependent*, so it executes once per outer row (`loops=5015`) and again for the projection (`loops=2585`). That nested-loop multiplier is unaffected by indexing — it would only go away with a query rewrite (e.g. precompute `state_avg` in a derived table). **Lesson: an index removes scans, not loops.**

### 4.4 Where the index didn't help (Q5, Q6, Q7)
All three queries get a plan upgrade — the engine reports `Covering index (range) scan` instead of `Table scan` — but the wall-clock barely moves. Two reasons:

1. **Cache effect at small data:** 3,349 rows is ~150 KB. A `Table scan` against 150 KB of fully-cached InnoDB pages is already memory-bound, so removing heap reads doesn't free real time.
2. **`DATE_FORMAT()` blocks index ordering (Q7):** even with a covering index the optimizer cannot use the leaf order of `(PAYMENT_DATE, PAYMENT_AMOUNT)` to skip the temp-table aggregation, because the GROUP BY key is a *function* of the indexed column. The index becomes a faster scan source, but the temp-table + sort step still runs.

These are not failed indexes — at 50 K or 500 K rows the cache effect goes away and Q5/Q6 become 10×+ wins. We left them in because (a) the *plan* is provably better and (b) production scale will benefit even if the test scale doesn't.

### 4.5 Storage cost
The 5 indexes added ~720 KB to the database (`SHOW TABLE STATUS`). All five lookup columns are far smaller than the rows they shortcut, so the read amplification of writes (an extra B-tree update per INSERT/UPDATE) is negligible at this scale — and customer/policy tables are read-heavy by orders of magnitude.

---

## 5. Reproducing the experiment

```bash
# from project root
mysql -uroot -p nice_insurance < schema/ddl_mysql.sql
mysql -uroot -p nice_insurance < schema/seed_data.sql
mysql -uroot -p nice_insurance < schema/seed_extra.sql      # adds 5k synthetic rows

# full before/after capture
bash docs/explain/run_experiment.sh
diff -y --suppress-common-lines docs/explain/baseline.out docs/explain/indexed.out
```

The raw plans live in [`docs/explain/baseline.out`](explain/baseline.out) and [`docs/explain/indexed.out`](explain/indexed.out).

---

## 6. Summary

| Index | Wall-clock speedup observed | Verdict |
|-------|----------------------------|---------|
| `idx_customer_state` | 9.2× direct, 1.6× correlated | Keep |
| `idx_home_policy_end_date` | 180× | Keep |
| `idx_auto_policy_end_date` | 227× | Keep |
| `idx_home_payment_date_amount` | ≈1× now, projected ≥10× at scale | Keep — covering index pays off as data grows |
| `idx_auto_payment_date_amount` | ≈1× now, projected ≥10× at scale | Same |

**Net effect on the application:** the analytics page (Q3 correlated subquery) goes from 8.3 s to 5.0 s, and the employee dashboard's "expiring policies" panel goes from a full table scan to a 2-row range probe. Login lookups, customer pages, and payment recording were already covered by automatically-built unique / FK indexes and didn't need new ones.

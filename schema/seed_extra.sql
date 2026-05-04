-- ============================================================
-- NICE Insurance — Bulk synthetic data for INDEX EXPERIMENT
-- Generates ~5,000 extra rows per major table using a recursive CTE.
-- Safe to re-run: every step skips rows the previous run inserted.
-- Run AFTER seed_data.sql.
--
-- Why we need this: with only 15 rows per table the optimizer
-- table-scans everything regardless of indexes — timing differences
-- sit below noise. 5k rows is enough that ref-lookups beat full
-- scans by a measurable margin (typically 10x – 100x).
--
-- Marker convention (used for cleanup / idempotency):
--   - bulk customers: STREET LIKE '% Test St'  (uniquely encodes seq.n)
--   - bulk vehicles : VEHICLE_VIN LIKE 'VIN%'
--   - bulk drivers  : LICENSE_NUM LIKE 'LIC%'
-- Names themselves are realistic (drawn from name pools by ELT) so
-- the UI doesn't show synthetic-looking 'SeedF<n>' rows.
-- ============================================================

USE nice_insurance;

-- Recursive CTE depth limit
SET SESSION cte_max_recursion_depth = 10000;

-- ── 1) Bulk customers ────────────────────────────────────────
INSERT INTO NTV_CUSTOMER
  (CUSTOMER_FNAME, CUSTOMER_LNAME, STREET, CITY, STATE, ZIP,
   CUST_GENDER, CUST_MARITAL, CUST_TYPE)
WITH RECURSIVE seq(n) AS (
    SELECT 1
    UNION ALL
    SELECT n + 1 FROM seq WHERE n < 5000
)
SELECT
  -- Pool sizes 50 (FNAME) and 47 (LNAME) are coprime: 50*47 = 2350
  -- distinct full names across 5000 bulk customers. Equal moduli
  -- would collapse to only 50 unique full names with ~100 dupes each.
  ELT(1 + ((n * 7) MOD 50),
      'James','Mary','John','Patricia','Robert','Jennifer','Michael','Linda',
      'William','Elizabeth','David','Barbara','Richard','Susan','Joseph','Jessica',
      'Thomas','Sarah','Charles','Karen','Christopher','Nancy','Daniel','Lisa',
      'Matthew','Margaret','Anthony','Betty','Donald','Sandra','Mark','Ashley',
      'Paul','Kimberly','Steven','Emily','Andrew','Donna','Kenneth','Michelle',
      'George','Carol','Joshua','Amanda','Kevin','Melissa','Brian','Deborah',
      'Edward','Stephanie')                          AS CUSTOMER_FNAME,
  ELT(1 + ((n * 13) MOD 47),
      'Smith','Johnson','Williams','Brown','Jones','Garcia','Miller','Davis',
      'Rodriguez','Martinez','Hernandez','Lopez','Gonzalez','Wilson','Anderson','Thomas',
      'Taylor','Moore','Jackson','Martin','Lee','Perez','Thompson','White',
      'Harris','Sanchez','Clark','Ramirez','Lewis','Robinson','Walker','Young',
      'Allen','King','Wright','Scott','Torres','Nguyen','Hill','Flores',
      'Green','Adams','Nelson','Baker','Hall','Rivera','Campbell')   AS CUSTOMER_LNAME,
  CONCAT(n, ' Test St')                              AS STREET,
  ELT(1 + (n MOD 8),
      'Brooklyn','Queens','Newark','Boston','Philly',
      'Hartford','Trenton','Manhattan')              AS CITY,
  ELT(1 + (n MOD 5), 'NY','NJ','CT','MA','PA')       AS STATE,
  LPAD(10000 + (n MOD 89999), 5, '0')                AS ZIP,
  ELT(1 + (n MOD 2), 'M','F')                        AS CUST_GENDER,
  ELT(1 + (n MOD 3), 'M','S','W')                    AS CUST_MARITAL,
  'B'                                                AS CUST_TYPE
FROM seq
WHERE NOT EXISTS (
    SELECT 1 FROM NTV_CUSTOMER WHERE STREET = CONCAT(seq.n, ' Test St')
);

-- ── 2) Bulk home policies (one per seeded customer) ──────────
INSERT INTO NTV_HOME_POLICY
  (START_DATE, END_DATE, PREMIUM_AMOUNT, STATUS, CUSTOMER_ID)
SELECT
  DATE_SUB(CURDATE(), INTERVAL (CUSTOMER_ID MOD 365) DAY)        AS START_DATE,
  DATE_ADD(CURDATE(), INTERVAL (CUSTOMER_ID MOD 365 + 365) DAY)  AS END_DATE,
  500 + (CUSTOMER_ID MOD 4500)                                   AS PREMIUM_AMOUNT,
  IF(CUSTOMER_ID MOD 7 = 0, 'E', 'C')                            AS STATUS,
  CUSTOMER_ID
FROM NTV_CUSTOMER c
WHERE c.STREET LIKE '% Test St'
  AND NOT EXISTS (SELECT 1 FROM NTV_HOME_POLICY hp WHERE hp.CUSTOMER_ID = c.CUSTOMER_ID);

-- ── 3) Bulk auto policies (one per seeded customer) ──────────
INSERT INTO NTV_AUTO_POLICY
  (START_DATE, END_DATE, AUTO_PREMIUM, STATUS, CUSTOMER_ID)
SELECT
  DATE_SUB(CURDATE(), INTERVAL (CUSTOMER_ID MOD 365) DAY)        AS START_DATE,
  DATE_ADD(CURDATE(), INTERVAL (CUSTOMER_ID MOD 365 + 365) DAY)  AS END_DATE,
  600 + (CUSTOMER_ID MOD 3500)                                   AS AUTO_PREMIUM,
  IF(CUSTOMER_ID MOD 7 = 0, 'E', 'C')                            AS STATUS,
  CUSTOMER_ID
FROM NTV_CUSTOMER c
WHERE c.STREET LIKE '% Test St'
  AND NOT EXISTS (SELECT 1 FROM NTV_AUTO_POLICY ap WHERE ap.CUSTOMER_ID = c.CUSTOMER_ID);

-- ── 4) Home invoices (one per seeded home policy) ────────────
-- DUE_DATE = INVOICE_DATE + 30 days  (always strictly > INVOICE_DATE).
INSERT INTO NTV_HOME_INVOICE (INVOICE_DATE, DUE_DATE, PAYMENT_DUE, HOME_POLICY_ID)
SELECT
  DATE_SUB(CURDATE(), INTERVAL (hp.HOME_POLICY_ID MOD 180) DAY)    AS INVOICE_DATE,
  DATE_SUB(CURDATE(), INTERVAL (hp.HOME_POLICY_ID MOD 180) - 30 DAY) AS DUE_DATE,
  hp.PREMIUM_AMOUNT / 4                                            AS PAYMENT_DUE,
  hp.HOME_POLICY_ID
FROM NTV_HOME_POLICY hp
JOIN NTV_CUSTOMER c ON c.CUSTOMER_ID = hp.CUSTOMER_ID
WHERE c.STREET LIKE '% Test St'
  AND NOT EXISTS (SELECT 1 FROM NTV_HOME_INVOICE hi WHERE hi.HOME_POLICY_ID = hp.HOME_POLICY_ID);

-- ── 5) Home payments (one per seeded home invoice) ───────────
INSERT INTO NTV_HOME_PAYMENT (PAYMENT_DATE, PAYMENT_AMOUNT, PAYMENT_METHOD, INVOICE_ID)
SELECT
  DATE_SUB(CURDATE(), INTERVAL (hi.INVOICE_ID MOD 90) DAY)             AS PAYMENT_DATE,
  hi.PAYMENT_DUE                                                       AS PAYMENT_AMOUNT,
  ELT(1 + (hi.INVOICE_ID MOD 4), 'PayPal','Credit','Debit','Check')    AS PAYMENT_METHOD,
  hi.INVOICE_ID
FROM NTV_HOME_INVOICE hi
JOIN NTV_HOME_POLICY hp ON hp.HOME_POLICY_ID = hi.HOME_POLICY_ID
JOIN NTV_CUSTOMER c     ON c.CUSTOMER_ID    = hp.CUSTOMER_ID
WHERE c.STREET LIKE '% Test St'
  AND (hi.INVOICE_ID MOD 3) <> 0   -- leave 1/3 unpaid for outstanding-invoice query
  AND NOT EXISTS (SELECT 1 FROM NTV_HOME_PAYMENT p WHERE p.INVOICE_ID = hi.INVOICE_ID);

-- ── 6) Auto invoices (one per seeded auto policy) ────────────
INSERT INTO NTV_AUTO_INVOICE (INVOICE_DATE, DUE_DATE, PAYMENT_DUE, AUTO_POLICY_ID)
SELECT
  DATE_SUB(CURDATE(), INTERVAL (ap.AUTO_POLICY_ID MOD 180) DAY)        AS INVOICE_DATE,
  DATE_SUB(CURDATE(), INTERVAL (ap.AUTO_POLICY_ID MOD 180) - 30 DAY)   AS DUE_DATE,
  ap.AUTO_PREMIUM / 4                                                  AS PAYMENT_DUE,
  ap.AUTO_POLICY_ID
FROM NTV_AUTO_POLICY ap
JOIN NTV_CUSTOMER c ON c.CUSTOMER_ID = ap.CUSTOMER_ID
WHERE c.STREET LIKE '% Test St'
  AND NOT EXISTS (SELECT 1 FROM NTV_AUTO_INVOICE ai WHERE ai.AUTO_POLICY_ID = ap.AUTO_POLICY_ID);

-- ── 7) Auto payments (one per seeded auto invoice) ───────────
INSERT INTO NTV_AUTO_PAYMENT (PAYMENT_DATE, PAYMENT_AMOUNT, PAYMENT_METHOD, INVOICE_ID)
SELECT
  DATE_SUB(CURDATE(), INTERVAL (ai.INVOICE_ID MOD 90) DAY)             AS PAYMENT_DATE,
  ai.PAYMENT_DUE                                                       AS PAYMENT_AMOUNT,
  ELT(1 + (ai.INVOICE_ID MOD 4), 'PayPal','Credit','Debit','Check')    AS PAYMENT_METHOD,
  ai.INVOICE_ID
FROM NTV_AUTO_INVOICE ai
JOIN NTV_AUTO_POLICY ap ON ap.AUTO_POLICY_ID = ai.AUTO_POLICY_ID
JOIN NTV_CUSTOMER c     ON c.CUSTOMER_ID    = ap.CUSTOMER_ID
WHERE c.STREET LIKE '% Test St'
  AND (ai.INVOICE_ID MOD 3) <> 0
  AND NOT EXISTS (SELECT 1 FROM NTV_AUTO_PAYMENT p WHERE p.INVOICE_ID = ai.INVOICE_ID);

-- ── 8) Vehicles (one per seeded auto policy) ─────────────────
INSERT INTO NTV_VEHICLE (VEHICLE_VIN, VEHICLE_MAKE, VEHICLE_MODEL,
                         VEHICLE_YEAR, VEHICLE_STATUS, AUTO_POLICY_ID)
SELECT
  CONCAT('VIN', LPAD(ap.AUTO_POLICY_ID, 14, '0'))           AS VEHICLE_VIN,
  ELT(1 + (ap.AUTO_POLICY_ID MOD 5),
      'Toyota','Honda','Ford','BMW','Tesla')                AS VEHICLE_MAKE,
  ELT(1 + (ap.AUTO_POLICY_ID MOD 4),
      'Camry','Civic','F-150','Model 3')                    AS VEHICLE_MODEL,
  2010 + (ap.AUTO_POLICY_ID MOD 15)                         AS VEHICLE_YEAR,
  ELT(1 + (ap.AUTO_POLICY_ID MOD 3), 'L','F','O')           AS VEHICLE_STATUS,
  ap.AUTO_POLICY_ID
FROM NTV_AUTO_POLICY ap
JOIN NTV_CUSTOMER c ON c.CUSTOMER_ID = ap.CUSTOMER_ID
WHERE c.STREET LIKE '% Test St'
  AND NOT EXISTS (SELECT 1 FROM NTV_VEHICLE v WHERE v.AUTO_POLICY_ID = ap.AUTO_POLICY_ID);

-- ── 9) Drivers (one per seeded vehicle) ──────────────────────
INSERT INTO NTV_DRIVER (LICENSE_NUM, DRIVER_FNAME, DRIVER_LNAME, DRIVER_DOB, VEHICLE_ID)
SELECT
  CONCAT('LIC', LPAD(v.VEHICLE_ID, 12, '0'))                AS LICENSE_NUM,
  -- Driver pool sizes (43, 53) coprime with BOTH customer pools
  -- (50 FNAME, 47 LNAME). Sharing a modulus with either would
  -- collapse driver names inside same-customer-name clusters.
  ELT(1 + ((v.VEHICLE_ID * 11) MOD 43),
      'Liam','Olivia','Noah','Emma','Oliver','Charlotte','Elijah','Amelia',
      'James','Ava','William','Sophia','Benjamin','Isabella','Lucas','Mia',
      'Henry','Evelyn','Theodore','Harper','Jack','Luna','Levi','Camila',
      'Alexander','Gianna','Jackson','Elizabeth','Mateo','Eleanor','Daniel','Ella',
      'Michael','Abigail','Mason','Sofia','Sebastian','Avery','Ethan','Scarlett',
      'Logan','Emily','Owen')                                      AS DRIVER_FNAME,
  ELT(1 + ((v.VEHICLE_ID * 17) MOD 53),
      'Smith','Johnson','Williams','Brown','Jones','Garcia','Miller','Davis',
      'Rodriguez','Martinez','Hernandez','Lopez','Gonzalez','Wilson','Anderson','Thomas',
      'Taylor','Moore','Jackson','Martin','Lee','Perez','Thompson','White',
      'Harris','Sanchez','Clark','Ramirez','Lewis','Robinson','Walker','Young',
      'Allen','King','Wright','Scott','Torres','Nguyen','Hill','Flores',
      'Green','Adams','Nelson','Baker','Hall','Rivera','Campbell','Mitchell',
      'Carter','Roberts','Phillips','Evans','Turner')              AS DRIVER_LNAME,
  DATE_SUB(CURDATE(),
           INTERVAL (18*365 + (v.VEHICLE_ID MOD (45*365))) DAY) AS DRIVER_DOB,
  v.VEHICLE_ID
FROM NTV_VEHICLE v
WHERE v.VEHICLE_VIN LIKE 'VIN%'
  AND NOT EXISTS (SELECT 1 FROM NTV_DRIVER d WHERE d.VEHICLE_ID = v.VEHICLE_ID);

SELECT 'Bulk seed complete.' AS status,
       (SELECT COUNT(*) FROM NTV_CUSTOMER)     AS customers,
       (SELECT COUNT(*) FROM NTV_HOME_POLICY)  AS home_policies,
       (SELECT COUNT(*) FROM NTV_AUTO_POLICY)  AS auto_policies,
       (SELECT COUNT(*) FROM NTV_HOME_PAYMENT) AS home_payments,
       (SELECT COUNT(*) FROM NTV_AUTO_PAYMENT) AS auto_payments,
       (SELECT COUNT(*) FROM NTV_VEHICLE)      AS vehicles,
       (SELECT COUNT(*) FROM NTV_DRIVER)       AS drivers;

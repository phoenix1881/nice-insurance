-- ============================================================
-- NICE Insurance — Rename bulk-seeded customers to realistic names
-- Run AFTER seed_extra.sql to replace 'SeedF%/SeedL%' placeholders
-- with deterministic real-world names (and update related driver
-- names to match their owner pattern).
--
-- Idempotent: safe to re-run. Uses STREET LIKE '% Test St' to
-- identify bulk-seeded rows, since FNAME may already have been
-- replaced by a previous run.
-- ============================================================
USE nice_insurance;

-- ── Customers ────────────────────────────────────────────────
-- Pool sizes 50 and 47 are coprime, so unique (first,last) pairs
-- = 50*47 = 2350 across 5000 bulk customers (~2 customers per
-- unique full name). Using two equal moduli would collapse to
-- only 50 unique full names with ~100 duplicates each.
UPDATE NTV_CUSTOMER
SET
  CUSTOMER_FNAME = ELT(1 + ((CUSTOMER_ID * 7) MOD 50),
    'James','Mary','John','Patricia','Robert','Jennifer','Michael','Linda',
    'William','Elizabeth','David','Barbara','Richard','Susan','Joseph','Jessica',
    'Thomas','Sarah','Charles','Karen','Christopher','Nancy','Daniel','Lisa',
    'Matthew','Margaret','Anthony','Betty','Donald','Sandra','Mark','Ashley',
    'Paul','Kimberly','Steven','Emily','Andrew','Donna','Kenneth','Michelle',
    'George','Carol','Joshua','Amanda','Kevin','Melissa','Brian','Deborah',
    'Edward','Stephanie'),
  CUSTOMER_LNAME = ELT(1 + ((CUSTOMER_ID * 13) MOD 47),
    'Smith','Johnson','Williams','Brown','Jones','Garcia','Miller','Davis',
    'Rodriguez','Martinez','Hernandez','Lopez','Gonzalez','Wilson','Anderson','Thomas',
    'Taylor','Moore','Jackson','Martin','Lee','Perez','Thompson','White',
    'Harris','Sanchez','Clark','Ramirez','Lewis','Robinson','Walker','Young',
    'Allen','King','Wright','Scott','Torres','Nguyen','Hill','Flores',
    'Green','Adams','Nelson','Baker','Hall','Rivera','Campbell')
WHERE STREET LIKE '% Test St';

-- ── Drivers ──────────────────────────────────────────────────
-- Driver pool sizes (43, 53) are coprime with BOTH customer pools
-- (50 FNAME, 47 LNAME). Bulk DRIVER_ID and CUSTOMER_ID step in
-- lockstep, so any modulus that matches a customer-name modulus
-- would collapse driver names within that customer-name cluster.
UPDATE NTV_DRIVER
SET
  DRIVER_FNAME = ELT(1 + ((DRIVER_ID * 11) MOD 43),
    'Liam','Olivia','Noah','Emma','Oliver','Charlotte','Elijah','Amelia',
    'James','Ava','William','Sophia','Benjamin','Isabella','Lucas','Mia',
    'Henry','Evelyn','Theodore','Harper','Jack','Luna','Levi','Camila',
    'Alexander','Gianna','Jackson','Elizabeth','Mateo','Eleanor','Daniel','Ella',
    'Michael','Abigail','Mason','Sofia','Sebastian','Avery','Ethan','Scarlett',
    'Logan','Emily','Owen'),
  DRIVER_LNAME = ELT(1 + ((DRIVER_ID * 17) MOD 53),
    'Smith','Johnson','Williams','Brown','Jones','Garcia','Miller','Davis',
    'Rodriguez','Martinez','Hernandez','Lopez','Gonzalez','Wilson','Anderson','Thomas',
    'Taylor','Moore','Jackson','Martin','Lee','Perez','Thompson','White',
    'Harris','Sanchez','Clark','Ramirez','Lewis','Robinson','Walker','Young',
    'Allen','King','Wright','Scott','Torres','Nguyen','Hill','Flores',
    'Green','Adams','Nelson','Baker','Hall','Rivera','Campbell','Mitchell',
    'Carter','Roberts','Phillips','Evans','Turner')
WHERE LICENSE_NUM LIKE 'LIC%';

SELECT 'Rename complete.' AS status,
       (SELECT COUNT(*) FROM NTV_CUSTOMER WHERE STREET LIKE '% Test St') AS bulk_customers,
       (SELECT COUNT(*) FROM NTV_DRIVER WHERE LICENSE_NUM LIKE 'LIC%')   AS bulk_drivers;

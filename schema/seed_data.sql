-- ============================================================
-- NICE Insurance — Seed Data (MySQL 8.0)
-- CS-GY 6083B Spring 2026 | Team NTV
-- 15 rows per table = 150+ total records
-- ============================================================
USE nice_insurance;

-- ============================================================
-- NTV_CUSTOMER (15 rows)
-- Type: A=Auto only, H=Home only, B=Both
-- ============================================================
INSERT INTO NTV_CUSTOMER (CUSTOMER_FNAME,CUSTOMER_LNAME,STREET,CITY,STATE,ZIP,CUST_GENDER,CUST_MARITAL,CUST_TYPE) VALUES
('James',    'Martinez',  '14 Oak Ave',         'New York',     'NY', '10001', 'M', 'M', 'B'),
('Sarah',    'Johnson',   '88 Elm St',           'Los Angeles',  'CA', '90001', 'F', 'S', 'A'),
('Michael',  'Williams',  '200 Pine Rd',         'Chicago',      'IL', '60601', 'M', 'M', 'H'),
('Emily',    'Brown',     '55 Maple Dr',         'Houston',      'TX', '77001', 'F', 'W', 'B'),
('David',    'Jones',     '320 Cedar Ln',        'Phoenix',      'AZ', '85001', 'M', 'S', 'A'),
('Jessica',  'Garcia',   '99 Birch Blvd',       'Philadelphia', 'PA', '19101', 'F', 'M', 'H'),
('Robert',   'Miller',   '10 Walnut St',        'San Antonio',  'TX', '78201', 'M', 'M', 'B'),
('Ashley',   'Davis',    '77 Spruce Ave',       'San Diego',    'CA', '92101', 'F', 'S', 'A'),
('Daniel',   'Wilson',   '404 Ash Ct',          'Dallas',       'TX', '75201', 'M', 'W', 'B'),
('Amanda',   'Anderson', '601 Poplar Way',      'San Jose',     'CA', '95101', 'F', 'M', 'H'),
('Thomas',   'Taylor',   '18 Hickory Pl',       'Austin',       'TX', '78701', 'M', 'S', 'A'),
('Melissa',  'Thomas',   '23 Magnolia Blvd',    'Jacksonville', 'FL', '32099', 'F', 'M', 'B'),
('Kevin',    'Jackson',  '512 Sycamore St',     'Columbus',     'OH', '43085', 'M', 'S', 'A'),
('Rachel',   'White',    '789 Chestnut Ave',    'Charlotte',    'NC', '28201', 'F', 'M', 'H'),
('Brian',    'Harris',   '33 Dogwood Dr',       'Indianapolis', 'IN', '46201', 'M', 'W', 'B');

-- ============================================================
-- NTV_HOME_POLICY (15 rows — customers with type H or B)
-- Customers: 1(B),3(H),4(B),6(H),7(B),9(B),10(H),12(B),14(H),15(B)
-- ============================================================
INSERT INTO NTV_HOME_POLICY (START_DATE,END_DATE,PREMIUM_AMOUNT,STATUS,CUSTOMER_ID) VALUES
('2024-01-15','2025-01-15', 1200.00,'E', 1),
('2025-01-16','2026-01-16', 1250.00,'C', 1),
('2024-03-01','2025-03-01', 980.00, 'E', 3),
('2025-03-01','2026-03-01', 1050.00,'C', 3),
('2024-06-01','2025-06-01', 1400.00,'E', 4),
('2025-06-01','2026-06-01', 1450.00,'C', 4),
('2025-02-01','2026-02-01', 875.00, 'C', 6),
('2025-04-01','2026-04-01', 1100.00,'C', 7),
('2024-08-01','2025-08-01', 1600.00,'E', 9),
('2025-08-01','2026-08-01', 1650.00,'C', 9),
('2025-01-01','2026-01-01', 920.00, 'C',10),
('2025-03-15','2026-03-15', 1300.00,'C',12),
('2024-07-01','2025-07-01', 1100.00,'E',14),
('2025-07-01','2026-07-01', 1150.00,'C',14),
('2025-05-01','2026-05-01', 1380.00,'C',15);

-- ============================================================
-- NTV_AUTO_POLICY (15 rows — customers with type A or B)
-- Customers: 1(B),2(A),4(B),5(A),7(B),8(A),9(B),11(A),12(B),13(A),15(B)
-- ============================================================
INSERT INTO NTV_AUTO_POLICY (START_DATE,END_DATE,AUTO_PREMIUM,STATUS,CUSTOMER_ID) VALUES
('2024-02-01','2025-02-01', 800.00, 'E', 1),
('2025-02-01','2026-02-01', 850.00, 'C', 1),
('2024-05-01','2025-05-01', 720.00, 'E', 2),
('2025-05-01','2026-05-01', 750.00, 'C', 2),
('2025-01-01','2026-01-01', 900.00, 'C', 4),
('2024-09-01','2025-09-01', 680.00, 'E', 5),
('2025-09-01','2026-09-01', 700.00, 'C', 5),
('2025-03-01','2026-03-01', 820.00, 'C', 7),
('2025-02-15','2026-02-15', 760.00, 'C', 8),
('2024-11-01','2025-11-01', 940.00, 'E', 9),
('2025-11-01','2026-11-01', 980.00, 'C', 9),
('2025-04-01','2026-04-01', 650.00, 'C',11),
('2025-06-01','2026-06-01',1050.00, 'C',12),
('2025-01-15','2026-01-15', 710.00, 'C',13),
('2025-07-01','2026-07-01', 880.00, 'C',15);

-- ============================================================
-- NTV_HOME (15 rows)
-- ============================================================
INSERT INTO NTV_HOME (PURCHASE_DATE,PURCHASE_VALUE,HOME_AREA,HOME_TYPE,AUTO_FIRE_NOTIF,HOME_SECURITY_SYSTEM,SWIMMING_POOL,BASEMENT,HOME_POLICY_ID) VALUES
('2018-06-01', 450000.00, 2200.00,'S',1,1,'U',1, 1),
('2020-03-15', 320000.00, 1800.00,'C',1,0, NULL,0, 2),
('2015-09-20', 275000.00, 1600.00,'T',0,1, NULL,0, 3),
('2019-12-01', 510000.00, 2800.00,'S',1,1,'O',1, 4),
('2021-04-10', 195000.00, 1200.00,'C',1,0, NULL,0, 5),
('2017-07-22', 380000.00, 2100.00,'S',0,1, NULL,1, 6),
('2022-01-05', 420000.00, 2400.00,'M',1,1,'I',0, 7),
('2016-11-30', 260000.00, 1500.00,'T',0,0, NULL,0, 8),
('2019-08-14', 615000.00, 3200.00,'S',1,1,'M',1, 9),
('2023-02-28', 310000.00, 1750.00,'C',1,1, NULL,0,10),
('2020-10-17', 480000.00, 2600.00,'S',1,0,'U',1,11),
('2018-05-03', 355000.00, 2000.00,'S',0,1, NULL,0,12),
('2021-09-25', 290000.00, 1650.00,'T',1,0, NULL,1,13),
('2017-03-19', 525000.00, 2900.00,'S',1,1,'O',1,14),
('2022-07-11', 410000.00, 2300.00,'M',1,1, NULL,0,15);

-- ============================================================
-- NTV_HOME_INVOICE (15 rows)
-- ============================================================
INSERT INTO NTV_HOME_INVOICE (INVOICE_DATE,DUE_DATE,PAYMENT_DUE,HOME_POLICY_ID) VALUES
('2025-01-16','2025-02-16', 625.00, 2),
('2025-02-16','2025-03-16', 625.00, 2),
('2025-03-01','2025-04-01', 525.00, 4),
('2025-03-01','2025-04-01', 350.00, 5),
('2025-04-01','2025-05-01', 437.50, 6),
('2025-06-01','2025-07-01', 550.00, 8),
('2025-02-01','2025-03-01', 275.00, 7),
('2025-08-01','2025-09-01', 825.00,10),
('2025-09-01','2025-10-01', 825.00,10),
('2025-01-01','2025-02-01', 460.00,11),
('2025-03-15','2025-04-15', 650.00,12),
('2025-07-01','2025-08-01', 575.00,14),
('2025-05-01','2025-06-01', 690.00,15),
('2025-04-01','2025-05-01', 480.00, 9),
('2025-02-01','2025-03-01', 262.50, 3);

-- ============================================================
-- NTV_HOME_PAYMENT (15 rows)
-- ============================================================
INSERT INTO NTV_HOME_PAYMENT (PAYMENT_DATE,PAYMENT_AMOUNT,PAYMENT_METHOD,INVOICE_ID) VALUES
('2025-02-01', 625.00,'Credit',  1),
('2025-03-01', 625.00,'PayPal',  2),
('2025-03-20', 525.00,'Debit',   3),
('2025-03-25', 350.00,'Check',   4),
('2025-04-15', 437.50,'Credit',  5),
('2025-06-20', 550.00,'PayPal',  6),
('2025-02-15', 275.00,'Debit',   7),
('2025-08-20', 412.50,'Credit',  8),
('2025-08-25', 412.50,'Credit',  8),
('2025-09-15', 825.00,'PayPal',  9),
('2025-01-20', 460.00,'Check',  10),
('2025-04-01', 650.00,'Credit', 11),
('2025-07-20', 575.00,'Debit',  12),
('2025-05-15', 690.00,'PayPal', 13),
('2025-02-10', 262.50,'Check',  15);

-- ============================================================
-- NTV_AUTO_INVOICE (15 rows)
-- ============================================================
INSERT INTO NTV_AUTO_INVOICE (INVOICE_DATE,DUE_DATE,PAYMENT_DUE,AUTO_POLICY_ID) VALUES
('2025-02-01','2025-03-01', 425.00, 2),
('2025-03-01','2025-04-01', 425.00, 2),
('2025-05-01','2025-06-01', 375.00, 4),
('2025-01-01','2025-02-01', 450.00, 5),
('2025-02-01','2025-03-01', 450.00, 5),
('2025-09-01','2025-10-01', 350.00, 7),
('2025-03-01','2025-04-01', 410.00, 8),
('2025-03-01','2025-04-01', 380.00, 9),
('2025-11-01','2025-12-01', 490.00,11),
('2025-12-01','2026-01-01', 490.00,11),
('2025-04-01','2025-05-01', 325.00,12),
('2025-06-01','2025-07-01', 525.00,13),
('2025-01-15','2025-02-15', 355.00,14),
('2025-07-01','2025-08-01', 440.00,15),
('2025-08-01','2025-09-01', 440.00,15);

-- ============================================================
-- NTV_AUTO_PAYMENT (15 rows)
-- ============================================================
INSERT INTO NTV_AUTO_PAYMENT (PAYMENT_DATE,PAYMENT_AMOUNT,PAYMENT_METHOD,INVOICE_ID) VALUES
('2025-02-20', 425.00,'Credit',  1),
('2025-03-20', 425.00,'PayPal',  2),
('2025-05-20', 375.00,'Debit',   3),
('2025-01-20', 450.00,'Check',   4),
('2025-02-20', 450.00,'Credit',  5),
('2025-09-20', 350.00,'PayPal',  6),
('2025-03-20', 410.00,'Debit',   7),
('2025-03-20', 380.00,'Check',   8),
('2025-11-20', 245.00,'Credit',  9),
('2025-11-25', 245.00,'Credit',  9),
('2025-12-20', 490.00,'PayPal', 10),
('2025-04-20', 325.00,'Debit',  11),
('2025-06-20', 525.00,'Check',  12),
('2025-01-25', 355.00,'Credit', 13),
('2025-07-20', 440.00,'PayPal', 14);

-- ============================================================
-- NTV_VEHICLE (15 rows)
-- ============================================================
INSERT INTO NTV_VEHICLE (VEHICLE_VIN,VEHICLE_MAKE,VEHICLE_MODEL,VEHICLE_YEAR,VEHICLE_STATUS,AUTO_POLICY_ID) VALUES
('1HGBH41JXMN109186','Honda',      'Civic',    2021,'O', 2),
('2T1BURHE0JC034829','Toyota',     'Corolla',  2020,'F', 4),
('3VWFE21C04M000001','Volkswagen', 'Jetta',    2019,'L', 5),
('1G1ZD5ST8JF100001','Chevrolet',  'Malibu',   2018,'O', 7),
('1FADP3F22JL200001','Ford',       'Focus',    2018,'F', 8),
('2HGFC2F52KH300001','Honda',      'Accord',   2019,'O', 9),
('JN1AZ4EH2FM400001','Nissan',     'Altima',   2020,'F',11),
('WBA3A5G50FNS00001','BMW',        '328i',     2015,'L',12),
('1VWBH7A35DC500001','Volkswagen', 'Passat',   2013,'O',13),
('1G1ZC5E02AF600001','Chevrolet',  'Cruze',    2010,'F',14),
('3GNAXNEV8JS700001','Chevrolet',  'Equinox',  2018,'O',15),
('5TDYK3DC5ES800001','Toyota',     'Sienna',   2014,'F', 2),
('1FTFW1EF0EKD00001','Ford',       'F-150',    2022,'O', 4),
('19XFC2F59GE900001','Honda',      'Civic',    2016,'L', 7),
('1N4AL3AP7JC100001','Nissan',     'Altima',   2018,'F', 9);

-- ============================================================
-- NTV_DRIVER (15 rows)
-- ============================================================
INSERT INTO NTV_DRIVER (LICENSE_NUM,DRIVER_FNAME,DRIVER_LNAME,DRIVER_DOB,VEHICLE_ID) VALUES
('NY1234567',  'James',    'Martinez',  '1985-04-12', 1),
('CA9876543',  'Sarah',    'Johnson',   '1990-07-23', 2),
('IL5551234',  'Michael',  'Williams',  '1978-11-05', 3),
('TX4449876',  'Emily',    'Brown',     '1995-02-18', 4),
('AZ3337777',  'David',    'Jones',     '1983-09-30', 5),
('PA2225555',  'Jessica',  'Garcia',    '1992-06-14', 6),
('TX1112222',  'Robert',   'Miller',    '1975-12-25', 7),
('CA6664444',  'Ashley',   'Davis',     '1998-03-07', 8),
('TX8883333',  'Daniel',   'Wilson',    '1980-08-19', 9),
('CA7771111',  'Amanda',   'Anderson',  '1987-05-02',10),
('TX9990000',  'Thomas',   'Taylor',    '1993-10-16',11),
('FL1230000',  'Melissa',  'Thomas',    '1982-01-28',12),
('OH4560000',  'Kevin',    'Jackson',   '1996-07-11',13),
('NC7890000',  'Rachel',   'White',     '1989-04-24',14),
('IN0120000',  'Brian',    'Harris',    '1976-09-03',15);

-- ============================================================
-- NTV_USERS — 10 employees + 10 customers
-- All employee passwords : Employee123!
-- All customer passwords  : Customer123!
-- Hashes: bcrypt rounds=12
-- ============================================================
INSERT INTO NTV_USERS (EMAIL, PASSWORD_HASH, ROLE, CUSTOMER_ID) VALUES
('emp1@nice.com',  '$2b$12$NxM/lj2XZ/vBsdKaOFTUKOSgIpEM/xw8HM1jleMw0D47RdqmZGEXG', 'employee', NULL),
('emp2@nice.com',  '$2b$12$oiHU5McBNwJPjCnyqx.UNuZoIQd1oiFjG3UTAlPz6vKPMQA.4rvga', 'employee', NULL),
('emp3@nice.com',  '$2b$12$BcgQ3iG8rUpTIaB5SkzbFOFQC84hv.7JyxRGIn1XgTjuXB0.p70e6', 'employee', NULL),
('emp4@nice.com',  '$2b$12$4327xFrr/pT4yuOZfxJh8ur6ftupFzmvgtb5lnlr3gJXwq9ybAk02', 'employee', NULL),
('emp5@nice.com',  '$2b$12$P/B3g8ij9rIhayL124DbRufTBcRCcJxF5ZkRq4XhQhZhTDG1GWKrO', 'employee', NULL),
('emp6@nice.com',  '$2b$12$z1BJ0V7MPdUjVyIu/6xL/e1RJOY77mhSwlQs1taLqLNhSvysYg2kK', 'employee', NULL),
('emp7@nice.com',  '$2b$12$IQAnmTpmr/YGSNOAomQefOXEoXiJ7fR7./QERptZ26x3fU/A9ZfxO', 'employee', NULL),
('emp8@nice.com',  '$2b$12$8m27tiD/nNK4gesmKWGtk.1qibcVOi7HPrgjMb5TG.CHO3fkdER2.', 'employee', NULL),
('emp9@nice.com',  '$2b$12$WEjouktfHpT1eLU5K3.Ar.7hbQcb9nbdn5wItgJLBs5FHA9Rtnvpu', 'employee', NULL),
('emp10@nice.com', '$2b$12$qaLTLdbR5lZVul6TnlINy.hh35QElf8izAkPERz7KBrlCQ6gPgcQq', 'employee', NULL),
('cust1@nice.com',  '$2b$12$n9bv6BKizOmWQjjS.mt6kebUVxQVfVAaicIZGc4Jye2MpXHAvJO8q', 'customer', 1),
('cust2@nice.com',  '$2b$12$QF1qF/1HWxNztOT2LE7toOkD6kGMk6sRSi.BbevuSS5KSYgnQFi02', 'customer', 2),
('cust3@nice.com',  '$2b$12$uyjv4nWENtA8/fZIowxhWex7cCqLnyqSKPQth5fIdncSJJMiQxYu.', 'customer', 3),
('cust4@nice.com',  '$2b$12$ghYH.3YIiOQZICuFcXUNzuLgxdNcD.xgLJeyg6khWrmWNAhEeaGda', 'customer', 4),
('cust5@nice.com',  '$2b$12$h4F5tlhrZ9z.a2OLy9WSAuX0fJhbyLv2Eo801TgsKyqQca0YCMIr2', 'customer', 5),
('cust6@nice.com',  '$2b$12$BWfSfAJI48mCxXp9LS0z2uIJOVubqDt1scJDS3UNPU1mmRVsZAuDe', 'customer', 6),
('cust7@nice.com',  '$2b$12$se0oZL/aFdSyXeAv9UDsXuMCA1XHYpfwh3kpGI4JObun/OFwk84P6', 'customer', 7),
('cust8@nice.com',  '$2b$12$2M4Qro5W4TupxbE2AYsUSeNtS4q3NH2yTsU7PHm.0Aajt6/pC4eVy', 'customer', 8),
('cust9@nice.com',  '$2b$12$IuJaajZNsom0UjxYWg.fjuzldzzLDVW8JL2DSqbtRg1jCVaZJuMfi', 'customer', 9),
('cust10@nice.com', '$2b$12$c3QWYnwcIKaZ.2wWLSky4./7P1C6sTYeTsMvp3zuL4vZiPxldVCpi', 'customer', 10);

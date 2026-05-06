"""
seed_fresh.py — Populate NICE Insurance with a clean, complete dataset.
Rules:
  - Every customer has ≥1 policy (current or expired)
  - Every auto policy has ≥1 vehicle with a driver
  - Every home policy has ≥1 property
  - Mix of current ('C') and expired ('E') and a couple pending ('P')
"""
import bcrypt
from datetime import date
from app import create_app
from db import get_db
from routes.policies import _generate_invoices

app = create_app()

CUSTOMERS = [
    # (fname, lname, street, city, state, zip, gender, marital, ctype, email, pw)
    ("James",   "Anderson", "142 Oak St",      "New York",     "NY","10001","M","M","A", "james.anderson@email.com",  "customer1"),
    ("Sarah",   "Thompson", "89 Maple Ave",     "Los Angeles",  "CA","90001","F","S","H", "sarah.thompson@email.com",  "customer1"),
    ("Michael", "Davis",    "317 Pine Rd",      "Chicago",      "IL","60601","M","M","B", "michael.davis@email.com",   "customer1"),
    ("Emily",   "Wilson",   "55 Cedar Lane",    "Houston",      "TX","77001","F","M","A", "emily.wilson@email.com",    "customer1"),
    ("Robert",  "Martinez", "204 Birch Blvd",   "Phoenix",      "AZ","85001","M","S","H", "robert.martinez@email.com", "customer1"),
    ("Jessica", "Taylor",   "671 Elm Street",   "Philadelphia", "PA","19101","F","W","B", "jessica.taylor@email.com",  "customer1"),
    ("William", "Brown",    "38 Walnut Drive",  "San Antonio",  "TX","78201","M","M","A", "william.brown@email.com",   "customer1"),
    ("Amanda",  "Garcia",   "512 Spruce Ct",    "San Diego",    "CA","92101","F","S","H", "amanda.garcia@email.com",   "customer1"),
    ("Daniel",  "Miller",   "101 Aspen Way",    "Dallas",       "TX","75201","M","M","B", "daniel.miller@email.com",   "customer1"),
    ("Laura",   "Jones",    "29 Willow Path",   "San Jose",     "CA","95101","F","M","A", "laura.jones@email.com",     "customer1"),
    ("Kevin",   "White",    "780 Sycamore St",  "Austin",       "TX","73301","M","S","H", "kevin.white@email.com",     "customer1"),
    ("Rachel",  "Harris",   "445 Magnolia Rd",  "Jacksonville", "FL","32201","F","M","B", "rachel.harris@email.com",   "customer1"),
    ("Steven",  "Clark",    "198 Hickory Ave",  "Fort Worth",   "TX","76101","M","M","A", "steven.clark@email.com",    "customer1"),
    ("Megan",   "Lewis",    "63 Poplar Blvd",   "Columbus",     "OH","43201","F","S","H", "megan.lewis@email.com",     "customer1"),
    ("Brian",   "Robinson", "825 Chestnut Dr",  "Charlotte",    "NC","28201","M","W","B", "brian.robinson@email.com",  "customer1"),
]

# Auto policies data: (cid_idx, start, end, premium, status, vehicles)
# vehicles: list of (vin, make, model, year, vstatus, lic, fname, lname, dob)
AUTO_POLICIES = [
    (0, "2022-01-01","2022-12-31",1400,"E", [
        ("1HGCM82633A004501","Toyota","Camry",2019,"O","NY1001001","James","Anderson","1982-04-15"),
    ]),
    (0, "2024-01-01","2024-12-31",1550,"C", [
        ("2T1BURHE0JC004502","Toyota","Corolla",2022,"F","NY1001002","James","Anderson","1982-04-15"),
    ]),
    (2, "2021-06-01","2022-05-31",1800,"E", [
        ("3VWFE21C04M004503","Honda","Accord",2018,"O","IL1003001","Michael","Davis","1975-09-22"),
        ("JN1AZ4EH2FM004504","Honda","CRV",   2020,"F","IL1003002","Susan","Davis",  "1977-03-10"),
    ]),
    (2, "2024-03-01","2025-02-28",2100,"C", [
        ("1C4RJFAG3EC004505","Jeep","Wrangler",2023,"F","IL1003003","Michael","Davis","1975-09-22"),
    ]),
    (3, "2023-01-01","2023-12-31",1650,"E", [
        ("5TDYK3DC0FS004506","Ford","Escape",  2021,"L","TX1004001","Emily","Wilson","1990-07-30"),
    ]),
    (3, "2025-01-01","2025-12-31",1750,"C", [
        ("9BWZZZ377VT004507","Ford","F-150",   2023,"O","TX1004002","Emily","Wilson","1990-07-30"),
    ]),
    (5, "2022-05-01","2023-04-30",1900,"E", [
        ("1FTFW1ET5EFA04508","BMW","3 Series", 2020,"L","PA1006001","Jessica","Taylor","1985-12-05"),
    ]),
    (5, "2024-05-01","2025-04-30",2200,"C", [
        ("2HGFG3B50DH004509","BMW","5 Series", 2022,"F","PA1006002","Jessica","Taylor","1985-12-05"),
    ]),
    (6, "2023-07-01","2024-06-30",1500,"E", [
        ("3GNKBCRSXAS004510","Chevrolet","Malibu",2021,"O","TX1007001","William","Brown","1978-02-19"),
    ]),
    (6, "2025-07-01","2026-06-30",1600,"C", [
        ("5NPE24AF3FH004511","Chevrolet","Equinox",2024,"F","TX1007002","William","Brown","1978-02-19"),
    ]),
    (8, "2022-09-01","2023-08-31",1700,"E", [
        ("1G1ZD5ST8JF004512","Nissan","Altima",2019,"O","TX1009001","Daniel","Miller","1980-06-12"),
    ]),
    (8, "2024-09-01","2025-08-31",1850,"C", [
        ("2B3KA43R76H004513","Nissan","Rogue",  2023,"L","TX1009002","Daniel","Miller","1980-06-12"),
    ]),
    (9, "2023-01-01","2023-12-31",1350,"E", [
        ("1ZVBP8AM8D5004514","Subaru","Outback",2020,"O","CA1010001","Laura","Jones","1992-11-28"),
    ]),
    (9, "2025-01-01","2025-12-31",1450,"C", [
        ("3C6JR6DT7EG004515","Subaru","Forester",2024,"F","CA1010002","Laura","Jones","1992-11-28"),
    ]),
    (11, "2021-01-01","2021-12-31",2000,"E", [
        ("1FMJK1HT8HEA04516","Mercedes","C-Class",2019,"L","FL1012001","Rachel","Harris","1987-08-14"),
        ("2GCEK13T771004517","Mercedes","E-Class",2021,"F","FL1012002","Tom","Harris",  "1984-05-30"),
    ]),
    (11, "2024-01-01","2024-12-31",2300,"C", [
        ("3D7KA28C46G004518","Audi","A4",        2023,"L","FL1012003","Rachel","Harris","1987-08-14"),
    ]),
    (12, "2023-04-01","2024-03-31",1450,"E", [
        ("1C3CDFBB4DD004519","Hyundai","Sonata",2020,"O","TX1013001","Steven","Clark","1976-01-07"),
    ]),
    (12, "2025-04-01","2026-03-31",1550,"C", [
        ("2C3CDXBG8CH004520","Hyundai","Tucson",2024,"F","TX1013002","Steven","Clark","1976-01-07"),
    ]),
    (14, "2022-01-01","2022-12-31",1950,"E", [
        ("1FA6P8TH0J5004521","Dodge","Charger",2021,"L","NC1015001","Brian","Robinson","1971-10-03"),
    ]),
    (14, "2024-06-01","2025-05-31",2050,"C", [
        ("2FMPK4J91JBB04522","Dodge","Durango",2024,"O","NC1015002","Brian","Robinson","1971-10-03"),
    ]),
    # Pending policies (new customers applied, awaiting employee activation)
    (6, "2026-06-01","2027-05-31",0,"P", [
        ("4T1BF3EK8AU004523","Toyota","Prius",2025,"F","TX1007003","William","Brown","1978-02-19"),
    ]),
]

# Home policies: (cid_idx, start, end, premium, status, properties)
# properties: (purchase_date, purchase_value, home_area, home_type, pool, auto_fire, security, basement)
HOME_POLICIES = [
    (1, "2020-01-01","2020-12-31", 900,"E", [
        ("2015-06-15",285000,1800,"S",None,0,1,0),
    ]),
    (1, "2023-01-01","2023-12-31",1050,"E", [
        ("2015-06-15",285000,1800,"S",None,0,1,0),
    ]),
    (1, "2025-01-01","2025-12-31",1150,"C", [
        ("2015-06-15",285000,1800,"S",None,0,1,0),
    ]),
    (2, "2019-05-01","2020-04-30", 950,"E", [
        ("2012-03-20",320000,2200,"M",None,1,0,1),
        ("2018-11-10",195000,1400,"C",None,0,0,0),
    ]),
    (2, "2022-05-01","2023-04-30",1100,"E", [
        ("2012-03-20",320000,2200,"M",None,1,0,1),
    ]),
    (2, "2025-05-01","2026-04-30",1200,"C", [
        ("2012-03-20",320000,2200,"M",None,1,0,1),
    ]),
    (4, "2021-08-01","2022-07-31", 850,"E", [
        ("2010-09-05",210000,1600,"S",None,0,0,0),
    ]),
    (4, "2024-08-01","2025-07-31",1000,"C", [
        ("2010-09-05",210000,1600,"S",None,0,0,0),
    ]),
    (5, "2020-03-01","2021-02-28",1300,"E", [
        ("2008-07-14",410000,2800,"T","U",1,1,1),
    ]),
    (5, "2023-03-01","2024-02-29",1450,"E", [
        ("2008-07-14",410000,2800,"T","U",1,1,1),
    ]),
    (5, "2025-03-01","2026-02-28",1600,"C", [
        ("2008-07-14",410000,2800,"T","U",1,1,1),
        ("2019-04-22",175000,1100,"C",None,0,1,0),
    ]),
    (7, "2022-10-01","2023-09-30", 780,"E", [
        ("2016-12-01",165000,1050,"C",None,0,0,0),
    ]),
    (7, "2025-10-01","2026-09-30", 900,"C", [
        ("2016-12-01",165000,1050,"C",None,0,0,0),
    ]),
    (8, "2021-02-01","2022-01-31",1100,"E", [
        ("2011-05-18",340000,2400,"S","O",1,1,0),
    ]),
    (8, "2024-02-01","2025-01-31",1250,"C", [
        ("2011-05-18",340000,2400,"S","O",1,1,0),
    ]),
    (10, "2020-07-01","2021-06-30", 820,"E", [
        ("2009-02-28",225000,1700,"M",None,0,0,1),
    ]),
    (10, "2023-07-01","2024-06-30", 950,"E", [
        ("2009-02-28",225000,1700,"M",None,0,0,1),
    ]),
    (10, "2025-07-01","2026-06-30",1050,"C", [
        ("2009-02-28",225000,1700,"M",None,0,0,1),
    ]),
    (11, "2019-11-01","2020-10-31",1800,"E", [
        ("2005-08-12",520000,3200,"S","I",1,1,1),
    ]),
    (11, "2022-11-01","2023-10-31",2000,"E", [
        ("2005-08-12",520000,3200,"S","I",1,1,1),
    ]),
    (11, "2025-11-01","2026-10-31",2200,"C", [
        ("2005-08-12",520000,3200,"S","I",1,1,1),
    ]),
    (13, "2023-09-01","2024-08-31", 870,"E", [
        ("2014-06-30",195000,1350,"T",None,0,1,0),
    ]),
    (13, "2025-09-01","2026-08-31", 980,"C", [
        ("2014-06-30",195000,1350,"T",None,0,1,0),
    ]),
    (14, "2020-04-01","2021-03-31",1400,"E", [
        ("2007-10-17",375000,2600,"S","M",1,1,1),
    ]),
    (14, "2023-04-01","2024-03-31",1550,"E", [
        ("2007-10-17",375000,2600,"S","M",1,1,1),
    ]),
    (14, "2025-04-01","2026-03-31",1700,"C", [
        ("2007-10-17",375000,2600,"S","M",1,1,1),
        ("2020-01-15",145000, 900,"C",None,0,0,0),
    ]),
    # Pending home policy
    (4, "2026-07-01","2027-06-30",   0,"P", [
        ("2024-03-10",480000,2900,"S",None,1,1,1),
    ]),
]

# Sample payments (invoice_id offset not needed — we'll pull actual IDs after insert)
PAYMENT_METHODS = ["Credit","Debit","Check","PayPal"]

with app.app_context():
    from db import get_db, query
    conn = get_db()
    cur  = conn.cursor()
    import bcrypt, random
    random.seed(42)

    print("Inserting customers...")
    cust_ids = []
    for fn,ln,st,ci,sta,zp,gn,ma,ct,em,pw in CUSTOMERS:
        cur.execute(
            "INSERT INTO NTV_CUSTOMER (CUSTOMER_FNAME,CUSTOMER_LNAME,STREET,CITY,STATE,ZIP,"
            "CUST_GENDER,CUST_MARITAL,CUST_TYPE) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            (fn,ln,st,ci,sta,zp,gn,ma,ct)
        )
        cid = cur.lastrowid
        cust_ids.append(cid)
        # Create login account
        pw_hash = bcrypt.hashpw(pw.encode(), bcrypt.gensalt(rounds=12)).decode()
        cur.execute(
            "INSERT INTO NTV_USERS (EMAIL,PASSWORD_HASH,ROLE,CUSTOMER_ID) VALUES (%s,%s,'customer',%s)",
            (em, pw_hash, cid)
        )
        print(f"  Customer #{cid}: {fn} {ln} ({ct}) — {em}")

    conn.commit()

    print("\nInserting auto policies + vehicles + drivers...")
    for (cidx, sd, ed, prem, stat, vehs) in AUTO_POLICIES:
        cid = cust_ids[cidx]
        cur.execute(
            "INSERT INTO NTV_AUTO_POLICY (START_DATE,END_DATE,AUTO_PREMIUM,STATUS,CUSTOMER_ID) VALUES (%s,%s,%s,%s,%s)",
            (sd, ed, prem, stat, cid)
        )
        ap_id = cur.lastrowid
        for (vin,make,model,year,vstatus,lic,dfn,dln,dob) in vehs:
            cur.execute(
                "INSERT INTO NTV_VEHICLE (VEHICLE_VIN,VEHICLE_MAKE,VEHICLE_MODEL,VEHICLE_YEAR,VEHICLE_STATUS,AUTO_POLICY_ID)"
                " VALUES (%s,%s,%s,%s,%s,%s)",
                (vin,make,model,year,vstatus,ap_id)
            )
            vid = cur.lastrowid
            cur.execute(
                "INSERT INTO NTV_DRIVER (LICENSE_NUM,DRIVER_FNAME,DRIVER_LNAME,DRIVER_DOB,VEHICLE_ID) VALUES (%s,%s,%s,%s,%s)",
                (lic,dfn,dln,dob,vid)
            )
        if stat == 'C' and prem > 0:
            from datetime import date as d
            _generate_invoices(cur,'A',ap_id,float(prem),d.fromisoformat(sd),d.fromisoformat(ed))
        print(f"  Auto policy #{ap_id} → customer #{cid} ({stat}) {len(vehs)} vehicle(s)")

    conn.commit()

    print("\nInserting home policies + properties...")
    for (cidx, sd, ed, prem, stat, props) in HOME_POLICIES:
        cid = cust_ids[cidx]
        cur.execute(
            "INSERT INTO NTV_HOME_POLICY (START_DATE,END_DATE,PREMIUM_AMOUNT,STATUS,CUSTOMER_ID) VALUES (%s,%s,%s,%s,%s)",
            (sd, ed, prem, stat, cid)
        )
        hp_id = cur.lastrowid
        for (pd,pv,ha,ht,pool,af,ss,bsmt) in props:
            cur.execute(
                "INSERT INTO NTV_HOME (PURCHASE_DATE,PURCHASE_VALUE,HOME_AREA,HOME_TYPE,"
                "AUTO_FIRE_NOTIF,HOME_SECURITY_SYSTEM,SWIMMING_POOL,BASEMENT,HOME_POLICY_ID)"
                " VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                (pd,pv,ha,ht,af,ss,pool,bsmt,hp_id)
            )
        if stat == 'C' and prem > 0:
            from datetime import date as d
            _generate_invoices(cur,'H',hp_id,float(prem),d.fromisoformat(sd),d.fromisoformat(ed))
        print(f"  Home policy #{hp_id} → customer #{cid} ({stat}) {len(props)} propert(y/ies)")

    conn.commit()

    # Add a handful of payments to make the dashboard interesting
    print("\nAdding sample payments...")
    auto_invoices = query("SELECT INVOICE_ID, PAYMENT_DUE FROM NTV_AUTO_INVOICE LIMIT 30")
    home_invoices = query("SELECT INVOICE_ID, PAYMENT_DUE FROM NTV_HOME_INVOICE LIMIT 30")
    methods = PAYMENT_METHODS

    for i, inv in enumerate(auto_invoices[:20]):
        pm = methods[i % len(methods)]
        cur.execute(
            "INSERT INTO NTV_AUTO_PAYMENT (INVOICE_ID,PAYMENT_DATE,PAYMENT_AMOUNT,PAYMENT_METHOD) VALUES (%s,%s,%s,%s)",
            (inv['INVOICE_ID'], "2025-01-15", float(inv['PAYMENT_DUE']), pm)
        )
    for i, inv in enumerate(home_invoices[:20]):
        pm = methods[i % len(methods)]
        cur.execute(
            "INSERT INTO NTV_HOME_PAYMENT (INVOICE_ID,PAYMENT_DATE,PAYMENT_AMOUNT,PAYMENT_METHOD) VALUES (%s,%s,%s,%s)",
            (inv['INVOICE_ID'], "2025-01-15", float(inv['PAYMENT_DUE']), pm)
        )
    conn.commit()

    cur.close()
    print("\n✓ Fresh seed complete!")
    # Verification
    r = query("SELECT COUNT(*) n FROM NTV_CUSTOMER", one=True)
    print(f"  Customers: {r['n']}")
    r = query("SELECT COUNT(*) n FROM NTV_AUTO_POLICY", one=True)
    print(f"  Auto policies: {r['n']}")
    r = query("SELECT COUNT(*) n FROM NTV_HOME_POLICY", one=True)
    print(f"  Home policies: {r['n']}")
    r = query("SELECT COUNT(*) n FROM NTV_VEHICLE", one=True)
    print(f"  Vehicles: {r['n']}")
    r = query("SELECT COUNT(*) n FROM NTV_HOME", one=True)
    print(f"  Properties: {r['n']}")
    r = query("SELECT COUNT(*) n FROM NTV_AUTO_INVOICE", one=True)
    print(f"  Auto invoices: {r['n']}")
    r = query("SELECT COUNT(*) n FROM NTV_HOME_INVOICE", one=True)
    print(f"  Home invoices: {r['n']}")

    # Verify no orphans
    x = query("SELECT COUNT(*) n FROM NTV_AUTO_POLICY ap WHERE NOT EXISTS (SELECT 1 FROM NTV_VEHICLE WHERE AUTO_POLICY_ID=ap.AUTO_POLICY_ID)", one=True)
    print(f"  Auto policies with NO vehicles: {x['n']} ← should be 0 (excluding Pending)")
    y = query("SELECT COUNT(*) n FROM NTV_HOME_POLICY hp WHERE NOT EXISTS (SELECT 1 FROM NTV_HOME WHERE HOME_POLICY_ID=hp.HOME_POLICY_ID)", one=True)
    print(f"  Home policies with NO homes: {y['n']} ← should be 0")
    z = query("SELECT COUNT(*) n FROM NTV_CUSTOMER c WHERE NOT EXISTS (SELECT 1 FROM NTV_AUTO_POLICY WHERE CUSTOMER_ID=c.CUSTOMER_ID) AND NOT EXISTS (SELECT 1 FROM NTV_HOME_POLICY WHERE CUSTOMER_ID=c.CUSTOMER_ID)", one=True)
    print(f"  Customers with NO policies: {z['n']} ← should be 0")

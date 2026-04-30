# NICE Insurance — Project Part II Context

## Course
CS-GY 6083B — Principles of Database Systems, Spring 2026  
Team: Tejdeep Chippa (tc4263), Vivek Reddy Devireddy (vd2438), Nikita Gupta (ng3230)

---

## What This Project Is

A full-stack web application for **National Insurance Care Excellence (NICE)** — an insurance company offering Auto and Home insurance. Built on the relational database schema designed in Part I, now wrapped in a Flask web app with a MySQL backend.

---

## Tech Stack

| Layer | Choice |
|---|---|
| Backend | Python 3 + Flask |
| Database | MySQL 8.0+ |
| ORM/Driver | mysql-connector-python (raw parameterized queries — no ORM) |
| Auth | Flask-Login + bcrypt (passwords never stored in plaintext) |
| CSRF | Flask-WTF (every POST/PUT/DELETE is CSRF-protected) |
| Frontend | Jinja2 templates + Bootstrap 5 + vanilla JS |
| Sessions | Flask server-side sessions (secret key from env var) |

---

## Project Directory Structure

```
Project/
├── CONTEXT.md                  ← this file
├── app.py                      ← Flask app factory, registers all blueprints
├── config.py                   ← DB config, secret key, session settings
├── requirements.txt
├── schema/
│   ├── ddl_mysql.sql           ← Oracle DDL converted to MySQL 8.0
│   └── seed_data.sql           ← 144+ sample rows, all FK/CHECK compliant
├── routes/
│   ├── auth.py                 ← /register  /login  /logout
│   ├── customers.py            ← /customers  CRUD
│   ├── policies.py             ← /home-policies  /auto-policies  CRUD
│   ├── vehicles.py             ← /vehicles  /drivers  CRUD
│   ├── invoices.py             ← /invoices  view only
│   ├── payments.py             ← /payments  create + view
│   └── analytics.py            ← /analytics  6 business SQL queries
├── templates/
│   ├── base.html               ← navbar, flash messages, Bootstrap 5 CDN
│   ├── index.html              ← landing page
│   ├── auth/
│   │   ├── login.html
│   │   └── register.html
│   ├── dashboard/
│   │   ├── employee.html       ← full stats overview
│   │   └── customer.html       ← own policies/invoices/payments
│   ├── customers/
│   │   ├── list.html
│   │   ├── detail.html
│   │   └── form.html           ← shared create/edit form
│   ├── policies/
│   │   ├── home_list.html
│   │   ├── home_form.html
│   │   ├── auto_list.html
│   │   └── auto_form.html
│   ├── vehicles/
│   │   ├── list.html
│   │   └── form.html
│   ├── drivers/
│   │   ├── list.html
│   │   └── form.html
│   ├── invoices/
│   │   └── list.html
│   └── payments/
│       ├── list.html
│       └── form.html
└── static/
    ├── css/
    │   └── main.css
    └── js/
        └── main.js
```

---

## Database Schema (10 tables + 1 auth table)

### Original 10 tables (from Part I):
1. **NTV_CUSTOMER** — supertype; discriminator CUST_TYPE (A/H/B)
2. **NTV_HOME_POLICY** — subtype; FK → NTV_CUSTOMER
3. **NTV_AUTO_POLICY** — subtype; FK → NTV_CUSTOMER
4. **NTV_HOME** — insured home; FK → NTV_HOME_POLICY
5. **NTV_HOME_INVOICE** — invoice per home policy; FK → NTV_HOME_POLICY
6. **NTV_HOME_PAYMENT** — payment per home invoice; FK → NTV_HOME_INVOICE
7. **NTV_AUTO_INVOICE** — invoice per auto policy; FK → NTV_AUTO_POLICY
8. **NTV_AUTO_PAYMENT** — payment per auto invoice; FK → NTV_AUTO_INVOICE
9. **NTV_VEHICLE** — vehicle under auto policy; FK → NTV_AUTO_POLICY
10. **NTV_DRIVER** — driver per vehicle; FK → NTV_VEHICLE

### Added for Part II:
11. **NTV_USERS** — authentication; stores email, bcrypt password_hash, role (customer/employee), optional FK → NTV_CUSTOMER

### Schema changes from Oracle → MySQL:
- `NUMBER(n)` → `INT` or `DECIMAL(p,s)`
- `VARCHAR2(n)` → `VARCHAR(n)`
- Oracle sequences removed → `AUTO_INCREMENT`
- Oracle triggers rewritten in MySQL syntax
- `PAYMENT_AMOUNT DECIMAL(10,2)` added to both payment tables (needed for partial payments)
- All CHECK constraints kept (MySQL 8.0+ enforces them)

---

## Security Implementation

### 1. SQL Injection Prevention
- **Every** database query uses parameterized queries (`%s` placeholders with mysql-connector)
- Zero string concatenation into SQL anywhere in the codebase
- Stored procedures used for complex multi-step operations

### 2. XSS Prevention
- Jinja2 auto-escaping is ON by default for all `.html` templates
- No use of `| safe` filter on user-supplied data
- Content-Security-Policy header set via `after_request` hook

### 3. CSRF Protection
- Flask-WTF `CSRFProtect` applied globally — every POST form includes `{{ form.hidden_tag() }}` or `<input type="hidden" name="csrf_token" value="{{ csrf_token() }}">`
- AJAX requests send the token in `X-CSRFToken` header

### 4. Password Security
- bcrypt with work factor 12 — passwords hashed before INSERT, never stored plaintext
- Login uses `bcrypt.check_password_hash` — safe against timing attacks

### 5. Session Security
- `SESSION_COOKIE_HTTPONLY = True` — JS cannot read session cookie
- `SESSION_COOKIE_SAMESITE = 'Lax'` — CSRF mitigation
- `SESSION_COOKIE_SECURE = True` in production (env flag)
- Secret key loaded from environment variable `SECRET_KEY`, never hardcoded

### 6. Authorization
- `@login_required` decorator on all protected routes
- `@employee_required` decorator on all write/delete operations
- Customers can only read their own data (CUSTOMER_ID checked against session)

### 7. Transaction Safety
- Multi-step inserts (e.g., create policy + home in one request) wrapped in explicit `BEGIN / COMMIT / ROLLBACK`
- Consistent table lock ordering (alphabetical) to prevent deadlocks
- Short transactions — no user I/O between BEGIN and COMMIT

### 8. Input Validation
- Server-side type and range checks before every INSERT/UPDATE
- HTTP 400 returned for malformed input — never passed to the database raw

---

## Role-Based Access Control

| Action | Customer | Employee |
|---|---|---|
| View own policies/invoices | ✅ | ✅ |
| View all customers | ❌ | ✅ |
| Create/Edit/Delete customers | ❌ | ✅ |
| Create/Edit policies | ❌ | ✅ |
| Delete policies | ❌ | ✅ |
| Record payment | ✅ (own) | ✅ (any) |
| Analytics dashboard | ❌ | ✅ |

---

## 6 Business SQL Queries (for Report Section)

| # | Type | Business Question |
|---|---|---|
| Q1 | 3-table join | List all drivers with their vehicle VIN and the owning customer's full name |
| Q2 | Multi-row subquery | Find customers who have more than one policy (any type) |
| Q3 | Correlated subquery | Find home policies whose premium exceeds the average premium for their customer's state |
| Q4 | SET operator (UNION) | List all policy IDs and type (Home/Auto) for a given customer |
| Q5 | WITH clause | Monthly payment revenue by policy type using a CTE |
| Q6 | TOP-N | Top 10 customers by total premium paid (home + auto combined) |

---

## Current Build Status

- [x] CONTEXT.md written
- [ ] MySQL DDL schema (ddl_mysql.sql)
- [ ] Seed data (seed_data.sql)
- [ ] Flask app.py + config.py
- [ ] Auth routes + templates
- [ ] Customer CRUD routes + templates
- [ ] Policy CRUD routes + templates
- [ ] Vehicle/Driver CRUD routes + templates
- [ ] Invoice view routes + templates
- [ ] Payment routes + templates
- [ ] Analytics route + templates
- [ ] Static CSS/JS

---

## Key Design Decisions Carried Forward from Part I

- **CUST_TYPE discriminator** ('A', 'H', 'B') enforced by MySQL trigger + CHECK constraint
- **DRIVER_DOB** stored instead of age — age derived with `TIMESTAMPDIFF(YEAR, DRIVER_DOB, CURDATE())`
- **Payment direction** — INVOICE_ID sits in payment tables as FK (not the other way)
- **Surrogate PKs** — all AUTO_INCREMENT, no composite PKs
- **PAYMENT_AMOUNT added** in Part II — tracks the actual dollar amount per payment record

---

## How to Run Locally

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Set environment variables
export SECRET_KEY="your-secret-key-here"
export DB_HOST=localhost
export DB_USER=root
export DB_PASSWORD=yourpassword
export DB_NAME=nice_insurance

# 3. Create database and run schema
mysql -u root -p < schema/ddl_mysql.sql
mysql -u root -p nice_insurance < schema/seed_data.sql

# 4. Run the app
python app.py
# Visit http://localhost:5000
```

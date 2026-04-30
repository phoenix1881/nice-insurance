# NICE Insurance — Web Application
**CS-GY 6083B Spring 2026 | Team NTV**  
Tejdeep Chippa · Vivek Reddy Devireddy · Nikita Gupta

---

## Quick Start

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure environment
```bash
cp .env.example .env
# Edit .env — set DB_PASSWORD and SECRET_KEY
```

### 3. Create database & load schema
```bash
mysql -u root -p < schema/ddl_mysql.sql
mysql -u root -p nice_insurance < schema/seed_data.sql
```

### 4. Run the app
```bash
python app.py
# Visit http://localhost:5000
```

### 5. Create demo accounts via the web UI
- Go to `/auth/register`
- Create an **employee** account (full access)
- Create a **customer** account (own data only)

---

## Security Features
- bcrypt password hashing (work factor 12)
- CSRF protection on every POST form (Flask-WTF)
- Parameterized queries everywhere — zero SQL injection surface
- Jinja2 auto-escaping — XSS prevention built in
- HTTP security headers on every response (CSP, X-Frame-Options, etc.)
- Role-based access control (employee vs customer)
- Session cookies: HttpOnly + SameSite=Lax

---

## Project Structure
See [CONTEXT.md](CONTEXT.md) for full architecture documentation.

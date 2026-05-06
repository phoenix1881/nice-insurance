import hashlib
import secrets
from datetime import datetime, timedelta

import bcrypt as _bcrypt
from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app
from flask_login import login_user, logout_user, login_required, current_user

from models import User
from db import query, execute, get_db

auth_bp = Blueprint('auth', __name__, url_prefix='/auth')

# ── tunables ────────────────────────────────────────────────────────────────
MAX_FAILED_ATTEMPTS = 5
LOCKOUT_MINUTES     = 15
RESET_TOKEN_TTL_MIN = 15


# ── helpers ──────────────────────────────────────────────────────────────────

def _email_taken(email):
    return query("SELECT 1 FROM NTV_USERS WHERE EMAIL = %s", (email,), one=True)


def _hash_token(raw_token: str) -> str:
    """Tokens are stored only as a SHA-256 hash so a leaked DB doesn't leak resets."""
    return hashlib.sha256(raw_token.encode('utf-8')).hexdigest()


def _set_audit_user():
    """Make the current login email visible to the audit-trigger via @app_user."""
    if current_user.is_authenticated:
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SET @app_user = %s", (current_user.email,))
        cur.close()


# ── login (with lockout) ─────────────────────────────────────────────────────

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard_bp.dashboard'))

    if request.method == 'POST':
        email    = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')

        if not email or not password:
            flash('Email and password are required.', 'danger')
            return render_template('auth/login.html')

        # 1) Check lockout state BEFORE bcrypt-comparing — saves CPU and prevents
        #    timing-based account enumeration on locked accounts.
        row = query("SELECT * FROM NTV_USERS WHERE EMAIL = %s", (email,), one=True)
        if row and row.get('LOCKED_UNTIL') and row['LOCKED_UNTIL'] > datetime.now():
            mins_left = int((row['LOCKED_UNTIL'] - datetime.now()).total_seconds() // 60) + 1
            flash(f'Account is locked. Try again in ~{mins_left} minute(s).', 'danger')
            return render_template('auth/login.html')

        # 2) Verify password (constant-time via bcrypt).
        user = User.verify_password(email, password)
        if user is None:
            # increment failed-attempt counter only for accounts that exist;
            # for unknown emails, do nothing (avoids enumeration via lockouts).
            if row:
                _record_failed_login(row['USER_ID'], int(row.get('FAILED_ATTEMPTS') or 0))
            flash('Invalid email or password.', 'danger')
            return render_template('auth/login.html')

        # 3) Success — clear counters, stamp last login.
        conn = get_db()
        cur = conn.cursor()
        cur.execute(
            "UPDATE NTV_USERS SET FAILED_ATTEMPTS = 0, LOCKED_UNTIL = NULL, "
            "LAST_LOGIN_AT = CURRENT_TIMESTAMP WHERE USER_ID = %s",
            (user.id,)
        )
        conn.commit()
        cur.close()

        login_user(user, remember=False)
        next_page = request.args.get('next')
        return redirect(next_page or url_for('dashboard_bp.dashboard'))

    return render_template('auth/login.html')


def _record_failed_login(user_id: int, current_count: int):
    """Increment failed-attempt counter; lock account after the threshold."""
    new_count = current_count + 1
    locked_until = None
    if new_count >= MAX_FAILED_ATTEMPTS:
        locked_until = datetime.now() + timedelta(minutes=LOCKOUT_MINUTES)
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "UPDATE NTV_USERS SET FAILED_ATTEMPTS = %s, LOCKED_UNTIL = %s WHERE USER_ID = %s",
        (new_count, locked_until, user_id)
    )
    conn.commit()
    cur.close()


# ── register ─────────────────────────────────────────────────────────────────

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard_bp.dashboard'))
    if request.method == 'POST':
        email    = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        confirm  = request.form.get('confirm', '')
        # Public registration is customer-only.
        # Employees are created exclusively by existing employees via /employees/add.
        role = 'customer'

        if not email or not password or not confirm:
            flash('All fields are required.', 'danger')
            return render_template('auth/register.html')
        if len(password) < 8:
            flash('Password must be at least 8 characters.', 'danger')
            return render_template('auth/register.html')
        if password != confirm:
            flash('Passwords do not match.', 'danger')
            return render_template('auth/register.html')
        if _email_taken(email):
            flash('An account with that email already exists.', 'danger')
            return render_template('auth/register.html')

        if role == 'customer':
            fname     = request.form.get('fname', '').strip()
            lname     = request.form.get('lname', '').strip()
            street    = request.form.get('street', '').strip()
            city      = request.form.get('city', '').strip()
            state     = request.form.get('state', '').strip()
            zip_code  = request.form.get('zip', '').strip()
            marital   = request.form.get('marital', 'S')
            gender    = request.form.get('gender') or None
            cust_type = request.form.get('cust_type', 'A')

            if not all([fname, lname, street, city, state, zip_code]):
                flash('All address fields are required for customer registration.', 'danger')
                return render_template('auth/register.html')
            if cust_type not in ('A', 'H', 'B'):
                cust_type = 'A'

            conn = get_db()
            cur = conn.cursor()
            try:
                cur.execute(
                    """INSERT INTO NTV_CUSTOMER
                       (CUSTOMER_FNAME, CUSTOMER_LNAME, STREET, CITY, STATE, ZIP,
                        CUST_GENDER, CUST_MARITAL, CUST_TYPE)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (fname, lname, street, city, state, zip_code, gender, marital, cust_type)
                )
                customer_id = cur.lastrowid
                pw_hash = _bcrypt.hashpw(password.encode('utf-8'), _bcrypt.gensalt(rounds=12))
                cur.execute(
                    "INSERT INTO NTV_USERS (EMAIL, PASSWORD_HASH, ROLE, CUSTOMER_ID) VALUES (%s,%s,%s,%s)",
                    (email, pw_hash.decode('utf-8'), 'customer', customer_id)
                )
                conn.commit()
            except Exception as exc:
                conn.rollback()
                flash(f'Registration failed: {exc}', 'danger')
                return render_template('auth/register.html')
            finally:
                cur.close()

            # Auto-login and send straight to the apply page
            new_user = User.get_by_email(email)
            if new_user:
                login_user(new_user, remember=False)
                flash(f'Welcome, {fname}! Your account is ready. Apply for insurance below.', 'success')
                return redirect(url_for('policies.customer_apply'))

        flash('Account created! Please log in.', 'success')
        return redirect(url_for('auth.login'))
    return render_template('auth/register.html')


# ── logout ───────────────────────────────────────────────────────────────────

@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('auth.login'))


# ── password reset: request a token ─────────────────────────────────────────

@auth_bp.route('/forgot', methods=['GET', 'POST'])
def forgot_password():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard_bp.dashboard'))
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        if not email:
            flash('Email is required.', 'danger')
            return render_template('auth/forgot.html')

        # Always show the same response regardless of whether the email exists,
        # so an attacker can't probe for valid accounts.
        user_row = query("SELECT USER_ID FROM NTV_USERS WHERE EMAIL = %s", (email,), one=True)
        if user_row:
            raw_token  = secrets.token_urlsafe(32)
            token_hash = _hash_token(raw_token)
            expires_at = datetime.now() + timedelta(minutes=RESET_TOKEN_TTL_MIN)
            conn = get_db()
            cur  = conn.cursor()
            cur.execute(
                "INSERT INTO NTV_PASSWORD_RESET (USER_ID, TOKEN_HASH, EXPIRES_AT) "
                "VALUES (%s, %s, %s)",
                (user_row['USER_ID'], token_hash, expires_at)
            )
            conn.commit()
            cur.close()

            # Academic delivery: print the link to the Flask console.
            reset_link = url_for('auth.reset_password', token=raw_token, _external=True)
            current_app.logger.warning(
                'PASSWORD RESET LINK for %s (valid %d min): %s',
                email, RESET_TOKEN_TTL_MIN, reset_link
            )
            print(f'\n[PASSWORD RESET] {email} → {reset_link}\n')

        flash('If an account exists for that email, a reset link has been generated. '
              'Check the application console for the link.', 'info')
        return redirect(url_for('auth.login'))

    return render_template('auth/forgot.html')


# ── password reset: consume token + set new password ───────────────────────

@auth_bp.route('/reset/<token>', methods=['GET', 'POST'])
def reset_password(token):
    if current_user.is_authenticated:
        return redirect(url_for('dashboard_bp.dashboard'))
    if not token or len(token) < 16:
        flash('Invalid reset link.', 'danger')
        return redirect(url_for('auth.login'))

    token_hash = _hash_token(token)
    row = query(
        "SELECT * FROM NTV_PASSWORD_RESET "
        " WHERE TOKEN_HASH = %s AND USED_AT IS NULL AND EXPIRES_AT > NOW()",
        (token_hash,), one=True
    )
    if not row:
        flash('Reset link is invalid, expired, or already used.', 'danger')
        return redirect(url_for('auth.login'))

    if request.method == 'POST':
        password = request.form.get('password', '')
        confirm  = request.form.get('confirm', '')
        if not password or len(password) < 8:
            flash('Password must be at least 8 characters.', 'danger')
            return render_template('auth/reset.html', token=token)
        if password != confirm:
            flash('Passwords do not match.', 'danger')
            return render_template('auth/reset.html', token=token)

        pw_hash = _bcrypt.hashpw(password.encode('utf-8'), _bcrypt.gensalt(rounds=12))
        conn = get_db()
        cur  = conn.cursor()
        try:
            cur.execute(
                "UPDATE NTV_USERS SET PASSWORD_HASH = %s, "
                "       FAILED_ATTEMPTS = 0, LOCKED_UNTIL = NULL "
                " WHERE USER_ID = %s",
                (pw_hash.decode('utf-8'), row['USER_ID'])
            )
            cur.execute(
                "UPDATE NTV_PASSWORD_RESET SET USED_AT = NOW() WHERE RESET_ID = %s",
                (row['RESET_ID'],)
            )
            # Invalidate any other outstanding tokens for this user.
            cur.execute(
                "UPDATE NTV_PASSWORD_RESET SET USED_AT = NOW() "
                " WHERE USER_ID = %s AND USED_AT IS NULL",
                (row['USER_ID'],)
            )
            conn.commit()
        except Exception as exc:
            conn.rollback()
            flash(f'Could not reset password: {exc}', 'danger')
            return render_template('auth/reset.html', token=token)
        finally:
            cur.close()
        flash('Password reset successfully. Please sign in.', 'success')
        return redirect(url_for('auth.login'))

    return render_template('auth/reset.html', token=token)


# ── dashboard router (lives here to keep app.py clean) ───────────────────────

dashboard_bp = Blueprint('dashboard_bp', __name__)

@dashboard_bp.route('/dashboard')
@login_required
def dashboard():
    _set_audit_user()
    if current_user.is_employee:
        stats = {
            'customers':      query("SELECT COUNT(*) AS n FROM NTV_CUSTOMER", one=True)['n'],
            'home_policies':  query("SELECT COUNT(*) AS n FROM NTV_HOME_POLICY", one=True)['n'],
            'auto_policies':  query("SELECT COUNT(*) AS n FROM NTV_AUTO_POLICY", one=True)['n'],
            'vehicles':       query("SELECT COUNT(*) AS n FROM NTV_VEHICLE", one=True)['n'],
            'drivers':        query("SELECT COUNT(*) AS n FROM NTV_DRIVER", one=True)['n'],
            'home_active':    query("SELECT COUNT(*) AS n FROM NTV_HOME_POLICY WHERE STATUS='C'", one=True)['n'],
            'auto_active':    query("SELECT COUNT(*) AS n FROM NTV_AUTO_POLICY WHERE STATUS='C'", one=True)['n'],
        }

        premium = query(
            "SELECT "
            "  COALESCE((SELECT SUM(PREMIUM_AMOUNT) FROM NTV_HOME_POLICY WHERE STATUS='C'), 0) AS home_p, "
            "  COALESCE((SELECT SUM(AUTO_PREMIUM)   FROM NTV_AUTO_POLICY WHERE STATUS='C'), 0) AS auto_p",
            one=True
        )
        stats['home_premium']  = float(premium['home_p'] or 0)
        stats['auto_premium']  = float(premium['auto_p'] or 0)
        stats['total_premium'] = stats['home_premium'] + stats['auto_premium']

        outstanding = query(
            "SELECT "
            "  (SELECT COUNT(*) FROM NTV_HOME_INVOICE i "
            "     WHERE NOT EXISTS (SELECT 1 FROM NTV_HOME_PAYMENT p WHERE p.INVOICE_ID=i.INVOICE_ID)) AS h_n, "
            "  (SELECT COALESCE(SUM(PAYMENT_DUE),0) FROM NTV_HOME_INVOICE i "
            "     WHERE NOT EXISTS (SELECT 1 FROM NTV_HOME_PAYMENT p WHERE p.INVOICE_ID=i.INVOICE_ID)) AS h_amt, "
            "  (SELECT COUNT(*) FROM NTV_AUTO_INVOICE i "
            "     WHERE NOT EXISTS (SELECT 1 FROM NTV_AUTO_PAYMENT p WHERE p.INVOICE_ID=i.INVOICE_ID)) AS a_n, "
            "  (SELECT COALESCE(SUM(PAYMENT_DUE),0) FROM NTV_AUTO_INVOICE i "
            "     WHERE NOT EXISTS (SELECT 1 FROM NTV_AUTO_PAYMENT p WHERE p.INVOICE_ID=i.INVOICE_ID)) AS a_amt",
            one=True
        )
        stats['outstanding_count']  = int((outstanding['h_n'] or 0) + (outstanding['a_n'] or 0))
        stats['outstanding_amount'] = float((outstanding['h_amt'] or 0) + (outstanding['a_amt'] or 0))

        # ── Pending applications waiting for employee activation ────────────
        pending_home = query(
            """SELECT hp.HOME_POLICY_ID, hp.START_DATE, hp.END_DATE,
                      c.CUSTOMER_ID, c.CUSTOMER_FNAME, c.CUSTOMER_LNAME,
                      COUNT(h.HOME_ID) AS home_count
               FROM NTV_HOME_POLICY hp
               JOIN NTV_CUSTOMER c ON c.CUSTOMER_ID = hp.CUSTOMER_ID
               LEFT JOIN NTV_HOME h ON h.HOME_POLICY_ID = hp.HOME_POLICY_ID
               WHERE hp.STATUS = 'P'
               GROUP BY hp.HOME_POLICY_ID, c.CUSTOMER_ID, c.CUSTOMER_FNAME,
                        c.CUSTOMER_LNAME, hp.START_DATE, hp.END_DATE
               ORDER BY hp.HOME_POLICY_ID DESC"""
        )
        pending_auto = query(
            """SELECT ap.AUTO_POLICY_ID, ap.START_DATE, ap.END_DATE,
                      c.CUSTOMER_ID, c.CUSTOMER_FNAME, c.CUSTOMER_LNAME,
                      COUNT(v.VEHICLE_ID) AS vehicle_count
               FROM NTV_AUTO_POLICY ap
               JOIN NTV_CUSTOMER c ON c.CUSTOMER_ID = ap.CUSTOMER_ID
               LEFT JOIN NTV_VEHICLE v ON v.AUTO_POLICY_ID = ap.AUTO_POLICY_ID
               WHERE ap.STATUS = 'P'
               GROUP BY ap.AUTO_POLICY_ID, c.CUSTOMER_ID, c.CUSTOMER_FNAME,
                        c.CUSTOMER_LNAME, ap.START_DATE, ap.END_DATE
               ORDER BY ap.AUTO_POLICY_ID DESC"""
        )
        stats['pending_count'] = len(pending_home) + len(pending_auto)

        expiring = query(
            "SELECT 'H' AS kind, HOME_POLICY_ID AS pid, CUSTOMER_ID, END_DATE, PREMIUM_AMOUNT AS premium "
            "FROM NTV_HOME_POLICY WHERE END_DATE BETWEEN CURDATE() AND DATE_ADD(CURDATE(), INTERVAL 60 DAY) "
            "UNION ALL "
            "SELECT 'A' AS kind, AUTO_POLICY_ID AS pid, CUSTOMER_ID, END_DATE, AUTO_PREMIUM AS premium "
            "FROM NTV_AUTO_POLICY WHERE END_DATE BETWEEN CURDATE() AND DATE_ADD(CURDATE(), INTERVAL 60 DAY) "
            "ORDER BY END_DATE ASC LIMIT 6"
        )

        recent_payments = query(
            "SELECT 'H' AS kind, p.PAYMENT_ID, p.PAYMENT_DATE, p.PAYMENT_AMOUNT, p.PAYMENT_METHOD, "
            "       i.INVOICE_ID, i.HOME_POLICY_ID AS pid "
            "  FROM NTV_HOME_PAYMENT p JOIN NTV_HOME_INVOICE i ON p.INVOICE_ID=i.INVOICE_ID "
            "UNION ALL "
            "SELECT 'A', p.PAYMENT_ID, p.PAYMENT_DATE, p.PAYMENT_AMOUNT, p.PAYMENT_METHOD, "
            "       i.INVOICE_ID, i.AUTO_POLICY_ID AS pid "
            "  FROM NTV_AUTO_PAYMENT p JOIN NTV_AUTO_INVOICE i ON p.INVOICE_ID=i.INVOICE_ID "
            "ORDER BY PAYMENT_DATE DESC, PAYMENT_ID DESC LIMIT 6"
        )

        recent_customers = query(
            "SELECT CUSTOMER_ID, CUSTOMER_FNAME, CUSTOMER_LNAME, CUST_TYPE, CITY, STATE "
            "FROM NTV_CUSTOMER ORDER BY CUSTOMER_ID DESC LIMIT 6"
        )

        # Sparkline: last-6-months payment totals (for chart 5 in Feature 3)
        spark = query(
            "SELECT month, SUM(rev) AS rev FROM ( "
            "  SELECT DATE_FORMAT(PAYMENT_DATE,'%Y-%m') AS month, SUM(PAYMENT_AMOUNT) AS rev "
            "    FROM NTV_HOME_PAYMENT "
            "   WHERE PAYMENT_DATE >= DATE_SUB(CURDATE(), INTERVAL 6 MONTH) "
            "   GROUP BY month "
            "  UNION ALL "
            "  SELECT DATE_FORMAT(PAYMENT_DATE,'%Y-%m') AS month, SUM(PAYMENT_AMOUNT) AS rev "
            "    FROM NTV_AUTO_PAYMENT "
            "   WHERE PAYMENT_DATE >= DATE_SUB(CURDATE(), INTERVAL 6 MONTH) "
            "   GROUP BY month ) t "
            " GROUP BY month ORDER BY month"
        )

        return render_template('dashboard/employee.html',
                               stats=stats,
                               recent=recent_customers,
                               expiring=expiring,
                               recent_payments=recent_payments,
                               sparkline=spark,
                               pending_home=pending_home,
                               pending_auto=pending_auto)
    else:
        cid = current_user.customer_id
        home_policies = query(
            "SELECT * FROM NTV_HOME_POLICY WHERE CUSTOMER_ID=%s ORDER BY START_DATE DESC", (cid,)
        )
        auto_policies = query(
            "SELECT * FROM NTV_AUTO_POLICY WHERE CUSTOMER_ID=%s ORDER BY START_DATE DESC", (cid,)
        )

        customer = query(
            "SELECT CUSTOMER_FNAME, CUSTOMER_LNAME, CITY, STATE FROM NTV_CUSTOMER WHERE CUSTOMER_ID=%s",
            (cid,), one=True
        ) or {}

        # NEW: use the stored function for total premium (Feature 2 — UDF)
        sums = query(
            "SELECT "
            "  COALESCE((SELECT SUM(PREMIUM_AMOUNT) FROM NTV_HOME_POLICY WHERE CUSTOMER_ID=%s AND STATUS='C'),0) AS h, "
            "  COALESCE((SELECT SUM(AUTO_PREMIUM)   FROM NTV_AUTO_POLICY WHERE CUSTOMER_ID=%s AND STATUS='C'),0) AS a, "
            "  fn_customer_total_premium(%s) AS total_via_udf",
            (cid, cid, cid), one=True
        )
        totals = {
            'home_premium': float(sums['h'] or 0),
            'auto_premium': float(sums['a'] or 0),
        }
        totals['total_premium'] = float(sums['total_via_udf'] or 0)

        upcoming = query(
            "SELECT 'H' AS kind, i.INVOICE_ID, i.INVOICE_DATE, i.DUE_DATE, i.PAYMENT_DUE, i.HOME_POLICY_ID AS pid "
            "  FROM NTV_HOME_INVOICE i JOIN NTV_HOME_POLICY pl ON i.HOME_POLICY_ID=pl.HOME_POLICY_ID "
            " WHERE pl.CUSTOMER_ID=%s "
            "   AND NOT EXISTS (SELECT 1 FROM NTV_HOME_PAYMENT p WHERE p.INVOICE_ID=i.INVOICE_ID) "
            "UNION ALL "
            "SELECT 'A', i.INVOICE_ID, i.INVOICE_DATE, i.DUE_DATE, i.PAYMENT_DUE, i.AUTO_POLICY_ID AS pid "
            "  FROM NTV_AUTO_INVOICE i JOIN NTV_AUTO_POLICY pl ON i.AUTO_POLICY_ID=pl.AUTO_POLICY_ID "
            " WHERE pl.CUSTOMER_ID=%s "
            "   AND NOT EXISTS (SELECT 1 FROM NTV_AUTO_PAYMENT p WHERE p.INVOICE_ID=i.INVOICE_ID) "
            "ORDER BY DUE_DATE ASC LIMIT 5",
            (cid, cid)
        )

        recent_pays = query(
            "SELECT 'H' AS kind, p.PAYMENT_ID, p.PAYMENT_DATE, p.PAYMENT_AMOUNT, p.PAYMENT_METHOD, "
            "       i.INVOICE_ID "
            "  FROM NTV_HOME_PAYMENT p "
            "  JOIN NTV_HOME_INVOICE i ON p.INVOICE_ID=i.INVOICE_ID "
            "  JOIN NTV_HOME_POLICY pl ON i.HOME_POLICY_ID=pl.HOME_POLICY_ID "
            " WHERE pl.CUSTOMER_ID=%s "
            "UNION ALL "
            "SELECT 'A', p.PAYMENT_ID, p.PAYMENT_DATE, p.PAYMENT_AMOUNT, p.PAYMENT_METHOD, i.INVOICE_ID "
            "  FROM NTV_AUTO_PAYMENT p "
            "  JOIN NTV_AUTO_INVOICE i ON p.INVOICE_ID=i.INVOICE_ID "
            "  JOIN NTV_AUTO_POLICY pl ON i.AUTO_POLICY_ID=pl.AUTO_POLICY_ID "
            " WHERE pl.CUSTOMER_ID=%s "
            "ORDER BY PAYMENT_DATE DESC, PAYMENT_ID DESC LIMIT 4",
            (cid, cid)
        )

        return render_template('dashboard/customer.html',
                               home_policies=home_policies,
                               auto_policies=auto_policies,
                               customer=customer,
                               totals=totals,
                               upcoming=upcoming,
                               recent_pays=recent_pays)

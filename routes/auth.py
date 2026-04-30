from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user
from models import User
from db import query, execute, get_db

auth_bp = Blueprint('auth', __name__, url_prefix='/auth')


# ── helpers ──────────────────────────────────────────────────────────────────

def _email_taken(email):
    return query("SELECT 1 FROM NTV_USERS WHERE EMAIL = %s", (email,), one=True)


# ── routes ───────────────────────────────────────────────────────────────────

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
        user = User.verify_password(email, password)
        if user is None:
            flash('Invalid email or password.', 'danger')
            return render_template('auth/login.html')
        login_user(user, remember=False)
        next_page = request.args.get('next')
        return redirect(next_page or url_for('dashboard_bp.dashboard'))
    return render_template('auth/login.html')


@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard_bp.dashboard'))
    if request.method == 'POST':
        email    = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        confirm  = request.form.get('confirm', '')
        role     = request.form.get('role', 'customer')

        # --- server-side validation (never trust client) ---
        if not email or not password or not confirm:
            flash('All fields are required.', 'danger')
            return render_template('auth/register.html')
        if len(password) < 8:
            flash('Password must be at least 8 characters.', 'danger')
            return render_template('auth/register.html')
        if password != confirm:
            flash('Passwords do not match.', 'danger')
            return render_template('auth/register.html')
        if role not in ('customer', 'employee'):
            flash('Invalid role.', 'danger')
            return render_template('auth/register.html')
        if _email_taken(email):
            flash('An account with that email already exists.', 'danger')
            return render_template('auth/register.html')

        # --- for customer registration, also create a NTV_CUSTOMER row ---
        if role == 'customer':
            fname    = request.form.get('fname', '').strip()
            lname    = request.form.get('lname', '').strip()
            street   = request.form.get('street', '').strip()
            city     = request.form.get('city', '').strip()
            state    = request.form.get('state', '').strip()
            zip_code = request.form.get('zip', '').strip()
            marital  = request.form.get('marital', 'S')
            gender   = request.form.get('gender') or None

            if not all([fname, lname, street, city, state, zip_code]):
                flash('All address fields are required for customer registration.', 'danger')
                return render_template('auth/register.html')

            conn = get_db()
            cur = conn.cursor()
            try:
                cur.execute(
                    """INSERT INTO NTV_CUSTOMER
                       (CUSTOMER_FNAME, CUSTOMER_LNAME, STREET, CITY, STATE, ZIP,
                        CUST_GENDER, CUST_MARITAL, CUST_TYPE)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s,'A')""",
                    (fname, lname, street, city, state, zip_code, gender, marital)
                )
                customer_id = cur.lastrowid
                import bcrypt as _bcrypt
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
        else:
            User.create(email, password, role='employee')
            conn = get_db()
            conn.commit()

        flash('Account created! Please log in.', 'success')
        return redirect(url_for('auth.login'))
    return render_template('auth/register.html')


@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('auth.login'))


# ── dashboard router (lives here to keep app.py clean) ───────────────────────

from flask import Blueprint as _BP
from flask_login import login_required as _lr, current_user as _cu
from db import query as _q

dashboard_bp = Blueprint('dashboard_bp', __name__)

@dashboard_bp.route('/dashboard')
@login_required
def dashboard():
    if current_user.is_employee:
        stats = {
            'customers':      _q("SELECT COUNT(*) AS n FROM NTV_CUSTOMER", one=True)['n'],
            'home_policies':  _q("SELECT COUNT(*) AS n FROM NTV_HOME_POLICY", one=True)['n'],
            'auto_policies':  _q("SELECT COUNT(*) AS n FROM NTV_AUTO_POLICY", one=True)['n'],
            'vehicles':       _q("SELECT COUNT(*) AS n FROM NTV_VEHICLE", one=True)['n'],
        }
        recent_customers = _q(
            "SELECT CUSTOMER_ID, CUSTOMER_FNAME, CUSTOMER_LNAME, CUST_TYPE "
            "FROM NTV_CUSTOMER ORDER BY CUSTOMER_ID DESC LIMIT 5"
        )
        return render_template('dashboard/employee.html', stats=stats, recent=recent_customers)
    else:
        cid = current_user.customer_id
        home_policies = _q(
            "SELECT * FROM NTV_HOME_POLICY WHERE CUSTOMER_ID=%s ORDER BY START_DATE DESC", (cid,)
        )
        auto_policies = _q(
            "SELECT * FROM NTV_AUTO_POLICY WHERE CUSTOMER_ID=%s ORDER BY START_DATE DESC", (cid,)
        )
        return render_template('dashboard/customer.html',
                               home_policies=home_policies,
                               auto_policies=auto_policies)

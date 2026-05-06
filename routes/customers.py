from functools import wraps
from flask import Blueprint, render_template, redirect, url_for, flash, request, abort
from flask_login import login_required, current_user
from db import query, execute, execute_many, get_db

customers_bp = Blueprint('customers', __name__, url_prefix='/customers')


def employee_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_employee:
            abort(403)
        return f(*args, **kwargs)
    return decorated


def superuser_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_superuser:
            abort(403)
        return f(*args, **kwargs)
    return decorated


def _set_audit_user():
    """Make the current user's email visible to AFTER UPDATE/DELETE triggers
    via the @app_user MySQL session variable, so NTV_CUSTOMER_HISTORY records
    who made each change."""
    if current_user.is_authenticated:
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SET @app_user = %s", (current_user.email,))
        cur.close()


# ── LIST ──────────────────────────────────────────────────────────────────────

@customers_bp.route('/')
@login_required
@employee_required
def list_customers():
    search = request.args.get('q', '').strip()
    if search:
        rows = query(
            """SELECT * FROM NTV_CUSTOMER
               WHERE CUSTOMER_FNAME LIKE %s OR CUSTOMER_LNAME LIKE %s OR CUSTOMER_ID = %s
               ORDER BY CUSTOMER_ID""",
            (f'%{search}%', f'%{search}%', search if search.isdigit() else -1)
        )
    else:
        rows = query("SELECT * FROM NTV_CUSTOMER ORDER BY CUSTOMER_ID DESC")
    return render_template('customers/list.html', customers=rows, search=search)


# ── DETAIL ────────────────────────────────────────────────────────────────────

@customers_bp.route('/<int:cid>')
@login_required
def detail(cid):
    if current_user.is_customer and current_user.customer_id != cid:
        abort(403)
    customer = query("SELECT * FROM NTV_CUSTOMER WHERE CUSTOMER_ID=%s", (cid,), one=True)
    if not customer:
        abort(404)
    home_policies = query("SELECT * FROM NTV_HOME_POLICY WHERE CUSTOMER_ID=%s ORDER BY START_DATE DESC", (cid,))
    auto_policies = query("SELECT * FROM NTV_AUTO_POLICY WHERE CUSTOMER_ID=%s ORDER BY START_DATE DESC", (cid,))
    history = []
    if current_user.is_employee:
        history = query(
            "SELECT * FROM NTV_CUSTOMER_HISTORY WHERE CUSTOMER_ID=%s "
            "ORDER BY CHANGED_AT DESC LIMIT 25",
            (cid,)
        )
    return render_template('customers/detail.html',
                           customer=customer,
                           home_policies=home_policies,
                           auto_policies=auto_policies,
                           history=history)


# ── CREATE ────────────────────────────────────────────────────────────────────

@customers_bp.route('/new', methods=['GET', 'POST'])
@login_required
@employee_required
def create():
    if request.method == 'POST':
        data = _parse_customer_form()
        if data is None:
            return render_template('customers/form.html', action='Create', customer=None)
        conn = get_db()
        cur = conn.cursor()
        try:
            cur.execute(
                """INSERT INTO NTV_CUSTOMER
                   (CUSTOMER_FNAME,CUSTOMER_LNAME,STREET,CITY,STATE,ZIP,
                    CUST_GENDER,CUST_MARITAL,CUST_TYPE)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (data['fname'], data['lname'], data['street'], data['city'],
                 data['state'], data['zip'], data['gender'], data['marital'], data['ctype'])
            )
            new_cid = cur.lastrowid
            conn.commit()
            flash(f'Customer created — now set up their insurance policy.', 'success')
            # Redirect to policy application pre-selecting this customer
            ctype = data['ctype']
            if ctype == 'H':
                return redirect(url_for('policies.home_apply') + f'?cid={new_cid}')
            else:
                return redirect(url_for('policies.auto_apply') + f'?cid={new_cid}')
        except Exception as e:
            conn.rollback()
            flash(f'Error: {e}', 'danger')
        finally:
            cur.close()
    return render_template('customers/form.html', action='Create', customer=None)


# ── EDIT ──────────────────────────────────────────────────────────────────────

@customers_bp.route('/<int:cid>/edit', methods=['GET', 'POST'])
@login_required
@employee_required
def edit(cid):
    customer = query("SELECT * FROM NTV_CUSTOMER WHERE CUSTOMER_ID=%s", (cid,), one=True)
    if not customer:
        abort(404)
    if request.method == 'POST':
        data = _parse_customer_form()
        if data is None:
            return render_template('customers/form.html', action='Edit', customer=customer)
        _set_audit_user()
        conn = get_db()
        cur = conn.cursor()
        try:
            cur.execute(
                """UPDATE NTV_CUSTOMER SET
                   CUSTOMER_FNAME=%s, CUSTOMER_LNAME=%s, STREET=%s, CITY=%s,
                   STATE=%s, ZIP=%s, CUST_GENDER=%s, CUST_MARITAL=%s, CUST_TYPE=%s
                   WHERE CUSTOMER_ID=%s""",
                (data['fname'], data['lname'], data['street'], data['city'],
                 data['state'], data['zip'], data['gender'], data['marital'],
                 data['ctype'], cid)
            )
            conn.commit()
            flash('Customer updated.', 'success')
            return redirect(url_for('customers.detail', cid=cid))
        except Exception as e:
            conn.rollback()
            flash(f'Error: {e}', 'danger')
        finally:
            cur.close()
    return render_template('customers/form.html', action='Edit', customer=customer)


# ── DELETE ────────────────────────────────────────────────────────────────────

@customers_bp.route('/<int:cid>/delete', methods=['POST'])
@login_required
@employee_required
def delete(cid):
    _set_audit_user()

    # ── Count all policies belonging to this customer ──────────────────────
    policy_count = query(
        """SELECT
             (SELECT COUNT(*) FROM NTV_HOME_POLICY WHERE CUSTOMER_ID=%s) +
             (SELECT COUNT(*) FROM NTV_AUTO_POLICY  WHERE CUSTOMER_ID=%s) AS n""",
        (cid, cid), one=True
    )['n']

    if not current_user.is_superuser:
        # Regular employees: refuse if any policies exist
        if policy_count > 0:
            flash(
                f'Cannot delete — this customer has {policy_count} policy record(s). '
                f'Only the system administrator can force-delete customers with policies.',
                'danger'
            )
            return redirect(url_for('customers.list_customers'))
        # Safe delete: just remove user account + customer row
        conn = get_db()
        cur = conn.cursor()
        try:
            cur.execute("DELETE FROM NTV_USERS WHERE CUSTOMER_ID=%s", (cid,))
            cur.execute("DELETE FROM NTV_CUSTOMER WHERE CUSTOMER_ID=%s", (cid,))
            conn.commit()
            flash('Customer deleted.', 'success')
        except Exception as e:
            conn.rollback()
            flash(f'Cannot delete — {e}', 'danger')
        finally:
            cur.close()
        return redirect(url_for('customers.list_customers'))

    # ── Superuser: require typed confirmation ──────────────────────────────
    confirm = request.form.get('confirm_text', '').strip()
    if confirm != 'DELETE':
        flash('Hard delete cancelled — you must type DELETE to confirm.', 'warning')
        return redirect(url_for('customers.list_customers'))

    # Full cascading hard delete
    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute("""DELETE p FROM NTV_AUTO_PAYMENT p
            JOIN NTV_AUTO_INVOICE i  ON p.INVOICE_ID     = i.INVOICE_ID
            JOIN NTV_AUTO_POLICY  ap ON i.AUTO_POLICY_ID = ap.AUTO_POLICY_ID
            WHERE ap.CUSTOMER_ID=%s""", (cid,))
        cur.execute("""DELETE i FROM NTV_AUTO_INVOICE i
            JOIN NTV_AUTO_POLICY ap ON i.AUTO_POLICY_ID = ap.AUTO_POLICY_ID
            WHERE ap.CUSTOMER_ID=%s""", (cid,))
        cur.execute("""DELETE d FROM NTV_DRIVER d
            JOIN NTV_VEHICLE     v  ON d.VEHICLE_ID     = v.VEHICLE_ID
            JOIN NTV_AUTO_POLICY ap ON v.AUTO_POLICY_ID = ap.AUTO_POLICY_ID
            WHERE ap.CUSTOMER_ID=%s""", (cid,))
        cur.execute("""DELETE v FROM NTV_VEHICLE v
            JOIN NTV_AUTO_POLICY ap ON v.AUTO_POLICY_ID = ap.AUTO_POLICY_ID
            WHERE ap.CUSTOMER_ID=%s""", (cid,))
        cur.execute("DELETE FROM NTV_AUTO_POLICY WHERE CUSTOMER_ID=%s", (cid,))

        cur.execute("""DELETE p FROM NTV_HOME_PAYMENT p
            JOIN NTV_HOME_INVOICE i  ON p.INVOICE_ID     = i.INVOICE_ID
            JOIN NTV_HOME_POLICY  hp ON i.HOME_POLICY_ID = hp.HOME_POLICY_ID
            WHERE hp.CUSTOMER_ID=%s""", (cid,))
        cur.execute("""DELETE i FROM NTV_HOME_INVOICE i
            JOIN NTV_HOME_POLICY hp ON i.HOME_POLICY_ID = hp.HOME_POLICY_ID
            WHERE hp.CUSTOMER_ID=%s""", (cid,))
        cur.execute("""DELETE h FROM NTV_HOME h
            JOIN NTV_HOME_POLICY hp ON h.HOME_POLICY_ID = hp.HOME_POLICY_ID
            WHERE hp.CUSTOMER_ID=%s""", (cid,))
        cur.execute("DELETE FROM NTV_HOME_POLICY WHERE CUSTOMER_ID=%s", (cid,))

        cur.execute("DELETE FROM NTV_USERS    WHERE CUSTOMER_ID=%s", (cid,))
        cur.execute("DELETE FROM NTV_CUSTOMER WHERE CUSTOMER_ID=%s", (cid,))

        conn.commit()
        flash(f'Customer #{cid} and ALL associated records permanently deleted.', 'success')
    except Exception as e:
        conn.rollback()
        flash(f'Cannot delete — {e}', 'danger')
    finally:
        cur.close()
    return redirect(url_for('customers.list_customers'))


# ── helpers ───────────────────────────────────────────────────────────────────

def _parse_customer_form():
    fname   = request.form.get('fname', '').strip()
    lname   = request.form.get('lname', '').strip()
    street  = request.form.get('street', '').strip()
    city    = request.form.get('city', '').strip()
    state   = request.form.get('state', '').strip()
    zip_    = request.form.get('zip', '').strip()
    marital = request.form.get('marital', '')
    gender  = request.form.get('gender') or None
    ctype   = request.form.get('ctype', '')

    if not all([fname, lname, street, city, state, zip_, marital, ctype]):
        flash('All required fields must be filled.', 'danger')
        return None

    if marital not in ('M', 'S', 'W'):
        flash('Invalid marital status.', 'danger')
        return None
    if ctype not in ('A', 'H', 'B'):
        flash('Invalid customer type.', 'danger')
        return None
    if gender and gender not in ('M', 'F'):
        flash('Invalid gender value.', 'danger')
        return None
    return dict(fname=fname, lname=lname, street=street, city=city,
                state=state, zip=zip_, marital=marital, gender=gender, ctype=ctype)

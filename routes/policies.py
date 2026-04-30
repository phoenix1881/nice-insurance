from functools import wraps
from flask import Blueprint, render_template, redirect, url_for, flash, request, abort
from flask_login import login_required, current_user
from db import query, get_db

policies_bp = Blueprint('policies', __name__)


def employee_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_employee:
            abort(403)
        return f(*args, **kwargs)
    return decorated


# ════════════════════════════════════════════════════════
#  HOME POLICIES
# ════════════════════════════════════════════════════════

@policies_bp.route('/home-policies')
@login_required
@employee_required
def home_list():
    rows = query(
        """SELECT hp.*, c.CUSTOMER_FNAME, c.CUSTOMER_LNAME
           FROM NTV_HOME_POLICY hp
           JOIN NTV_CUSTOMER c ON c.CUSTOMER_ID = hp.CUSTOMER_ID
           ORDER BY hp.HOME_POLICY_ID DESC"""
    )
    return render_template('policies/home_list.html', policies=rows)


@policies_bp.route('/home-policies/new', methods=['GET', 'POST'])
@login_required
@employee_required
def home_create():
    customers = query(
        "SELECT CUSTOMER_ID, CUSTOMER_FNAME, CUSTOMER_LNAME FROM NTV_CUSTOMER "
        "WHERE CUST_TYPE IN ('H','B') ORDER BY CUSTOMER_LNAME"
    )
    if request.method == 'POST':
        data = _parse_home_policy()
        if data is None:
            return render_template('policies/home_form.html', action='Create',
                                   policy=None, customers=customers)
        conn = get_db()
        cur = conn.cursor()
        try:
            cur.execute(
                """INSERT INTO NTV_HOME_POLICY
                   (START_DATE,END_DATE,PREMIUM_AMOUNT,STATUS,CUSTOMER_ID)
                   VALUES (%s,%s,%s,%s,%s)""",
                (data['start'], data['end'], data['premium'], data['status'], data['cid'])
            )
            conn.commit()
            flash('Home policy created.', 'success')
            return redirect(url_for('policies.home_list'))
        except Exception as e:
            conn.rollback()
            flash(f'Error: {e}', 'danger')
        finally:
            cur.close()
    return render_template('policies/home_form.html', action='Create',
                           policy=None, customers=customers)


@policies_bp.route('/home-policies/<int:pid>/edit', methods=['GET', 'POST'])
@login_required
@employee_required
def home_edit(pid):
    policy = query("SELECT * FROM NTV_HOME_POLICY WHERE HOME_POLICY_ID=%s", (pid,), one=True)
    if not policy:
        abort(404)
    customers = query(
        "SELECT CUSTOMER_ID, CUSTOMER_FNAME, CUSTOMER_LNAME FROM NTV_CUSTOMER "
        "WHERE CUST_TYPE IN ('H','B') ORDER BY CUSTOMER_LNAME"
    )
    if request.method == 'POST':
        data = _parse_home_policy()
        if data is None:
            return render_template('policies/home_form.html', action='Edit',
                                   policy=policy, customers=customers)
        conn = get_db()
        cur = conn.cursor()
        try:
            cur.execute(
                """UPDATE NTV_HOME_POLICY SET
                   START_DATE=%s, END_DATE=%s, PREMIUM_AMOUNT=%s, STATUS=%s, CUSTOMER_ID=%s
                   WHERE HOME_POLICY_ID=%s""",
                (data['start'], data['end'], data['premium'], data['status'], data['cid'], pid)
            )
            conn.commit()
            flash('Home policy updated.', 'success')
            return redirect(url_for('policies.home_list'))
        except Exception as e:
            conn.rollback()
            flash(f'Error: {e}', 'danger')
        finally:
            cur.close()
    return render_template('policies/home_form.html', action='Edit',
                           policy=policy, customers=customers)


@policies_bp.route('/home-policies/<int:pid>/delete', methods=['POST'])
@login_required
@employee_required
def home_delete(pid):
    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute("DELETE FROM NTV_HOME_POLICY WHERE HOME_POLICY_ID=%s", (pid,))
        conn.commit()
        flash('Home policy deleted.', 'success')
    except Exception as e:
        conn.rollback()
        flash(f'Cannot delete — {e}', 'danger')
    finally:
        cur.close()
    return redirect(url_for('policies.home_list'))


# ════════════════════════════════════════════════════════
#  AUTO POLICIES
# ════════════════════════════════════════════════════════

@policies_bp.route('/auto-policies')
@login_required
@employee_required
def auto_list():
    rows = query(
        """SELECT ap.*, c.CUSTOMER_FNAME, c.CUSTOMER_LNAME
           FROM NTV_AUTO_POLICY ap
           JOIN NTV_CUSTOMER c ON c.CUSTOMER_ID = ap.CUSTOMER_ID
           ORDER BY ap.AUTO_POLICY_ID DESC"""
    )
    return render_template('policies/auto_list.html', policies=rows)


@policies_bp.route('/auto-policies/new', methods=['GET', 'POST'])
@login_required
@employee_required
def auto_create():
    customers = query(
        "SELECT CUSTOMER_ID, CUSTOMER_FNAME, CUSTOMER_LNAME FROM NTV_CUSTOMER "
        "WHERE CUST_TYPE IN ('A','B') ORDER BY CUSTOMER_LNAME"
    )
    if request.method == 'POST':
        data = _parse_auto_policy()
        if data is None:
            return render_template('policies/auto_form.html', action='Create',
                                   policy=None, customers=customers)
        conn = get_db()
        cur = conn.cursor()
        try:
            cur.execute(
                """INSERT INTO NTV_AUTO_POLICY
                   (START_DATE,END_DATE,AUTO_PREMIUM,STATUS,CUSTOMER_ID)
                   VALUES (%s,%s,%s,%s,%s)""",
                (data['start'], data['end'], data['premium'], data['status'], data['cid'])
            )
            conn.commit()
            flash('Auto policy created.', 'success')
            return redirect(url_for('policies.auto_list'))
        except Exception as e:
            conn.rollback()
            flash(f'Error: {e}', 'danger')
        finally:
            cur.close()
    return render_template('policies/auto_form.html', action='Create',
                           policy=None, customers=customers)


# ── COMBINED: New Auto Insurance Application (policy + vehicle + driver) ─────

@policies_bp.route('/apply/auto', methods=['GET', 'POST'])
@login_required
def auto_apply():
    """
    One-step form: creates auto policy + vehicle + driver in a single transaction.
    Employees can pick any eligible customer; customers get assigned to themselves.
    """
    if current_user.is_employee:
        customers = query(
            "SELECT CUSTOMER_ID, CUSTOMER_FNAME, CUSTOMER_LNAME FROM NTV_CUSTOMER "
            "WHERE CUST_TYPE IN ('A','B') ORDER BY CUSTOMER_LNAME"
        )
    else:
        # Customer must have type A or B — fetch their own record
        customers = query(
            "SELECT CUSTOMER_ID, CUSTOMER_FNAME, CUSTOMER_LNAME FROM NTV_CUSTOMER "
            "WHERE CUSTOMER_ID = %s AND CUST_TYPE IN ('A','B')",
            (current_user.customer_id,)
        )
        if not customers:
            flash('Your account is not set up for auto insurance. Please contact an agent.', 'danger')
            return redirect(url_for('dashboard_bp.dashboard'))

    if request.method == 'POST':
        # ── Policy fields ────────────────────────────────────────────────────
        cid     = request.form.get('customer_id', '') or (str(current_user.customer_id) if current_user.is_customer else '')
        start   = request.form.get('start_date', '')
        end     = request.form.get('end_date', '')
        premium = request.form.get('premium', '')
        status  = request.form.get('status', 'C')

        # ── Vehicle fields ───────────────────────────────────────────────────
        vin     = request.form.get('vin', '').strip().upper()
        make    = request.form.get('make', '').strip()
        model   = request.form.get('model', '').strip()
        year    = request.form.get('year', '')
        vstatus = request.form.get('vstatus', '')

        # ── Driver fields ────────────────────────────────────────────────────
        lic     = request.form.get('license_num', '').strip().upper()
        dfname  = request.form.get('driver_fname', '').strip()
        dlname  = request.form.get('driver_lname', '').strip()
        dob     = request.form.get('driver_dob', '')

        # ── Server-side validation ───────────────────────────────────────────
        errors = []
        if not all([cid, start, end, premium]):
            errors.append('All policy fields are required.')
        if not all([vin, make, model, year, vstatus]):
            errors.append('All vehicle fields are required.')
        if not all([lic, dfname, dlname, dob]):
            errors.append('All driver fields are required.')
        if vin and len(vin) != 17:
            errors.append('VIN must be exactly 17 characters.')
        if vstatus and vstatus not in ('L', 'F', 'O'):
            errors.append('Invalid vehicle status.')
        if status not in ('C', 'E'):
            errors.append('Invalid policy status.')

        try:
            cid     = int(cid)
            premium = float(premium)
            year    = int(year)
        except (ValueError, TypeError):
            errors.append('Invalid numeric value in form.')

        # Enforce customer can only apply for themselves
        if current_user.is_customer and cid != current_user.customer_id:
            abort(403)

        if errors:
            for e in errors:
                flash(e, 'danger')
            return render_template('policies/auto_apply.html', customers=customers)

        # ── Single transaction: policy → vehicle → driver ────────────────────
        conn = get_db()
        cur = conn.cursor()
        try:
            cur.execute(
                "INSERT INTO NTV_AUTO_POLICY (START_DATE,END_DATE,AUTO_PREMIUM,STATUS,CUSTOMER_ID) "
                "VALUES (%s,%s,%s,%s,%s)",
                (start, end, premium, status, cid)
            )
            policy_id = cur.lastrowid

            cur.execute(
                "INSERT INTO NTV_VEHICLE (VEHICLE_VIN,VEHICLE_MAKE,VEHICLE_MODEL,VEHICLE_YEAR,VEHICLE_STATUS,AUTO_POLICY_ID) "
                "VALUES (%s,%s,%s,%s,%s,%s)",
                (vin, make, model, year, vstatus, policy_id)
            )
            vehicle_id = cur.lastrowid

            cur.execute(
                "INSERT INTO NTV_DRIVER (LICENSE_NUM,DRIVER_FNAME,DRIVER_LNAME,DRIVER_DOB,VEHICLE_ID) "
                "VALUES (%s,%s,%s,%s,%s)",
                (lic, dfname, dlname, dob, vehicle_id)
            )
            conn.commit()
            flash(f'Auto insurance policy #{policy_id} created with vehicle and driver — all in one step!', 'success')
            return redirect(url_for('dashboard_bp.dashboard'))
        except Exception as e:
            conn.rollback()
            flash(f'Error creating policy: {e}', 'danger')
        finally:
            cur.close()

    return render_template('policies/auto_apply.html', customers=customers)


@policies_bp.route('/auto-policies/<int:pid>/edit', methods=['GET', 'POST'])
@login_required
@employee_required
def auto_edit(pid):
    policy = query("SELECT * FROM NTV_AUTO_POLICY WHERE AUTO_POLICY_ID=%s", (pid,), one=True)
    if not policy:
        abort(404)
    customers = query(
        "SELECT CUSTOMER_ID, CUSTOMER_FNAME, CUSTOMER_LNAME FROM NTV_CUSTOMER "
        "WHERE CUST_TYPE IN ('A','B') ORDER BY CUSTOMER_LNAME"
    )
    if request.method == 'POST':
        data = _parse_auto_policy()
        if data is None:
            return render_template('policies/auto_form.html', action='Edit',
                                   policy=policy, customers=customers)
        conn = get_db()
        cur = conn.cursor()
        try:
            cur.execute(
                """UPDATE NTV_AUTO_POLICY SET
                   START_DATE=%s, END_DATE=%s, AUTO_PREMIUM=%s, STATUS=%s, CUSTOMER_ID=%s
                   WHERE AUTO_POLICY_ID=%s""",
                (data['start'], data['end'], data['premium'], data['status'], data['cid'], pid)
            )
            conn.commit()
            flash('Auto policy updated.', 'success')
            return redirect(url_for('policies.auto_list'))
        except Exception as e:
            conn.rollback()
            flash(f'Error: {e}', 'danger')
        finally:
            cur.close()
    return render_template('policies/auto_form.html', action='Edit',
                           policy=policy, customers=customers)


@policies_bp.route('/auto-policies/<int:pid>/delete', methods=['POST'])
@login_required
@employee_required
def auto_delete(pid):
    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute("DELETE FROM NTV_AUTO_POLICY WHERE AUTO_POLICY_ID=%s", (pid,))
        conn.commit()
        flash('Auto policy deleted.', 'success')
    except Exception as e:
        conn.rollback()
        flash(f'Cannot delete — {e}', 'danger')
    finally:
        cur.close()
    return redirect(url_for('policies.auto_list'))


# ── helpers ───────────────────────────────────────────────────────────────────

def _parse_home_policy():
    start   = request.form.get('start_date', '')
    end     = request.form.get('end_date', '')
    premium = request.form.get('premium', '')
    status  = request.form.get('status', '')
    cid     = request.form.get('customer_id', '')
    if not all([start, end, premium, status, cid]):
        flash('All fields are required.', 'danger')
        return None
    try:
        premium = float(premium)
        cid = int(cid)
    except ValueError:
        flash('Invalid numeric value.', 'danger')
        return None
    if status not in ('C', 'E'):
        flash('Invalid status.', 'danger')
        return None
    return dict(start=start, end=end, premium=premium, status=status, cid=cid)


def _parse_auto_policy():
    start   = request.form.get('start_date', '')
    end     = request.form.get('end_date', '')
    premium = request.form.get('premium', '')
    status  = request.form.get('status', '')
    cid     = request.form.get('customer_id', '')
    if not all([start, end, premium, status, cid]):
        flash('All fields are required.', 'danger')
        return None
    try:
        premium = float(premium)
        cid = int(cid)
    except ValueError:
        flash('Invalid numeric value.', 'danger')
        return None
    if status not in ('C', 'E'):
        flash('Invalid status.', 'danger')
        return None
    return dict(start=start, end=end, premium=premium, status=status, cid=cid)

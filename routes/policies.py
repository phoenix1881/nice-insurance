import calendar
from datetime import date, timedelta
from functools import wraps
from flask import Blueprint, render_template, redirect, url_for, flash, request, abort, jsonify
from flask_login import login_required, current_user
from db import query, get_db

policies_bp = Blueprint('policies', __name__)


# ════════════════════════════════════════════════════════
#  Invoice auto-generation helper
# ════════════════════════════════════════════════════════

def _generate_invoices(cur, policy_type, policy_id, premium, start_date, end_date):
    """
    Auto-generate monthly installment invoices for a newly activated policy.
    policy_type: 'H' for home, 'A' for auto.
    Invoices are dated the 1st of each coverage month; due on the 15th.
    """
    if isinstance(start_date, str):
        start_date = date.fromisoformat(start_date)
    if isinstance(end_date, str):
        end_date = date.fromisoformat(end_date)

    months = (end_date.year - start_date.year) * 12 + (end_date.month - start_date.month)
    if months < 1:
        months = 1

    monthly_amt = round(float(premium) / months, 2)
    inv_date = start_date.replace(day=1)

    for i in range(months):
        # Last invoice absorbs any rounding remainder
        amt = monthly_amt if i < months - 1 else round(float(premium) - monthly_amt * (months - 1), 2)
        due_date = inv_date.replace(day=min(15, calendar.monthrange(inv_date.year, inv_date.month)[1]))

        if policy_type == 'H':
            cur.execute(
                "INSERT INTO NTV_HOME_INVOICE (INVOICE_DATE, DUE_DATE, PAYMENT_DUE, HOME_POLICY_ID) "
                "VALUES (%s, %s, %s, %s)",
                (inv_date, due_date, amt, policy_id)
            )
        else:
            cur.execute(
                "INSERT INTO NTV_AUTO_INVOICE (INVOICE_DATE, DUE_DATE, PAYMENT_DUE, AUTO_POLICY_ID) "
                "VALUES (%s, %s, %s, %s)",
                (inv_date, due_date, amt, policy_id)
            )

        # Advance to next month
        m = inv_date.month + 1
        y = inv_date.year + (1 if m > 12 else 0)
        m = m if m <= 12 else 1
        inv_date = inv_date.replace(year=y, month=m, day=1)


def employee_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_employee:
            abort(403)
        return f(*args, **kwargs)
    return decorated


# ════════════════════════════════════════════════════════
#  AJAX helpers — JSON endpoints for dynamic forms
# ════════════════════════════════════════════════════════

@policies_bp.route('/api/customer/<int:cid>/vehicles')
@login_required
@employee_required
def api_customer_vehicles(cid):
    """Return vehicles + their drivers for all auto policies of a customer."""
    rows = query(
        """SELECT v.VEHICLE_ID, v.VEHICLE_VIN, v.VEHICLE_MAKE, v.VEHICLE_MODEL,
                  v.VEHICLE_YEAR, v.VEHICLE_STATUS, v.AUTO_POLICY_ID,
                  d.DRIVER_ID, d.LICENSE_NUM, d.DRIVER_FNAME, d.DRIVER_LNAME, d.DRIVER_DOB
           FROM NTV_VEHICLE v
           JOIN NTV_AUTO_POLICY ap ON ap.AUTO_POLICY_ID = v.AUTO_POLICY_ID
           LEFT JOIN NTV_DRIVER d ON d.VEHICLE_ID = v.VEHICLE_ID
           WHERE ap.CUSTOMER_ID = %s
           ORDER BY v.VEHICLE_ID DESC""",
        (cid,)
    )
    # Group drivers under vehicles
    vehicles = {}
    for r in rows:
        vid = r['VEHICLE_ID']
        if vid not in vehicles:
            vehicles[vid] = {
                'id': vid,
                'vin': r['VEHICLE_VIN'],
                'make': r['VEHICLE_MAKE'],
                'model': r['VEHICLE_MODEL'],
                'year': r['VEHICLE_YEAR'],
                'status': r['VEHICLE_STATUS'],
                'policy_id': r['AUTO_POLICY_ID'],
                'drivers': []
            }
        if r['DRIVER_ID']:
            vehicles[vid]['drivers'].append({
                'id': r['DRIVER_ID'],
                'license': r['LICENSE_NUM'],
                'fname': r['DRIVER_FNAME'],
                'lname': r['DRIVER_LNAME'],
                'dob': str(r['DRIVER_DOB']) if r['DRIVER_DOB'] else ''
            })
    return jsonify(list(vehicles.values()))


@policies_bp.route('/api/customer/<int:cid>/homes')
@login_required
@employee_required
def api_customer_homes(cid):
    """Return existing homes/properties for a customer's home policies."""
    rows = query(
        """SELECT h.HOME_ID, h.PURCHASE_DATE, h.PURCHASE_VALUE, h.HOME_AREA,
                  h.HOME_TYPE, h.AUTO_FIRE_NOTIF, h.HOME_SECURITY_SYSTEM,
                  h.SWIMMING_POOL, h.BASEMENT, h.HOME_POLICY_ID
           FROM NTV_HOME h
           JOIN NTV_HOME_POLICY hp ON hp.HOME_POLICY_ID = h.HOME_POLICY_ID
           WHERE hp.CUSTOMER_ID = %s
           ORDER BY h.HOME_ID DESC""",
        (cid,)
    )
    result = []
    for r in rows:
        result.append({
            'id': r['HOME_ID'],
            'purchase_date': str(r['PURCHASE_DATE']) if r['PURCHASE_DATE'] else '',
            'purchase_value': float(r['PURCHASE_VALUE']),
            'home_area': float(r['HOME_AREA']),
            'home_type': r['HOME_TYPE'],
            'auto_fire_notif': bool(r['AUTO_FIRE_NOTIF']),
            'home_security_system': bool(r['HOME_SECURITY_SYSTEM']),
            'swimming_pool': r['SWIMMING_POOL'] or '',
            'basement': bool(r['BASEMENT']),
            'policy_id': r['HOME_POLICY_ID']
        })
    return jsonify(result)


@policies_bp.route('/api/check/vin/<vin>')
@login_required
@employee_required
def api_check_vin(vin):
    """Check if a VIN already exists; return vehicle info if so."""
    row = query(
        """SELECT v.*, c.CUSTOMER_FNAME, c.CUSTOMER_LNAME
           FROM NTV_VEHICLE v
           JOIN NTV_AUTO_POLICY ap ON ap.AUTO_POLICY_ID = v.AUTO_POLICY_ID
           JOIN NTV_CUSTOMER c ON c.CUSTOMER_ID = ap.CUSTOMER_ID
           WHERE v.VEHICLE_VIN = %s""",
        (vin.upper(),), one=True
    )
    if row:
        return jsonify({
            'exists': True,
            'vehicle_id': row['VEHICLE_ID'],
            'make': row['VEHICLE_MAKE'],
            'model': row['VEHICLE_MODEL'],
            'year': row['VEHICLE_YEAR'],
            'owner': f"{row['CUSTOMER_FNAME']} {row['CUSTOMER_LNAME']}"
        })
    return jsonify({'exists': False})


@policies_bp.route('/api/check/license/<lic>')
@login_required
@employee_required
def api_check_license(lic):
    """Check if a driver license already exists."""
    row = query(
        "SELECT * FROM NTV_DRIVER WHERE LICENSE_NUM = %s",
        (lic.upper(),), one=True
    )
    if row:
        return jsonify({
            'exists': True,
            'driver_id': row['DRIVER_ID'],
            'fname': row['DRIVER_FNAME'],
            'lname': row['DRIVER_LNAME'],
            'dob': str(row['DRIVER_DOB']) if row['DRIVER_DOB'] else ''
        })
    return jsonify({'exists': False})


# ════════════════════════════════════════════════════════
#  CUSTOMER APPLY LANDING + ACTIVATION
# ════════════════════════════════════════════════════════

@policies_bp.route('/apply')
@login_required
def customer_apply():
    """Landing page shown to a newly registered customer — lets them apply for home/auto/both."""
    if current_user.is_employee:
        return redirect(url_for('dashboard_bp.dashboard'))
    cid = current_user.customer_id
    customer = query("SELECT * FROM NTV_CUSTOMER WHERE CUSTOMER_ID=%s", (cid,), one=True)
    pending_home = query(
        "SELECT COUNT(*) AS n FROM NTV_HOME_POLICY WHERE CUSTOMER_ID=%s AND STATUS='P'", (cid,), one=True
    )['n']
    pending_auto = query(
        "SELECT COUNT(*) AS n FROM NTV_AUTO_POLICY WHERE CUSTOMER_ID=%s AND STATUS='P'", (cid,), one=True
    )['n']
    return render_template('policies/customer_apply.html',
                           customer=customer,
                           pending_home=pending_home,
                           pending_auto=pending_auto)


@policies_bp.route('/home-policies/<int:pid>/activate', methods=['GET', 'POST'])
@login_required
@employee_required
def home_activate(pid):
    """Employee sets premium + finalises dates, activates policy, generates invoices."""
    policy = query(
        """SELECT hp.*, c.CUSTOMER_FNAME, c.CUSTOMER_LNAME
           FROM NTV_HOME_POLICY hp
           JOIN NTV_CUSTOMER c ON c.CUSTOMER_ID = hp.CUSTOMER_ID
           WHERE hp.HOME_POLICY_ID=%s AND hp.STATUS='P'""",
        (pid,), one=True
    )
    if not policy:
        flash('Pending policy not found.', 'danger')
        return redirect(url_for('dashboard_bp.dashboard'))

    if request.method == 'POST':
        premium    = request.form.get('premium', '').strip()
        start_date = request.form.get('start_date', '').strip()
        end_date   = request.form.get('end_date', '').strip()
        errors = []
        if not all([premium, start_date, end_date]):
            errors.append('All fields are required.')
        try:
            premium_f = float(premium)
            sd = date.fromisoformat(start_date)
            ed = date.fromisoformat(end_date)
            if sd < date.today():
                errors.append('Start date cannot be in the past.')
            if ed <= sd:
                errors.append('End date must be after start date.')
        except (ValueError, TypeError):
            errors.append('Invalid date or premium value.')
            sd = ed = None

        if errors:
            for e in errors:
                flash(e, 'danger')
            return render_template('policies/activate_home.html', policy=policy)

        conn = get_db()
        cur  = conn.cursor()
        try:
            cur.execute(
                "UPDATE NTV_HOME_POLICY SET STATUS='C', PREMIUM_AMOUNT=%s, "
                "START_DATE=%s, END_DATE=%s WHERE HOME_POLICY_ID=%s",
                (premium_f, start_date, end_date, pid)
            )
            _generate_invoices(cur, 'H', pid, premium_f, sd, ed)
            conn.commit()
            flash(f'Policy #{pid} activated! Monthly invoices have been generated.', 'success')
            return redirect(url_for('policies.home_list'))
        except Exception as e:
            conn.rollback()
            flash(f'Error activating policy: {e}', 'danger')
        finally:
            cur.close()

    return render_template('policies/activate_home.html', policy=policy, today=date.today().isoformat())


@policies_bp.route('/auto-policies/<int:pid>/activate', methods=['GET', 'POST'])
@login_required
@employee_required
def auto_activate(pid):
    """Employee sets premium + finalises dates, activates auto policy, generates invoices."""
    policy = query(
        """SELECT ap.*, c.CUSTOMER_FNAME, c.CUSTOMER_LNAME
           FROM NTV_AUTO_POLICY ap
           JOIN NTV_CUSTOMER c ON c.CUSTOMER_ID = ap.CUSTOMER_ID
           WHERE ap.AUTO_POLICY_ID=%s AND ap.STATUS='P'""",
        (pid,), one=True
    )
    if not policy:
        flash('Pending policy not found.', 'danger')
        return redirect(url_for('dashboard_bp.dashboard'))

    if request.method == 'POST':
        premium    = request.form.get('premium', '').strip()
        start_date = request.form.get('start_date', '').strip()
        end_date   = request.form.get('end_date', '').strip()
        errors = []
        if not all([premium, start_date, end_date]):
            errors.append('All fields are required.')
        try:
            premium_f = float(premium)
            sd = date.fromisoformat(start_date)
            ed = date.fromisoformat(end_date)
            if sd < date.today():
                errors.append('Start date cannot be in the past.')
            if ed <= sd:
                errors.append('End date must be after start date.')
        except (ValueError, TypeError):
            errors.append('Invalid date or premium value.')
            sd = ed = None

        if errors:
            for e in errors:
                flash(e, 'danger')
            return render_template('policies/activate_auto.html', policy=policy)

        conn = get_db()
        cur  = conn.cursor()
        try:
            cur.execute(
                "UPDATE NTV_AUTO_POLICY SET STATUS='C', AUTO_PREMIUM=%s, "
                "START_DATE=%s, END_DATE=%s WHERE AUTO_POLICY_ID=%s",
                (premium_f, start_date, end_date, pid)
            )
            _generate_invoices(cur, 'A', pid, premium_f, sd, ed)
            conn.commit()
            flash(f'Auto policy #{pid} activated! Monthly invoices have been generated.', 'success')
            return redirect(url_for('policies.auto_list'))
        except Exception as e:
            conn.rollback()
            flash(f'Error activating policy: {e}', 'danger')
        finally:
            cur.close()

    return render_template('policies/activate_auto.html', policy=policy, today=date.today().isoformat())


# ════════════════════════════════════════════════════════
#  HOME POLICIES
# ════════════════════════════════════════════════════════

@policies_bp.route('/home-policies')
@login_required
@employee_required
def home_list():
    rows = query(
        """SELECT hp.*, c.CUSTOMER_FNAME, c.CUSTOMER_LNAME, c.CUSTOMER_ID,
                  COUNT(h.HOME_ID) AS home_count
           FROM NTV_HOME_POLICY hp
           JOIN NTV_CUSTOMER c ON c.CUSTOMER_ID = hp.CUSTOMER_ID
           LEFT JOIN NTV_HOME h ON h.HOME_POLICY_ID = hp.HOME_POLICY_ID
           GROUP BY hp.HOME_POLICY_ID, c.CUSTOMER_FNAME, c.CUSTOMER_LNAME, c.CUSTOMER_ID
           ORDER BY hp.HOME_POLICY_ID DESC"""
    )
    return render_template('policies/home_list.html', policies=rows)


@policies_bp.route('/apply/home', methods=['GET', 'POST'])
@login_required
def home_apply():
    """
    Single-flow form: creates home policy + ONE OR MORE properties (NTV_HOME)
    in a single transaction. Multiple homes can be insured under one policy.
    Customers create PENDING (P) policies — no premium; employees create active (C) ones.
    Supports reusing existing homes from the customer's previous policies.
    """
    is_employee = current_user.is_employee
    if is_employee:
        customers = query(
            "SELECT CUSTOMER_ID, CUSTOMER_FNAME, CUSTOMER_LNAME FROM NTV_CUSTOMER "
            "WHERE CUST_TYPE IN ('H','B') ORDER BY CUSTOMER_LNAME"
        )
    else:
        cust = query(
            "SELECT CUSTOMER_ID, CUSTOMER_FNAME, CUSTOMER_LNAME, CUST_TYPE FROM NTV_CUSTOMER "
            "WHERE CUSTOMER_ID=%s",
            (current_user.customer_id,), one=True
        )
        if not cust:
            flash('Customer account not found.', 'danger')
            return redirect(url_for('dashboard_bp.dashboard'))
        if cust['CUST_TYPE'] not in ('H', 'B'):
            flash('Your account is set up for auto insurance only. You are not eligible to apply for home insurance.', 'danger')
            return redirect(url_for('dashboard_bp.dashboard'))
        customers = [cust]

    if request.method == 'POST':
        # ── Policy fields ────────────────────────────────────────────────────
        if is_employee:
            cid     = request.form.get('customer_id', '').strip()
            premium = request.form.get('premium', '').strip()
            status  = request.form.get('status', 'C')
        else:
            cid     = str(current_user.customer_id)
            premium = '0'      # set by employee on activation
            status  = 'P'      # pending — employee must activate

        start   = request.form.get('start_date', '').strip()
        end     = request.form.get('end_date', '').strip()

        # ── Single property fields ───────────────────────────────────────────
        pd = request.form.get('purchase_date', '').strip()
        pv = request.form.get('purchase_value', '').strip()
        ha = request.form.get('home_area', '').strip()
        ht = request.form.get('home_type', '').strip()
        pl = request.form.get('swimming_pool', '').strip()
        auto_fire = 1 if request.form.get('auto_fire_notif') else 0
        security  = 1 if request.form.get('home_security_system') else 0
        basement  = 1 if request.form.get('basement') else 0

        errors = []
        if not all([cid, start, end]):
            errors.append('Customer, start date, and end date are required.')
        if is_employee and not premium:
            errors.append('Premium is required.')

        if not all([pd, pv, ha, ht]):
            errors.append('All property fields are required.')

        try:
            cid     = int(cid)
            premium = float(premium)
            pv_f    = float(pv) if pv else 0
            ha_f    = float(ha) if ha else 0
        except (ValueError, TypeError):
            errors.append('Invalid numeric value.')

        if ht and ht not in ('S', 'M', 'C', 'T'):
            errors.append('Invalid home type.')
        if pl and pl not in ('U', 'O', 'I', 'M'):
            errors.append('Invalid swimming pool value.')

        if is_employee and status not in ('C', 'E', 'P'):
            errors.append('Invalid policy status.')

        if not is_employee and start:
            try:
                if date.fromisoformat(start) < date.today():
                    errors.append('Start date must be today or a future date.')
            except ValueError:
                errors.append('Invalid start date.')

        # Duplicate detection
        if not errors:
            dup = query(
                """SELECT h.HOME_ID FROM NTV_HOME h
                   JOIN NTV_HOME_POLICY hp ON h.HOME_POLICY_ID=hp.HOME_POLICY_ID
                   WHERE hp.CUSTOMER_ID=%s
                     AND h.PURCHASE_DATE=%s AND h.PURCHASE_VALUE=%s
                     AND h.HOME_AREA=%s AND h.HOME_TYPE=%s""",
                (cid, pd, pv_f, ha_f, ht), one=True
            )
            if dup:
                errors.append(f'A property with these exact details already exists for this customer (Home #{dup["HOME_ID"]}).')

        if errors:
            for e in errors:
                flash(e, 'danger')
            return render_template('policies/home_apply.html',
                                   customers=customers, is_employee=is_employee,
                                   today=date.today().isoformat(),
                                   preselect_cid=request.form.get('customer_id',''))

        conn = get_db()
        cur  = conn.cursor()
        try:
            # 1. Create the home policy
            cur.execute(
                "INSERT INTO NTV_HOME_POLICY (START_DATE,END_DATE,PREMIUM_AMOUNT,STATUS,CUSTOMER_ID) "
                "VALUES (%s,%s,%s,%s,%s)",
                (start, end, float(premium), status, int(cid))
            )
            policy_id = cur.lastrowid

            # 2. Insert the property
            cur.execute(
                """INSERT INTO NTV_HOME
                   (PURCHASE_DATE,PURCHASE_VALUE,HOME_AREA,HOME_TYPE,
                    AUTO_FIRE_NOTIF,HOME_SECURITY_SYSTEM,SWIMMING_POOL,BASEMENT,HOME_POLICY_ID)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (pd, pv_f, ha_f, ht, auto_fire, security, pl or None, basement, policy_id)
            )

            # 3. Auto-generate invoices if status is 'C'
            if status == 'C':
                _generate_invoices(cur, 'H', policy_id, float(premium),
                                   date.fromisoformat(start), date.fromisoformat(end))

            conn.commit()
            if status == 'P':
                flash(
                    'Home insurance application submitted! '
                    'An employee will review and set your premium.',
                    'success'
                )
                return redirect(url_for('policies.customer_apply'))
            flash(
                f'Home insurance policy #{policy_id} created with 1 property and invoices generated!',
                'success'
            )
            return redirect(url_for('policies.home_list'))
        except Exception as e:
            conn.rollback()
            flash(f'Error creating policy: {e}', 'danger')
        finally:
            cur.close()

    preselect_cid = request.args.get('cid', '')
    existing_homes = query(
        """SELECT h.HOME_ID, h.PURCHASE_DATE, h.PURCHASE_VALUE, h.HOME_AREA,
                  h.HOME_TYPE, h.AUTO_FIRE_NOTIF, h.HOME_SECURITY_SYSTEM,
                  h.SWIMMING_POOL, h.BASEMENT,
                  c.CUSTOMER_FNAME, c.CUSTOMER_LNAME
           FROM NTV_HOME h
           JOIN NTV_HOME_POLICY hp ON hp.HOME_POLICY_ID = h.HOME_POLICY_ID
           JOIN NTV_CUSTOMER c ON c.CUSTOMER_ID = hp.CUSTOMER_ID
           ORDER BY c.CUSTOMER_LNAME, h.HOME_ID DESC"""
    )
    return render_template('policies/home_apply.html', customers=customers,
                           is_employee=is_employee, today=date.today().isoformat(),
                           preselect_cid=preselect_cid, existing_homes=existing_homes)


@policies_bp.route('/home-policies/<int:pid>/edit', methods=['GET', 'POST'])
@login_required
@employee_required
def home_edit(pid):
    policy = query("SELECT * FROM NTV_HOME_POLICY WHERE HOME_POLICY_ID=%s", (pid,), one=True)
    if not policy:
        abort(404)
    customers = query(
        "SELECT CUSTOMER_ID, CUSTOMER_FNAME, CUSTOMER_LNAME FROM NTV_CUSTOMER "
        "ORDER BY CUSTOMER_LNAME"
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
    confirm = request.form.get('confirm_text', '').strip()
    if confirm != 'DELETE':
        flash('Deletion cancelled — type DELETE in the confirmation box to proceed.', 'warning')
        return redirect(url_for('policies.home_list'))
    conn = get_db()
    cur = conn.cursor()
    try:
        # Cascade: payments → invoices → homes → policy
        cur.execute("DELETE p FROM NTV_HOME_PAYMENT p JOIN NTV_HOME_INVOICE i ON p.INVOICE_ID=i.INVOICE_ID WHERE i.HOME_POLICY_ID=%s", (pid,))
        cur.execute("DELETE FROM NTV_HOME_INVOICE WHERE HOME_POLICY_ID=%s", (pid,))
        cur.execute("DELETE FROM NTV_HOME WHERE HOME_POLICY_ID=%s", (pid,))
        cur.execute("DELETE FROM NTV_HOME_POLICY WHERE HOME_POLICY_ID=%s", (pid,))
        conn.commit()
        flash(f'Home policy #{pid} and all associated records deleted.', 'success')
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


@policies_bp.route('/auto-policies/<int:pid>/edit', methods=['GET', 'POST'])
@login_required
@employee_required
def auto_edit(pid):
    policy = query("SELECT * FROM NTV_AUTO_POLICY WHERE AUTO_POLICY_ID=%s", (pid,), one=True)
    if not policy:
        abort(404)
    customers = query(
        "SELECT CUSTOMER_ID, CUSTOMER_FNAME, CUSTOMER_LNAME FROM NTV_CUSTOMER "
        "ORDER BY CUSTOMER_LNAME"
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
    confirm = request.form.get('confirm_text', '').strip()
    if confirm != 'DELETE':
        flash('Deletion cancelled — type DELETE in the confirmation box to proceed.', 'warning')
        return redirect(url_for('policies.auto_list'))
    conn = get_db()
    cur = conn.cursor()
    try:
        # Cascade: payments → invoices → drivers → vehicles → policy
        cur.execute("DELETE p FROM NTV_AUTO_PAYMENT p JOIN NTV_AUTO_INVOICE i ON p.INVOICE_ID=i.INVOICE_ID WHERE i.AUTO_POLICY_ID=%s", (pid,))
        cur.execute("DELETE FROM NTV_AUTO_INVOICE WHERE AUTO_POLICY_ID=%s", (pid,))
        cur.execute("DELETE d FROM NTV_DRIVER d JOIN NTV_VEHICLE v ON d.VEHICLE_ID=v.VEHICLE_ID WHERE v.AUTO_POLICY_ID=%s", (pid,))
        cur.execute("DELETE FROM NTV_VEHICLE WHERE AUTO_POLICY_ID=%s", (pid,))
        cur.execute("DELETE FROM NTV_AUTO_POLICY WHERE AUTO_POLICY_ID=%s", (pid,))
        conn.commit()
        flash(f'Auto policy #{pid} and all associated records deleted.', 'success')
    except Exception as e:
        conn.rollback()
        flash(f'Cannot delete — {e}', 'danger')
    finally:
        cur.close()
    return redirect(url_for('policies.auto_list'))


# ── COMBINED: New Auto Insurance Application (policy + vehicle + driver) ─────

@policies_bp.route('/apply/auto', methods=['GET', 'POST'])
@login_required
def auto_apply():
    """
    One-step form: creates auto policy + vehicle + driver in a single transaction.
    Employees can pick any eligible customer and reuse existing vehicles/drivers.
    Customers get assigned to themselves.
    """
    if current_user.is_employee:
        customers = query(
            "SELECT CUSTOMER_ID, CUSTOMER_FNAME, CUSTOMER_LNAME FROM NTV_CUSTOMER "
            "WHERE CUST_TYPE IN ('A','B') ORDER BY CUSTOMER_LNAME"
        )
    else:
        cust = query(
            "SELECT CUSTOMER_ID, CUSTOMER_FNAME, CUSTOMER_LNAME, CUST_TYPE FROM NTV_CUSTOMER "
            "WHERE CUSTOMER_ID = %s",
            (current_user.customer_id,), one=True
        )
        if not cust:
            flash('Customer account not found.', 'danger')
            return redirect(url_for('dashboard_bp.dashboard'))
        if cust['CUST_TYPE'] not in ('A', 'B'):
            flash('Your account is set up for home insurance only. You are not eligible to apply for auto insurance.', 'danger')
            return redirect(url_for('dashboard_bp.dashboard'))
        customers = [cust]

    is_employee = current_user.is_employee

    if request.method == 'POST':
        # ── Policy fields ────────────────────────────────────────────────────
        if is_employee:
            cid     = request.form.get('customer_id', '').strip()
            premium = request.form.get('premium', '')
            status  = request.form.get('status', 'C')
        else:
            cid     = str(current_user.customer_id)
            premium = '0'
            status  = 'P'

        start   = request.form.get('start_date', '')
        end     = request.form.get('end_date', '')

        # ── Vehicle fields (single vehicle) ─────────────────────────────────
        vin      = request.form.get('vin', '').strip().upper()
        make     = request.form.get('make', '').strip()
        model    = request.form.get('model', '').strip()
        year     = request.form.get('year', '').strip()
        vstatus  = request.form.get('vstatus', '').strip()

        # ── Driver fields ────────────────────────────────────────────────────
        lic    = request.form.get('license_num', '').strip().upper()
        dfname = request.form.get('driver_fname', '').strip()
        dlname = request.form.get('driver_lname', '').strip()
        dob    = request.form.get('driver_dob', '').strip()

        # ── Validation ───────────────────────────────────────────────────────
        errors = []
        if not all([cid, start, end]):
            errors.append('Customer, start date, and end date are required.')
        if is_employee and not premium:
            errors.append('Premium is required.')

        if not vin:
            errors.append('Vehicle is required.')
        elif len(vin) != 17:
            errors.append('VIN must be exactly 17 characters.')
        elif query("SELECT 1 FROM NTV_VEHICLE WHERE VEHICLE_VIN=%s", (vin,), one=True):
            errors.append(f'VIN {vin} already exists in the database.')

        if vstatus not in ('L', 'F', 'O'):
            errors.append('Invalid ownership status.')

        if not all([lic, dfname, dlname, dob]):
            errors.append('All primary driver fields are required.')

        if is_employee and status not in ('C', 'E', 'P'):
            errors.append('Invalid policy status.')

        if not is_employee and start:
            try:
                if date.fromisoformat(start) < date.today():
                    errors.append('Start date must be today or a future date.')
            except ValueError:
                errors.append('Invalid start date.')

        try:
            cid     = int(cid)
            premium = float(premium)
            year    = int(year)
        except (ValueError, TypeError):
            errors.append('Invalid numeric value in form.')

        if current_user.is_customer and int(cid) != current_user.customer_id:
            abort(403)

        if errors:
            for e in errors:
                flash(e, 'danger')
            return render_template('policies/auto_apply.html',
                                   customers=customers, is_employee=is_employee,
                                   today=date.today().isoformat(),
                                   preselect_cid=request.form.get('customer_id',''))

        # ── Single transaction: policy + vehicle + primary driver ────────────
        conn = get_db()
        cur  = conn.cursor()
        try:
            # 1. Create auto policy
            cur.execute(
                "INSERT INTO NTV_AUTO_POLICY (START_DATE,END_DATE,AUTO_PREMIUM,STATUS,CUSTOMER_ID) "
                "VALUES (%s,%s,%s,%s,%s)",
                (start, end, float(premium), status, int(cid))
            )
            policy_id = cur.lastrowid

            # 2. Insert vehicle
            cur.execute(
                "INSERT INTO NTV_VEHICLE "
                "(VEHICLE_VIN,VEHICLE_MAKE,VEHICLE_MODEL,VEHICLE_YEAR,VEHICLE_STATUS,AUTO_POLICY_ID) "
                "VALUES (%s,%s,%s,%s,%s,%s)",
                (vin, make, model, year, vstatus, policy_id)
            )
            vehicle_id = cur.lastrowid

            # 3. Insert primary driver
            cur.execute(
                "INSERT INTO NTV_DRIVER "
                "(LICENSE_NUM,DRIVER_FNAME,DRIVER_LNAME,DRIVER_DOB,VEHICLE_ID) "
                "VALUES (%s,%s,%s,%s,%s)",
                (lic, dfname, dlname, dob, vehicle_id)
            )

            # 4. Auto-generate invoices if activating directly
            if status == 'C':
                _generate_invoices(cur, 'A', policy_id, float(premium),
                                   date.fromisoformat(start), date.fromisoformat(end))

            conn.commit()
            if status == 'P':
                flash(
                    'Auto insurance application submitted! '
                    'An employee will review and set your premium.',
                    'success'
                )
                return redirect(url_for('policies.customer_apply'))
            flash(
                f'Auto policy #{policy_id} created with 1 vehicle and invoices generated!',
                'success'
            )
            return redirect(url_for('policies.auto_list'))
        except Exception as e:
            conn.rollback()
            flash(f'Error creating policy: {e}', 'danger')
        finally:
            cur.close()

    preselect_cid = request.args.get('cid', '')
    # Load ALL vehicles from the database for the prefill dropdown
    v_rows = query(
        """SELECT v.VEHICLE_ID, v.VEHICLE_VIN, v.VEHICLE_MAKE, v.VEHICLE_MODEL,
                  v.VEHICLE_YEAR, v.VEHICLE_STATUS,
                  c.CUSTOMER_FNAME, c.CUSTOMER_LNAME
           FROM NTV_VEHICLE v
           JOIN NTV_AUTO_POLICY ap ON ap.AUTO_POLICY_ID = v.AUTO_POLICY_ID
           JOIN NTV_CUSTOMER c ON c.CUSTOMER_ID = ap.CUSTOMER_ID
           ORDER BY c.CUSTOMER_LNAME, v.VEHICLE_ID DESC"""
    )
    # Load ALL drivers from the database for the prefill dropdown
    d_rows = query(
        """SELECT d.DRIVER_ID, d.LICENSE_NUM, d.DRIVER_FNAME, d.DRIVER_LNAME, d.DRIVER_DOB
           FROM NTV_DRIVER d
           ORDER BY d.DRIVER_LNAME, d.DRIVER_FNAME"""
    )
    return render_template('policies/auto_apply.html', customers=customers,
                           is_employee=is_employee, today=date.today().isoformat(),
                           preselect_cid=preselect_cid,
                           existing_vehicles=v_rows,
                           existing_drivers=d_rows)


# ════════════════════════════════════════════════════════
#  PROPERTIES (NTV_HOME) management
# ════════════════════════════════════════════════════════

@policies_bp.route('/properties')
@login_required
@employee_required
def property_list():
    rows = query(
        """SELECT h.*, hp.START_DATE, hp.END_DATE, hp.STATUS AS POLICY_STATUS,
                  c.CUSTOMER_FNAME, c.CUSTOMER_LNAME, c.CUSTOMER_ID
           FROM NTV_HOME h
           JOIN NTV_HOME_POLICY hp ON hp.HOME_POLICY_ID = h.HOME_POLICY_ID
           JOIN NTV_CUSTOMER c ON c.CUSTOMER_ID = hp.CUSTOMER_ID
           ORDER BY h.HOME_ID DESC"""
    )
    return render_template('properties/list.html', properties=rows)


@policies_bp.route('/properties/<int:hid>/edit', methods=['GET', 'POST'])
@login_required
@employee_required
def property_edit(hid):
    prop = query("SELECT * FROM NTV_HOME WHERE HOME_ID=%s", (hid,), one=True)
    if not prop:
        abort(404)
    home_policies = query(
        """SELECT hp.HOME_POLICY_ID, hp.STATUS, c.CUSTOMER_FNAME, c.CUSTOMER_LNAME
           FROM NTV_HOME_POLICY hp
           JOIN NTV_CUSTOMER c ON c.CUSTOMER_ID = hp.CUSTOMER_ID
           WHERE hp.STATUS IN ('C','P')
              OR hp.HOME_POLICY_ID = %s
           ORDER BY c.CUSTOMER_LNAME""",
        (prop['HOME_POLICY_ID'],)
    )
    if request.method == 'POST':
        data = _parse_home_property()
        if data is None:
            return render_template('properties/form.html', action='Edit',
                                   prop=prop, home_policies=home_policies)
        conn = get_db()
        cur = conn.cursor()
        try:
            cur.execute(
                """UPDATE NTV_HOME SET
                   PURCHASE_DATE=%s, PURCHASE_VALUE=%s, HOME_AREA=%s, HOME_TYPE=%s,
                   AUTO_FIRE_NOTIF=%s, HOME_SECURITY_SYSTEM=%s, SWIMMING_POOL=%s,
                   BASEMENT=%s, HOME_POLICY_ID=%s
                   WHERE HOME_ID=%s""",
                (data['purchase_date'], data['purchase_value'], data['home_area'],
                 data['home_type'], data['auto_fire'], data['security'],
                 data['pool'], data['basement'], data['policy_id'], hid)
            )
            conn.commit()
            flash('Property updated.', 'success')
            return redirect(url_for('policies.property_list'))
        except Exception as e:
            conn.rollback()
            flash(f'Error: {e}', 'danger')
        finally:
            cur.close()
    return render_template('properties/form.html', action='Edit',
                           prop=prop, home_policies=home_policies)


@policies_bp.route('/properties/<int:hid>/delete', methods=['POST'])
@login_required
@employee_required
def property_delete(hid):
    # Block if still linked to a policy
    linked = query(
        "SELECT HOME_POLICY_ID FROM NTV_HOME WHERE HOME_ID=%s", (hid,), one=True
    )
    if linked and linked['HOME_POLICY_ID']:
        flash(
            f'Cannot delete property #{hid} — it is still linked to home policy '
            f'#{linked["HOME_POLICY_ID"]}. Remove it from the policy first.',
            'danger'
        )
        return redirect(url_for('policies.property_list'))
    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute("DELETE FROM NTV_HOME WHERE HOME_ID=%s", (hid,))
        conn.commit()
        flash('Property deleted.', 'success')
    except Exception as e:
        conn.rollback()
        flash(f'Cannot delete — {e}', 'danger')
    finally:
        cur.close()
    return redirect(url_for('policies.property_list'))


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


def _parse_home_property():
    purchase_date  = request.form.get('purchase_date', '').strip()
    purchase_value = request.form.get('purchase_value', '').strip()
    home_area      = request.form.get('home_area', '').strip()
    home_type      = request.form.get('home_type', '').strip()
    auto_fire      = 1 if request.form.get('auto_fire_notif') else 0
    security       = 1 if request.form.get('home_security_system') else 0
    pool           = request.form.get('swimming_pool', '') or None
    basement       = 1 if request.form.get('basement') else 0
    policy_id      = request.form.get('home_policy_id', '').strip()

    if not all([purchase_date, purchase_value, home_area, home_type, policy_id]):
        flash('All required fields must be filled.', 'danger')
        return None
    try:
        purchase_value = float(purchase_value)
        home_area      = float(home_area)
        policy_id      = int(policy_id)
    except ValueError:
        flash('Invalid numeric value.', 'danger')
        return None
    if home_type not in ('S', 'M', 'C', 'T'):
        flash('Invalid home type.', 'danger')
        return None
    if pool and pool not in ('U', 'O', 'I', 'M'):
        flash('Invalid swimming pool value.', 'danger')
        return None
    return dict(purchase_date=purchase_date, purchase_value=purchase_value,
                home_area=home_area, home_type=home_type, auto_fire=auto_fire,
                security=security, pool=pool, basement=basement, policy_id=policy_id)

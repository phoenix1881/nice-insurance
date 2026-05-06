from functools import wraps
from flask import Blueprint, render_template, redirect, url_for, flash, request, abort
from flask_login import login_required, current_user
from db import query, get_db

vehicles_bp = Blueprint('vehicles', __name__)


def employee_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_employee:
            abort(403)
        return f(*args, **kwargs)
    return decorated


# ════════════════════════════════════════════════════════
#  VEHICLES
# ════════════════════════════════════════════════════════

@vehicles_bp.route('/vehicles')
@login_required
@employee_required
def vehicle_list():
    rows = query(
        """SELECT v.*, ap.AUTO_POLICY_ID,
                  c.CUSTOMER_FNAME, c.CUSTOMER_LNAME
           FROM NTV_VEHICLE v
           JOIN NTV_AUTO_POLICY ap ON ap.AUTO_POLICY_ID = v.AUTO_POLICY_ID
           JOIN NTV_CUSTOMER c ON c.CUSTOMER_ID = ap.CUSTOMER_ID
           ORDER BY v.VEHICLE_ID DESC"""
    )
    return render_template('vehicles/list.html', vehicles=rows)


@vehicles_bp.route('/vehicles/new', methods=['GET', 'POST'])
@login_required
@employee_required
def vehicle_create():
    auto_policies = query(
        """SELECT ap.AUTO_POLICY_ID, ap.STATUS, c.CUSTOMER_FNAME, c.CUSTOMER_LNAME
           FROM NTV_AUTO_POLICY ap
           JOIN NTV_CUSTOMER c ON c.CUSTOMER_ID = ap.CUSTOMER_ID
           WHERE ap.STATUS IN ('C','P')
           ORDER BY c.CUSTOMER_LNAME"""
    )
    all_drivers = query(
        """SELECT d.DRIVER_ID, d.LICENSE_NUM, d.DRIVER_FNAME, d.DRIVER_LNAME, d.DRIVER_DOB
           FROM NTV_DRIVER d ORDER BY d.DRIVER_LNAME, d.DRIVER_FNAME"""
    )
    if request.method == 'POST':
        data = _parse_vehicle()
        ddata = _parse_driver_inline()
        if data is None or ddata is None:
            return render_template('vehicles/form.html', action='Create',
                                   vehicle=None, auto_policies=auto_policies,
                                   driver=None, all_drivers=all_drivers)
        conn = get_db()
        cur = conn.cursor()
        try:
            cur.execute(
                """INSERT INTO NTV_VEHICLE
                   (VEHICLE_VIN,VEHICLE_MAKE,VEHICLE_MODEL,VEHICLE_YEAR,VEHICLE_STATUS,AUTO_POLICY_ID)
                   VALUES (%s,%s,%s,%s,%s,%s)""",
                (data['vin'], data['make'], data['model'], data['year'],
                 data['vstatus'], data['policy_id'])
            )
            vid = cur.lastrowid
            cur.execute(
                """INSERT INTO NTV_DRIVER (LICENSE_NUM,DRIVER_FNAME,DRIVER_LNAME,DRIVER_DOB,VEHICLE_ID)
                   VALUES (%s,%s,%s,%s,%s)""",
                (ddata['lic'], ddata['fname'], ddata['lname'], ddata['dob'], vid)
            )
            conn.commit()
            flash('Vehicle and primary driver added.', 'success')
            return redirect(url_for('vehicles.vehicle_list'))
        except Exception as e:
            conn.rollback()
            flash(f'Error: {e}', 'danger')
        finally:
            cur.close()
    return render_template('vehicles/form.html', action='Create',
                           vehicle=None, auto_policies=auto_policies,
                           driver=None, all_drivers=all_drivers)


@vehicles_bp.route('/vehicles/<int:vid>/edit', methods=['GET', 'POST'])
@login_required
@employee_required
def vehicle_edit(vid):
    vehicle = query("SELECT * FROM NTV_VEHICLE WHERE VEHICLE_ID=%s", (vid,), one=True)
    if not vehicle:
        abort(404)
    auto_policies = query(
        """SELECT ap.AUTO_POLICY_ID, ap.STATUS, c.CUSTOMER_FNAME, c.CUSTOMER_LNAME
           FROM NTV_AUTO_POLICY ap
           JOIN NTV_CUSTOMER c ON c.CUSTOMER_ID = ap.CUSTOMER_ID
           WHERE ap.STATUS IN ('C','P')
              OR ap.AUTO_POLICY_ID = %s
           ORDER BY c.CUSTOMER_LNAME""",
        (vehicle['AUTO_POLICY_ID'],)
    )
    driver = query("SELECT * FROM NTV_DRIVER WHERE VEHICLE_ID=%s", (vid,), one=True)
    if request.method == 'POST':
        data = _parse_vehicle()
        if data is None:
            return render_template('vehicles/form.html', action='Edit',
                                   vehicle=vehicle, auto_policies=auto_policies,
                                   driver=driver, all_drivers=[])
        conn = get_db()
        cur = conn.cursor()
        try:
            cur.execute(
                """UPDATE NTV_VEHICLE SET
                   VEHICLE_VIN=%s, VEHICLE_MAKE=%s, VEHICLE_MODEL=%s,
                   VEHICLE_YEAR=%s, VEHICLE_STATUS=%s, AUTO_POLICY_ID=%s
                   WHERE VEHICLE_ID=%s""",
                (data['vin'], data['make'], data['model'], data['year'],
                 data['vstatus'], data['policy_id'], vid)
            )
            conn.commit()
            flash('Vehicle updated.', 'success')
            return redirect(url_for('vehicles.vehicle_list'))
        except Exception as e:
            conn.rollback()
            flash(f'Error: {e}', 'danger')
        finally:
            cur.close()
    return render_template('vehicles/form.html', action='Edit',
                           vehicle=vehicle, auto_policies=auto_policies,
                           driver=driver, all_drivers=[])


@vehicles_bp.route('/vehicles/<int:vid>/delete', methods=['POST'])
@login_required
@employee_required
def vehicle_delete(vid):
    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute("DELETE FROM NTV_VEHICLE WHERE VEHICLE_ID=%s", (vid,))
        conn.commit()
        flash('Vehicle deleted.', 'success')
    except Exception as e:
        conn.rollback()
        flash(f'Cannot delete — {e}', 'danger')
    finally:
        cur.close()
    return redirect(url_for('vehicles.vehicle_list'))


# ════════════════════════════════════════════════════════
#  DRIVERS
# ════════════════════════════════════════════════════════

@vehicles_bp.route('/drivers')
@login_required
@employee_required
def driver_list():
    rows = query(
        """SELECT d.*, v.VEHICLE_VIN, v.VEHICLE_MAKE, v.VEHICLE_MODEL,
                  TIMESTAMPDIFF(YEAR, d.DRIVER_DOB, CURDATE()) AS DRIVER_AGE
           FROM NTV_DRIVER d
           JOIN NTV_VEHICLE v ON v.VEHICLE_ID = d.VEHICLE_ID
           ORDER BY d.DRIVER_ID DESC"""
    )
    return render_template('drivers/list.html', drivers=rows)


@vehicles_bp.route('/drivers/new', methods=['GET', 'POST'])
@login_required
@employee_required
def driver_create():
    vehicles = query(
        "SELECT VEHICLE_ID, VEHICLE_VIN, VEHICLE_MAKE, VEHICLE_MODEL FROM NTV_VEHICLE ORDER BY VEHICLE_ID"
    )
    if request.method == 'POST':
        data = _parse_driver()
        if data is None:
            return render_template('drivers/form.html', action='Create',
                                   driver=None, vehicles=vehicles)
        conn = get_db()
        cur = conn.cursor()
        try:
            cur.execute(
                """INSERT INTO NTV_DRIVER
                   (LICENSE_NUM,DRIVER_FNAME,DRIVER_LNAME,DRIVER_DOB,VEHICLE_ID)
                   VALUES (%s,%s,%s,%s,%s)""",
                (data['lic'], data['fname'], data['lname'], data['dob'], data['vid'])
            )
            conn.commit()
            flash('Driver added.', 'success')
            return redirect(url_for('vehicles.driver_list'))
        except Exception as e:
            conn.rollback()
            flash(f'Error: {e}', 'danger')
        finally:
            cur.close()
    return render_template('drivers/form.html', action='Create',
                           driver=None, vehicles=vehicles)


@vehicles_bp.route('/drivers/<int:did>/edit', methods=['GET', 'POST'])
@login_required
@employee_required
def driver_edit(did):
    driver = query("SELECT * FROM NTV_DRIVER WHERE DRIVER_ID=%s", (did,), one=True)
    if not driver:
        abort(404)
    vehicles = query(
        "SELECT VEHICLE_ID, VEHICLE_VIN, VEHICLE_MAKE, VEHICLE_MODEL FROM NTV_VEHICLE ORDER BY VEHICLE_ID"
    )
    if request.method == 'POST':
        data = _parse_driver()
        if data is None:
            return render_template('drivers/form.html', action='Edit',
                                   driver=driver, vehicles=vehicles)
        conn = get_db()
        cur = conn.cursor()
        try:
            cur.execute(
                """UPDATE NTV_DRIVER SET
                   LICENSE_NUM=%s, DRIVER_FNAME=%s, DRIVER_LNAME=%s,
                   DRIVER_DOB=%s, VEHICLE_ID=%s
                   WHERE DRIVER_ID=%s""",
                (data['lic'], data['fname'], data['lname'], data['dob'], data['vid'], did)
            )
            conn.commit()
            flash('Driver updated.', 'success')
            return redirect(url_for('vehicles.driver_list'))
        except Exception as e:
            conn.rollback()
            flash(f'Error: {e}', 'danger')
        finally:
            cur.close()
    return render_template('drivers/form.html', action='Edit',
                           driver=driver, vehicles=vehicles)


@vehicles_bp.route('/drivers/<int:did>/delete', methods=['POST'])
@login_required
@employee_required
def driver_delete(did):
    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute("DELETE FROM NTV_DRIVER WHERE DRIVER_ID=%s", (did,))
        conn.commit()
        flash('Driver deleted.', 'success')
    except Exception as e:
        conn.rollback()
        flash(f'Cannot delete — {e}', 'danger')
    finally:
        cur.close()
    return redirect(url_for('vehicles.driver_list'))


# ── helpers ───────────────────────────────────────────────────────────────────

def _parse_vehicle():
    vin       = request.form.get('vin', '').strip().upper()
    make      = request.form.get('make', '').strip()
    model     = request.form.get('model', '').strip()
    year      = request.form.get('year', '')
    vstatus   = request.form.get('vstatus', '')
    policy_id = request.form.get('auto_policy_id', '')
    if not all([vin, make, model, year, vstatus, policy_id]):
        flash('All fields are required.', 'danger')
        return None
    if len(vin) != 17:
        flash('VIN must be exactly 17 characters.', 'danger')
        return None
    try:
        year = int(year)
        policy_id = int(policy_id)
    except ValueError:
        flash('Invalid numeric value.', 'danger')
        return None
    if vstatus not in ('L', 'F', 'O'):
        flash('Invalid vehicle status.', 'danger')
        return None
    return dict(vin=vin, make=make, model=model, year=year,
                vstatus=vstatus, policy_id=policy_id)


def _parse_driver():
    lic   = request.form.get('license_num', '').strip().upper()
    fname = request.form.get('fname', '').strip()
    lname = request.form.get('lname', '').strip()
    dob   = request.form.get('dob', '')
    vid   = request.form.get('vehicle_id', '')
    if not all([lic, fname, lname, dob, vid]):
        flash('All fields are required.', 'danger')
        return None
    try:
        vid = int(vid)
    except ValueError:
        flash('Invalid vehicle.', 'danger')
        return None
    return dict(lic=lic, fname=fname, lname=lname, dob=dob, vid=vid)


def _parse_driver_inline():
    """Parse driver fields submitted inline on the vehicle create form."""
    lic   = request.form.get('license_num', '').strip().upper()
    fname = request.form.get('driver_fname', '').strip()
    lname = request.form.get('driver_lname', '').strip()
    dob   = request.form.get('driver_dob', '')
    if not all([lic, fname, lname, dob]):
        flash('Primary driver details are required.', 'danger')
        return None
    return dict(lic=lic, fname=fname, lname=lname, dob=dob)

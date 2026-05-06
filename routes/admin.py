"""
routes/admin.py — Superuser-only administration panel.
  - Manage employees (add / reset password / delete)
  - Accessible only by users with role='superuser'
"""
from functools import wraps

import bcrypt
from flask import Blueprint, render_template, redirect, url_for, flash, request, abort
from flask_login import login_required, current_user

from db import query, get_db

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')


# ── Auth guard ────────────────────────────────────────────────────────────────

def superuser_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_superuser:
            abort(403)
        return f(*args, **kwargs)
    return decorated


# ── Employee list ─────────────────────────────────────────────────────────────

@admin_bp.route('/employees')
@login_required
@superuser_required
def employee_list():
    employees = query(
        "SELECT USER_ID, EMAIL, ROLE, CREATED_AT, LAST_LOGIN_AT "
        "FROM NTV_USERS WHERE ROLE IN ('employee','superuser') "
        "ORDER BY ROLE DESC, EMAIL"
    )
    return render_template('admin/employee_list.html', employees=employees)


# ── Add employee ──────────────────────────────────────────────────────────────

@admin_bp.route('/employees/new', methods=['GET', 'POST'])
@login_required
@superuser_required
def employee_new():
    if request.method == 'POST':
        email    = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '').strip()
        role     = request.form.get('role', 'employee')

        errors = []
        if not email:
            errors.append('Email is required.')
        if len(password) < 8:
            errors.append('Password must be at least 8 characters.')
        if role not in ('employee', 'superuser'):
            errors.append('Invalid role.')

        existing = query("SELECT USER_ID FROM NTV_USERS WHERE EMAIL=%s", (email,), one=True)
        if existing:
            errors.append(f'An account with email {email} already exists.')

        if errors:
            for e in errors:
                flash(e, 'danger')
            return render_template('admin/employee_form.html', action='Add')

        pw_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=12)).decode()
        conn = get_db()
        cur  = conn.cursor()
        try:
            cur.execute(
                "INSERT INTO NTV_USERS (EMAIL, PASSWORD_HASH, ROLE, CUSTOMER_ID) "
                "VALUES (%s, %s, %s, NULL)",
                (email, pw_hash, role)
            )
            conn.commit()
            flash(f'Employee {email} ({role}) created successfully.', 'success')
            return redirect(url_for('admin.employee_list'))
        except Exception as e:
            conn.rollback()
            flash(f'Error creating employee: {e}', 'danger')
        finally:
            cur.close()

    return render_template('admin/employee_form.html', action='Add')


# ── Reset password ────────────────────────────────────────────────────────────

@admin_bp.route('/employees/<int:uid>/reset-password', methods=['POST'])
@login_required
@superuser_required
def employee_reset_pw(uid):
    new_pw = request.form.get('new_password', '').strip()
    if len(new_pw) < 8:
        flash('New password must be at least 8 characters.', 'danger')
        return redirect(url_for('admin.employee_list'))

    pw_hash = bcrypt.hashpw(new_pw.encode(), bcrypt.gensalt(rounds=12)).decode()
    conn = get_db()
    cur  = conn.cursor()
    try:
        cur.execute(
            "UPDATE NTV_USERS SET PASSWORD_HASH=%s, FAILED_ATTEMPTS=0, LOCKED_UNTIL=NULL "
            "WHERE USER_ID=%s AND ROLE IN ('employee','superuser')",
            (pw_hash, uid)
        )
        conn.commit()
        flash('Password reset successfully.', 'success')
    except Exception as e:
        conn.rollback()
        flash(f'Error: {e}', 'danger')
    finally:
        cur.close()
    return redirect(url_for('admin.employee_list'))


# ── Delete employee ───────────────────────────────────────────────────────────

@admin_bp.route('/employees/<int:uid>/delete', methods=['POST'])
@login_required
@superuser_required
def employee_delete(uid):
    # Cannot delete yourself
    if uid == current_user.id:
        flash('You cannot delete your own superuser account.', 'danger')
        return redirect(url_for('admin.employee_list'))

    confirm = request.form.get('confirm_text', '').strip()
    if confirm != 'DELETE':
        flash('Deletion cancelled — type DELETE to confirm.', 'warning')
        return redirect(url_for('admin.employee_list'))

    conn = get_db()
    cur  = conn.cursor()
    try:
        cur.execute(
            "DELETE FROM NTV_USERS WHERE USER_ID=%s AND ROLE IN ('employee','superuser')",
            (uid,)
        )
        conn.commit()
        flash('Employee account deleted.', 'success')
    except Exception as e:
        conn.rollback()
        flash(f'Cannot delete — {e}', 'danger')
    finally:
        cur.close()
    return redirect(url_for('admin.employee_list'))

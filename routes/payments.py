from flask import Blueprint, render_template, redirect, url_for, flash, request, abort
from flask_login import login_required, current_user
from db import query, get_db

payments_bp = Blueprint('payments', __name__)


# ════════════════════════════════════════════════════════
#  HOME PAYMENTS
# ════════════════════════════════════════════════════════

@payments_bp.route('/payments/home')
@login_required
def home_payments():
    if current_user.is_employee:
        rows = query(
            """SELECT hp.*, hi.HOME_POLICY_ID, hi.PAYMENT_DUE,
                      c.CUSTOMER_FNAME, c.CUSTOMER_LNAME
               FROM NTV_HOME_PAYMENT hp
               JOIN NTV_HOME_INVOICE hi ON hi.INVOICE_ID = hp.INVOICE_ID
               JOIN NTV_HOME_POLICY hpol ON hpol.HOME_POLICY_ID = hi.HOME_POLICY_ID
               JOIN NTV_CUSTOMER c ON c.CUSTOMER_ID = hpol.CUSTOMER_ID
               ORDER BY hp.PAYMENT_ID DESC"""
        )
    else:
        cid = current_user.customer_id
        rows = query(
            """SELECT hp.*, hi.HOME_POLICY_ID, hi.PAYMENT_DUE,
                      c.CUSTOMER_FNAME, c.CUSTOMER_LNAME
               FROM NTV_HOME_PAYMENT hp
               JOIN NTV_HOME_INVOICE hi ON hi.INVOICE_ID = hp.INVOICE_ID
               JOIN NTV_HOME_POLICY hpol ON hpol.HOME_POLICY_ID = hi.HOME_POLICY_ID
               JOIN NTV_CUSTOMER c ON c.CUSTOMER_ID = hpol.CUSTOMER_ID
               WHERE hpol.CUSTOMER_ID = %s
               ORDER BY hp.PAYMENT_ID DESC""",
            (cid,)
        )
    return render_template('payments/home_list.html', payments=rows)


@payments_bp.route('/payments/home/new', methods=['GET', 'POST'])
@login_required
def home_payment_create():
    if current_user.is_employee:
        invoices = query(
            """SELECT hi.INVOICE_ID, hi.PAYMENT_DUE, hi.DUE_DATE,
                      c.CUSTOMER_FNAME, c.CUSTOMER_LNAME
               FROM NTV_HOME_INVOICE hi
               JOIN NTV_HOME_POLICY hp ON hp.HOME_POLICY_ID = hi.HOME_POLICY_ID
               JOIN NTV_CUSTOMER c ON c.CUSTOMER_ID = hp.CUSTOMER_ID
               ORDER BY hi.DUE_DATE"""
        )
    else:
        cid = current_user.customer_id
        invoices = query(
            """SELECT hi.INVOICE_ID, hi.PAYMENT_DUE, hi.DUE_DATE,
                      c.CUSTOMER_FNAME, c.CUSTOMER_LNAME
               FROM NTV_HOME_INVOICE hi
               JOIN NTV_HOME_POLICY hp ON hp.HOME_POLICY_ID = hi.HOME_POLICY_ID
               JOIN NTV_CUSTOMER c ON c.CUSTOMER_ID = hp.CUSTOMER_ID
               WHERE hp.CUSTOMER_ID = %s
               ORDER BY hi.DUE_DATE""",
            (cid,)
        )
    if request.method == 'POST':
        data = _parse_payment()
        if data is None:
            return render_template('payments/home_form.html', invoices=invoices)
        if not current_user.is_employee:
            inv = query(
                """SELECT hi.INVOICE_ID FROM NTV_HOME_INVOICE hi
                   JOIN NTV_HOME_POLICY hp ON hp.HOME_POLICY_ID = hi.HOME_POLICY_ID
                   WHERE hi.INVOICE_ID = %s AND hp.CUSTOMER_ID = %s""",
                (data['invoice_id'], current_user.customer_id), one=True
            )
            if not inv:
                abort(403)
        conn = get_db()
        cur = conn.cursor()
        try:
            cur.execute(
                """INSERT INTO NTV_HOME_PAYMENT
                   (PAYMENT_DATE, PAYMENT_AMOUNT, PAYMENT_METHOD, INVOICE_ID)
                   VALUES (%s,%s,%s,%s)""",
                (data['date'], data['amount'], data['method'], data['invoice_id'])
            )
            conn.commit()
            flash('Payment recorded.', 'success')
            return redirect(url_for('payments.home_payments'))
        except Exception as e:
            conn.rollback()
            flash(f'Error: {e}', 'danger')
        finally:
            cur.close()
    return render_template('payments/home_form.html', invoices=invoices)


# ════════════════════════════════════════════════════════
#  AUTO PAYMENTS
# ════════════════════════════════════════════════════════

@payments_bp.route('/payments/auto')
@login_required
def auto_payments():
    if current_user.is_employee:
        rows = query(
            """SELECT ap.*, ai.AUTO_POLICY_ID, ai.PAYMENT_DUE,
                      c.CUSTOMER_FNAME, c.CUSTOMER_LNAME
               FROM NTV_AUTO_PAYMENT ap
               JOIN NTV_AUTO_INVOICE ai ON ai.INVOICE_ID = ap.INVOICE_ID
               JOIN NTV_AUTO_POLICY apol ON apol.AUTO_POLICY_ID = ai.AUTO_POLICY_ID
               JOIN NTV_CUSTOMER c ON c.CUSTOMER_ID = apol.CUSTOMER_ID
               ORDER BY ap.PAYMENT_ID DESC"""
        )
    else:
        cid = current_user.customer_id
        rows = query(
            """SELECT ap.*, ai.AUTO_POLICY_ID, ai.PAYMENT_DUE,
                      c.CUSTOMER_FNAME, c.CUSTOMER_LNAME
               FROM NTV_AUTO_PAYMENT ap
               JOIN NTV_AUTO_INVOICE ai ON ai.INVOICE_ID = ap.INVOICE_ID
               JOIN NTV_AUTO_POLICY apol ON apol.AUTO_POLICY_ID = ai.AUTO_POLICY_ID
               JOIN NTV_CUSTOMER c ON c.CUSTOMER_ID = apol.CUSTOMER_ID
               WHERE apol.CUSTOMER_ID = %s
               ORDER BY ap.PAYMENT_ID DESC""",
            (cid,)
        )
    return render_template('payments/auto_list.html', payments=rows)


@payments_bp.route('/payments/auto/new', methods=['GET', 'POST'])
@login_required
def auto_payment_create():
    if current_user.is_employee:
        invoices = query(
            """SELECT ai.INVOICE_ID, ai.PAYMENT_DUE, ai.DUE_DATE,
                      c.CUSTOMER_FNAME, c.CUSTOMER_LNAME
               FROM NTV_AUTO_INVOICE ai
               JOIN NTV_AUTO_POLICY ap ON ap.AUTO_POLICY_ID = ai.AUTO_POLICY_ID
               JOIN NTV_CUSTOMER c ON c.CUSTOMER_ID = ap.CUSTOMER_ID
               ORDER BY ai.DUE_DATE"""
        )
    else:
        cid = current_user.customer_id
        invoices = query(
            """SELECT ai.INVOICE_ID, ai.PAYMENT_DUE, ai.DUE_DATE,
                      c.CUSTOMER_FNAME, c.CUSTOMER_LNAME
               FROM NTV_AUTO_INVOICE ai
               JOIN NTV_AUTO_POLICY ap ON ap.AUTO_POLICY_ID = ai.AUTO_POLICY_ID
               JOIN NTV_CUSTOMER c ON c.CUSTOMER_ID = ap.CUSTOMER_ID
               WHERE ap.CUSTOMER_ID = %s
               ORDER BY ai.DUE_DATE""",
            (cid,)
        )
    if request.method == 'POST':
        data = _parse_payment()
        if data is None:
            return render_template('payments/auto_form.html', invoices=invoices)
        if not current_user.is_employee:
            inv = query(
                """SELECT ai.INVOICE_ID FROM NTV_AUTO_INVOICE ai
                   JOIN NTV_AUTO_POLICY ap ON ap.AUTO_POLICY_ID = ai.AUTO_POLICY_ID
                   WHERE ai.INVOICE_ID = %s AND ap.CUSTOMER_ID = %s""",
                (data['invoice_id'], current_user.customer_id), one=True
            )
            if not inv:
                abort(403)
        conn = get_db()
        cur = conn.cursor()
        try:
            cur.execute(
                """INSERT INTO NTV_AUTO_PAYMENT
                   (PAYMENT_DATE, PAYMENT_AMOUNT, PAYMENT_METHOD, INVOICE_ID)
                   VALUES (%s,%s,%s,%s)""",
                (data['date'], data['amount'], data['method'], data['invoice_id'])
            )
            conn.commit()
            flash('Payment recorded.', 'success')
            return redirect(url_for('payments.auto_payments'))
        except Exception as e:
            conn.rollback()
            flash(f'Error: {e}', 'danger')
        finally:
            cur.close()
    return render_template('payments/auto_form.html', invoices=invoices)


# ── helpers ───────────────────────────────────────────────────────────────────

def _parse_payment():
    date       = request.form.get('payment_date', '')
    amount     = request.form.get('amount', '')
    method     = request.form.get('method', '')
    invoice_id = request.form.get('invoice_id', '')
    if not all([date, amount, method, invoice_id]):
        flash('All fields are required.', 'danger')
        return None
    try:
        amount     = float(amount)
        invoice_id = int(invoice_id)
    except ValueError:
        flash('Invalid numeric value.', 'danger')
        return None
    if amount <= 0:
        flash('Payment amount must be positive.', 'danger')
        return None
    if method not in ('PayPal', 'Credit', 'Debit', 'Check'):
        flash('Invalid payment method.', 'danger')
        return None
    return dict(date=date, amount=amount, method=method, invoice_id=invoice_id)

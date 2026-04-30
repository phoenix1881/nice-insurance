from flask import Blueprint, render_template, abort
from flask_login import login_required, current_user
from db import query

invoices_bp = Blueprint('invoices', __name__)


@invoices_bp.route('/invoices/home')
@login_required
def home_invoices():
    if current_user.is_employee:
        rows = query(
            """SELECT hi.*, hp.CUSTOMER_ID,
                      c.CUSTOMER_FNAME, c.CUSTOMER_LNAME
               FROM NTV_HOME_INVOICE hi
               JOIN NTV_HOME_POLICY hp ON hp.HOME_POLICY_ID = hi.HOME_POLICY_ID
               JOIN NTV_CUSTOMER c ON c.CUSTOMER_ID = hp.CUSTOMER_ID
               ORDER BY hi.INVOICE_ID DESC"""
        )
    else:
        cid = current_user.customer_id
        rows = query(
            """SELECT hi.*, hp.CUSTOMER_ID,
                      c.CUSTOMER_FNAME, c.CUSTOMER_LNAME
               FROM NTV_HOME_INVOICE hi
               JOIN NTV_HOME_POLICY hp ON hp.HOME_POLICY_ID = hi.HOME_POLICY_ID
               JOIN NTV_CUSTOMER c ON c.CUSTOMER_ID = hp.CUSTOMER_ID
               WHERE hp.CUSTOMER_ID = %s
               ORDER BY hi.INVOICE_ID DESC""",
            (cid,)
        )
    return render_template('invoices/home_list.html', invoices=rows)


@invoices_bp.route('/invoices/auto')
@login_required
def auto_invoices():
    if current_user.is_employee:
        rows = query(
            """SELECT ai.*, ap.CUSTOMER_ID,
                      c.CUSTOMER_FNAME, c.CUSTOMER_LNAME
               FROM NTV_AUTO_INVOICE ai
               JOIN NTV_AUTO_POLICY ap ON ap.AUTO_POLICY_ID = ai.AUTO_POLICY_ID
               JOIN NTV_CUSTOMER c ON c.CUSTOMER_ID = ap.CUSTOMER_ID
               ORDER BY ai.INVOICE_ID DESC"""
        )
    else:
        cid = current_user.customer_id
        rows = query(
            """SELECT ai.*, ap.CUSTOMER_ID,
                      c.CUSTOMER_FNAME, c.CUSTOMER_LNAME
               FROM NTV_AUTO_INVOICE ai
               JOIN NTV_AUTO_POLICY ap ON ap.AUTO_POLICY_ID = ai.AUTO_POLICY_ID
               JOIN NTV_CUSTOMER c ON c.CUSTOMER_ID = ap.CUSTOMER_ID
               WHERE ap.CUSTOMER_ID = %s
               ORDER BY ai.INVOICE_ID DESC""",
            (cid,)
        )
    return render_template('invoices/auto_list.html', invoices=rows)

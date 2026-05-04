from functools import wraps
from flask import Blueprint, render_template, abort
from flask_login import login_required, current_user
from db import query

analytics_bp = Blueprint('analytics', __name__, url_prefix='/analytics')


def employee_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_employee:
            abort(403)
        return f(*args, **kwargs)
    return decorated


@analytics_bp.route('/')
@login_required
@employee_required
def analytics():
    # Q1 — 3-table join: drivers with vehicle VIN and customer name
    q1 = query(
        """SELECT d.DRIVER_ID, d.DRIVER_FNAME, d.DRIVER_LNAME,
                  TIMESTAMPDIFF(YEAR, d.DRIVER_DOB, CURDATE()) AS AGE,
                  v.VEHICLE_VIN, v.VEHICLE_MAKE, v.VEHICLE_MODEL, v.VEHICLE_YEAR,
                  c.CUSTOMER_FNAME, c.CUSTOMER_LNAME
           FROM NTV_DRIVER d
           JOIN NTV_VEHICLE v   ON v.VEHICLE_ID   = d.VEHICLE_ID
           JOIN NTV_AUTO_POLICY ap ON ap.AUTO_POLICY_ID = v.AUTO_POLICY_ID
           JOIN NTV_CUSTOMER c  ON c.CUSTOMER_ID  = ap.CUSTOMER_ID
           ORDER BY c.CUSTOMER_LNAME, d.DRIVER_LNAME"""
    )

    # Q2 — Multi-row subquery: customers with more than one policy
    q2 = query(
        """SELECT c.CUSTOMER_ID, c.CUSTOMER_FNAME, c.CUSTOMER_LNAME,
                  c.CUST_TYPE, c.CITY, c.STATE
           FROM NTV_CUSTOMER c
           WHERE c.CUSTOMER_ID IN (
               SELECT CUSTOMER_ID FROM NTV_HOME_POLICY
               UNION ALL
               SELECT CUSTOMER_ID FROM NTV_AUTO_POLICY
           )
           GROUP BY c.CUSTOMER_ID, c.CUSTOMER_FNAME, c.CUSTOMER_LNAME, c.CUST_TYPE, c.CITY, c.STATE
           HAVING COUNT(*) > 1
           ORDER BY c.CUSTOMER_LNAME"""
    )

    # Q3 — Correlated subquery: home policies above state avg premium
    q3 = query(
        """SELECT hp.HOME_POLICY_ID, hp.PREMIUM_AMOUNT, hp.STATUS,
                  c.CUSTOMER_FNAME, c.CUSTOMER_LNAME, c.STATE,
                  (SELECT AVG(hp2.PREMIUM_AMOUNT)
                   FROM NTV_HOME_POLICY hp2
                   JOIN NTV_CUSTOMER c2 ON c2.CUSTOMER_ID = hp2.CUSTOMER_ID
                   WHERE c2.STATE = c.STATE) AS STATE_AVG
           FROM NTV_HOME_POLICY hp
           JOIN NTV_CUSTOMER c ON c.CUSTOMER_ID = hp.CUSTOMER_ID
           WHERE hp.PREMIUM_AMOUNT > (
               SELECT AVG(hp2.PREMIUM_AMOUNT)
               FROM NTV_HOME_POLICY hp2
               JOIN NTV_CUSTOMER c2 ON c2.CUSTOMER_ID = hp2.CUSTOMER_ID
               WHERE c2.STATE = c.STATE
           )
           ORDER BY c.STATE, hp.PREMIUM_AMOUNT DESC"""
    )

    # Q4 — SET operator (UNION): all policies per customer
    q4 = query(
        """SELECT CUSTOMER_ID, HOME_POLICY_ID AS POLICY_ID, 'Home' AS POLICY_TYPE,
                  START_DATE, END_DATE, PREMIUM_AMOUNT AS PREMIUM, STATUS
           FROM NTV_HOME_POLICY
           UNION
           SELECT CUSTOMER_ID, AUTO_POLICY_ID AS POLICY_ID, 'Auto' AS POLICY_TYPE,
                  START_DATE, END_DATE, AUTO_PREMIUM AS PREMIUM, STATUS
           FROM NTV_AUTO_POLICY
           ORDER BY CUSTOMER_ID, POLICY_TYPE"""
    )

    # Q5 — WITH clause: monthly revenue by policy type
    q5 = query(
        """WITH monthly_home AS (
               SELECT DATE_FORMAT(hp.PAYMENT_DATE, '%Y-%m') AS MONTH,
                      SUM(hp.PAYMENT_AMOUNT) AS REVENUE
               FROM NTV_HOME_PAYMENT hp
               GROUP BY DATE_FORMAT(hp.PAYMENT_DATE, '%Y-%m')
           ),
           monthly_auto AS (
               SELECT DATE_FORMAT(ap.PAYMENT_DATE, '%Y-%m') AS MONTH,
                      SUM(ap.PAYMENT_AMOUNT) AS REVENUE
               FROM NTV_AUTO_PAYMENT ap
               GROUP BY DATE_FORMAT(ap.PAYMENT_DATE, '%Y-%m')
           )
           SELECT COALESCE(h.MONTH, a.MONTH) AS MONTH,
                  COALESCE(h.REVENUE, 0)     AS HOME_REVENUE,
                  COALESCE(a.REVENUE, 0)     AS AUTO_REVENUE,
                  COALESCE(h.REVENUE,0) + COALESCE(a.REVENUE,0) AS TOTAL
           FROM monthly_home h
           LEFT JOIN monthly_auto a ON a.MONTH = h.MONTH
           UNION
           SELECT COALESCE(h.MONTH, a.MONTH),
                  COALESCE(h.REVENUE, 0),
                  COALESCE(a.REVENUE, 0),
                  COALESCE(h.REVENUE,0) + COALESCE(a.REVENUE,0)
           FROM monthly_auto a
           LEFT JOIN monthly_home h ON h.MONTH = a.MONTH
           ORDER BY MONTH DESC
           LIMIT 24"""
    )

    # Q6 — TOP-N: top 10 customers by total premium
    q6 = query(
        """SELECT c.CUSTOMER_ID, c.CUSTOMER_FNAME, c.CUSTOMER_LNAME,
                  COALESCE(SUM(hp.PREMIUM_AMOUNT),0) AS HOME_TOTAL,
                  COALESCE(SUM(ap.AUTO_PREMIUM),0)   AS AUTO_TOTAL,
                  COALESCE(SUM(hp.PREMIUM_AMOUNT),0)
                  + COALESCE(SUM(ap.AUTO_PREMIUM),0) AS GRAND_TOTAL
           FROM NTV_CUSTOMER c
           LEFT JOIN NTV_HOME_POLICY hp ON hp.CUSTOMER_ID = c.CUSTOMER_ID
           LEFT JOIN NTV_AUTO_POLICY  ap ON ap.CUSTOMER_ID = c.CUSTOMER_ID
           GROUP BY c.CUSTOMER_ID, c.CUSTOMER_FNAME, c.CUSTOMER_LNAME
           ORDER BY GRAND_TOTAL DESC
           LIMIT 10"""
    )

    # Q7 — Customer count and total premium by state (for the stacked bar chart)
    q7 = query(
        """SELECT c.STATE,
                  COUNT(DISTINCT c.CUSTOMER_ID)        AS CUSTOMERS,
                  COALESCE(SUM(hp.PREMIUM_AMOUNT), 0)  AS HOME_PREMIUM,
                  COALESCE(SUM(ap.AUTO_PREMIUM), 0)    AS AUTO_PREMIUM
             FROM NTV_CUSTOMER c
             LEFT JOIN NTV_HOME_POLICY hp ON hp.CUSTOMER_ID = c.CUSTOMER_ID AND hp.STATUS = 'C'
             LEFT JOIN NTV_AUTO_POLICY ap ON ap.CUSTOMER_ID = c.CUSTOMER_ID AND ap.STATUS = 'C'
            GROUP BY c.STATE
            ORDER BY (COALESCE(SUM(hp.PREMIUM_AMOUNT),0) + COALESCE(SUM(ap.AUTO_PREMIUM),0)) DESC
            LIMIT 10"""
    )

    return render_template('analytics/index.html',
                           q1=q1, q2=q2, q3=q3, q4=q4, q5=q5, q6=q6, q7=q7)

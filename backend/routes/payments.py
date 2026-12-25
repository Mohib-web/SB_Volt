"""routes/payments.py - payment history and Record Payment.

The trg_payments_before_insert trigger refuses a payment larger than the balance,
and trg_payments_after_insert sets the invoice to Partial or Paid by itself.
"""
from datetime import date

import mysql.connector
import queries
from db import execute, query, rule_message
from flask import (
    Blueprint,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    url_for,
)
from services.security import admin_required

from routes.forms import form_date, form_money

bp = Blueprint("payments", __name__, url_prefix="/admin")


@bp.route("/payments")
@admin_required
def list_payments():
    rows = query(
        """SELECT p.payment_id, p.invoice_id, p.payment_date, p.amount, p.payment_method, p.reference_no,
                  v.invoice_no, v.customer_name
           FROM payments p
           JOIN v_invoice_payment_summary v ON v.invoice_id = p.invoice_id
           ORDER BY p.payment_date DESC, p.payment_id DESC"""
    )
    payments = [
        {"id": r["payment_id"], "invoice_id": r["invoice_id"], "date": r["payment_date"],
         "amount": r["amount"], "method": r["payment_method"], "reference": r["reference_no"] or "",
         "invoice": {"invoice_no": r["invoice_no"], "customer": {"name": r["customer_name"]}}}
        for r in rows
    ]
    totals = query(
        """SELECT
             (SELECT COALESCE(SUM(amount), 0) FROM payments
               WHERE YEAR(payment_date) = YEAR(CURDATE()) AND MONTH(payment_date) = MONTH(CURDATE())) AS this_month,
             (SELECT COALESCE(SUM(amount), 0) FROM payments)                                        AS total_received,
             (SELECT COALESCE(SUM(balance_due), 0) FROM v_invoice_payment_summary)                  AS outstanding""",
        one=True,
    )
    return render_template("admin/payments.html", payments=payments, **totals)


@bp.route("/invoices/<int:invoice_id>/payment", methods=["POST"])
@admin_required
def record(invoice_id):
    invoice = query("SELECT invoice_id, invoice_date FROM invoices WHERE invoice_id = %s",
                    (invoice_id,), one=True) or abort(404)
    amount = form_money("amount")
    paid_on = form_date("date", date.today())
    method = request.form.get("method", "Cash")
    reference = request.form.get("reference", "").strip()

    if amount is None or amount <= 0:
        flash("Enter a payment amount greater than PKR 0.", "danger")
    elif method not in queries.PAYMENT_METHODS:
        flash("Choose a payment method from the list.", "danger")
    elif paid_on > date.today():
        flash("The payment date cannot be in the future.", "danger")
    elif paid_on < invoice["invoice_date"]:
        flash("The payment date cannot be before the invoice date.", "danger")
    elif len(reference) > 50:
        flash("The reference can be at most 50 characters.", "danger")
    else:
        try:
            execute(
                """INSERT INTO payments (invoice_id, payment_date, amount, payment_method, reference_no, received_by)
                   VALUES (%s, %s, %s, %s, %s, %s)""",
                (invoice_id, paid_on, amount, method, reference or None, g.user["employee_id"]),
            )
            flash(f"Payment of PKR {amount:,.0f} recorded.", "success")
        except mysql.connector.Error as err:
            message = rule_message(err)        # e.g. "Payment exceeds invoice balance ..."
            if not message:
                raise
            flash(message, "danger")
    return redirect(url_for("invoices.view", invoice_id=invoice_id))

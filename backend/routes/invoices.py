"""routes/invoices.py - invoice list, Generate Invoice (stored procedure), invoice view and PDF."""
from io import BytesIO

import mysql.connector
import queries
from db import ER_DUP_ENTRY, call_proc, query, rule_message
from flask import Blueprint, abort, flash, redirect, render_template, send_file, url_for
from services.invoice_pdf import build_invoice_pdf
from services.security import admin_required

from routes.forms import form_date, form_money

bp = Blueprint("invoices", __name__, url_prefix="/admin")


@bp.route("/invoices")
@admin_required
def list_invoices():
    return render_template("admin/invoices.html", invoices=queries.list_invoices())


@bp.route("/bookings/<int:booking_id>/invoice", methods=["POST"])
@admin_required
def generate(booking_id):
    """The Generate Invoice modal posts here. Every rule (Completed, has lines, not
    invoiced yet, discount range, due date) is checked by the generate_invoice
    procedure; a broken rule comes back as MySQL error 1644 with its message."""
    discount = form_money("discount")          # None if not a valid amount -> procedure refuses it
    due_date = form_date("due_date")           # None if not a valid date   -> procedure refuses it
    try:
        call_proc("generate_invoice", (booking_id, due_date, discount))
    except mysql.connector.Error as err:
        if err.errno == ER_DUP_ENTRY:          # two clicks at the same moment: UNIQUE(booking_id) wins
            flash("This booking already has an invoice.", "danger")
        elif rule_message(err):
            flash(rule_message(err), "danger")
        else:
            raise
        return redirect(url_for("bookings.detail", booking_id=booking_id))

    invoice = query(
        """SELECT invoice_id, invoice_no FROM v_invoice_payment_summary WHERE booking_id = %s""",
        (booking_id,),
        one=True,
    )
    flash(f"Invoice {invoice['invoice_no']} generated for SBV-{booking_id}.", "success")
    return redirect(url_for("invoices.view", invoice_id=invoice["invoice_id"]))


@bp.route("/invoices/<int:invoice_id>")
@admin_required
def view(invoice_id):
    invoice = queries.get_invoice(invoice_id) or abort(404)
    booking = queries.get_booking(invoice["booking_id"])
    return render_template("admin/invoice_view.html", invoice=invoice, booking=booking,
                           methods=queries.PAYMENT_METHODS)


@bp.route("/invoices/<int:invoice_id>/pdf")
@admin_required
def pdf(invoice_id):
    """Download the stored invoice as a PDF (built with ReportLab)."""
    invoice = queries.get_invoice(invoice_id) or abort(404)
    booking = queries.get_booking(invoice["booking_id"])
    pdf_bytes = build_invoice_pdf(invoice, booking)
    return send_file(BytesIO(pdf_bytes), mimetype="application/pdf", as_attachment=True,
                     download_name=f"{invoice['invoice_no']}.pdf")

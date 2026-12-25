"""routes/bookings.py - booking list, new booking, booking detail, assignment/status, service lines."""
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

import mysql.connector
import queries
from db import execute, rule_message, transaction
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from services.security import admin_required

from routes.forms import form_date, form_int

bp = Blueprint("bookings", __name__, url_prefix="/admin/bookings")

BOOKING_TABS = ["All", "Pending", "In Progress", "Completed", "Cancelled"]


@bp.route("")
@admin_required
def list_bookings():
    status = request.args.get("status", "All")
    if status not in BOOKING_TABS:
        status = "All"
    # Optional ?technician=<employee_id> ("View jobs" on the Technicians page).
    # Unknown ids are ignored, so the list falls back to every technician.
    technician = next((t for t in queries.list_technicians()
                       if t["id"] == request.args.get("technician", type=int)), None)
    tech_id = technician["id"] if technician else None

    per_status = queries.booking_counts(tech_id)
    counts = {tab: per_status.get(tab, 0) for tab in BOOKING_TABS}
    counts["All"] = sum(per_status.values())
    return render_template("admin/bookings.html",
                           bookings=queries.list_bookings(None if status == "All" else status, tech_id),
                           tabs=BOOKING_TABS, active_tab=status, counts=counts, technician=technician)


MAX_LINES = 20
MAX_QTY = 1000
MAX_PRICE = Decimal("9999999999.99")      # DECIMAL(12,2)


def _read_lines(services):
    """The repeatable service-line rows (service_id[] / qty[] / unit_price[]).

    Returns (lines, line_errors, valid_lines): `lines` re-fills the form as typed,
    `line_errors` maps a row index to its message, `valid_lines` is what gets inserted.
    Completely empty rows are skipped."""
    by_id = {s["id"]: s for s in services}
    ids = request.form.getlist("service_id")
    qtys = request.form.getlist("qty")
    prices = request.form.getlist("unit_price")
    lines, line_errors, valid = [], {}, []
    for i in range(min(max(len(ids), len(qtys), len(prices)), MAX_LINES)):
        raw_id, raw_qty, raw_price = (lst[i].strip() if i < len(lst) else ""
                                      for lst in (ids, qtys, prices))
        if not raw_id and raw_price == "" and raw_qty in ("", "1"):
            continue                                   # untouched empty row
        index = len(lines)
        lines.append({"service_id": raw_id, "qty": raw_qty, "unit_price": raw_price})
        service = by_id.get(int(raw_id)) if raw_id.isdigit() else None
        try:
            qty = int(raw_qty)
        except ValueError:
            qty = 0
        try:
            price = Decimal(raw_price) if raw_price else (service["unit_price"] if service else None)
        except InvalidOperation:
            price = None
        if not service:
            line_errors[index] = "Choose a service from the list."
        elif not 1 <= qty <= MAX_QTY:
            line_errors[index] = f"Quantity must be between 1 and {MAX_QTY}."
        elif (price is None or not price.is_finite() or price < 0 or price > MAX_PRICE
              or price != price.quantize(Decimal("0.01"))):
            line_errors[index] = "Unit price must be 0 or more, with at most 2 decimals."
        else:
            valid.append((service["id"], qty, price))
    return lines, line_errors, valid


@bp.route("/new", methods=["GET", "POST"])
@admin_required
def new():
    errors, line_errors = {}, {}
    values = {"scheduled_date": (date.today() + timedelta(days=1)).isoformat()}
    lines = [{"service_id": "", "qty": "1", "unit_price": ""}]
    services = queries.list_services()
    technicians = queries.list_technicians()          # active technicians only

    if request.method == "POST":
        values = request.form.to_dict()                # single fields (lists are read in _read_lines)
        customer = queries.get_customer(form_int("customer_id"))
        scheduled = form_date("scheduled_date")
        address = values.get("address", "").strip()
        notes = values.get("notes", "").strip()
        tech_id = form_int("technician_id") or None
        lines, line_errors, valid_lines = _read_lines(services)

        if not customer:
            errors["customer_id"] = "Choose a customer."
        if not scheduled:
            errors["scheduled_date"] = "Choose a valid date."
        elif scheduled < date.today():
            errors["scheduled_date"] = "The scheduled date cannot be in the past."
        if not address:
            errors["address"] = "Address is required."
        elif len(address) > 255:
            errors["address"] = "Address can be at most 255 characters."
        if len(notes) > 500:
            errors["notes"] = "Notes can be at most 500 characters."
        if tech_id and not queries.is_active_technician(tech_id):
            errors["technician_id"] = "Choose one of the listed technicians."
        if not lines:
            errors["lines"] = "Add at least one service."
        elif line_errors:
            errors["lines"] = "Fix the highlighted service lines."
        if not lines:
            lines = [{"service_id": "", "qty": "1", "unit_price": ""}]

        if not errors:
            # Assigned now -> Confirmed, otherwise Pending (the table default).
            status = "Confirmed" if tech_id else "Pending"
            try:
                # The booking and ALL its service lines are saved together, or not at all.
                with transaction() as cur:
                    cur.execute(
                        """INSERT INTO service_bookings
                               (customer_id, employee_id, scheduled_date, service_address, notes, booking_status)
                           VALUES (%s, %s, %s, %s, %s, %s)""",
                        (customer["id"], tech_id, scheduled, address, notes or None, status),
                    )
                    booking_id = cur.lastrowid
                    for service_id, qty, price in valid_lines:
                        cur.execute(
                            """INSERT INTO booking_details (booking_id, service_id, quantity, unit_price)
                               SELECT %s, service_id, %s, %s
                               FROM services WHERE service_id = %s AND active = TRUE""",
                            (booking_id, qty, price, service_id),
                        )
                        if cur.rowcount != 1:          # service deactivated meanwhile -> undo everything
                            raise LookupError(service_id)
            except LookupError:
                errors["lines"] = "One of the services is no longer offered. Choose again."
            except mysql.connector.Error as err:
                message = rule_message(err)
                if not message:
                    raise
                errors["technician_id"] = message
            else:
                flash(f"Booking SBV-{booking_id} created"
                      f"{' and assigned' if tech_id else ''} with {len(valid_lines)} service "
                      f"line{'s' if len(valid_lines) != 1 else ''}.", "success")
                return redirect(url_for("bookings.detail", booking_id=booking_id))

    return render_template("admin/booking_form.html", customers=queries.customers_for_booking(),
                           services=services, technicians=technicians, values=values,
                           lines=lines, line_errors=line_errors, errors=errors)


@bp.route("/<int:booking_id>")
@admin_required
def detail(booking_id):
    booking = queries.get_booking(booking_id)
    if not booking:
        abort(404)
    return render_template("admin/booking_detail.html", booking=booking,
                           technicians=queries.list_technicians(), services=queries.list_services(),
                           statuses=queries.BOOKING_STATUSES)


@bp.route("/<int:booking_id>/update", methods=["POST"])
@admin_required
def update(booking_id):
    """Assign a technician and/or change the status.
    'Completed' is refused by the trg_bookings_before_update trigger unless the
    technician has submitted the completion report."""
    booking = queries.get_booking(booking_id) or abort(404)
    tech_id = form_int("technician_id") or None
    status = request.form.get("status", booking["status"])

    if tech_id and not queries.is_active_technician(tech_id):
        flash("Choose one of the listed technicians.", "danger")
    elif status not in queries.BOOKING_STATUSES:
        flash("Choose a valid status.", "danger")
    else:
        try:
            execute(
                """UPDATE service_bookings SET employee_id = %s, booking_status = %s
                   WHERE booking_id = %s""",
                (tech_id, status, booking_id),
            )
            flash(f"Booking SBV-{booking_id} saved.", "success")
        except mysql.connector.Error as err:
            message = rule_message(err)
            if not message:
                raise
            flash(message, "warning")
    return redirect(url_for("bookings.detail", booking_id=booking_id))


@bp.route("/<int:booking_id>/lines", methods=["POST"])
@admin_required
def add_line(booking_id):
    """Add a service line. Locked by the trg_details_before_insert trigger once invoiced."""
    booking = queries.get_booking(booking_id) or abort(404)
    qty = form_int("qty", 1)
    if booking["status"] == "Cancelled":
        flash("A cancelled booking cannot get new service lines.", "warning")
    elif qty < 1 or qty > 1000:
        flash("Quantity must be between 1 and 1000.", "danger")
    else:
        try:
            with transaction() as cur:
                cur.execute(
                    """INSERT INTO booking_details (booking_id, service_id, quantity, unit_price)
                       SELECT %s, service_id, %s, base_price
                       FROM services WHERE service_id = %s AND active = TRUE""",
                    (booking_id, qty, form_int("service_id")),
                )
                added = cur.rowcount
            if added:
                flash("Service line added.", "success")
            else:
                flash("Choose a service from the list.", "danger")
        except mysql.connector.Error as err:
            message = rule_message(err)
            if not message:
                raise
            flash(message, "warning")
    return redirect(url_for("bookings.detail", booking_id=booking_id))

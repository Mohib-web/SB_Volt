"""
queries.py - the SELECT queries that more than one page needs.

Each function runs plain, parameterized SQL and turns the rows into the shape
the Jinja templates already use (booking.customer.name, invoice.balance ...),
so the templates from Phase 1 did not have to change.
Writes (INSERT / UPDATE / CALL) live in the route that does them.
"""
from datetime import date

from db import query

BOOKING_STATUSES = ["Pending", "Confirmed", "In Progress", "Completed", "Cancelled"]
PAYMENT_METHODS = ["Cash", "Bank Transfer", "JazzCash", "Easypaisa", "Cheque"]  # = payments.payment_method ENUM


# ---------------------------------------------------------------------------
# Bookings (read through the v_booking_overview view)
# ---------------------------------------------------------------------------
def _booking(row):
    """One v_booking_overview row -> the dict the booking templates use."""
    return {
        "id": row["booking_id"],
        "code": row["booking_code"],
        "status": row["booking_status"],
        "booking_date": row["booking_date"],
        "scheduled_date": row["scheduled_date"],
        "address": row["service_address"],
        "notes": row["notes"] or "",
        "customer": {
            "id": row["customer_id"],
            "name": row["customer_name"],
            "phone": row["customer_phone"],
            "email": row["customer_email"],
        },
        "technician": ({"id": row["employee_id"], "name": row["employee_name"]}
                       if row["employee_id"] else None),
        "service_summary": row["service_summary"],
        "line_count": int(row["line_count"]),
        "lines_total": row["lines_total"],
        "invoice": {"id": row["invoice_id"]} if row["invoice_id"] else None,
        # From the completed_jobs_awaiting_invoice view:
        # Completed AND has service lines AND has no invoice.
        "can_generate_invoice": bool(row["can_generate_invoice"]),
    }


def list_bookings(status=None, technician_id=None):
    """All bookings, newest first. None means "any" for status and technician."""
    rows = query(
        """SELECT * FROM v_booking_overview
           WHERE (%s IS NULL OR booking_status = %s)
             AND (%s IS NULL OR employee_id = %s)
           ORDER BY booking_id DESC""",
        (status, status, technician_id, technician_id),
    )
    return [_booking(r) for r in rows]


def booking_counts(technician_id=None):
    """{'Pending': 2, 'Completed': 12, ...} for the filter tabs (optionally for one technician)."""
    rows = query(
        """SELECT booking_status, COUNT(*) AS n FROM service_bookings
           WHERE (%s IS NULL OR employee_id = %s)
           GROUP BY booking_status""",
        (technician_id, technician_id),
    )
    return {r["booking_status"]: r["n"] for r in rows}


def open_bookings():
    """Technicians page: every Pending / Confirmed / In Progress job, soonest first."""
    rows = query(
        """SELECT * FROM v_booking_overview
           WHERE booking_status IN ('Pending', 'Confirmed', 'In Progress')
           ORDER BY scheduled_date, booking_id"""
    )
    return [_booking(r) for r in rows]


def recent_reports(limit=5):
    """Technicians page: the latest completion reports with technician, job and customer."""
    return query(
        """SELECT r.booking_id, CONCAT('SBV-', r.booking_id) AS booking_code, r.submitted_at,
                  e.employee_name AS technician, c.customer_name AS customer,
                  LEFT(r.work_notes, 80) AS notes_start, CHAR_LENGTH(r.work_notes) > 80 AS notes_cut
           FROM job_reports r
           JOIN employees e        ON e.employee_id = r.employee_id
           JOIN service_bookings b ON b.booking_id = r.booking_id
           JOIN customers c        ON c.customer_id = b.customer_id
           ORDER BY r.submitted_at DESC, r.report_id DESC
           LIMIT %s""",
        (limit,),
    )


def dashboard_counts():
    """Dashboard stat cards (also the sidebar's Today card): today's bookings, active jobs, unpaid invoices."""
    return query(
        """SELECT
             (SELECT COUNT(*) FROM service_bookings WHERE scheduled_date = CURDATE())       AS todays_bookings,
             (SELECT COUNT(*) FROM service_bookings WHERE booking_status = 'In Progress')  AS active_jobs,
             (SELECT COUNT(*) FROM invoices WHERE invoice_status <> 'Paid')                AS pending_invoices""",
        one=True,
    )


def recent_jobs(limit=6):
    """Dashboard table: open and recent jobs (last 3 days), newest first, no cancelled ones."""
    rows = query(
        """SELECT * FROM v_booking_overview
           WHERE booking_status <> 'Cancelled'
             AND scheduled_date >= CURDATE() - INTERVAL 3 DAY
           ORDER BY booking_id DESC
           LIMIT %s""",
        (limit,),
    )
    return [_booking(r) for r in rows]


def get_booking(booking_id):
    """One booking with its service lines, completion report and invoice summary, or None."""
    row = query("SELECT * FROM v_booking_overview WHERE booking_id = %s", (booking_id,), one=True)
    if not row:
        return None
    booking = _booking(row)
    booking["line_rows"] = [
        {"service": {"name": ln["service_name"]}, "qty": ln["quantity"],
         "unit_price": ln["unit_price"], "line_total": ln["line_total"]}
        for ln in query(
            """SELECT s.service_name, d.quantity, d.unit_price, d.line_total
               FROM booking_details d
               JOIN services s ON s.service_id = d.service_id
               WHERE d.booking_id = %s
               ORDER BY d.detail_id""",
            (booking_id,),
        )
    ]
    booking["report"] = get_report(booking_id)
    if booking["invoice"]:
        booking["invoice"] = get_invoice(booking["invoice"]["id"])
    return booking


def get_report(booking_id):
    """The technician's completion report for a booking, or None."""
    return query(
        """SELECT work_notes, completion_details, observations, submitted_at AS submitted_on
           FROM job_reports WHERE booking_id = %s""",
        (booking_id,),
        one=True,
    )


# ---------------------------------------------------------------------------
# Invoices (read through the v_invoice_payment_summary view)
# ---------------------------------------------------------------------------
def _invoice(row):
    return {
        "id": row["invoice_id"],
        "invoice_no": row["invoice_no"],
        "booking_id": row["booking_id"],
        "booking_code": f"SBV-{row['booking_id']}",   # display text only, not SQL
        "customer": {"id": row["customer_id"], "name": row["customer_name"]},
        "issue_date": row["invoice_date"],
        "due_date": row["due_date"],
        "lines_total": row["lines_total"],
        "discount": row["discount_amount"],
        "total": row["total_amount"],
        "paid": row["paid_amount"],
        "balance": row["balance_due"],
        "status": row["invoice_status"],
    }


def list_invoices(open_only=False):
    """All invoices, newest first; open_only=True keeps those with a balance (oldest due first)."""
    if open_only:
        rows = query(
            """SELECT * FROM v_invoice_payment_summary
               WHERE balance_due > 0
               ORDER BY due_date"""
        )
    else:
        rows = query("SELECT * FROM v_invoice_payment_summary ORDER BY invoice_id DESC")
    return [_invoice(r) for r in rows]


def get_invoice(invoice_id):
    """One invoice with the customer's contact details and its payments, or None."""
    row = query("SELECT * FROM v_invoice_payment_summary WHERE invoice_id = %s", (invoice_id,), one=True)
    if not row:
        return None
    invoice = _invoice(row)
    invoice["customer"] = query(
        """SELECT customer_id AS id, customer_name AS name, phone, email, address
           FROM customers WHERE customer_id = %s""",
        (row["customer_id"],),
        one=True,
    )
    invoice["payments"] = [
        {"id": p["payment_id"], "date": p["payment_date"], "amount": p["amount"],
         "method": p["payment_method"], "reference": p["reference_no"] or ""}
        for p in query(
            """SELECT payment_id, payment_date, amount, payment_method, reference_no
               FROM payments WHERE invoice_id = %s
               ORDER BY payment_date, payment_id""",
            (invoice_id,),
        )
    ]
    return invoice


# ---------------------------------------------------------------------------
# Technicians
# ---------------------------------------------------------------------------
def list_technicians():
    """Active technicians with job counts. "On job" = has a job In Progress (not stored)."""
    rows = query(
        """SELECT e.employee_id, e.employee_name, e.phone, e.speciality,
                  COALESCE(SUM(b.booking_status = 'Completed'), 0)                          AS jobs_completed,
                  COALESCE(SUM(b.booking_status IN ('Pending', 'Confirmed', 'In Progress')), 0) AS jobs_open,
                  COALESCE(SUM(b.booking_status = 'In Progress'), 0)                        AS jobs_in_progress
           FROM employees e
           LEFT JOIN service_bookings b ON b.employee_id = e.employee_id
           WHERE e.job_role = 'Technician' AND e.active = TRUE
           GROUP BY e.employee_id, e.employee_name, e.phone, e.speciality
           ORDER BY e.employee_id"""
    )
    return [
        {"id": r["employee_id"], "name": r["employee_name"], "phone": r["phone"],
         "speciality": r["speciality"] or "",
         "jobs_completed": int(r["jobs_completed"]), "jobs_open": int(r["jobs_open"]),
         "status": "On job" if r["jobs_in_progress"] else "Available"}
        for r in rows
    ]


def is_active_technician(employee_id):
    return query(
        """SELECT 1 FROM employees
           WHERE employee_id = %s AND job_role = 'Technician' AND active = TRUE""",
        (employee_id,),
        one=True,
    ) is not None


# ---------------------------------------------------------------------------
# Customers, services, inventory
# ---------------------------------------------------------------------------
def list_customers():
    return query(
        """SELECT customer_id AS id, customer_name AS name, phone, email, address
           FROM customers ORDER BY customer_name"""
    )


def customers_for_booking():
    """New booking form: each customer with contact details and how many bookings they already have."""
    return query(
        """SELECT c.customer_id AS id, c.customer_name AS name, c.phone, c.address,
                  COUNT(b.booking_id) AS bookings
           FROM customers c
           LEFT JOIN service_bookings b ON b.customer_id = c.customer_id
           GROUP BY c.customer_id, c.customer_name, c.phone, c.address
           ORDER BY c.customer_name"""
    )


def get_customer(customer_id):
    return query(
        """SELECT customer_id AS id, customer_name AS name, phone, email, address
           FROM customers WHERE customer_id = %s""",
        (customer_id,),
        one=True,
    )


def list_services():
    """The active price list (for the booking form and the Add service line form)."""
    return query(
        """SELECT service_id AS id, service_name AS name, base_price AS unit_price
           FROM services WHERE active = TRUE ORDER BY service_name"""
    )


def _item(row):
    return {
        "id": row["item_id"], "name": row["item_name"], "category": row["item_category"],
        "unit": row["unit"], "stock": row["stock_qty"], "reorder_level": row["reorder_level"],
        "unit_cost": int(row["unit_cost"]), "supplier": row["supplier_name"] or "",
    }


def list_inventory():
    rows = query(
        """SELECT item_id, item_name, item_category, unit, stock_qty, reorder_level, unit_cost, supplier_name
           FROM inventory_items ORDER BY item_name"""
    )
    return [_item(r) for r in rows]


def low_stock_items():
    """Report R5: items at or below their reorder level."""
    rows = query(
        """SELECT item_id, item_name, item_category, unit, stock_qty, reorder_level, unit_cost, supplier_name
           FROM inventory_items
           WHERE stock_qty <= reorder_level
           ORDER BY stock_qty - reorder_level, item_name"""
    )
    return [_item(r) for r in rows]


# ---------------------------------------------------------------------------
# Money
# ---------------------------------------------------------------------------
def monthly_revenue(months=6):
    """Report R4: payments received per calendar month, oldest first, empty months = 0."""
    today = date.today()
    keys = []
    y, m = today.year, today.month
    for _ in range(months):
        keys.append((y, m))
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    keys.reverse()
    first_day = date(keys[0][0], keys[0][1], 1)

    rows = query(
        """SELECT YEAR(payment_date) AS y, MONTH(payment_date) AS m, SUM(amount) AS received
           FROM payments
           WHERE payment_date >= %s
           GROUP BY YEAR(payment_date), MONTH(payment_date)""",
        (first_day,),
    )
    received = {(r["y"], r["m"]): r["received"] for r in rows}
    return [{"label": date(y, m, 1).strftime("%b %Y"), "amount": float(received.get((y, m), 0))}
            for (y, m) in keys]

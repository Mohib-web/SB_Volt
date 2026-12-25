"""routes/reports.py - the Reports page. Same queries as database/reports.sql (R3-R6).
The chart numbers are passed to Chart.js as JSON inside the page (no hard-coded data)."""
import queries
from db import query
from flask import Blueprint, render_template
from services.security import admin_required

bp = Blueprint("reports", __name__, url_prefix="/admin/reports")


@bp.route("")
@admin_required
def index():
    # R6: completed jobs per technician
    per_technician = [
        {"name": r["technician"], "count": int(r["completed_jobs"])}
        for r in query(
            """SELECT e.employee_name AS technician, COUNT(b.booking_id) AS completed_jobs
               FROM employees e
               LEFT JOIN service_bookings b
                      ON b.employee_id = e.employee_id AND b.booking_status = 'Completed'
               WHERE e.job_role = 'Technician' AND e.active = TRUE
               GROUP BY e.employee_id, e.employee_name
               ORDER BY e.employee_id"""
        )
    ]
    return render_template(
        "admin/reports.html",
        open_invoices=queries.list_invoices(open_only=True),   # R3 invoice balances
        revenue=queries.monthly_revenue(6),                     # R4 monthly received revenue
        per_technician=per_technician,                          # R6
        low_stock=queries.low_stock_items(),                    # R5 low stock
    )

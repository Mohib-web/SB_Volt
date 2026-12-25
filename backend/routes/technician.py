"""
routes/technician.py - the technician panel (/technician/...).

Rules:
* A technician only ever sees their OWN jobs: every query filters on the
  signed-in technician's employee_id. Another technician's job returns 404,
  exactly like a job that does not exist.
* No prices, invoices or payments are read here (the SELECTs list only the
  columns the pages show).
* Start Job calls the start_job procedure; the completion report calls
  submit_completion_report, which saves the report and completes the job in
  one transaction.
"""
import mysql.connector
import queries
from db import call_proc, query, rule_message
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
from services.security import technician_required

bp = Blueprint("technician", __name__, url_prefix="/technician")


def _job(row, services, with_report=False):
    job = {
        "id": row["booking_id"],
        "code": row["booking_code"],
        "status": row["booking_status"],
        "scheduled_date": row["scheduled_date"],
        "address": row["service_address"],
        "notes": row["notes"] or "",
        "customer": {"name": row["customer_name"], "phone": row["customer_phone"]},
        "services": services,
        "report": None,
    }
    if with_report:
        job["report"] = queries.get_report(row["booking_id"])
    return job


def own_job_or_404(booking_id):
    """The booking, only if it is assigned to the signed-in technician."""
    row = query(
        """SELECT booking_id, booking_code, booking_status, scheduled_date, service_address, notes,
                  customer_name, customer_phone
           FROM v_booking_overview
           WHERE booking_id = %s AND employee_id = %s""",
        (booking_id, g.user["employee_id"]),
        one=True,
    )
    if row is None:
        abort(404)
    services = [
        {"name": s["service_name"], "qty": s["quantity"]}
        for s in query(
            """SELECT s.service_name, d.quantity
               FROM booking_details d
               JOIN services s ON s.service_id = d.service_id
               WHERE d.booking_id = %s
               ORDER BY d.detail_id""",
            (booking_id,),
        )
    ]
    return _job(row, services, with_report=True)


@bp.route("/jobs")
@technician_required
def jobs():
    employee_id = g.user["employee_id"]
    # Current work first (soonest first), then finished jobs (most recent first).
    rows = query(
        """SELECT booking_id, booking_code, booking_status, scheduled_date, service_address, notes,
                  customer_name, customer_phone
           FROM v_booking_overview
           WHERE employee_id = %s
           ORDER BY CASE booking_status
                        WHEN 'In Progress' THEN 0
                        WHEN 'Pending'     THEN 1
                        WHEN 'Confirmed'   THEN 1
                        WHEN 'Completed'   THEN 2
                        ELSE 3 END,
                    CASE WHEN booking_status IN ('Completed', 'Cancelled')
                         THEN DATEDIFF(CURDATE(), scheduled_date)
                         ELSE DATEDIFF(scheduled_date, CURDATE()) END,
                    booking_id""",
        (employee_id,),
    )
    # Service names and quantities of all this technician's jobs, in one query.
    services = {}
    for s in query(
        """SELECT d.booking_id, s.service_name, d.quantity
           FROM booking_details d
           JOIN services s ON s.service_id = d.service_id
           JOIN service_bookings b ON b.booking_id = d.booking_id
           WHERE b.employee_id = %s
           ORDER BY d.detail_id""",
        (employee_id,),
    ):
        services.setdefault(s["booking_id"], []).append({"name": s["service_name"], "qty": s["quantity"]})

    return render_template("technician/my_jobs.html",
                           jobs=[_job(r, services.get(r["booking_id"], [])) for r in rows])


@bp.route("/jobs/<int:booking_id>")
@technician_required
def job_detail(booking_id):
    return render_template("technician/job_detail.html", job=own_job_or_404(booking_id))


@bp.route("/jobs/<int:booking_id>/start", methods=["POST"])
@technician_required
def start_job(booking_id):
    """Pending / Confirmed -> In Progress (checked again by the start_job procedure)."""
    job = own_job_or_404(booking_id)
    if job["status"] not in ("Pending", "Confirmed"):
        flash("Only a Pending or Confirmed job can be started.", "warning")
    else:
        try:
            call_proc("start_job", (booking_id, g.user["employee_id"]))
            flash(f"{job['code']} started.", "success")
        except mysql.connector.Error as err:
            message = rule_message(err)
            if not message:
                raise
            flash(message, "warning")
    return redirect(url_for("technician.job_detail", booking_id=booking_id))


@bp.route("/jobs/<int:booking_id>/report", methods=["GET", "POST"])
@technician_required
def completion_report(booking_id):
    job = own_job_or_404(booking_id)
    if job["status"] != "In Progress":
        flash("Only a job that is In Progress can be completed.", "warning")
        return redirect(url_for("technician.job_detail", booking_id=booking_id))

    errors, values = {}, {}
    if request.method == "POST":
        values = {k: request.form.get(k, "").strip()
                  for k in ("work_notes", "completion_details", "observations")}
        for field, label in (("work_notes", "Work notes"), ("completion_details", "Completion details"),
                             ("observations", "Important observations")):
            if not values[field]:
                errors[field] = f"{label} is required" + (
                    " (write 'None' if there are none)." if field == "observations" else ".")
            elif len(values[field]) > 5000:
                errors[field] = f"{label} can be at most 5000 characters."
        if not errors:
            try:
                # The ONLY way a job becomes Completed: report + status change in one transaction.
                call_proc("submit_completion_report",
                          (booking_id, g.user["employee_id"], values["work_notes"],
                           values["completion_details"], values["observations"]))
                flash(f"Completion report submitted. {job['code']} is now Completed.", "success")
                return redirect(url_for("technician.job_detail", booking_id=booking_id))
            except mysql.connector.Error as err:
                message = rule_message(err)
                if not message:
                    raise
                flash(message, "danger")

    return render_template("technician/completion_report.html", job=job, values=values, errors=errors)

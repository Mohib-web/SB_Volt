"""routes/technicians.py - admin view of the technicians, their workload and their latest reports."""
import queries
from flask import Blueprint, render_template
from services.security import admin_required

bp = Blueprint("technicians", __name__, url_prefix="/admin/technicians")


@bp.route("")
@admin_required
def list_technicians():
    technicians = queries.list_technicians()
    assignments = queries.open_bookings()        # Pending / Confirmed / In Progress
    stats = {
        "total": len(technicians),
        "available": sum(1 for t in technicians if t["status"] == "Available"),
        "on_job": sum(1 for t in technicians if t["status"] == "On job"),
        "open_jobs": len(assignments),
        "unassigned": sum(1 for b in assignments if not b["technician"]),
    }
    # Workload bar: open jobs relative to the busiest technician (0 open jobs everywhere -> empty bars).
    busiest = max((t["jobs_open"] for t in technicians), default=0)
    return render_template("admin/technicians.html", technicians=technicians, stats=stats,
                           busiest=busiest, assignments=assignments,
                           reports=queries.recent_reports(5))

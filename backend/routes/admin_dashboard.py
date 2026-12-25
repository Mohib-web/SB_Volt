"""routes/admin_dashboard.py - the admin home page (stat cards, recent jobs, technicians)."""
import queries
from flask import Blueprint, render_template
from services.security import admin_required

bp = Blueprint("dashboard", __name__, url_prefix="/admin")


@bp.route("/dashboard")
@admin_required
def index():
    counts = queries.dashboard_counts()   # same query feeds the sidebar's Today card
    technicians = queries.list_technicians()
    stats = {
        **counts,
        "technicians_free": sum(1 for t in technicians if t["status"] == "Available"),
        "technicians_total": len(technicians),
    }
    return render_template("admin/dashboard.html", stats=stats,
                           jobs=queries.recent_jobs(), technicians=technicians)

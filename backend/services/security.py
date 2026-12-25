"""
services/security.py - who is signed in, and who may open which page.

* The session cookie only stores the user_id. On every request the account is
  read again from user_accounts, so a deactivated account is signed out at once
  and a role can never be changed by editing the cookie (it is signed anyway).
* @admin_required / @technician_required protect every route:
    - not signed in          -> redirect to the login page
    - signed in, wrong role  -> 403 Forbidden
"""
from functools import wraps
from urllib.parse import urlparse

from db import query
from flask import abort, flash, g, redirect, request, session, url_for


def load_logged_in_user():
    """before_request: put the signed-in account in g.user (or None)."""
    g.user = None
    if request.endpoint == "static":
        return
    user_id = session.get("user_id")
    if user_id is None:
        return
    row = query(
        """SELECT u.user_id, u.username, u.role, u.employee_id, u.active,
                  e.employee_name, e.active AS employee_active
           FROM user_accounts u
           LEFT JOIN employees e ON e.employee_id = u.employee_id
           WHERE u.user_id = %s""",
        (user_id,),
        one=True,
    )
    if not row or not row["active"] or (row["employee_id"] and not row["employee_active"]):
        session.clear()
        return
    g.user = {
        "id": row["user_id"],
        "username": row["username"],
        "role": row["role"].lower(),            # 'admin' or 'technician'
        "employee_id": row["employee_id"],
        "display_name": row["employee_name"] or row["username"],
    }


def home_url_for(user):
    """Where a user lands after signing in."""
    if user and user["role"] == "technician":
        return url_for("technician.jobs")
    return url_for("dashboard.index")


def role_required(role):
    """Decorator: only signed-in users with this role may open the page."""
    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            if g.get("user") is None:
                flash("Please sign in to continue.", "warning")
                return redirect(url_for("auth.login", next=request.full_path.rstrip("?")))
            if g.user["role"] != role:
                abort(403)
            return view(*args, **kwargs)
        return wrapper
    return decorator


admin_required = role_required("admin")
technician_required = role_required("technician")


def safe_next_url(target):
    """Only follow ?next= to a page on this site (no open redirect to other sites)."""
    if not target:
        return None
    parts = urlparse(target)
    if parts.scheme or parts.netloc or not target.startswith("/") or target.startswith("//"):
        return None
    return target

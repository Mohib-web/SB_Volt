"""
routes/auth.py - sign in and sign out.

One login form (username + password). The role is read from user_accounts and
decides where the user lands: Admin -> dashboard, Technician -> My Jobs.
Passwords are checked with Werkzeug's check_password_hash against the hash in
user_accounts; the plain password is never stored or logged.
"""
from db import query
from flask import (
    Blueprint,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from services.security import home_url_for, safe_next_url
from werkzeug.security import check_password_hash, generate_password_hash

bp = Blueprint("auth", __name__)

# Used when the username does not exist, so a wrong username takes as long to
# reject as a wrong password (no hint which usernames exist).
_DUMMY_HASH = generate_password_hash("not-a-real-password")

# One message for every failure: unknown username, wrong password, inactive account.
LOGIN_FAILED = "Incorrect username or password"

# ?next= is only followed inside the signed-in user's own panel, so a technician sent to
# the login page from an admin URL still lands on My Jobs (not on a 403 page).
ROLE_AREAS = {"admin": "/admin/", "technician": "/technician/"}


@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.user:                                   # already signed in -> own panel
        return redirect(home_url_for(g.user))

    username = ""
    error = None
    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "")

        account = query(
            """SELECT u.user_id, u.password_hash, u.role, u.active, e.active AS employee_active
               FROM user_accounts u
               LEFT JOIN employees e ON e.employee_id = u.employee_id
               WHERE u.username = %s""",
            (username,),
            one=True,
        )
        if account is None:
            check_password_hash(_DUMMY_HASH, password)   # same work as a real check
            password_ok = False
        else:
            password_ok = check_password_hash(account["password_hash"], password)
        active = account is not None and account["active"] and account["employee_active"] in (None, 1)

        if password_ok and active:
            role = account["role"].lower()           # 'admin' or 'technician'
            session.clear()                          # new session on every login
            session["user_id"] = account["user_id"]
            session.permanent = bool(request.form.get("remember"))
            next_url = safe_next_url(request.args.get("next"))
            if next_url and not next_url.startswith(ROLE_AREAS.get(role, "/")):
                next_url = None
            return redirect(next_url or home_url_for({"role": role}))

        error = LOGIN_FAILED

    return render_template("login.html", username=username, error=error)


@bp.route("/logout")
def logout():
    session.clear()
    flash("You have been signed out.", "info")
    return redirect(url_for("auth.login"))

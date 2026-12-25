"""
app.py - SB Volt, Phase 2 (Flask + MySQL).

Builds the Flask app: settings from .env, CSRF protection, the blueprints in
routes/, template filters and friendly error pages (no stack traces are shown).

Run:  python backend/app.py   then open http://127.0.0.1:5000
"""
import logging
from datetime import date, timedelta
from pathlib import Path

import mysql.connector
import queries
from config import Config
from db import close_db
from flask import Flask, g, redirect, render_template, url_for
from flask_wtf.csrf import CSRFError, CSRFProtect
from routes import register_blueprints
from services.security import home_url_for, load_logged_in_user

BASE_DIR = Path(__file__).resolve().parent.parent
csrf = CSRFProtect()


def create_app(overrides=None):
    app = Flask(
        __name__,
        template_folder=str(BASE_DIR / "frontend" / "templates"),
        static_folder=str(BASE_DIR / "frontend" / "static"),
    )
    app.config.from_object(Config)
    if overrides:
        app.config.update(overrides)
    if not app.config.get("SECRET_KEY"):
        raise RuntimeError("SECRET_KEY is not set. Copy backend/.env.example to backend/.env and fill it in.")

    csrf.init_app(app)                         # every POST form must send csrf_token
    app.before_request(load_logged_in_user)    # g.user for every request
    app.teardown_appcontext(close_db)          # close the MySQL connection
    register_blueprints(app)

    @app.route("/")
    def index():
        if g.user is None:
            return redirect(url_for("auth.login"))
        return redirect(home_url_for(g.user))

    _register_template_helpers(app)
    _register_error_pages(app)
    return app


def _register_template_helpers(app):
    @app.template_filter("pkr")
    def pkr(amount) -> str:
        """12000 -> 'PKR 12,000'"""
        return f"PKR {(amount or 0):,.0f}"

    @app.template_filter("datefmt")
    def datefmt(value) -> str:
        """date(2026,12,8) -> '08 Dec 2026'"""
        return value.strftime("%d %b %Y") if value else ""

    def asset_url(filename: str) -> str:
        """url_for('static') plus ?v=<file modified time>, so browsers fetch our own
        CSS/JS again after every change instead of showing a stale cached copy."""
        try:
            version = int((Path(app.static_folder) / filename).stat().st_mtime)
        except OSError:
            version = 0
        return url_for("static", filename=filename, v=version)

    @app.context_processor
    def inject_globals():
        today = date.today()
        return {
            "today": today,
            "default_due": (today + timedelta(days=14)).isoformat(),  # Generate Invoice modal default
            "current_user": g.get("user"),
            # Called by base.html only when it draws the admin sidebar's Today card,
            # so other pages (login, errors, technician) never run the query.
            "sidebar_today": queries.dashboard_counts,
            "asset_url": asset_url,
        }


def _register_error_pages(app):
    def error_page(code, title, message):
        return render_template("error.html", code=code, title=title, message=message), code

    @app.errorhandler(400)
    def bad_request(_err):
        return error_page(400, "Bad request", "The form could not be read. Go back and try again.")

    @app.errorhandler(CSRFError)
    def csrf_error(_err):
        return error_page(400, "Form expired",
                          "This form was open too long or did not come from SB Volt. "
                          "Go back, reload the page and try again.")

    @app.errorhandler(403)
    def forbidden(_err):
        return error_page(403, "Access denied", "Your account does not have access to this page.")

    @app.errorhandler(404)
    def not_found(_err):
        return error_page(404, "Page not found", "That page doesn't exist, or you don't have access to it.")

    @app.errorhandler(405)
    def method_not_allowed(_err):
        return error_page(405, "Not allowed", "That action is not available here.")

    # MySQL client errors meaning "cannot reach the server":
    # 2002/2003 cannot connect, 2005 unknown host, 2006 server gone away, 2013/2055 connection lost
    connection_errors = {2002, 2003, 2005, 2006, 2013, 2055}

    @app.errorhandler(mysql.connector.Error)
    def database_error(err):
        app.logger.exception("Database error: %s", err)
        if isinstance(err, mysql.connector.InterfaceError) or getattr(err, "errno", None) in connection_errors:
            return error_page(503, "Database unavailable",
                              "SB Volt cannot reach the MySQL database right now. Please try again shortly.")
        return error_page(500, "Something went wrong", "The database could not complete that request.")

    @app.errorhandler(500)
    def server_error(_err):
        return error_page(500, "Something went wrong",
                          "An unexpected error happened. The details were written to the server log.")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    application = create_app()
    application.run(debug=application.config["DEBUG"])

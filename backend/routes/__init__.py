"""routes package: one Flask Blueprint per area of the app."""
from routes import (admin_dashboard, auth, bookings, customers, inventory, invoices, payments,
                    reports, technician, technicians)

BLUEPRINTS = [
    auth.bp,             # /login, /logout
    admin_dashboard.bp,  # /admin/dashboard
    customers.bp,        # /admin/customers
    bookings.bp,         # /admin/bookings
    invoices.bp,         # /admin/invoices, /admin/bookings/<id>/invoice, /admin/invoices/<id>/pdf
    payments.bp,         # /admin/payments, /admin/invoices/<id>/payment
    inventory.bp,        # /admin/inventory
    reports.bp,          # /admin/reports
    technicians.bp,      # /admin/technicians
    technician.bp,       # /technician/jobs ... (technician panel)
]


def register_blueprints(app):
    for bp in BLUEPRINTS:
        app.register_blueprint(bp)

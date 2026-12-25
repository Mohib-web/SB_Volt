"""
tests/test_invoice_rules.py - the business rules, tested in MySQL and through the app.

Run from the project folder:   python -m pytest -v

Sample data used (see backend/database/sample_data.sql):
  SBV-1036 Completed, already invoiced (INV-1001)    SBV-1042 Completed, lines 4,500, no invoice
  SBV-1044 Pending (Hamza)                            SBV-1045 Completed, lines 5,000, no invoice
  SBV-1043 In Progress (Usman), no report             SBV-1046 In Progress (Usman), no report
  SBV-1050 Confirmed (Bilal)                          SBV-1053 Completed, NO service lines
  INV-1007 (id 7) Partial, balance 4,000              INV-1009 (id 9) Unpaid, balance 4,500
"""
from datetime import date, timedelta

import mysql.connector
import pytest

from conftest import TEST_PASSWORD, login, scalar
from db import stored_results

FUTURE = date.today() + timedelta(days=14)


def call(db, proc, args):
    cur = db.cursor()
    try:
        cur.callproc(proc, args)
        for result in stored_results(cur):
            result.fetchall()
    finally:
        cur.close()


def expect_rule(db, proc, args, text):
    """The procedure must refuse with SIGNAL (error 1644) and this message."""
    with pytest.raises(mysql.connector.Error) as info:
        call(db, proc, args)
    assert info.value.errno == 1644
    assert text in info.value.msg


# ---------------------------------------------------------------------------
# generate_invoice procedure: the 6 checks
# ---------------------------------------------------------------------------
def test_invoice_missing_booking(db):
    expect_rule(db, "generate_invoice", (99999, FUTURE, 0), "Booking does not exist")


def test_invoice_pending_job_refused(db):
    expect_rule(db, "generate_invoice", (1044, FUTURE, 0), "Only a Completed job can be invoiced")


def test_invoice_twice_refused(db):
    expect_rule(db, "generate_invoice", (1036, FUTURE, 0), "already has an invoice")


def test_invoice_without_lines_refused(db):
    expect_rule(db, "generate_invoice", (1053, FUTURE, 0), "at least one service line")


@pytest.mark.parametrize("discount", [-1, 4501])
def test_invoice_discount_out_of_range_refused(db, discount):
    expect_rule(db, "generate_invoice", (1042, FUTURE, discount), "Discount must be between")


def test_invoice_due_date_in_past_refused(db):
    expect_rule(db, "generate_invoice", (1042, date.today() - timedelta(days=1), 0), "Due date cannot be in the past")


def test_generate_invoice_through_the_app(admin, db):
    # the button is shown only for a Completed job with lines and no invoice
    assert b"data-invoice-url" in admin.get("/admin/bookings/1042").data
    assert b"data-invoice-url" not in admin.get("/admin/bookings/1053").data   # no lines
    assert b"data-invoice-url" not in admin.get("/admin/bookings/1044").data   # Pending
    assert b"data-invoice-url" not in admin.get("/admin/bookings/1036").data   # already invoiced

    response = admin.post("/admin/bookings/1042/invoice",
                          data={"due_date": FUTURE.isoformat(), "discount": "500"})
    assert response.status_code == 302 and "/admin/invoices/" in response.headers["Location"]
    assert scalar(db, "SELECT total_amount FROM invoices WHERE booking_id = 1042") == 4000
    assert scalar(db, "SELECT invoice_status FROM invoices WHERE booking_id = 1042") == "Unpaid"

    # second attempt: the procedure's message is shown as a flash message
    page = admin.post("/admin/bookings/1042/invoice", data={"due_date": FUTURE.isoformat(), "discount": "0"},
                      follow_redirects=True)
    assert b"This booking already has an invoice." in page.data
    assert scalar(db, "SELECT COUNT(*) FROM invoices WHERE booking_id = 1042") == 1
    assert b"data-invoice-url" not in admin.get("/admin/bookings/1042").data


def test_invoice_pdf_download(admin):
    response = admin.get("/admin/invoices/7/pdf")
    assert response.status_code == 200
    assert response.mimetype == "application/pdf"
    assert response.data.startswith(b"%PDF")


# ---------------------------------------------------------------------------
# Payments: overpayment trigger, status trigger
# ---------------------------------------------------------------------------
def test_overpayment_refused_in_mysql(db):
    cur = db.cursor()
    with pytest.raises(mysql.connector.Error) as info:
        cur.execute("INSERT INTO payments (invoice_id, amount) VALUES (%s, %s)", (7, 4000.01))
    assert info.value.errno == 1644
    assert "Payment exceeds invoice balance" in info.value.msg


def test_overpayment_refused_through_the_app(admin, db):
    before = scalar(db, "SELECT COUNT(*) FROM payments WHERE invoice_id = 7")
    page = admin.post("/admin/invoices/7/payment",
                      data={"amount": "5000", "date": date.today().isoformat(), "method": "Cash"},
                      follow_redirects=True)
    assert b"Payment exceeds invoice balance" in page.data
    assert scalar(db, "SELECT COUNT(*) FROM payments WHERE invoice_id = 7") == before
    assert scalar(db, "SELECT invoice_status FROM invoices WHERE invoice_id = 7") == "Partial"


def test_partial_then_full_payment(admin, db):
    today = date.today().isoformat()
    admin.post("/admin/invoices/9/payment", data={"amount": "1500", "date": today, "method": "Cash"})
    assert scalar(db, "SELECT invoice_status FROM invoices WHERE invoice_id = 9") == "Partial"
    admin.post("/admin/invoices/9/payment",
               data={"amount": "3000", "date": today, "method": "JazzCash", "reference": "JC-1"})
    assert scalar(db, "SELECT invoice_status FROM invoices WHERE invoice_id = 9") == "Paid"
    assert scalar(db, "SELECT balance_due FROM v_invoice_payment_summary WHERE invoice_id = 9") == 0
    # the admin who took the payment is recorded
    assert scalar(db, "SELECT received_by FROM payments WHERE invoice_id = 9 ORDER BY payment_id DESC LIMIT 1") == 5


# ---------------------------------------------------------------------------
# Completion: no Completed without a report
# ---------------------------------------------------------------------------
def test_complete_without_report_refused_in_mysql(db):
    cur = db.cursor()
    with pytest.raises(mysql.connector.Error) as info:
        cur.execute("UPDATE service_bookings SET booking_status = 'Completed' WHERE booking_id = %s", (1043,))
    assert info.value.errno == 1644
    assert scalar(db, "SELECT booking_status FROM service_bookings WHERE booking_id = 1043") == "In Progress"


def test_admin_cannot_set_completed(admin, db):
    page = admin.post("/admin/bookings/1046/update", data={"technician_id": "2", "status": "Completed"},
                      follow_redirects=True)
    assert b"cannot be Completed without a completion report" in page.data
    assert scalar(db, "SELECT booking_status FROM service_bookings WHERE booking_id = 1046") == "In Progress"


def test_report_completes_job(usman, db):
    response = usman.post("/technician/jobs/1046/report", data={
        "work_notes": "Rewired the shop.", "completion_details": "All circuits tested.", "observations": "None"})
    assert response.status_code == 302
    assert scalar(db, "SELECT booking_status FROM service_bookings WHERE booking_id = 1046") == "Completed"
    assert scalar(db, "SELECT employee_id FROM job_reports WHERE booking_id = 1046") == 2


def test_report_fields_required(usman, db):
    page = usman.post("/technician/jobs/1043/report",
                      data={"work_notes": "Done", "completion_details": "", "observations": ""})
    assert b"Completion details is required." in page.data
    assert scalar(db, "SELECT booking_status FROM service_bookings WHERE booking_id = 1043") == "In Progress"


# ---------------------------------------------------------------------------
# Technician access isolation
# ---------------------------------------------------------------------------
def test_technician_sees_only_own_jobs(bilal):
    page = bilal.get("/technician/jobs").get_data(as_text=True)
    assert "SBV-1054" in page and "SBV-1050" in page        # Bilal's jobs
    assert "SBV-1043" not in page and "SBV-1044" not in page  # Usman's / Hamza's
    assert "PKR" not in page                                  # no prices for technicians


@pytest.mark.parametrize("method,url", [
    ("get", "/technician/jobs/1043"),            # Usman's job
    ("post", "/technician/jobs/1044/start"),     # Hamza's job
    ("get", "/technician/jobs/1043/report"),
    ("post", "/technician/jobs/1043/report"),
])
def test_other_technicians_job_is_404(bilal, db, method, url):
    response = getattr(bilal, method)(url, data={"work_notes": "x", "completion_details": "x", "observations": "x"})
    assert response.status_code == 404
    assert scalar(db, "SELECT booking_status FROM service_bookings WHERE booking_id = 1044") == "Pending"


def test_start_job_own_and_once(bilal, db):
    bilal.post("/technician/jobs/1050/start")
    assert scalar(db, "SELECT booking_status FROM service_bookings WHERE booking_id = 1050") == "In Progress"
    page = bilal.post("/technician/jobs/1050/start", follow_redirects=True)
    assert b"Only a Pending or Confirmed job can be started." in page.data


def test_start_job_procedure_checks_owner(db):
    expect_rule(db, "start_job", (1044, 1), "not assigned to you")


@pytest.mark.parametrize("url", ["/admin/dashboard", "/admin/bookings", "/admin/invoices", "/admin/payments",
                                 "/admin/customers", "/admin/inventory", "/admin/reports",
                                 "/admin/technicians", "/admin/invoices/7", "/admin/invoices/7/pdf"])
def test_admin_pages_forbidden_for_technician(bilal, url):
    assert bilal.get(url).status_code == 403


def test_admin_actions_forbidden_for_technician(bilal, db):
    assert bilal.post("/admin/bookings/1045/invoice", data={"due_date": FUTURE.isoformat()}).status_code == 403
    assert bilal.post("/admin/invoices/7/payment", data={"amount": "1"}).status_code == 403
    assert scalar(db, "SELECT COUNT(*) FROM invoices WHERE booking_id = 1045") == 0


def test_technician_pages_forbidden_for_admin(admin):
    assert admin.get("/technician/jobs").status_code == 403


def test_anonymous_redirected_to_login(client):
    response = client.get("/admin/bookings")
    assert response.status_code == 302 and "/login" in response.headers["Location"]


# ---------------------------------------------------------------------------
# Login: one form, role read from user_accounts, one generic error
# ---------------------------------------------------------------------------
LOGIN_FAILED = b"Incorrect username or password"


def test_admin_login_lands_on_dashboard(client):
    response = login(client, "admin")
    assert response.status_code == 302 and response.headers["Location"].endswith("/admin/dashboard")


def test_technician_login_lands_on_my_jobs(client):
    response = login(client, "bilal")
    assert response.status_code == 302 and response.headers["Location"].endswith("/technician/jobs")


@pytest.mark.parametrize("username, password", [
    ("admin", "nope"),                # wrong password
    ("nobody", TEST_PASSWORD),        # unknown username
    ("", ""),                         # empty form
])
def test_failed_login_shows_one_generic_message(client, username, password):
    page = login(client, username, password)
    assert page.status_code == 200 and LOGIN_FAILED in page.data
    assert b"Wrong" not in page.data and b"Switch to" not in page.data
    assert client.get("/admin/dashboard").status_code == 302      # still signed out


def test_inactive_account_gets_the_same_message(client, db):
    db.cursor().execute("UPDATE user_accounts SET active = FALSE WHERE username = 'zubair'")
    try:
        page = login(client, "zubair")
        assert page.status_code == 200 and LOGIN_FAILED in page.data
    finally:
        db.cursor().execute("UPDATE user_accounts SET active = TRUE WHERE username = 'zubair'")


def test_signed_in_user_opening_login_goes_to_own_panel(admin, app):
    assert admin.get("/login").headers["Location"].endswith("/admin/dashboard")
    tech = app.test_client()
    login(tech, "bilal")
    assert tech.get("/login").headers["Location"].endswith("/technician/jobs")


def test_next_url_outside_own_panel_is_ignored(client):
    response = client.post("/login?next=/admin/invoices", data={"username": "bilal", "password": TEST_PASSWORD})
    assert response.headers["Location"].endswith("/technician/jobs")


def test_technician_opening_admin_url_is_forbidden(bilal):
    assert bilal.get("/admin/dashboard").status_code == 403


def test_login_page_has_single_form_without_extras(client):
    page = client.get("/login").data
    assert b"Welcome back" in page and b"Sign in to continue to SB Volt" in page
    for gone in (b"role-tab", b"Admin sign in", b"Demo access", b"DBMS Project", b'name="role"'):
        assert gone not in page


# ---------------------------------------------------------------------------
# Customers: UNIQUE phone
# ---------------------------------------------------------------------------
def test_duplicate_phone_refused_in_mysql(db):
    cur = db.cursor()
    with pytest.raises(mysql.connector.IntegrityError) as info:
        cur.execute("INSERT INTO customers (customer_name, phone, address) VALUES (%s, %s, %s)",
                    ("Copy Cat", "0300-2145789", "Somewhere, Karachi"))
    assert info.value.errno == 1062


def test_duplicate_phone_shown_inline(admin, db):
    before = scalar(db, "SELECT COUNT(*) FROM customers")
    page = admin.post("/admin/customers/new", data={
        "name": "Copy Cat", "phone": "0300-2145789", "email": "", "address": "Somewhere, Karachi"})
    assert page.status_code == 200
    assert b"This phone number already belongs to another customer." in page.data
    assert b'id="phoneError"' in page.data
    assert scalar(db, "SELECT COUNT(*) FROM customers") == before


# ---------------------------------------------------------------------------
# CSRF protection is on in the real app
# ---------------------------------------------------------------------------
def test_post_without_csrf_token_is_refused():
    from app import create_app
    from conftest import TEST_DB
    app = create_app({"TESTING": True, "DB_NAME": TEST_DB})      # CSRF left ON
    response = app.test_client().post("/login", data={"username": "admin", "password": "x"})
    assert response.status_code == 400
    assert b"Form expired" in response.data

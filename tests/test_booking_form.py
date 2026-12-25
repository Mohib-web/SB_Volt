"""
tests/test_booking_form.py - New booking (several service lines, optional technician, one
transaction) and the Technicians page / technician filter.

Every booking a test creates is deleted again, so the shared sample data stays as it is.
"""
from datetime import date, timedelta

import pytest

from conftest import scalar

TOMORROW = (date.today() + timedelta(days=1)).isoformat()


@pytest.fixture
def created(db):
    """Collects new booking ids and removes them (lines first) after the test."""
    ids = []
    yield ids
    cur = db.cursor()
    for booking_id in ids:
        cur.execute("DELETE FROM booking_details WHERE booking_id = %s", (booking_id,))
        cur.execute("DELETE FROM service_bookings WHERE booking_id = %s", (booking_id,))
    cur.close()


@pytest.fixture
def ref(db):
    """Ids from the sample data: a customer, an active technician and two active services."""
    cur = db.cursor()
    cur.execute("SELECT service_id, base_price FROM services WHERE active = TRUE ORDER BY service_id LIMIT 2")
    services = cur.fetchall()
    cur.close()
    return {
        "customer": scalar(db, "SELECT MIN(customer_id) FROM customers"),
        "tech": scalar(db, "SELECT MAX(employee_id) FROM employees WHERE job_role = 'Technician' AND active = TRUE"),
        "services": services,
    }


def max_booking(db):
    return scalar(db, "SELECT COALESCE(MAX(booking_id), 0) FROM service_bookings")


def post_booking(client, ref, lines, tech="", when=TOMORROW, address="House 1, Street 2, Karachi"):
    data = {"customer_id": ref["customer"], "scheduled_date": when, "address": address,
            "notes": "", "technician_id": tech,
            "service_id": [l[0] for l in lines], "qty": [l[1] for l in lines],
            "unit_price": [l[2] for l in lines]}
    return client.post("/admin/bookings/new", data=data)


def test_booking_with_two_lines_and_technician_saved_in_one_go(admin, db, ref, created):
    (s1, p1), (s2, _p2) = ref["services"]
    before = max_booking(db)
    response = post_booking(admin, ref, [(s1, "2", ""), (s2, "1", "1234.50")], tech=ref["tech"])
    assert response.status_code == 302
    booking_id = max_booking(db)
    created.append(booking_id)
    assert booking_id > before

    cur = db.cursor(dictionary=True)
    cur.execute("SELECT employee_id, booking_status, scheduled_date FROM service_bookings WHERE booking_id = %s",
                (booking_id,))
    booking = cur.fetchone()
    cur.execute("SELECT service_id, quantity, unit_price, line_total FROM booking_details "
                "WHERE booking_id = %s ORDER BY detail_id", (booking_id,))
    lines = cur.fetchall()
    cur.close()

    assert booking["employee_id"] == ref["tech"] and booking["booking_status"] == "Confirmed"
    assert booking["scheduled_date"].isoformat() == TOMORROW
    assert [(l["service_id"], l["quantity"]) for l in lines] == [(s1, 2), (s2, 1)]
    assert lines[0]["unit_price"] == p1                   # blank price -> the service's base price
    assert str(lines[1]["unit_price"]) == "1234.50"       # edited price is kept
    assert lines[0]["line_total"] == 2 * p1


def test_booking_without_technician_starts_pending(admin, db, ref, created):
    (s1, _), _ = ref["services"]
    assert post_booking(admin, ref, [(s1, "1", "")]).status_code == 302
    booking_id = max_booking(db)
    created.append(booking_id)
    assert scalar(db, "SELECT booking_status FROM service_bookings WHERE booking_id = %s", (booking_id,)) == "Pending"
    assert scalar(db, "SELECT employee_id FROM service_bookings WHERE booking_id = %s", (booking_id,)) is None


@pytest.mark.parametrize("lines, when, message", [
    ([("", "1", "")], TOMORROW, b"Add at least one service."),
    ([], TOMORROW, b"Add at least one service."),
    ([("SERVICE", "0", "")], TOMORROW, b"Quantity must be between 1 and 1000."),
    ([("SERVICE", "1", "-5")], TOMORROW, b"Unit price must be 0 or more"),
    ([("999999", "1", "")], TOMORROW, b"Choose a service from the list."),
    ([("SERVICE", "1", "")], (date.today() - timedelta(days=1)).isoformat(),
     b"The scheduled date cannot be in the past."),
])
def test_invalid_booking_shows_inline_error_and_saves_nothing(admin, db, ref, lines, when, message):
    service = str(ref["services"][0][0])
    lines = [(service if l[0] == "SERVICE" else l[0], l[1], l[2]) for l in lines]
    before = max_booking(db)
    page = post_booking(admin, ref, lines, when=when)
    assert page.status_code == 200 and message in page.data
    assert max_booking(db) == before


def test_unknown_technician_refused(admin, db, ref):
    (s1, _), _ = ref["services"]
    before = max_booking(db)
    page = post_booking(admin, ref, [(s1, "1", "")], tech="99999")
    assert b"Choose one of the listed technicians." in page.data
    assert max_booking(db) == before


def test_technicians_page_sections(admin):
    page = admin.get("/admin/technicians").get_data(as_text=True)
    for text in ("Total technicians", "Available now", "On job", "Open jobs",
                 "Current assignments", "Recent completion reports", "View jobs", 'href="tel:'):
        assert text in page


def test_bookings_filtered_by_technician(admin, db):
    tech = scalar(db, "SELECT employee_id FROM employees WHERE job_role = 'Technician' AND active = TRUE "
                      "ORDER BY employee_id LIMIT 1")
    page = admin.get(f"/admin/bookings?technician={tech}").get_data(as_text=True)
    total = scalar(db, "SELECT COUNT(*) FROM service_bookings WHERE employee_id = %s", (tech,))
    assert "Technician:" in page
    assert page.count('class="job-id"') == total

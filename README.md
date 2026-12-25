# SB Volt – Electrical Service Management System

**Phase 2: Flask + MySQL.** A university DBMS project for SB Services ("It's all about trust"),
a Karachi electrical, solar and CCTV service business. Every page now reads and writes a real
MySQL 8 database. The business rules are enforced **in the database** with constraints, views,
stored procedures and triggers, and the Flask app shows their messages to the user.

## How to run

### 1. Install MySQL 8
Install **MySQL Community Server 8.0** (8.0.16 or newer) and MySQL Workbench from
https://dev.mysql.com/downloads/. Remember the `root` password you choose.

### 2. Create the database
**In MySQL Workbench:** open `backend/database/schema.sql` (File > Open SQL Script) and run it with
the lightning-bolt button, then open and run `backend/database/sample_data.sql`.

**Or with the mysql command line client:**
```bash
mysql -u root -p < backend/database/schema.sql
mysql -u root -p < backend/database/sample_data.sql
```

`schema.sql` drops and recreates the `sb_volt` database. Run `sample_data.sql` again at any time
to reset the demo data. Its dates are relative to the day you run it, so the dashboard always
has jobs "today".

### 3. Create `backend/.env`
Copy `backend/.env.example` to `backend/.env` and fill in your MySQL password and a random
`SECRET_KEY`:
```bash
python -c "import secrets; print(secrets.token_hex(32))"
```
`.env` is listed in `.gitignore`, so it is never committed.

### 4. Install and start
```bash
pip install -r requirements.txt
python backend/app.py
```
Open http://127.0.0.1:5000.

(Alternative to step 2 once `.env` exists: `python backend/database/setup_db.py` loads both
files through Python.)

## Demo logins

| Role | Username | Password | Sees |
|---|---|---|---|
| Admin (Nadia Hussain, office) | `admin` | `Admin@2026` | full admin panel |
| Technician | `bilal` | `Bilal@2026` | Bilal K.'s jobs only |
| Technician | `usman` | `Usman@2026` | Usman T.'s jobs only |
| Technician | `hamza` | `Hamza@2026` | Hamza A.'s jobs only |
| Technician | `zubair` | `Zubair@2026` | Zubair S.'s jobs only |

There is one login form. The role stored in `user_accounts` decides where you land: Admin goes
to the dashboard, a Technician to My Jobs. A wrong username, wrong password or inactive account
all get the same message ("Incorrect username or password"). Passwords are stored only as
Werkzeug (scrypt) hashes in `user_accounts`.

## Tests

```bash
python -m pytest -v
```
49 pytest tests in `tests/test_invoice_rules.py`. They build a separate database `sb_volt_test`
from the same `.sql` files, so your `sb_volt` data is untouched, and they drop it at the end.

`backend/database/tests.sql` holds 13 SQL test cases. Run it in Workbench after `schema.sql` and
`sample_data.sql`: the last result grid should show 13 PASS. It changes data, so run
`sample_data.sql` again afterwards.

## Where each business rule lives

| Rule | Database | App |
|---|---|---|
| One customer per phone number | `UNIQUE uq_customers_phone` | inline error on the customer form |
| No negative prices, quantities, stock | `CHECK` constraints | form validation |
| Generate Invoice only when Completed + has lines + no invoice | view `completed_jobs_awaiting_invoice`, procedure `generate_invoice` (6 checks, `SIGNAL 45000`) | button shown only for rows in the view; error 1644 shown as a flash message |
| One invoice per booking | `UNIQUE (booking_id)` on invoices | |
| No overpayment | trigger `trg_payments_before_insert` | browser check + flash message |
| Invoice status Unpaid / Partial / Paid | trigger `trg_payments_after_insert` | |
| Completed only with a completion report | trigger `trg_bookings_before_update` + procedure `submit_completion_report` (one transaction) | "Completed" disabled in the admin status list |
| Technician may only start own Pending/Confirmed job | procedure `start_job` | route checks `employee_id` |
| Service lines locked after invoicing | trigger `trg_details_before_insert` | Add-line form hidden |
| Only active technicians can be assigned | triggers on `service_bookings` | dropdown lists technicians only |

## Security
- Login against `user_accounts` with `check_password_hash`. The session stores only the user id,
  and the account is re-read on every request, so a deactivated account is signed out at once.
- `@admin_required` / `@technician_required` (`backend/services/security.py`): signed-out users go
  to the login page, and the wrong role gets **403**. A technician asking for another technician's
  job gets **404**. Technician pages never query prices, invoices or payments.
- CSRF token on every POST form (Flask-WTF). The session cookie is HttpOnly and SameSite=Lax, and
  Secure when `SESSION_COOKIE_SECURE=1`.
- Every SQL statement is parameterized (`%s` placeholders). No SQL is built with string formatting.
- Flat error pages for 400/403/404/500/503. No stack traces are shown (`FLASK_DEBUG=0`).

## Folder structure

```
SB_Volt/
  backend/
    app.py                 create_app(): config, CSRF, blueprints, filters, error pages
    config.py              settings from backend/.env
    db.py                  MySQL connection per request + query / execute / transaction / call_proc
    queries.py             shared SELECTs (bookings, invoices, technicians ...) shaped for the templates
    .env.example           copy to .env
    routes/                Flask blueprints
      auth.py              /login, /logout
      admin_dashboard.py   /admin/dashboard
      customers.py         /admin/customers
      bookings.py          /admin/bookings (new, detail, assign/status, service lines)
      invoices.py          /admin/invoices, Generate Invoice, /admin/invoices/<id>/pdf
      payments.py          /admin/payments, Record Payment
      inventory.py         /admin/inventory
      reports.py           /admin/reports
      technicians.py       /admin/technicians
      technician.py        /technician/jobs (technician panel)
      forms.py             reads ints, dates and money amounts from forms
    services/
      security.py          current user, admin_required / technician_required
      invoice_pdf.py       ReportLab invoice PDF
    database/
      schema.sql           tables, indexes, 3 views, 3 procedures, 5 triggers
      sample_data.sql      Karachi sample data + hashed logins
      reports.sql          the 9 report queries
      tests.sql            13 SQL test cases
      setup_db.py          loads the .sql files from Python (also used by pytest)
  frontend/                templates, css, js, images (flat design from Phase 1)
  tests/                   pytest suite
```

## Database at a glance
11 tables: `customers`, `employees`, `service_categories`, `services`, `service_bookings`,
`booking_details` (`line_total` is a generated column), `invoices`, `payments`, `inventory_items`,
`job_reports` (new), `user_accounts` (new). Every foreign key is `ON DELETE RESTRICT`.
Views: `completed_jobs_awaiting_invoice`, `v_invoice_payment_summary`, `v_booking_overview`.

Invoice numbers are shown as `INV-` + (1000 + invoice_id), and job numbers as `SBV-` + booking_id.

I have attached two images: (1) the UI reference screenshot and (2) the SB Services logo.
Before building anything, save the screenshot as docs/ui_reference.png and the logo as
frontend/static/img/logo_original.jpg, then continue with the instructions below.

You are building PHASE 1 (FRONTEND ONLY) of a university DBMS project called "SB Volt – Electrical Service Management System" for a Karachi electrical/solar/CCTV service business (brand name on the logo: SB Services, "It's all about trust"). Flask + MySQL will be added in Phase 2, so in this phase use mock data only. Do NOT write SQL or connect to a database.

## Reference files
- docs/ui_reference.png : the exact visual style to match (Flat Design admin dashboard). Study it carefully before coding.
- frontend/static/img/logo_original.jpg : the company logo (gold tools and house icon on a black background).

## Design: Flat Design (match the reference)
- Flat only: no gradients, no drop shadows, no glossy effects, no heavy borders. Solid colors, rounded corners (4-6px), generous spacing.
- Palette (CSS variables in style.css): sidebar/dark navy #2F4158, table header slate #34495E, page background #ECEFF1, cards white #FFFFFF, primary blue #2E86C1, accent orange #E67E22 (active nav item and the Generate Invoice button), success green #27AE60, info blue #3498DB, warning yellow #F1C40F, danger red #E74C3C, text #2C3E50, muted text #7F8C8D.
- Fonts: Montserrat (headings, numbers, labels) and Open Sans or Source Sans (body). Use Google Fonts with a system-font fallback.
- Status pills: rounded pill, solid color, white or dark text for contrast. Completed = green, In Progress = blue, Pending = yellow, Confirmed = slate, Cancelled = red, Unpaid = red, Partial = yellow, Paid = green.
- Layout (admin): fixed left sidebar (logo + "SB Volt / Electrical Service" at top, nav items, "Signed in as Admin" at the bottom, active item filled orange), top bar with page title, search box and a blue "+ New Booking" button, then 4 stat cards, then a recent-jobs table beside a Technicians availability card (green dot = Available, orange dot = On job).
- Do not show the label "FLAT DESIGN" from the reference; it is only a caption.

## Logo handling
1. Using Pillow, create frontend/static/img/logo.png: crop to the icon area (tools + house, without the text) and make the black background transparent so it sits cleanly on the navy sidebar.
2. Also create frontend/static/img/logo_full.png (tools + "SB SERVICES" + tagline, transparent background) for the login page.
3. Create a favicon from the icon.
Use the real logo images. Do not redraw or recreate the logo.

## Tech stack (no build tools, no React/Vue)
- HTML5 + Jinja2 templates served by a minimal Flask app
- Bootstrap 5 for grid, forms, modals and tables (customised heavily so it looks flat and matches the palette)
- Bootstrap Icons, Chart.js, vanilla JavaScript
- Put Bootstrap, Icons and Chart.js in frontend/static/vendor/ so the demo works offline (use a CDN only if downloading fails, and tell me)

## Folder structure (create exactly this)
sb_volt/
  frontend/
    templates/
      base.html                 (shared layout; admin and technician variants via blocks)
      login.html
      admin/ dashboard.html, customers.html, customer_form.html, bookings.html, booking_detail.html, booking_form.html, technicians.html, invoices.html, invoice_view.html, payments.html, inventory.html, reports.html
      technician/ my_jobs.html, job_detail.html, completion_report.html
    static/ css/style.css, js/app.js, img/..., vendor/...
  backend/
    app.py            (Flask app, routes only render templates)
    mock_data.py      (all sample data as Python dicts/lists, with comments marking where Phase 2 will replace it with MySQL queries)
    routes/ (empty placeholder files for Phase 2 are fine)
  docs/ui_reference.png
  requirements.txt (flask only), README.md (how to run: python backend/app.py)

## Pages and behaviour

LOGIN: logo_full, username and password fields, role hint text only (Admin / Technician). For Phase 1, a "Login as Admin" and a "Login as Technician" demo button are fine; use a simple Flask session so the two panels are separate.

ADMIN PANEL (sidebar: Dashboard, Bookings, Technicians, Invoices, Payments, Customers, Inventory, Reports)
- Dashboard: match the reference. Stat cards: Today's bookings, Active jobs, Technicians free, Pending invoices. Recent jobs table: Job ID (format SBV-1042), Customer, Service, Technician, Status pill, Action. Technicians availability card.
- Customers: searchable table (name, phone, email, address) + Add/Edit form. Phone must be unique (show an inline error for a duplicate in the mock validation).
- Bookings: table with status filter tabs (All, Pending, In Progress, Completed, Cancelled); booking_form (customer dropdown, scheduled date, address, notes); booking_detail shows customer, service lines table (service, qty, unit price, line total, lines total), assigned technician dropdown, status, the technician's completion report once submitted, and invoice status.
- GENERATE INVOICE BUTTON (key feature): show an orange "Generate Invoice" button ONLY when status = Completed AND the booking has service lines AND no invoice exists. It appears in the dashboard table and in booking_detail. Clicking opens a Bootstrap modal asking for Due date and Discount; show a live preview: Lines total - Discount = Invoice total. On confirm, show a success message and (in mock mode) redirect to the invoice view. Hide the button for Pending/In Progress bookings and for already-invoiced ones (show "View invoice" instead).
- Invoices: table (invoice no., customer, total, paid, balance, status pill) and invoice_view: printable invoice layout with logo, customer details, service lines, discount, total, payments received, balance, and buttons "Download PDF" (placeholder in Phase 1) and "Record Payment" (modal: amount, date, method, reference; block amounts larger than the balance).
- Payments: payment history table + monthly received-revenue figure.
- Inventory: stock table; rows with stock <= reorder level highlighted in light red with a "Low stock" pill; Add/Update item modal.
- Technicians: cards or table with name, phone, status (Available / On job), jobs completed.
- Reports: invoice balances, monthly revenue (Chart.js bar chart), completed jobs per technician (Chart.js), low-stock list.

TECHNICIAN PANEL (separate layout, simpler sidebar: My Jobs, Logout; same flat style)
- My Jobs: list of ONLY the logged-in technician's jobs (use Bilal K. in the mock) showing customer details, service information and scheduled date, with status pills.
- Job detail: customer name, phone, address, service lines (NO prices, NO invoice or payment info), scheduled date. Status buttons: "Start Job" (Pending/Confirmed -> In Progress). "Mark Completed" is NOT a plain button: it opens completion_report.
- Completion report form: Work notes, Completion details, Important observations. A job can only become Completed by submitting this report (all three fields required; observations may be "None"). On submit, show the job as Completed.
- The technician must never see admin pages, invoices, payments or other technicians' jobs. Add a simple role check in the mock Flask app (redirect to login).

## Mock data
Use realistic Karachi sample data, e.g. customers Ahmed Raza, Sana Malik, Faisal Iqbal, Ayesha Noor, Kamran Ali; technicians Bilal K., Usman T., Hamza A., Zubair S.; services like Ceiling fan installation, DB board repair, UPS wiring, AC socket fitting, Full house rewiring, Solar inspection, CCTV camera installation; amounts in PKR (format "PKR 11,000"). Include jobs in every status, at least one Completed job without an invoice, one with a partial payment, one fully paid, and one low-stock item. The dashboard numbers must be computed from the mock data, not hard-coded.

## Quality requirements
- Responsive: sidebar collapses to a top bar/hamburger on small screens; tables scroll horizontally on mobile.
- Reusable Jinja macros/partials for status pills, stat cards and the Generate Invoice button/modal (no copy-pasted markup).
- Accessible: labels on inputs, sufficient contrast, keyboard-focus styles, alt text on images.
- Clean, commented code a student can explain in a viva. No inline styles. One style.css using CSS variables.
- Add "TODO Phase 2" comments wherever a form submit or data load will later hit the backend/MySQL.

## Verify before finishing
1. Run the app and open every page without errors.
2. If Playwright is available, take screenshots of the dashboard, bookings, booking_detail with the Generate Invoice modal, invoice_view, inventory, reports, and the technician pages. Compare the dashboard against docs/ui_reference.png and fix differences in colors, spacing and typography.
3. Test both roles: admin cannot be confused with technician pages, and the technician cannot open admin URLs.
4. Check the Generate Invoice button appears only for the correct bookings.

## Deliverable
The working frontend with mock data, a README with run steps, and a short summary of what each page does and which Phase 2 hooks (TODO comments) are left. Do not start Phase 2.

 

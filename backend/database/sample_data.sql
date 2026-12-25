-- =============================================================================
-- SB Volt - sample_data.sql
-- Realistic Karachi sample data (same people, jobs and prices as the Phase 1 demo).
-- Run AFTER schema.sql. Running it again resets every table to this data.
--
-- Dates are relative to the day you run it (CURDATE() - INTERVAL n DAY), so the
-- dashboard always has jobs "today". Re-run this file to refresh the dates.
--
-- The data goes in through the same rules the app uses:
--   * jobs are inserted as In Progress, get their completion report, and only
--     then are UPDATEd to Completed (the trigger refuses it without a report);
--   * payments go through the payment triggers, which set invoice_status.
-- Demo passwords are listed in README.md.
-- =============================================================================
USE sb_volt;

-- ---- Empty every table and restart the AUTO_INCREMENT counters --------------
SET FOREIGN_KEY_CHECKS = 0;
TRUNCATE TABLE payments;
TRUNCATE TABLE invoices;
TRUNCATE TABLE job_reports;
TRUNCATE TABLE booking_details;
TRUNCATE TABLE service_bookings;
TRUNCATE TABLE user_accounts;
TRUNCATE TABLE inventory_items;
TRUNCATE TABLE services;
TRUNCATE TABLE service_categories;
TRUNCATE TABLE employees;
TRUNCATE TABLE customers;
SET FOREIGN_KEY_CHECKS = 1;

-- ---- Customers ---------------------------------------------------------------
INSERT INTO customers (customer_id, customer_name, phone, email, address) VALUES
(1, 'Ahmed Raza',     '0300-2145789', 'ahmed.raza@gmail.com',     'House 42, Street 7, DHA Phase 6, Karachi'),
(2, 'Sana Malik',     '0321-8890132', 'sana.malik@yahoo.com',     'Flat B-12, Block 13-D, Gulshan-e-Iqbal, Karachi'),
(3, 'Faisal Iqbal',   '0333-4412907', 'faisal.iqbal@outlook.com', 'House R-88, Block H, North Nazimabad, Karachi'),
(4, 'Ayesha Khan',    '0345-2201876', 'ayesha.khan@gmail.com',    'Apartment 5C, Block 5, Clifton, Karachi'),
(5, 'Kamran Ali',     '0312-7765420', 'kamran.ali@gmail.com',     'House 19, Block 2, PECHS, Karachi'),
(6, 'Hina Shah',      '0301-5567321', 'hina.shah@hotmail.com',    'Plot 23, Bahadurabad, Karachi'),
(7, 'Imran Siddiqui', '0322-9034417', 'imran.siddiqui@gmail.com', 'House 7, Askari 5, Malir Cantt, Karachi');

-- ---- Employees: 4 technicians + 1 office admin ------------------------------
INSERT INTO employees (employee_id, employee_name, phone, job_role, speciality) VALUES
(1, 'Bilal K.',      '0300-1112233', 'Technician',   'Wiring & DB boards'),
(2, 'Usman T.',      '0321-4445566', 'Technician',   'House rewiring'),
(3, 'Hamza A.',      '0333-7778899', 'Technician',   'UPS & inverters'),
(4, 'Zubair S.',     '0345-1231234', 'Technician',   'Solar & CCTV'),
(5, 'Arij Bhatti', '0300-9988776', 'Office Admin', 'Front office & billing');

-- ---- Service categories and the price list (PKR) ---------------------------
INSERT INTO service_categories (category_id, category_name, description) VALUES
(1, 'Fans & Fixtures',     'Ceiling, exhaust and pedestal fan work'),
(2, 'Wiring & DB Boards',  'Distribution boards, breakers and house wiring'),
(3, 'Power Backup',        'UPS and inverter wiring'),
(4, 'Sockets & AC Points', 'Power sockets and dedicated AC points'),
(5, 'Solar',               'Solar panel and inverter inspection'),
(6, 'Security Systems',    'CCTV cameras and NVR setup');

INSERT INTO services (service_id, category_id, service_name, description, base_price) VALUES
(1, 1, 'Ceiling fan installation', 'Fit one ceiling fan with regulator',          1500.00),
(2, 2, 'DB board repair',          'Find and fix faults in a distribution board', 4500.00),
(3, 3, 'UPS wiring',               'Wire a UPS to the selected circuits',          6000.00),
(4, 4, 'AC socket fitting',        'One 15A AC socket with its own breaker',      2500.00),
(5, 2, 'Full house rewiring',      'Replace all wiring of a house or shop',      85000.00),
(6, 5, 'Solar inspection',         'Panels, inverter and connections check',      5000.00),
(7, 6, 'CCTV camera installation', 'Mount one camera and run its cable',          3500.00);

-- ---- Bookings ------------------------------------------------------------------
-- Jobs that will be Completed are inserted as 'In Progress' first (see header).
INSERT INTO service_bookings
    (booking_id, customer_id, employee_id, booking_date, scheduled_date, service_address, booking_status, notes)
VALUES
-- older jobs: completed, invoiced and paid (they feed the revenue chart)
(1036, 3, 4, CURDATE() - INTERVAL 153 DAY, CURDATE() - INTERVAL 150 DAY, 'House R-88, Block H, North Nazimabad, Karachi',   'In Progress', 'Annual solar check.'),
(1037, 5, 2, CURDATE() - INTERVAL 130 DAY, CURDATE() - INTERVAL 125 DAY, 'House 19, Block 2, PECHS, Karachi',               'In Progress', 'Old aluminium wiring.'),
(1038, 4, 1, CURDATE() - INTERVAL 97 DAY,  CURDATE() - INTERVAL 95 DAY,  'Apartment 5C, Block 5, Clifton, Karachi',         'In Progress', '6 cameras, NVR already on site.'),
(1039, 2, 3, CURDATE() - INTERVAL 72 DAY,  CURDATE() - INTERVAL 70 DAY,  'Flat B-12, Block 13-D, Gulshan-e-Iqbal, Karachi', 'In Progress', NULL),
(1040, 1, 1, CURDATE() - INTERVAL 42 DAY,  CURDATE() - INTERVAL 40 DAY,  'House 42, Street 7, DHA Phase 6, Karachi',        'In Progress', NULL),
(1041, 6, 2, CURDATE() - INTERVAL 17 DAY,  CURDATE() - INTERVAL 15 DAY,  'Plot 23, Bahadurabad, Karachi',                   'In Progress', NULL),
-- current jobs
(1042, 1, 1, CURDATE() - INTERVAL 3 DAY,   CURDATE() - INTERVAL 1 DAY,   'House 42, Street 7, DHA Phase 6, Karachi',        'In Progress', 'Three fans in bedrooms.'),
(1043, 2, 2, CURDATE() - INTERVAL 2 DAY,   CURDATE(),                    'Flat B-12, Block 13-D, Gulshan-e-Iqbal, Karachi', 'In Progress', 'Breaker trips at night.'),
(1044, 3, 3, CURDATE() - INTERVAL 2 DAY,   CURDATE(),                    'House R-88, Block H, North Nazimabad, Karachi',   'Pending',     'Customer will buy UPS himself.'),
(1045, 4, 1, CURDATE() - INTERVAL 4 DAY,   CURDATE() - INTERVAL 2 DAY,   'Apartment 5C, Block 5, Clifton, Karachi',         'In Progress', 'Two split ACs.'),
(1046, 5, 2, CURDATE() - INTERVAL 3 DAY,   CURDATE(),                    'Shop 3, Tariq Road, Karachi',                     'In Progress', 'Shop rewiring, 2-day job.'),
-- invoiced jobs: partial / fully paid / unpaid
(1047, 6, 4, CURDATE() - INTERVAL 11 DAY,  CURDATE() - INTERVAL 9 DAY,   'Plot 23, Bahadurabad, Karachi',                   'In Progress', NULL),
(1048, 7, 1, CURDATE() - INTERVAL 14 DAY,  CURDATE() - INTERVAL 12 DAY,  'House 7, Askari 5, Malir Cantt, Karachi',         'In Progress', '4 outdoor cameras.'),
(1049, 1, 3, CURDATE() - INTERVAL 8 DAY,   CURDATE() - INTERVAL 6 DAY,   'House 42, Street 7, DHA Phase 6, Karachi',        'In Progress', NULL),
-- upcoming and other statuses
(1050, 2, 1, CURDATE() - INTERVAL 1 DAY,   CURDATE() + INTERVAL 1 DAY,   'Flat B-12, Block 13-D, Gulshan-e-Iqbal, Karachi', 'Confirmed',   'Kitchen exhaust fan point too.'),
(1051, 3, 1, CURDATE() - INTERVAL 1 DAY,   CURDATE(),                    'House R-88, Block H, North Nazimabad, Karachi',   'Pending',     'Roof access via stairs.'),
(1052, 5, 4, CURDATE() - INTERVAL 6 DAY,   CURDATE() - INTERVAL 3 DAY,   'House 19, Block 2, PECHS, Karachi',               'Cancelled',   'Customer travelling.'),
-- completed fault-finding visit with NO service lines: Generate Invoice must stay hidden
(1053, 4, 4, CURDATE() - INTERVAL 2 DAY,   CURDATE() - INTERVAL 1 DAY,   'Apartment 5C, Block 5, Clifton, Karachi',         'In Progress', 'Fault finding visit; charges to be added.'),
(1054, 6, 1, CURDATE() - INTERVAL 1 DAY,   CURDATE(),                    'Plot 23, Bahadurabad, Karachi',                   'In Progress', NULL);

-- ---- Service lines (unit_price copied from the price list) ----------------------
INSERT INTO booking_details (booking_id, service_id, quantity, unit_price) VALUES
(1036, 6, 1, 5000.00), (1036, 2, 1, 4500.00),
(1037, 5, 1, 85000.00),
(1038, 7, 6, 3500.00),
(1039, 3, 1, 6000.00), (1039, 4, 2, 2500.00),
(1040, 1, 4, 1500.00),
(1041, 2, 1, 4500.00), (1041, 4, 1, 2500.00),
(1042, 1, 3, 1500.00),
(1043, 2, 1, 4500.00),
(1044, 3, 1, 6000.00),
(1045, 4, 2, 2500.00),
(1046, 5, 1, 85000.00),
(1047, 6, 1, 5000.00), (1047, 2, 1, 4500.00),
(1048, 7, 4, 3500.00),
(1049, 2, 1, 4500.00),
(1050, 1, 1, 1500.00),
(1051, 6, 1, 5000.00),
(1052, 4, 1, 2500.00),
(1054, 3, 1, 6000.00);

-- ---- Completion reports, then the jobs become Completed -------------------------
INSERT INTO job_reports (booking_id, employee_id, work_notes, completion_details, observations, submitted_at) VALUES
(1036, 4, 'Inspected 6 panels and inverter, tightened DB connections.', 'Panels cleaned, output normal.',       'None',                                TIMESTAMP(CURDATE() - INTERVAL 150 DAY, '16:10:00')),
(1037, 2, 'Replaced full house wiring with 2.5mm and 4mm copper.',     'All circuits tested with a megger.',    'Earth pit needs watering in summer.', TIMESTAMP(CURDATE() - INTERVAL 121 DAY, '18:00:00')),
(1038, 1, 'Mounted 6 dome cameras and ran cable to the NVR.',          'Mobile viewing configured.',            'None',                                TIMESTAMP(CURDATE() - INTERVAL 95 DAY,  '17:20:00')),
(1039, 3, 'UPS wired to lights and fans circuit, 2 AC sockets fitted.', 'Changeover tested.',                   'Battery is 3 years old.',             TIMESTAMP(CURDATE() - INTERVAL 70 DAY,  '15:45:00')),
(1040, 1, 'Installed 4 ceiling fans with new capacitors.',             'All fans balanced.',                    'None',                                TIMESTAMP(CURDATE() - INTERVAL 40 DAY,  '13:30:00')),
(1041, 2, 'Replaced burnt busbar in DB, fitted AC socket.',            'Load balanced across phases.',          'Main breaker is undersized.',         TIMESTAMP(CURDATE() - INTERVAL 15 DAY,  '16:40:00')),
(1042, 1, 'Installed 3 ceiling fans with regulators.',                 'All fans tested at every speed.',       'Lounge switchboard is loose.',        TIMESTAMP(CURDATE() - INTERVAL 1 DAY,   '14:15:00')),
(1045, 1, 'Fitted 2 x 15A AC sockets with dedicated breakers.',        'Both ACs running on new sockets.',      'None',                                TIMESTAMP(CURDATE() - INTERVAL 2 DAY,   '12:50:00')),
(1047, 4, 'Solar system inspected, DB board repaired.',                'Inverter firmware updated.',            'Panel 4 has a cracked corner.',       TIMESTAMP(CURDATE() - INTERVAL 9 DAY,   '17:05:00')),
(1048, 1, 'Installed 4 bullet cameras around the boundary wall.',      'Night vision checked.',                 'None',                                TIMESTAMP(CURDATE() - INTERVAL 12 DAY,  '18:30:00')),
(1049, 3, 'Replaced 2 MCBs in the DB board.',                          'Board labelled.',                       'None',                                TIMESTAMP(CURDATE() - INTERVAL 6 DAY,   '11:20:00')),
(1053, 4, 'Traced short circuit to the kitchen socket.',               'Socket isolated.',                      'Kitchen wiring needs replacement.',   TIMESTAMP(CURDATE() - INTERVAL 1 DAY,   '19:00:00'));

UPDATE service_bookings
   SET booking_status = 'Completed'
 WHERE booking_id IN (1036, 1037, 1038, 1039, 1040, 1041, 1042, 1045, 1047, 1048, 1049, 1053);

-- ---- Invoices -----------------------------------------------------------------
-- total_amount = SUM(line_total) - discount, read from the booking's own lines.
-- 1042 and 1045 are Completed with lines and NO invoice: ready to invoice.
INSERT INTO invoices (invoice_id, booking_id, invoice_date, due_date, total_amount, discount_amount)
SELECT 1, 1036, CURDATE() - INTERVAL 150 DAY, CURDATE() - INTERVAL 136 DAY, SUM(line_total) - 500, 500
  FROM booking_details WHERE booking_id = 1036;
INSERT INTO invoices (invoice_id, booking_id, invoice_date, due_date, total_amount, discount_amount)
SELECT 2, 1037, CURDATE() - INTERVAL 121 DAY, CURDATE() - INTERVAL 107 DAY, SUM(line_total) - 5000, 5000
  FROM booking_details WHERE booking_id = 1037;
INSERT INTO invoices (invoice_id, booking_id, invoice_date, due_date, total_amount, discount_amount)
SELECT 3, 1038, CURDATE() - INTERVAL 95 DAY, CURDATE() - INTERVAL 81 DAY, SUM(line_total) - 1000, 1000
  FROM booking_details WHERE booking_id = 1038;
INSERT INTO invoices (invoice_id, booking_id, invoice_date, due_date, total_amount, discount_amount)
SELECT 4, 1039, CURDATE() - INTERVAL 70 DAY, CURDATE() - INTERVAL 56 DAY, SUM(line_total), 0
  FROM booking_details WHERE booking_id = 1039;
INSERT INTO invoices (invoice_id, booking_id, invoice_date, due_date, total_amount, discount_amount)
SELECT 5, 1040, CURDATE() - INTERVAL 40 DAY, CURDATE() - INTERVAL 26 DAY, SUM(line_total), 0
  FROM booking_details WHERE booking_id = 1040;
INSERT INTO invoices (invoice_id, booking_id, invoice_date, due_date, total_amount, discount_amount)
SELECT 6, 1041, CURDATE() - INTERVAL 15 DAY, CURDATE() - INTERVAL 1 DAY, SUM(line_total), 0
  FROM booking_details WHERE booking_id = 1041;
INSERT INTO invoices (invoice_id, booking_id, invoice_date, due_date, total_amount, discount_amount)
SELECT 7, 1047, CURDATE() - INTERVAL 9 DAY, CURDATE() + INTERVAL 5 DAY, SUM(line_total) - 500, 500
  FROM booking_details WHERE booking_id = 1047;
INSERT INTO invoices (invoice_id, booking_id, invoice_date, due_date, total_amount, discount_amount)
SELECT 8, 1048, CURDATE() - INTERVAL 12 DAY, CURDATE() + INTERVAL 2 DAY, SUM(line_total) - 1000, 1000
  FROM booking_details WHERE booking_id = 1048;
INSERT INTO invoices (invoice_id, booking_id, invoice_date, due_date, total_amount, discount_amount)
SELECT 9, 1049, CURDATE() - INTERVAL 6 DAY, CURDATE() + INTERVAL 8 DAY, SUM(line_total), 0
  FROM booking_details WHERE booking_id = 1049;

-- ---- Payments (the triggers check the balance and set invoice_status) ---------
-- INV-1007 is part-paid (5,000 of 9,000); INV-1008 is paid in two parts;
-- INV-1009 has no payment yet.
INSERT INTO payments (invoice_id, payment_date, amount, payment_method, reference_no, received_by) VALUES
(1, CURDATE() - INTERVAL 148 DAY,  9000.00, 'Cash',          NULL,        5),
(2, CURDATE() - INTERVAL 121 DAY, 50000.00, 'Bank Transfer', 'HBL-77821', 5),
(2, CURDATE() - INTERVAL 110 DAY, 30000.00, 'Bank Transfer', 'HBL-78310', 5),
(3, CURDATE() - INTERVAL 92 DAY,  20000.00, 'JazzCash',      'JC-552190', 5),
(4, CURDATE() - INTERVAL 66 DAY,  11000.00, 'Cash',          NULL,        5),
(5, CURDATE() - INTERVAL 38 DAY,   6000.00, 'Easypaisa',     'EP-310045', 5),
(6, CURDATE() - INTERVAL 12 DAY,   7000.00, 'Cash',          NULL,        5),
(7, CURDATE() - INTERVAL 7 DAY,    5000.00, 'Cash',          NULL,        5),
(8, CURDATE() - INTERVAL 11 DAY,   8000.00, 'Bank Transfer', 'MCB-10293', 5),
(8, CURDATE() - INTERVAL 4 DAY,    5000.00, 'JazzCash',      'JC-601877', 5);

-- ---- Inventory (2 items at or below their reorder level) ----------------------
INSERT INTO inventory_items (item_name, item_category, unit, stock_qty, reorder_level, unit_cost, supplier_name) VALUES
('Copper wire 2.5mm (90m coil)', 'Wiring',     'coil',   14,  5,  9800.00, 'Saddar Electric Wholesale'),
('Copper wire 4mm (90m coil)',   'Wiring',     'coil',    6,  4, 15500.00, 'Saddar Electric Wholesale'),
('Circuit breaker 32A (MCB)',    'Protection', 'pcs',     3, 10,   950.00, 'Abdullah Haroon Road Traders'),
('Ceiling fan capacitor 2.5uF',  'Fans',       'pcs',    40, 15,   180.00, 'Karachi Fan Parts House'),
('PVC conduit pipe 20mm',        'Conduit',    'length', 120, 50,  220.00, 'Saddar Electric Wholesale'),
('DB box 8-way',                 'Boards',     'pcs',     5,  5,  3200.00, 'Abdullah Haroon Road Traders'),
('CCTV dome camera 2MP',         'CCTV',       'pcs',     9,  6,  6500.00, 'Techno Security Supplies'),
('Solar MC4 connector (pair)',   'Solar',      'pair',   30, 20,   350.00, 'Sunrise Solar Traders'),
('AC socket 15A',                'Sockets',    'pcs',    12, 10,   450.00, 'Abdullah Haroon Road Traders');

-- ---- Logins (Werkzeug scrypt hashes; the plain passwords are in README.md) ----
INSERT INTO user_accounts (username, password_hash, role, employee_id) VALUES
('admin',  'scrypt:32768:8:1$SxjayShv8CIJJDL4$f8c42764fd77df1b8b92bad9d02d9c6b052690468267231daeede274bfddcc3bb553e31c01861e832195246f0926bcd16d8d55860bc64010445dc1a8f8f23922', 'Admin',      5),
('bilal',  'scrypt:32768:8:1$M4qY3PCJJNijBNtb$2748e40260f12be166b9ca499e1994ca8a21dbcdf431a8f44cf5988d2499097a17ec800166ffc1a74812065488fc40edee2b450dd7089cbdc5d183194023c1e2', 'Technician', 1),
('usman',  'scrypt:32768:8:1$XsHn1t7FtY1BLYlP$2dabc31181074bf1edf25b60b36d185a774860e3715fd83a7ba66520afd2163de17cfd4ea2cc21099fa0802222be6b834ac68348a7c4f6677c0c593d9974ae62', 'Technician', 2),
('hamza',  'scrypt:32768:8:1$cpV3n6KhL7tn41cv$b8a10a3cd9b1e4a602e65d4ea6890ff2a4af280138b935277e260283f0ce029dc50c609ab3fde0cda0fe0b0daf6ff69474bf5ba326d8541c05b56fab08eb2e1f', 'Technician', 3),
('zubair', 'scrypt:32768:8:1$6Ncz8IskAfSJcxzk$f7e1ab13fbbebc8e763996dedf2be061f4aed00bee205949cd13509203ecbc7376d3904a6658999b597284ffefb459a5271f65f942531e6938d90c7355fa7741', 'Technician', 4);

-- ---- Quick check: every invoice status was set by the triggers -----------------
SELECT invoice_no, total_amount, paid_amount, balance_due, invoice_status
  FROM v_invoice_payment_summary
 ORDER BY invoice_id;

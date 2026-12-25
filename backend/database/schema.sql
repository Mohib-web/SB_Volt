-- =============================================================================
-- SB Volt - Electrical Service Management System
-- schema.sql : database, tables, indexes, views, stored procedures and triggers
--
-- Run this file first (MySQL Workbench: File > Open SQL Script, then the
-- lightning-bolt "Execute all" button), then sample_data.sql.
-- WARNING: it drops and recreates the sb_volt database.
-- Requires MySQL 8.0.16 or newer (CHECK constraints, expression defaults).
-- =============================================================================

DROP DATABASE IF EXISTS sb_volt;
CREATE DATABASE sb_volt CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE sb_volt;

-- -----------------------------------------------------------------------------
-- 1. TABLES  (parents first, so every FOREIGN KEY points at an existing table)
--    Every foreign key is ON DELETE RESTRICT: a customer, service, booking or
--    invoice that is still referenced can never be deleted by accident.
-- -----------------------------------------------------------------------------

-- Customers: one row per customer; a phone number belongs to one customer only.
CREATE TABLE customers (
    customer_id    INT          NOT NULL AUTO_INCREMENT,
    customer_name  VARCHAR(100) NOT NULL,
    phone          VARCHAR(20)  NOT NULL,
    email          VARCHAR(120) NULL,
    address        VARCHAR(255) NOT NULL,
    created_at     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_customers PRIMARY KEY (customer_id),
    CONSTRAINT uq_customers_phone UNIQUE (phone),
    CONSTRAINT chk_customers_name CHECK (TRIM(customer_name) <> '')
);

-- Employees: technicians and office staff.
-- speciality is shown on the Technicians page (e.g. "Solar & CCTV").
CREATE TABLE employees (
    employee_id    INT          NOT NULL AUTO_INCREMENT,
    employee_name  VARCHAR(100) NOT NULL,
    phone          VARCHAR(20)  NOT NULL,
    job_role       ENUM('Technician', 'Office Admin') NOT NULL DEFAULT 'Technician',
    speciality     VARCHAR(80)  NULL,
    active         BOOLEAN      NOT NULL DEFAULT TRUE,
    CONSTRAINT pk_employees PRIMARY KEY (employee_id),
    CONSTRAINT uq_employees_phone UNIQUE (phone)
);

-- Service categories (Fans & Lighting, Solar, CCTV ...).
CREATE TABLE service_categories (
    category_id    INT          NOT NULL AUTO_INCREMENT,
    category_name  VARCHAR(60)  NOT NULL,
    description    VARCHAR(255) NULL,
    CONSTRAINT pk_service_categories PRIMARY KEY (category_id),
    CONSTRAINT uq_service_categories_name UNIQUE (category_name)
);

-- Services: the price list. base_price is copied into booking_details when a
-- line is added, so a later price change never alters an old job or invoice.
CREATE TABLE services (
    service_id     INT           NOT NULL AUTO_INCREMENT,
    category_id    INT           NOT NULL,
    service_name   VARCHAR(100)  NOT NULL,
    description    VARCHAR(255)  NULL,
    base_price     DECIMAL(12,2) NOT NULL,
    active         BOOLEAN       NOT NULL DEFAULT TRUE,
    CONSTRAINT pk_services PRIMARY KEY (service_id),
    CONSTRAINT uq_services_name UNIQUE (service_name),
    CONSTRAINT fk_services_category FOREIGN KEY (category_id)
        REFERENCES service_categories (category_id) ON DELETE RESTRICT,
    CONSTRAINT chk_services_price CHECK (base_price >= 0)
);

-- Service bookings (jobs). employee_id is NULL until a technician is assigned.
CREATE TABLE service_bookings (
    booking_id      INT          NOT NULL AUTO_INCREMENT,
    customer_id     INT          NOT NULL,
    employee_id     INT          NULL,
    booking_date    DATE         NOT NULL DEFAULT (CURDATE()),
    scheduled_date  DATE         NOT NULL,
    service_address VARCHAR(255) NOT NULL,
    booking_status  ENUM('Pending', 'Confirmed', 'In Progress', 'Completed', 'Cancelled')
                    NOT NULL DEFAULT 'Pending',
    notes           VARCHAR(500) NULL,
    CONSTRAINT pk_service_bookings PRIMARY KEY (booking_id),
    CONSTRAINT fk_bookings_customer FOREIGN KEY (customer_id)
        REFERENCES customers (customer_id) ON DELETE RESTRICT,
    CONSTRAINT fk_bookings_employee FOREIGN KEY (employee_id)
        REFERENCES employees (employee_id) ON DELETE RESTRICT
);

-- Booking details: the service lines of a booking.
-- line_total is calculated by MySQL and can never disagree with qty x price.
CREATE TABLE booking_details (
    detail_id   INT           NOT NULL AUTO_INCREMENT,
    booking_id  INT           NOT NULL,
    service_id  INT           NOT NULL,
    quantity    INT           NOT NULL DEFAULT 1,
    unit_price  DECIMAL(12,2) NOT NULL,
    line_total  DECIMAL(12,2) GENERATED ALWAYS AS (quantity * unit_price) STORED,
    CONSTRAINT pk_booking_details PRIMARY KEY (detail_id),
    CONSTRAINT fk_details_booking FOREIGN KEY (booking_id)
        REFERENCES service_bookings (booking_id) ON DELETE RESTRICT,
    CONSTRAINT fk_details_service FOREIGN KEY (service_id)
        REFERENCES services (service_id) ON DELETE RESTRICT,
    CONSTRAINT chk_details_quantity CHECK (quantity > 0),
    CONSTRAINT chk_details_price CHECK (unit_price >= 0)
);

-- Invoices: at most ONE invoice per booking (UNIQUE booking_id).
-- total_amount = lines total - discount, fixed when the invoice is generated.
-- invoice_status is kept up to date by the payment triggers.
CREATE TABLE invoices (
    invoice_id      INT           NOT NULL AUTO_INCREMENT,
    booking_id      INT           NOT NULL,
    invoice_date    DATE          NOT NULL DEFAULT (CURDATE()),
    due_date        DATE          NOT NULL,
    total_amount    DECIMAL(12,2) NOT NULL,
    discount_amount DECIMAL(12,2) NOT NULL DEFAULT 0,
    invoice_status  ENUM('Unpaid', 'Partial', 'Paid') NOT NULL DEFAULT 'Unpaid',
    remarks         VARCHAR(255)  NULL,
    CONSTRAINT pk_invoices PRIMARY KEY (invoice_id),
    CONSTRAINT uq_invoices_booking UNIQUE (booking_id),
    CONSTRAINT fk_invoices_booking FOREIGN KEY (booking_id)
        REFERENCES service_bookings (booking_id) ON DELETE RESTRICT,
    CONSTRAINT chk_invoices_total CHECK (total_amount >= 0),
    CONSTRAINT chk_invoices_discount CHECK (discount_amount >= 0),
    CONSTRAINT chk_invoices_due CHECK (due_date >= invoice_date)
);

-- Payments: an invoice can be paid in several parts.
-- received_by is the office employee who took the payment.
CREATE TABLE payments (
    payment_id      INT           NOT NULL AUTO_INCREMENT,
    invoice_id      INT           NOT NULL,
    payment_date    DATE          NOT NULL DEFAULT (CURDATE()),
    amount          DECIMAL(12,2) NOT NULL,
    payment_method  ENUM('Cash', 'Bank Transfer', 'JazzCash', 'Easypaisa', 'Cheque') NOT NULL DEFAULT 'Cash',
    reference_no    VARCHAR(50)   NULL,
    received_by     INT           NULL,
    notes           VARCHAR(255)  NULL,
    CONSTRAINT pk_payments PRIMARY KEY (payment_id),
    CONSTRAINT fk_payments_invoice FOREIGN KEY (invoice_id)
        REFERENCES invoices (invoice_id) ON DELETE RESTRICT,
    CONSTRAINT fk_payments_employee FOREIGN KEY (received_by)
        REFERENCES employees (employee_id) ON DELETE RESTRICT,
    CONSTRAINT chk_payments_amount CHECK (amount > 0)
);

-- Inventory: stock of parts. An item is "low stock" when stock_qty <= reorder_level.
CREATE TABLE inventory_items (
    item_id        INT           NOT NULL AUTO_INCREMENT,
    item_name      VARCHAR(100)  NOT NULL,
    item_category  VARCHAR(50)   NOT NULL,
    unit           VARCHAR(20)   NOT NULL DEFAULT 'pcs',
    stock_qty      INT           NOT NULL DEFAULT 0,
    reorder_level  INT           NOT NULL DEFAULT 0,
    unit_cost      DECIMAL(12,2) NOT NULL DEFAULT 0,
    supplier_name  VARCHAR(100)  NULL,
    last_updated   DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT pk_inventory_items PRIMARY KEY (item_id),
    CONSTRAINT uq_inventory_items_name UNIQUE (item_name),
    CONSTRAINT chk_inventory_stock CHECK (stock_qty >= 0),
    CONSTRAINT chk_inventory_reorder CHECK (reorder_level >= 0),
    CONSTRAINT chk_inventory_cost CHECK (unit_cost >= 0)
);

-- NEW: job_reports - the technician's completion report, one per booking.
-- A booking can only become Completed once its report exists (see triggers).
CREATE TABLE job_reports (
    report_id          INT      NOT NULL AUTO_INCREMENT,
    booking_id         INT      NOT NULL,
    employee_id        INT      NOT NULL,
    work_notes         TEXT     NOT NULL,
    completion_details TEXT     NOT NULL,
    observations       TEXT     NOT NULL,
    submitted_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_job_reports PRIMARY KEY (report_id),
    CONSTRAINT uq_job_reports_booking UNIQUE (booking_id),
    CONSTRAINT fk_reports_booking FOREIGN KEY (booking_id)
        REFERENCES service_bookings (booking_id) ON DELETE RESTRICT,
    CONSTRAINT fk_reports_employee FOREIGN KEY (employee_id)
        REFERENCES employees (employee_id) ON DELETE RESTRICT,
    CONSTRAINT chk_reports_not_blank CHECK (TRIM(work_notes) <> ''
                                           AND TRIM(completion_details) <> ''
                                           AND TRIM(observations) <> '')
);

-- NEW: user_accounts - logins. Passwords are stored only as Werkzeug hashes.
-- A Technician login must be linked to an employee; one login per employee.
CREATE TABLE user_accounts (
    user_id        INT          NOT NULL AUTO_INCREMENT,
    username       VARCHAR(50)  NOT NULL,
    password_hash  VARCHAR(255) NOT NULL,
    role           ENUM('Admin', 'Technician') NOT NULL,
    employee_id    INT          NULL,
    active         BOOLEAN      NOT NULL DEFAULT TRUE,
    CONSTRAINT pk_user_accounts PRIMARY KEY (user_id),
    CONSTRAINT uq_user_accounts_username UNIQUE (username),
    CONSTRAINT uq_user_accounts_employee UNIQUE (employee_id),
    CONSTRAINT fk_users_employee FOREIGN KEY (employee_id)
        REFERENCES employees (employee_id) ON DELETE RESTRICT,
    CONSTRAINT chk_users_technician_employee CHECK (role = 'Admin' OR employee_id IS NOT NULL)
);

-- -----------------------------------------------------------------------------
-- 2. INDEXES for the columns the app filters and sorts on.
--    (Primary keys, UNIQUE columns and foreign keys are indexed automatically.)
-- -----------------------------------------------------------------------------
CREATE INDEX idx_bookings_status    ON service_bookings (booking_status);
CREATE INDEX idx_bookings_scheduled ON service_bookings (scheduled_date);
CREATE INDEX idx_payments_date      ON payments (payment_date);
CREATE INDEX idx_invoices_status    ON invoices (invoice_status);

-- -----------------------------------------------------------------------------
-- 3. VIEWS
-- -----------------------------------------------------------------------------

-- Jobs that are ready to invoice: Completed + at least one service line + no invoice.
-- The orange "Generate Invoice" button is shown only for bookings in this view.
CREATE VIEW completed_jobs_awaiting_invoice AS
SELECT b.booking_id,
       b.customer_id,
       c.customer_name,
       b.employee_id,
       b.scheduled_date,
       COUNT(d.detail_id) AS line_count,
       SUM(d.line_total)  AS lines_total
FROM service_bookings b
JOIN customers c       ON c.customer_id = b.customer_id
JOIN booking_details d ON d.booking_id  = b.booking_id          -- inner join: needs >= 1 line
LEFT JOIN invoices i   ON i.booking_id  = b.booking_id
WHERE b.booking_status = 'Completed'
  AND i.invoice_id IS NULL                                     -- no invoice yet
GROUP BY b.booking_id, b.customer_id, c.customer_name, b.employee_id, b.scheduled_date;

-- One row per invoice with what has been paid and what is still owed.
-- invoice_no is formatted here so every page shows the same number (INV-1001 ...).
CREATE VIEW v_invoice_payment_summary AS
SELECT i.invoice_id,
       CONCAT('INV-', 1000 + i.invoice_id)            AS invoice_no,
       i.booking_id,
       b.customer_id,
       c.customer_name,
       i.invoice_date,
       i.due_date,
       i.total_amount + i.discount_amount             AS lines_total,
       i.discount_amount,
       i.total_amount,
       COALESCE(p.paid_amount, 0)                     AS paid_amount,
       i.total_amount - COALESCE(p.paid_amount, 0)    AS balance_due,
       i.invoice_status
FROM invoices i
JOIN service_bookings b ON b.booking_id = i.booking_id
JOIN customers c        ON c.customer_id = b.customer_id
LEFT JOIN (SELECT invoice_id, SUM(amount) AS paid_amount
           FROM payments
           GROUP BY invoice_id) p ON p.invoice_id = i.invoice_id;

-- One row per booking with everything the booking lists need: customer,
-- technician, a summary of its services, the lines total, its invoice (if any)
-- and whether it is ready to invoice (from completed_jobs_awaiting_invoice).
-- The Flask app reads bookings through this view so each page uses one simple SELECT.
CREATE VIEW v_booking_overview AS
SELECT b.booking_id,
       CONCAT('SBV-', b.booking_id)              AS booking_code,
       b.booking_date,
       b.scheduled_date,
       b.booking_status,
       b.service_address,
       b.notes,
       c.customer_id,
       c.customer_name,
       c.phone                                   AS customer_phone,
       c.email                                   AS customer_email,
       b.employee_id,
       e.employee_name,
       COALESCE(l.services, 'Not added yet')     AS service_summary,
       COALESCE(l.line_count, 0)                 AS line_count,
       COALESCE(l.lines_total, 0)                AS lines_total,
       i.invoice_id,
       (a.booking_id IS NOT NULL)                AS can_generate_invoice
FROM service_bookings b
JOIN customers c      ON c.customer_id = b.customer_id
LEFT JOIN employees e ON e.employee_id = b.employee_id
LEFT JOIN (SELECT d.booking_id,
                  GROUP_CONCAT(s.service_name ORDER BY d.detail_id SEPARATOR ', ') AS services,
                  COUNT(*)          AS line_count,
                  SUM(d.line_total) AS lines_total
           FROM booking_details d
           JOIN services s ON s.service_id = d.service_id
           GROUP BY d.booking_id) l ON l.booking_id = b.booking_id
LEFT JOIN invoices i  ON i.booking_id = b.booking_id
LEFT JOIN completed_jobs_awaiting_invoice a ON a.booking_id = b.booking_id;

-- -----------------------------------------------------------------------------
-- 4. STORED PROCEDURES
--    Business rules are checked in the database, so they hold no matter which
--    program (the Flask app, Workbench, a test script) changes the data.
--    A broken rule raises SQLSTATE '45000' (MySQL error 1644) with a message
--    the app shows to the user as it is.
-- -----------------------------------------------------------------------------
DELIMITER $$

-- generate_invoice: create the invoice for a completed booking.
CREATE PROCEDURE generate_invoice(
    IN p_booking_id INT,
    IN p_due_date   DATE,
    IN p_discount   DECIMAL(12,2)
)
BEGIN
    DECLARE v_status      VARCHAR(20);
    DECLARE v_line_count  INT           DEFAULT 0;
    DECLARE v_lines_total DECIMAL(12,2) DEFAULT 0;
    DECLARE v_message     VARCHAR(255);

    SET v_status = (SELECT booking_status FROM service_bookings WHERE booking_id = p_booking_id);

    -- (1) the booking must exist
    IF v_status IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Booking does not exist.';
    END IF;

    -- (2) only a Completed job can be invoiced
    IF v_status <> 'Completed' THEN
        SET v_message = CONCAT('Only a Completed job can be invoiced. This job is ', v_status, '.');
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_message;
    END IF;

    -- (3) one invoice per booking
    IF EXISTS (SELECT 1 FROM invoices WHERE booking_id = p_booking_id) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'This booking already has an invoice.';
    END IF;

    -- (4) at least one service line
    SELECT COUNT(*), COALESCE(SUM(line_total), 0)
      INTO v_line_count, v_lines_total
      FROM booking_details
     WHERE booking_id = p_booking_id;

    IF v_line_count = 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Add at least one service line before generating the invoice.';
    END IF;

    -- (5) discount between 0 and the lines total
    IF p_discount IS NULL OR p_discount < 0 OR p_discount > v_lines_total THEN
        SET v_message = CONCAT('Discount must be between PKR 0 and the lines total (PKR ',
                               FORMAT(v_lines_total, 0), ').');
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_message;
    END IF;

    -- (6) due date not in the past
    IF p_due_date IS NULL OR p_due_date < CURDATE() THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Due date cannot be in the past.';
    END IF;

    INSERT INTO invoices (booking_id, invoice_date, due_date, total_amount, discount_amount, invoice_status)
    VALUES (p_booking_id, CURDATE(), p_due_date, v_lines_total - p_discount, p_discount, 'Unpaid');

    -- return the new invoice
    SELECT * FROM v_invoice_payment_summary WHERE invoice_id = LAST_INSERT_ID();
END$$

-- start_job: a technician moves their own Pending/Confirmed job to In Progress.
CREATE PROCEDURE start_job(
    IN p_booking_id  INT,
    IN p_employee_id INT
)
BEGIN
    DECLARE v_status   VARCHAR(20);
    DECLARE v_employee INT;

    IF NOT EXISTS (SELECT 1 FROM service_bookings WHERE booking_id = p_booking_id) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Booking does not exist.';
    END IF;

    SELECT booking_status, employee_id
      INTO v_status, v_employee
      FROM service_bookings
     WHERE booking_id = p_booking_id;

    IF v_employee IS NULL OR v_employee <> p_employee_id THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'This job is not assigned to you.';
    END IF;

    IF v_status NOT IN ('Pending', 'Confirmed') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Only a Pending or Confirmed job can be started.';
    END IF;

    UPDATE service_bookings SET booking_status = 'In Progress' WHERE booking_id = p_booking_id;
END$$

-- submit_completion_report: save the report AND complete the job in ONE transaction.
-- If anything fails, both changes are rolled back.
CREATE PROCEDURE submit_completion_report(
    IN p_booking_id         INT,
    IN p_employee_id        INT,
    IN p_work_notes         TEXT,
    IN p_completion_details TEXT,
    IN p_observations       TEXT
)
BEGIN
    DECLARE v_status   VARCHAR(20);
    DECLARE v_employee INT;

    -- on any error: undo everything, then pass the same error on to the caller
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    START TRANSACTION;

    IF NOT EXISTS (SELECT 1 FROM service_bookings WHERE booking_id = p_booking_id) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Booking does not exist.';
    END IF;

    -- FOR UPDATE locks the booking row until COMMIT (no double submission)
    SELECT booking_status, employee_id
      INTO v_status, v_employee
      FROM service_bookings
     WHERE booking_id = p_booking_id
       FOR UPDATE;

    IF v_employee IS NULL OR v_employee <> p_employee_id THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'This job is not assigned to you.';
    END IF;

    IF v_status <> 'In Progress' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Only a job that is In Progress can be completed.';
    END IF;

    IF TRIM(COALESCE(p_work_notes, '')) = ''
       OR TRIM(COALESCE(p_completion_details, '')) = ''
       OR TRIM(COALESCE(p_observations, '')) = '' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Work notes, completion details and observations are all required.';
    END IF;

    INSERT INTO job_reports (booking_id, employee_id, work_notes, completion_details, observations)
    VALUES (p_booking_id, p_employee_id, TRIM(p_work_notes), TRIM(p_completion_details), TRIM(p_observations));

    UPDATE service_bookings SET booking_status = 'Completed' WHERE booking_id = p_booking_id;

    COMMIT;
END$$

-- -----------------------------------------------------------------------------
-- 5. TRIGGERS
-- -----------------------------------------------------------------------------

-- A new booking cannot start as Completed (it has no report yet),
-- and only an active technician can be assigned.
CREATE TRIGGER trg_bookings_before_insert
BEFORE INSERT ON service_bookings
FOR EACH ROW
BEGIN
    IF NEW.booking_status = 'Completed' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'A new booking cannot start as Completed.';
    END IF;

    IF NEW.employee_id IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM employees
         WHERE employee_id = NEW.employee_id AND job_role = 'Technician' AND active = TRUE) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Only an active technician can be assigned to a booking.';
    END IF;
END$$

-- A booking becomes Completed ONLY when its completion report exists,
-- and a Completed booking cannot be moved back to another status.
CREATE TRIGGER trg_bookings_before_update
BEFORE UPDATE ON service_bookings
FOR EACH ROW
BEGIN
    IF NEW.booking_status = 'Completed' AND OLD.booking_status <> 'Completed'
       AND NOT EXISTS (SELECT 1 FROM job_reports WHERE booking_id = NEW.booking_id) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'A booking cannot be Completed without a completion report from the technician.';
    END IF;

    IF OLD.booking_status = 'Completed' AND NEW.booking_status <> 'Completed' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'A Completed booking cannot change status.';
    END IF;

    IF NEW.employee_id IS NOT NULL AND NOT (NEW.employee_id <=> OLD.employee_id) AND NOT EXISTS (
        SELECT 1 FROM employees
         WHERE employee_id = NEW.employee_id AND job_role = 'Technician' AND active = TRUE) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Only an active technician can be assigned to a booking.';
    END IF;
END$$

-- Service lines are locked once the booking has an invoice
-- (otherwise the invoice total would no longer match its lines).
CREATE TRIGGER trg_details_before_insert
BEFORE INSERT ON booking_details
FOR EACH ROW
BEGIN
    IF EXISTS (SELECT 1 FROM invoices WHERE booking_id = NEW.booking_id) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'This booking is already invoiced; its service lines are locked.';
    END IF;
END$$

-- Block overpayment: a payment can never be more than the invoice balance.
CREATE TRIGGER trg_payments_before_insert
BEFORE INSERT ON payments
FOR EACH ROW
BEGIN
    DECLARE v_total   DECIMAL(12,2);
    DECLARE v_paid    DECIMAL(12,2);
    DECLARE v_message VARCHAR(255);

    IF NOT EXISTS (SELECT 1 FROM invoices WHERE invoice_id = NEW.invoice_id) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Invoice does not exist.';
    END IF;

    -- FOR UPDATE: two payments for the same invoice are checked one after the other
    SELECT total_amount INTO v_total FROM invoices WHERE invoice_id = NEW.invoice_id FOR UPDATE;
    SELECT COALESCE(SUM(amount), 0) INTO v_paid FROM payments WHERE invoice_id = NEW.invoice_id;

    IF NEW.amount > v_total - v_paid THEN
        SET v_message = CONCAT('Payment exceeds invoice balance (balance due: PKR ',
                               FORMAT(v_total - v_paid, 0), ').');
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_message;
    END IF;
END$$

-- After every payment, set the invoice status from what has been paid so far.
CREATE TRIGGER trg_payments_after_insert
AFTER INSERT ON payments
FOR EACH ROW
BEGIN
    DECLARE v_total DECIMAL(12,2);
    DECLARE v_paid  DECIMAL(12,2);

    SELECT total_amount INTO v_total FROM invoices WHERE invoice_id = NEW.invoice_id;
    SELECT SUM(amount)  INTO v_paid  FROM payments WHERE invoice_id = NEW.invoice_id;

    UPDATE invoices
       SET invoice_status = CASE WHEN v_paid >= v_total THEN 'Paid'
                                 WHEN v_paid > 0        THEN 'Partial'
                                 ELSE 'Unpaid' END
     WHERE invoice_id = NEW.invoice_id;
END$$

DELIMITER ;

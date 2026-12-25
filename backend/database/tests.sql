-- =============================================================================
-- SB Volt - tests.sql : 13 test cases for the constraints, procedures and triggers
--
-- Run on a fresh database: schema.sql, then sample_data.sql, then this file.
-- The tests CHANGE data (they generate an invoice, add payments, complete a job),
-- so run sample_data.sql again afterwards to reset the demo data.
--
-- How it works: a statement that SHOULD fail is run through test_expect_error(),
-- which catches the error and records PASS when the expected MySQL error number
-- came back. test_check() compares a value with the expected one. The last
-- SELECT shows every result; all 13 rows should say PASS.
--
-- MySQL error numbers used:
--   1062 duplicate value in a UNIQUE column      1452 foreign key points nowhere
--   3819 CHECK constraint violated               1644 our own SIGNAL (business rule)
-- =============================================================================
USE sb_volt;

DROP TEMPORARY TABLE IF EXISTS test_results;
CREATE TEMPORARY TABLE test_results (
    test_no   VARCHAR(5),
    test_name VARCHAR(100),
    expected  VARCHAR(60),
    result    VARCHAR(4),
    detail    VARCHAR(255)
);

DROP PROCEDURE IF EXISTS test_expect_error;
DROP PROCEDURE IF EXISTS test_check;

DELIMITER $$

-- Run p_sql and record PASS if it fails with MySQL error p_errno.
CREATE PROCEDURE test_expect_error(IN p_no VARCHAR(5), IN p_name VARCHAR(100),
                                   IN p_errno INT, IN p_sql TEXT)
BEGIN
    DECLARE v_errno INT DEFAULT 0;
    DECLARE v_msg   VARCHAR(255) DEFAULT '';
    DECLARE CONTINUE HANDLER FOR SQLEXCEPTION
        GET DIAGNOSTICS CONDITION 1 v_errno = MYSQL_ERRNO, v_msg = MESSAGE_TEXT;

    SET @test_sql = p_sql;
    PREPARE test_stmt FROM @test_sql;
    EXECUTE test_stmt;
    DEALLOCATE PREPARE test_stmt;

    INSERT INTO test_results VALUES (
        p_no, p_name, CONCAT('rejected, error ', p_errno),
        IF(v_errno = p_errno, 'PASS', 'FAIL'),
        IF(v_errno = 0, 'Statement was accepted (should have failed)', CONCAT(v_errno, ': ', v_msg)));
END$$

-- Record PASS if p_actual equals p_expected.
CREATE PROCEDURE test_check(IN p_no VARCHAR(5), IN p_name VARCHAR(100),
                            IN p_expected VARCHAR(60), IN p_actual VARCHAR(255))
BEGIN
    INSERT INTO test_results VALUES (
        p_no, p_name, p_expected,
        IF(p_actual = p_expected, 'PASS', 'FAIL'),
        CONCAT('got: ', COALESCE(p_actual, 'NULL')));
END$$

DELIMITER ;

-- T01 Duplicate phone: 0300-2145789 already belongs to Ahmed Raza (UNIQUE phone).
CALL test_expect_error('T01', 'Duplicate customer phone is rejected', 1062,
  'INSERT INTO customers (customer_name, phone, address) VALUES (''Test Person'', ''0300-2145789'', ''Test address, Karachi'')');

-- T02 Invalid foreign key: customer 9999 does not exist.
CALL test_expect_error('T02', 'Booking for a missing customer is rejected', 1452,
  'INSERT INTO service_bookings (customer_id, scheduled_date, service_address) VALUES (9999, CURDATE(), ''Nowhere'')');

-- T03 Negative price: CHECK (base_price >= 0).
CALL test_expect_error('T03', 'Service with a negative price is rejected', 3819,
  'INSERT INTO services (category_id, service_name, base_price) VALUES (1, ''Test negative service'', -100)');

-- T04 Invoice a Pending job: SBV-1044 is Pending.
CALL test_expect_error('T04', 'Invoice for a Pending job is rejected', 1644,
  'CALL generate_invoice(1044, CURDATE() + INTERVAL 14 DAY, 0)');

-- T05 Invoice twice: SBV-1036 already has INV-1001.
CALL test_expect_error('T05', 'Second invoice for the same job is rejected', 1644,
  'CALL generate_invoice(1036, CURDATE() + INTERVAL 14 DAY, 0)');

-- T06 Invoice with no service lines: SBV-1053 is Completed but has no lines.
CALL test_expect_error('T06', 'Invoice for a job with no lines is rejected', 1644,
  'CALL generate_invoice(1053, CURDATE() + INTERVAL 14 DAY, 0)');

-- T07 Discount larger than the lines total: SBV-1042 lines total is PKR 4,500.
CALL test_expect_error('T07', 'Discount above the lines total is rejected', 1644,
  'CALL generate_invoice(1042, CURDATE() + INTERVAL 14 DAY, 5000)');

-- T08 Due date in the past.
CALL test_expect_error('T08', 'Invoice due date in the past is rejected', 1644,
  'CALL generate_invoice(1042, CURDATE() - INTERVAL 1 DAY, 0)');

-- T09 Overpayment: INV-1007 (invoice_id 7) has a balance of PKR 4,000.
CALL test_expect_error('T09', 'Payment above the invoice balance is rejected', 1644,
  'INSERT INTO payments (invoice_id, amount, payment_method) VALUES (7, 5000, ''Cash'')');

-- T10 Complete without a report: SBV-1043 is In Progress and has no report ...
CALL test_expect_error('T10', 'Completed without a report is rejected', 1644,
  'UPDATE service_bookings SET booking_status = ''Completed'' WHERE booking_id = 1043');

-- T11 ... but the technician's report completes it (report + status in one transaction).
CALL submit_completion_report(1043, 2, 'Replaced the tripping breaker.', 'Tested for 2 hours under load.', 'None');
CALL test_check('T11', 'Report submission completes the job', 'Completed / 1 report',
  (SELECT CONCAT(b.booking_status, ' / ', COUNT(r.report_id), ' report')
     FROM service_bookings b LEFT JOIN job_reports r ON r.booking_id = b.booking_id
    WHERE b.booking_id = 1043 GROUP BY b.booking_status));

-- T12 Partial then full payment: invoice SBV-1045 (PKR 5,000), pay 2,000 then 3,000.
CALL generate_invoice(1045, CURDATE() + INTERVAL 14 DAY, 0);
SET @t12_invoice = (SELECT invoice_id FROM invoices WHERE booking_id = 1045);
INSERT INTO payments (invoice_id, amount, payment_method) VALUES (@t12_invoice, 2000, 'Cash');
SET @t12_after_first = (SELECT invoice_status FROM invoices WHERE invoice_id = @t12_invoice);
INSERT INTO payments (invoice_id, amount, payment_method, reference_no) VALUES (@t12_invoice, 3000, 'JazzCash', 'JC-TEST');
CALL test_check('T12', 'Status goes Unpaid > Partial > Paid', 'Partial then Paid',
  (SELECT CONCAT(@t12_after_first, ' then ', invoice_status) FROM invoices WHERE invoice_id = @t12_invoice));

-- T13 Low stock: MCB 32A (3 of 10) and DB box 8-way (5 of 5) are at/below reorder level.
CALL test_check('T13', 'Low-stock query finds the 2 low items', '2',
  (SELECT COUNT(*) FROM inventory_items WHERE stock_qty <= reorder_level));

-- Results ---------------------------------------------------------------------
SELECT test_no, result, test_name, expected, detail FROM test_results ORDER BY test_no;
SELECT SUM(result = 'PASS') AS passed, SUM(result = 'FAIL') AS failed, COUNT(*) AS total FROM test_results;

DROP PROCEDURE IF EXISTS test_expect_error;
DROP PROCEDURE IF EXISTS test_check;

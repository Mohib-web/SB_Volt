-- =============================================================================
-- SB Volt - reports.sql
-- The 9 report queries. Read-only: safe to run at any time after sample_data.sql.
-- The Flask app runs the same queries (see backend/queries.py and routes/reports.py).
-- =============================================================================
USE sb_volt;

-- R1. Booking list: every job with its customer, technician, services and value.
SELECT CONCAT('SBV-', b.booking_id)                       AS job_id,
       c.customer_name,
       COALESCE(e.employee_name, 'Unassigned')            AS technician,
       b.scheduled_date,
       b.booking_status,
       GROUP_CONCAT(s.service_name ORDER BY d.detail_id SEPARATOR ', ') AS services,
       COALESCE(SUM(d.line_total), 0)                     AS lines_total
FROM service_bookings b
JOIN customers c            ON c.customer_id = b.customer_id
LEFT JOIN employees e       ON e.employee_id = b.employee_id
LEFT JOIN booking_details d ON d.booking_id  = b.booking_id
LEFT JOIN services s        ON s.service_id  = d.service_id
GROUP BY b.booking_id, c.customer_name, e.employee_name, b.scheduled_date, b.booking_status
ORDER BY b.booking_id DESC;

-- R2. Service catalogue: price list by category, with how often each service was booked.
SELECT sc.category_name,
       s.service_name,
       s.base_price,
       COUNT(d.detail_id)             AS times_booked,
       COALESCE(SUM(d.quantity), 0)   AS units_sold
FROM services s
JOIN service_categories sc  ON sc.category_id = s.category_id
LEFT JOIN booking_details d ON d.service_id   = s.service_id
WHERE s.active = TRUE
GROUP BY sc.category_name, s.service_id, s.service_name, s.base_price
ORDER BY sc.category_name, s.service_name;

-- R3. Invoice balances: every invoice that still has money owed, oldest due date first.
SELECT invoice_no, customer_name, invoice_date, due_date,
       total_amount, paid_amount, balance_due, invoice_status,
       CASE WHEN due_date < CURDATE() THEN 'Overdue' ELSE 'Not due yet' END AS due_state
FROM v_invoice_payment_summary
WHERE balance_due > 0
ORDER BY due_date;

-- R4. Monthly received revenue: payments actually received, per month (last 6 months).
SELECT DATE_FORMAT(payment_date, '%Y-%m') AS month,
       COUNT(*)                           AS payments,
       SUM(amount)                        AS received
FROM payments
WHERE payment_date >= DATE_FORMAT(CURDATE() - INTERVAL 5 MONTH, '%Y-%m-01')
GROUP BY DATE_FORMAT(payment_date, '%Y-%m')
ORDER BY month;

-- R5. Low stock: items at or below their reorder level, and how many to buy.
SELECT item_name, item_category, stock_qty, reorder_level, unit,
       reorder_level - stock_qty + 1 AS suggested_order_qty,
       supplier_name
FROM inventory_items
WHERE stock_qty <= reorder_level
ORDER BY stock_qty - reorder_level, item_name;

-- R6. Completed jobs per technician (technicians with no completed job show 0).
SELECT e.employee_name AS technician,
       COUNT(b.booking_id) AS completed_jobs
FROM employees e
LEFT JOIN service_bookings b
       ON b.employee_id = e.employee_id AND b.booking_status = 'Completed'
WHERE e.job_role = 'Technician' AND e.active = TRUE
GROUP BY e.employee_id, e.employee_name
ORDER BY e.employee_id;

-- R7. Customer history: bookings, amount invoiced, amount paid and last visit per customer.
SELECT c.customer_name,
       c.phone,
       COUNT(b.booking_id)                AS bookings,
       COALESCE(SUM(v.total_amount), 0)   AS invoiced,
       COALESCE(SUM(v.paid_amount), 0)    AS paid,
       COALESCE(SUM(v.balance_due), 0)    AS balance_due,
       MAX(b.scheduled_date)              AS last_visit
FROM customers c
LEFT JOIN service_bookings b          ON b.customer_id = c.customer_id
LEFT JOIN v_invoice_payment_summary v ON v.booking_id  = b.booking_id
GROUP BY c.customer_id, c.customer_name, c.phone
ORDER BY invoiced DESC, c.customer_name;

-- R8. Invoice status reconciliation: the stored status (set by the triggers) must
--     match the status worked out from the payments. Every row should say OK.
SELECT invoice_no,
       total_amount,
       paid_amount,
       invoice_status AS stored_status,
       CASE WHEN paid_amount >= total_amount THEN 'Paid'
            WHEN paid_amount > 0             THEN 'Partial'
            ELSE 'Unpaid' END AS expected_status,
       IF(invoice_status = CASE WHEN paid_amount >= total_amount THEN 'Paid'
                                WHEN paid_amount > 0             THEN 'Partial'
                                ELSE 'Unpaid' END, 'OK', 'MISMATCH') AS check_result
FROM v_invoice_payment_summary
ORDER BY invoice_id;

-- R9. Jobs ready to invoice (Completed + service lines + no invoice yet).
SELECT CONCAT('SBV-', booking_id) AS job_id, customer_name, scheduled_date, line_count, lines_total
FROM completed_jobs_awaiting_invoice
ORDER BY booking_id;

-- =====================================================
-- Hospital-D | Database Operations & Queries
-- COMP464 – Team 5
-- D.2 Database Operations
-- =====================================================

-- =====================================================
-- 1. CRUD OPERATIONS
-- =====================================================

-- ---------------------
-- STOCK (CREATE)
-- ---------------------
INSERT INTO stock (
    hospital_id,
    product_code,
    current_stock_units,
    daily_consumption_units,
    days_of_supply,
    reorder_threshold,
    max_stock_level
)
VALUES (
    'Hospital-D',
    'PHYSIO-SALINE-500ML',
    100,
    40,
    ROUND(100.0 / 40.0, 2),
    2.0,
    400
);

-- ---------------------
-- STOCK (READ)
-- ---------------------
SELECT
    current_stock_units,
    daily_consumption_units,
    days_of_supply,
    last_updated
FROM stock
WHERE hospital_id = 'Hospital-D'
  AND product_code = 'PHYSIO-SALINE-500ML'
ORDER BY last_updated DESC
LIMIT 1;

-- ---------------------
-- STOCK (UPDATE)
-- ---------------------
UPDATE stock
SET current_stock_units = 75,
    daily_consumption_units = 50,
    days_of_supply = ROUND(75.0 / 50.0, 2),
    last_updated = NOW()
WHERE hospital_id = 'Hospital-D'
  AND product_code = 'PHYSIO-SALINE-500ML';

-- ---------------------
-- ORDERS (CREATE)
-- ---------------------
INSERT INTO orders (
    order_id,
    command_id,
    hospital_id,
    product_code,
    order_quantity,
    priority,
    order_status,
    warehouse_id,
    received_at
)
VALUES (
    'ORD-TEST-001',
    'CMD-TEST-001',
    'Hospital-D',
    'PHYSIO-SALINE-500ML',
    200,
    'HIGH',
    'RECEIVED',
    'CENTRAL-WAREHOUSE',
    NOW()
);

-- ---------------------
-- ORDERS (UPDATE STATUS)
-- ---------------------
UPDATE orders
SET order_status = 'DELIVERED',
    actual_delivery_date = NOW()
WHERE order_id = 'ORD-TEST-001';

-- ---------------------
-- EVENT LOG (CREATE)
-- ---------------------
INSERT INTO event_log (
    event_type,
    direction,
    architecture,
    payload,
    status,
    latency_ms
)
VALUES (
    'INVENTORY_EVENT_PUBLISHED',
    'OUTGOING',
    'SERVERLESS',
    '{"event":"InventoryLow"}',
    'SUCCESS',
    120
);

-- ---------------------
-- CONSUMPTION HISTORY (CREATE)
-- ---------------------
INSERT INTO consumption_history (
    hospital_id,
    product_code,
    consumption_date,
    units_consumed,
    opening_stock,
    closing_stock,
    day_of_week,
    is_weekend
)
VALUES (
    'Hospital-D',
    'PHYSIO-SALINE-500ML',
    CURRENT_DATE - INTERVAL '1 day',
    45,
    120,
    75,
    'MONDAY',
    FALSE
);

-- ---------------------
-- ALERTS (CREATE)
-- ---------------------
INSERT INTO alerts (
    hospital_id,
    alert_type,
    severity,
    current_stock,
    daily_consumption,
    days_of_supply,
    threshold
)
VALUES (
    'Hospital-D',
    'LOW_STOCK',
    'HIGH',
    75,
    50,
    1.5,
    2.0
);

-- =====================================================
-- 2. REPORT / SELECT QUERIES
-- =====================================================

-- 1️⃣ Current stock level
SELECT
    current_stock_units,
    daily_consumption_units,
    days_of_supply
FROM stock
WHERE hospital_id = 'Hospital-D';

-- 2️⃣ Daily consumption average (last 7 days)
SELECT
    AVG(units_consumed) AS avg_daily_consumption
FROM consumption_history
WHERE hospital_id = 'Hospital-D'
  AND consumption_date >= CURRENT_DATE - INTERVAL '7 days';

-- 3️⃣ Pending orders
SELECT *
FROM orders
WHERE hospital_id = 'Hospital-D'
  AND order_status = 'PENDING';

-- 4️⃣ Delivered orders
SELECT *
FROM orders
WHERE hospital_id = 'Hospital-D'
  AND order_status = 'DELIVERED';

-- 5️⃣ Event log by date range
SELECT *
FROM event_log
WHERE timestamp BETWEEN
      CURRENT_DATE - INTERVAL '7 days'
      AND CURRENT_DATE
ORDER BY timestamp DESC;

-- 6️⃣ Consumption history
SELECT *
FROM consumption_history
WHERE hospital_id = 'Hospital-D'
ORDER BY consumption_date DESC;

-- 7️⃣ Unacknowledged alerts
SELECT *
FROM alerts
WHERE hospital_id = 'Hospital-D'
  AND acknowledged = FALSE;

-- =====================================================
-- 3. INDEX DEFINITIONS (REFERENCE)
-- =====================================================
-- (Indexes are created in init.sql – listed here for clarity)

-- stock(hospital_id, product_code)
-- orders(order_id, hospital_id, order_status)
-- event_log(timestamp, event_type)
-- consumption_history(consumption_date, hospital_id)
-- alerts(created_at, acknowledged)

-- =====================================================
-- END OF FILE
-- =====================================================

-- ============================================
-- Hospital-D Local Database Schema (FINAL)
-- Team 5 – Client Hospital
-- PostgreSQL 15+
-- ============================================

-- =========================
-- ENUM TYPES
-- =========================
CREATE TYPE order_priority AS ENUM ('URGENT', 'HIGH', 'NORMAL');

CREATE TYPE order_status AS ENUM (
    'PENDING',
    'RECEIVED',
    'DELIVERED'
);

CREATE TYPE event_type_enum AS ENUM (
    'STOCK_UPDATE_SENT',
    'INVENTORY_EVENT_PUBLISHED',
    'ORDER_RECEIVED'
);

CREATE TYPE direction_enum AS ENUM ('OUTGOING', 'INCOMING');

CREATE TYPE architecture_enum AS ENUM ('SOA', 'SERVERLESS');

CREATE TYPE alert_type_enum AS ENUM (
    'LOW_STOCK',
    'CRITICAL_STOCK',
    'OUT_OF_STOCK'
);

CREATE TYPE alert_severity_enum AS ENUM ('NORMAL', 'HIGH', 'URGENT');

CREATE TYPE log_status_enum AS ENUM ('SUCCESS', 'FAILURE');

-- =========================
-- 1. STOCK TABLE
-- =========================
CREATE TABLE stock (
    stock_id SERIAL PRIMARY KEY,
    hospital_id VARCHAR(50) NOT NULL DEFAULT 'Hospital-D',
    product_code VARCHAR(50) NOT NULL DEFAULT 'PHYSIO-SALINE-500ML',
    current_stock_units INT NOT NULL CHECK (current_stock_units >= 0),
    daily_consumption_units INT NOT NULL CHECK (daily_consumption_units >= 0),
    days_of_supply NUMERIC(10,2) NOT NULL,
    reorder_threshold NUMERIC(10,2) DEFAULT 2.0,
    max_stock_level INT NOT NULL,
    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT unique_hospital_product UNIQUE (hospital_id, product_code)
);

-- Initial Stock Data (D.3.2)
INSERT INTO stock (
    hospital_id,
    product_code,
    current_stock_units,
    daily_consumption_units,
    days_of_supply,
    reorder_threshold,
    max_stock_level
) VALUES (
    'Hospital-D',
    'PHYSIO-SALINE-500ML',
    80,
    50,
    ROUND((80.0 / 50.0)::numeric, 2),
    2.0,
    500
);

-- =========================
-- 2. ORDERS TABLE
-- =========================
CREATE TABLE orders (
    order_id VARCHAR(100) PRIMARY KEY,
    command_id VARCHAR(100) UNIQUE,
    hospital_id VARCHAR(50) NOT NULL DEFAULT 'Hospital-D',
    product_code VARCHAR(50) NOT NULL,
    order_quantity INT NOT NULL CHECK (order_quantity > 0),
    priority order_priority NOT NULL,
    order_status order_status NOT NULL,
    estimated_delivery_date TIMESTAMP,
    actual_delivery_date TIMESTAMP,
    warehouse_id VARCHAR(50),
    received_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- =========================
-- 3. EVENT LOG TABLE
-- =========================
CREATE TABLE event_log (
    log_id SERIAL PRIMARY KEY,
    event_type event_type_enum NOT NULL,
    direction direction_enum NOT NULL,
    architecture architecture_enum NOT NULL,
    payload TEXT,
    status log_status_enum NOT NULL,
    error_message TEXT,
    latency_ms INT,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- =========================
-- 4. CONSUMPTION HISTORY
-- =========================
CREATE TABLE consumption_history (
    consumption_id SERIAL PRIMARY KEY,
    hospital_id VARCHAR(50) NOT NULL DEFAULT 'Hospital-D',
    product_code VARCHAR(50) NOT NULL,
    consumption_date DATE NOT NULL,
    units_consumed INT NOT NULL CHECK (units_consumed >= 0),
    opening_stock INT,
    closing_stock INT,
    day_of_week VARCHAR(10),
    is_weekend BOOLEAN,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT unique_consumption_date UNIQUE (hospital_id, product_code, consumption_date)
);

-- =========================
-- 5. ALERTS TABLE
-- =========================
CREATE TABLE alerts (
    alert_id SERIAL PRIMARY KEY,
    hospital_id VARCHAR(50) NOT NULL DEFAULT 'Hospital-D',
    alert_type alert_type_enum NOT NULL,
    severity alert_severity_enum NOT NULL,
    current_stock INT NOT NULL,
    daily_consumption INT NOT NULL,
    days_of_supply NUMERIC(10,2) NOT NULL,
    threshold NUMERIC(10,2) NOT NULL,
    acknowledged BOOLEAN DEFAULT FALSE,
    acknowledged_at TIMESTAMP,
    resolved_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- =========================
-- INDEXES
-- =========================
CREATE INDEX idx_stock_hospital_product
    ON stock(hospital_id, product_code);

CREATE INDEX idx_orders_hospital_status
    ON orders(hospital_id, order_status);

CREATE INDEX idx_orders_order_id
    ON orders(order_id);

CREATE INDEX idx_event_log_timestamp
    ON event_log(timestamp);

CREATE INDEX idx_event_log_type
    ON event_log(event_type);

CREATE INDEX idx_consumption_date_hospital
    ON consumption_history(consumption_date, hospital_id);

CREATE INDEX idx_alerts_created_ack
    ON alerts(created_at, acknowledged);

-- =========================
-- ADDITIONAL CONSTRAINTS
-- =========================
ALTER TABLE stock
    ADD CONSTRAINT check_days_supply_range
    CHECK (days_of_supply >= 0 AND days_of_supply <= 365);

ALTER TABLE orders
    ADD CONSTRAINT check_delivery_dates
    CHECK (actual_delivery_date IS NULL OR actual_delivery_date >= received_at);

ALTER TABLE alerts
    ADD CONSTRAINT check_alert_threshold
    CHECK (threshold > 0 AND threshold <= 30);

-- =========================
-- VIEWS (REPORTING)
-- =========================

-- Current inventory status
CREATE VIEW v_current_inventory AS
SELECT
    hospital_id,
    product_code,
    current_stock_units,
    daily_consumption_units,
    days_of_supply,
    reorder_threshold,
    CASE
        WHEN days_of_supply < 1.0 THEN 'CRITICAL'
        WHEN days_of_supply < 2.0 THEN 'LOW'
        ELSE 'SUFFICIENT'
    END AS stock_status,
    last_updated
FROM stock;

-- Recent orders summary
CREATE VIEW v_recent_orders AS
SELECT
    order_id,
    hospital_id,
    order_quantity,
    priority,
    order_status,
    warehouse_id,
    received_at,
    actual_delivery_date,
    EXTRACT(EPOCH FROM (actual_delivery_date - received_at))/3600 AS delivery_hours
FROM orders
WHERE received_at >= CURRENT_DATE - INTERVAL '30 days'
ORDER BY received_at DESC;

-- Performance metrics (FIXED)
CREATE VIEW v_performance_metrics AS
SELECT
    architecture,
    event_type,
    COUNT(*) AS total_calls,
    SUM(CASE WHEN status = 'SUCCESS' THEN 1 ELSE 0 END) AS success_count,
    SUM(CASE WHEN status = 'FAILURE' THEN 1 ELSE 0 END) AS failure_count,
    ROUND(AVG(latency_ms)::numeric, 2) AS avg_latency_ms,
    ROUND(
        PERCENTILE_CONT(0.95)
        WITHIN GROUP (ORDER BY latency_ms)::numeric,
        2
    ) AS p95_latency_ms
FROM event_log
WHERE latency_ms IS NOT NULL
GROUP BY architecture, event_type;

-- =========================
-- VERIFICATION
-- =========================
DO $$
BEGIN
    RAISE NOTICE 'Schema created successfully';
    RAISE NOTICE 'Tables: stock, orders, event_log, consumption_history, alerts';
    RAISE NOTICE 'Indexes created';
    RAISE NOTICE 'Views created';
    RAISE NOTICE 'Initial stock loaded for Hospital-D';
END $$;

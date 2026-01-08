"""
StockMS - InventoryLowEvent Producer
Team 5 – Hospital-D
COMPLETE VERSION - Includes ALL Section A Requirements
- A.1: Stock Tracking System
- A.2: Consumption Simulation
- A.3: Alert Mechanism
FIXED: Event Hub integration with proper env vars and error handling
"""

import json
import time
import logging
import asyncio
import random
import uuid
from datetime import datetime, date, timedelta
import psycopg2
from psycopg2 import pool
import os
from decimal import Decimal
from contextlib import contextmanager

from azure.eventhub.aio import EventHubProducerClient
from azure.eventhub import EventData, TransportType

# =================================================
# CONFIG
# =================================================
HOSPITAL_ID_DB = "Hospital-D"
HOSPITAL_ID_EVENT = "HOSPITAL-D"
PRODUCT_CODE = "PHYSIO-SALINE-500ML"
THRESHOLD = 2.0

# Base consumption from dataset (Hospital-D: 52 units/day)
BASE_DAILY_CONSUMPTION = 52

DB_CONFIG = {
    "host": os.environ.get("DB_HOST", "localhost"),
    "database": os.environ.get("DB_NAME", "hospitald"),
    "user": os.environ.get("DB_USER", "postgres"),
    "password": os.environ.get("DB_PASSWORD", "postgres")
}

# ✅ FIX 1: ENV VAR names must match docker-compose.yml
EVENT_HUB_CONN_STR = os.environ.get("EVENT_HUB_CONNECTION_STRING")
EVENT_HUB_NAME = os.environ.get("EVENT_HUB_NAME")

# =================================================
# LOGGING
# =================================================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("HospitalD-StockMS")

# =================================================
# DATABASE CONNECTION POOL
# =================================================
try:
    connection_pool = pool.SimpleConnectionPool(1, 10, **DB_CONFIG)
    logger.info("✅ Database connection pool created")
except Exception as e:
    logger.error(f"❌ Failed to create connection pool: {e}")
    connection_pool = None

@contextmanager
def get_db_connection():
    """Context manager for database connections"""
    conn = None
    try:
        if connection_pool:
            conn = connection_pool.getconn()
        else:
            conn = psycopg2.connect(**DB_CONFIG)
        yield conn
    except Exception as e:
        if conn:
            conn.rollback()
        logger.error(f"Database error: {e}")
        raise
    finally:
        if conn and connection_pool:
            connection_pool.putconn(conn)
        elif conn:
            conn.close()

# =================================================
# A.1: STOCK TRACKING SYSTEM
# =================================================

def create_stock(current_stock, daily_consumption):
    """A.1: Create initial stock record"""
    try:
        days_of_supply = round(
            current_stock / daily_consumption if daily_consumption > 0 else 0,
            2
        )

        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO stock (
                        hospital_id,
                        product_code,
                        current_stock_units,
                        daily_consumption_units,
                        days_of_supply,
                        reorder_threshold,
                        max_stock_level
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                """, (
                    HOSPITAL_ID_DB,
                    PRODUCT_CODE,
                    current_stock,
                    daily_consumption,
                    days_of_supply,
                    THRESHOLD,
                    daily_consumption * 10
                ))
                conn.commit()
        
        logger.info(f"✅ Stock record created: {current_stock} units")
    except Exception as e:
        logger.error(f"❌ Failed to create stock: {e}")
        raise


def get_current_stock():
    """A.1: Retrieve current stock level"""
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT current_stock_units,
                           daily_consumption_units,
                           days_of_supply
                    FROM stock
                    WHERE hospital_id = %s
                      AND product_code = %s
                    ORDER BY last_updated DESC
                    LIMIT 1
                """, (HOSPITAL_ID_DB, PRODUCT_CODE))
                
                row = cur.fetchone()
                return row
    except Exception as e:
        logger.error(f"❌ Failed to get stock: {e}")
        return None


def update_stock(current_stock, daily_consumption):
    """A.1: Update stock levels and calculate days of supply"""
    try:
        days_of_supply = round(
            current_stock / daily_consumption if daily_consumption > 0 else 0,
            2
        )

        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    UPDATE stock
                    SET current_stock_units = %s,
                        daily_consumption_units = %s,
                        days_of_supply = %s,
                        last_updated = NOW()
                    WHERE hospital_id = %s
                      AND product_code = %s
                """, (
                    current_stock,
                    daily_consumption,
                    days_of_supply,
                    HOSPITAL_ID_DB,
                    PRODUCT_CODE
                ))
                conn.commit()

        logger.info(f"📊 Stock updated: {current_stock} units, {days_of_supply} days supply")
        return days_of_supply
    except Exception as e:
        logger.error(f"❌ Failed to update stock: {e}")
        raise


def log_stock_movement(movement_type, amount, reason):
    """A.1: Log every stock movement"""
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO event_log (
                        event_type,
                        direction,
                        architecture,
                        payload,
                        status
                    )
                    VALUES (%s, %s, %s, %s, %s)
                """, (
                    "STOCK_UPDATE_SENT",
                    "OUTGOING",
                    "SOA",
                    json.dumps({
                        "movement_type": movement_type,
                        "amount": amount,
                        "reason": reason,
                        "timestamp": datetime.utcnow().isoformat()
                    }),
                    "SUCCESS"
                ))
                conn.commit()
    except Exception as e:
        logger.error(f"❌ Failed to log movement: {e}")

# =================================================
# A.2: CONSUMPTION SIMULATION
# =================================================

def calculate_daily_consumption():
    """
    A.2: Calculate consumption with variations
    - Base consumption from dataset
    - Weekday/Weekend difference
    - Random variation (±15%)
    - Spike probability (5% chance of 50% increase)
    """
    today = date.today()
    is_weekend = today.weekday() >= 5
    day_of_week = today.strftime("%A")
    
    consumption = BASE_DAILY_CONSUMPTION
    
    if is_weekend:
        consumption *= 0.8
        logger.info(f"📅 Weekend detected - consumption reduced")
    
    variation = random.uniform(-0.15, 0.15)
    consumption *= (1 + variation)
    
    is_spike = random.random() < 0.05
    if is_spike:
        consumption *= 1.5
        logger.warning(f"⚡ SPIKE: Consumption increased by 50%!")
    
    consumption = int(consumption)
    
    logger.info(f"📊 Calculated consumption: {consumption} units (base: {BASE_DAILY_CONSUMPTION})")
    
    return {
        "units": consumption,
        "day_of_week": day_of_week,
        "is_weekend": is_weekend,
        "is_spike": is_spike,
        "variation_percent": round(variation * 100, 1)
    }


def record_consumption(opening_stock, consumption_data):
    """A.2: Record consumption pattern to database"""
    try:
        units = consumption_data["units"]
        closing_stock = max(0, opening_stock - units)
        
        notes = []
        if consumption_data["is_spike"]:
            notes.append("SPIKE_DETECTED")
        if consumption_data["variation_percent"] > 10:
            notes.append(f"HIGH_VARIATION_{consumption_data['variation_percent']}%")
        
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO consumption_history (
                        hospital_id,
                        product_code,
                        consumption_date,
                        units_consumed,
                        opening_stock,
                        closing_stock,
                        day_of_week,
                        is_weekend,
                        notes
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    HOSPITAL_ID_DB,
                    PRODUCT_CODE,
                    date.today(),
                    units,
                    opening_stock,
                    closing_stock,
                    consumption_data["day_of_week"],
                    consumption_data["is_weekend"],
                    ", ".join(notes) if notes else None
                ))
                conn.commit()
        
        logger.info(f"✅ Consumption recorded: {units} units")
        return closing_stock
    except Exception as e:
        logger.error(f"❌ Failed to record consumption: {e}")
        raise


def perform_trend_analysis():
    """A.2: Analyze consumption trends"""
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT AVG(units_consumed) as avg_7d
                    FROM consumption_history
                    WHERE hospital_id = %s
                      AND consumption_date >= CURRENT_DATE - INTERVAL '7 days'
                """, (HOSPITAL_ID_DB,))
                avg_7d = float(cur.fetchone()[0] or 0)
                
                cur.execute("""
                    SELECT AVG(units_consumed) as avg_30d
                    FROM consumption_history
                    WHERE hospital_id = %s
                      AND consumption_date >= CURRENT_DATE - INTERVAL '30 days'
                """, (HOSPITAL_ID_DB,))
                avg_30d = float(cur.fetchone()[0] or 0)
        
        if avg_7d > avg_30d * 1.1:
            trend = "INCREASING"
        elif avg_7d < avg_30d * 0.9:
            trend = "DECREASING"
        else:
            trend = "STABLE"
        
        logger.info(f"📈 Trend: {trend} (7d: {avg_7d:.1f}, 30d: {avg_30d:.1f})")
        
        return {
            "avg_7d": float(avg_7d),
            "avg_30d": float(avg_30d),
            "trend": trend
        }
    except Exception as e:
        logger.error(f"❌ Failed to analyze trends: {e}")
        return {"avg_7d": 0, "avg_30d": 0, "trend": "UNKNOWN"}


def detect_anomaly(consumption_units, expected_base):
    """A.2: Detect consumption anomalies"""
    anomalies = []
    
    if consumption_units == 0:
        anomalies.append("ZERO_CONSUMPTION")
        logger.error("❌ ANOMALY: Zero consumption detected!")
    
    if consumption_units < 0:
        anomalies.append("NEGATIVE_CONSUMPTION")
        logger.error("❌ ANOMALY: Negative consumption!")
    
    if consumption_units > expected_base * 1.5:
        anomalies.append("EXTREME_SPIKE")
        logger.warning(f"⚠️ ANOMALY: Consumption {consumption_units} is 50%+ above expected {expected_base}")
    
    return anomalies

# =================================================
# A.3: ALERT MECHANISM
# =================================================

def determine_alert_type(days_of_supply):
    """A.3: Define alert conditions"""
    if days_of_supply <= 0:
        return "OUT_OF_STOCK", "URGENT"
    elif days_of_supply < 1.0:
        return "CRITICAL_STOCK", "URGENT"
    elif days_of_supply < THRESHOLD:
        return "LOW_STOCK", "HIGH"
    else:
        return None, "NORMAL"


def create_alert_record(alert_type, severity, current_stock, daily_consumption, days_of_supply):
    """A.3: Create alert record with all required fields"""
    try:
        alert_id = str(uuid.uuid4())
        
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO alerts (
                        hospital_id,
                        alert_type,
                        severity,
                        current_stock,
                        daily_consumption,
                        days_of_supply,
                        threshold,
                        acknowledged
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING alert_id
                """, (
                    HOSPITAL_ID_DB,
                    alert_type,
                    severity,
                    current_stock,
                    daily_consumption,
                    days_of_supply,
                    THRESHOLD,
                    False
                ))
                
                db_alert_id = cur.fetchone()[0]
                conn.commit()
        
        logger.warning(f"🚨 ALERT CREATED: {alert_type} - {severity} (ID: {db_alert_id})")
        
        return {
            "alertId": alert_id,
            "dbAlertId": db_alert_id,
            "hospitalId": HOSPITAL_ID_DB,
            "alertType": alert_type,
            "currentStock": current_stock,
            "dailyConsumption": daily_consumption,
            "daysOfSupply": float(days_of_supply),
            "severity": severity,
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "acknowledged": False
        }
    except Exception as e:
        logger.error(f"❌ Failed to create alert: {e}")
        raise


def get_alert_history():
    """A.3: Maintain alert history"""
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT alert_id,
                           alert_type,
                           severity,
                           created_at,
                           acknowledged,
                           resolved_at
                    FROM alerts
                    WHERE hospital_id = %s
                    ORDER BY created_at DESC
                    LIMIT 10
                """, (HOSPITAL_ID_DB,))
                
                alerts = cur.fetchall()
                return alerts
    except Exception as e:
        logger.error(f"❌ Failed to get alert history: {e}")
        return []

# =================================================
# EVENT LOGGING
# =================================================

def log_event(payload, status="SUCCESS", error_message=None):
    """Log event publication"""
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO event_log (
                        event_type,
                        direction,
                        architecture,
                        payload,
                        status,
                        error_message
                    )
                    VALUES (%s, %s, %s, %s, %s, %s)
                """, (
                    "INVENTORY_EVENT_PUBLISHED",
                    "OUTGOING",
                    "SERVERLESS",
                    json.dumps(payload, default=str),
                    status,
                    error_message
                ))
                conn.commit()
    except Exception as e:
        logger.error(f"❌ Failed to log event: {e}")

# =================================================
# AZURE EVENT HUB PRODUCER
# =================================================

async def send_event(event):
    """
    Publish event to Azure Event Hub
    ✅ FIX 2: TransportType.AmqpOverWebSockets (plural)
    ✅ FIX 3: Debug logging for configuration
    ✅ FIX 4: CloudEvents format support
    """
    # ✅ FIX 3: Log configuration status
    logger.info(
        f"EventHub config | "
        f"conn_str={'SET' if EVENT_HUB_CONN_STR else 'MISSING'} | "
        f"hub={EVENT_HUB_NAME}"
    )
    
    if not EVENT_HUB_CONN_STR:
        logger.warning("⚠️ Event Hub connection string not set - skipping publish")
        return
    
    if not EVENT_HUB_NAME:
        logger.warning("⚠️ Event Hub name not set - skipping publish")
        return
    
    try:
        producer = EventHubProducerClient.from_connection_string(
            conn_str=EVENT_HUB_CONN_STR,
            eventhub_name=EVENT_HUB_NAME,
            transport_type=TransportType.AmqpOverWebsocket  # ✅ FIX 2: Plural!
        )

        async with producer:
            batch = await producer.create_batch()
            batch.add(EventData(json.dumps(event)))
            await producer.send_batch(batch)

        logger.info("📤 InventoryLowEvent published to Azure Event Hub")
        logger.info(f"   Event ID: {event.get('id', 'N/A')}")
        logger.info(f"   Hospital: {event.get('source', 'N/A')}")
        
    except Exception as e:
        logger.error(f"❌ Event Hub publish failed: {e}")
        logger.error(f"   Connection string length: {len(EVENT_HUB_CONN_STR) if EVENT_HUB_CONN_STR else 0}")
        logger.error(f"   Hub name: {EVENT_HUB_NAME}")
        raise

# =================================================
# MAIN - COMPLETE A SECTION WORKFLOW
# =================================================

def main():
    """
    Complete Section A Workflow:
    A.1: Stock Tracking
    A.2: Consumption Simulation
    A.3: Alert Mechanism
    """
    logger.info("=" * 60)
    logger.info("🏥 Starting StockMS - Hospital-D")
    logger.info("=" * 60)
    
    # ========== A.1: GET CURRENT STOCK ==========
    stock = get_current_stock()
    if not stock:
        logger.error("❌ No stock record found in database")
        return

    current_stock, daily_consumption, days_of_supply = stock
    logger.info(f"📊 Current Stock: {current_stock} units")
    logger.info(f"📊 Daily Consumption: {daily_consumption} units")
    logger.info(f"📊 Days of Supply: {days_of_supply}")
    
    # ========== A.2: CONSUMPTION SIMULATION ==========
    logger.info("\n" + "=" * 60)
    logger.info("A.2: CONSUMPTION SIMULATION")
    logger.info("=" * 60)
    
    consumption_data = calculate_daily_consumption()
    
    anomalies = detect_anomaly(consumption_data["units"], BASE_DAILY_CONSUMPTION)
    if anomalies:
        logger.warning(f"⚠️ Anomalies detected: {', '.join(anomalies)}")
    
    opening_stock = current_stock
    closing_stock = record_consumption(opening_stock, consumption_data)
    
    new_days_of_supply = update_stock(closing_stock, BASE_DAILY_CONSUMPTION)
    
    trend_data = perform_trend_analysis()
    
    log_stock_movement("CONSUMPTION", consumption_data["units"], "Daily usage simulation")
    
    # ========== A.3: THRESHOLD CHECK & ALERT ==========
    logger.info("\n" + "=" * 60)
    logger.info("A.3: THRESHOLD CHECK & ALERT MECHANISM")
    logger.info("=" * 60)
    
    alert_type, severity = determine_alert_type(new_days_of_supply)
    
    if alert_type:
        logger.warning(f"🚨 THRESHOLD BREACH DETECTED!")
        logger.warning(f"   Alert Type: {alert_type}")
        logger.warning(f"   Severity: {severity}")
        logger.warning(f"   Days of Supply: {new_days_of_supply}")
        
        alert_record = create_alert_record(
            alert_type,
            severity,
            closing_stock,
            BASE_DAILY_CONSUMPTION,
            new_days_of_supply
        )
        
        # ========== TRIGGER DUAL-PATH ==========
        logger.info("\n" + "=" * 60)
        logger.info("🚀 TRIGGERING DUAL-PATH ALERTS")
        logger.info("=" * 60)
        
        # ✅ FIX 4: CloudEvents format (F3-F5 compatible)
        event = {
            "specversion": "1.0",
            "type": "com.hospital.inventory.low",
            "source": f"/hospitals/{HOSPITAL_ID_EVENT}",
            "id": str(uuid.uuid4()),
            "time": datetime.utcnow().isoformat() + "Z",
            "datacontenttype": "application/json",
            "data": {
                "hospitalId": HOSPITAL_ID_EVENT,
                "productCode": PRODUCT_CODE,
                "currentStockUnits": closing_stock,
                "dailyConsumptionUnits": BASE_DAILY_CONSUMPTION,
                "daysOfSupply": float(new_days_of_supply),
                "threshold": THRESHOLD,
                "alertType": alert_type,
                "severity": severity
            }
        }
        
        # Path 1: SOAP (handled by monitor script)
        logger.info("📤 Path 1: SOAP StockUpdateService (handled externally)")
        
        # Path 2: Event Hub
        logger.info("📤 Path 2: Publishing to Event Hub...")
        try:
            asyncio.run(send_event(event))
            log_event(event, status="SUCCESS")
        except Exception as e:
            logger.error(f"❌ Event Hub publish failed: {e}")
            log_event(event, status="FAILURE", error_message=str(e))
        
    else:
        logger.info(f"✅ Stock sufficient: {new_days_of_supply} days (threshold: {THRESHOLD})")
        logger.info("   No alert triggered")
    
    # ========== SUMMARY ==========
    logger.info("\n" + "=" * 60)
    logger.info("📋 PROCESSING SUMMARY")
    logger.info("=" * 60)
    logger.info(f"Opening Stock: {opening_stock} units")
    logger.info(f"Consumption: {consumption_data['units']} units")
    logger.info(f"Closing Stock: {closing_stock} units")
    logger.info(f"Days of Supply: {new_days_of_supply}")
    logger.info(f"Trend: {trend_data['trend']}")
    logger.info(f"Alert Triggered: {'YES' if alert_type else 'NO'}")
    logger.info("=" * 60)
    logger.info("✅ StockMS processing completed successfully")
    logger.info("=" * 60)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        logger.error(f"❌ Fatal error: {e}")
        raise
    finally:
        if connection_pool:
            connection_pool.closeall()
            logger.info("Database connection pool closed")
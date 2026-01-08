"""
StockMS - InventoryLowEvent Producer
Team 5 – Hospital-D
FINAL VERSION (D.2 FULLY COMPLIANT)
"""

import json
import time
import logging
from datetime import datetime
import psycopg2
import os

# --------------------------------------------
# Config
# --------------------------------------------
HOSPITAL_ID_DB = "Hospital-D"      # Database constant
HOSPITAL_ID_EVENT = "HOSPITAL-D"   # JSON Schema format

PRODUCT_CODE = "PHYSIO-SALINE-500ML"
THRESHOLD = 2.0

DB_CONFIG = {
    "host": os.environ["DB_HOST"],
    "database": os.environ["DB_NAME"],
    "user": os.environ["DB_USER"],
    "password": os.environ["DB_PASSWORD"]
}

# --------------------------------------------
# Logging
# --------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("HospitalD-StockMS")

# =================================================
# CRUD OPERATIONS - STOCK
# =================================================

# ---------- CREATE ----------
def create_stock(current_stock, daily_consumption):
    days_of_supply = round(
        current_stock / daily_consumption if daily_consumption > 0 else 0,
        2
    )

    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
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
    cur.close()
    conn.close()

    logger.info("Stock record created")


# ---------- READ ----------
def get_current_stock():
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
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
    cur.close()
    conn.close()
    return row


# ---------- UPDATE ----------
def update_stock(current_stock, daily_consumption):
    days_of_supply = round(
        current_stock / daily_consumption if daily_consumption > 0 else 0,
        2
    )

    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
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
    cur.close()
    conn.close()

    logger.info("Stock record updated")


# ---------- DELETE ----------
def delete_stock():
    """
    DELETE operation included for CRUD completeness.
    Intended for test/reset purposes.
    """
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
    cur.execute("""
        DELETE FROM stock
        WHERE hospital_id = %s
          AND product_code = %s
    """, (HOSPITAL_ID_DB, PRODUCT_CODE))
    conn.commit()
    cur.close()
    conn.close()

    logger.warning("Stock record deleted (test/reset)")


# =================================================
# ADDITIONAL DATABASE OPERATIONS (D.2)
# =================================================

# ---------- INSERT CONSUMPTION HISTORY ----------
def insert_consumption_record(
    consumption_date,
    units_consumed,
    opening_stock,
    closing_stock,
    day_of_week,
    is_weekend,
    notes=None
):
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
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
        consumption_date,
        units_consumed,
        opening_stock,
        closing_stock,
        day_of_week,
        is_weekend,
        notes
    ))
    conn.commit()
    cur.close()
    conn.close()

    logger.info("Consumption history inserted")


# ---------- INSERT ALERT ----------
def insert_alert(
    alert_type,
    severity,
    current_stock,
    daily_consumption,
    days_of_supply,
    threshold
):
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO alerts (
            hospital_id,
            alert_type,
            severity,
            current_stock,
            daily_consumption,
            days_of_supply,
            threshold
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s)
    """, (
        HOSPITAL_ID_DB,
        alert_type,
        severity,
        current_stock,
        daily_consumption,
        days_of_supply,
        threshold
    ))
    conn.commit()
    cur.close()
    conn.close()

    logger.warning("Alert inserted")


# =================================================
# EVENT LOGGING
# =================================================
def log_event(payload, status="SUCCESS", error_message=None):
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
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
        json.dumps(payload),
        status,
        error_message
    ))
    conn.commit()
    cur.close()
    conn.close()


# =================================================
# MOCK EVENT HUB PRODUCER
# =================================================
def send_event(event):
    logger.warning("📤 InventoryLowEvent published (mock)")
    logger.info(json.dumps(event, indent=2))


# =================================================
# MAIN
# =================================================
def main():
    logger.info("Starting StockMS")

    stock = get_current_stock()
    if not stock:
        logger.error("No stock record found")
        return

    current_stock, daily_consumption, days_of_supply = stock
    logger.info(f"Current daysOfSupply: {days_of_supply}")

    if days_of_supply >= THRESHOLD:
        logger.info("Stock sufficient. No event triggered.")
        return

    event = {
        "eventId": f"INV-{int(time.time())}",
        "eventType": "InventoryLow",
        "hospitalId": HOSPITAL_ID_EVENT,
        "productCode": PRODUCT_CODE,
        "currentStockUnits": current_stock,
        "dailyConsumptionUnits": daily_consumption,
        "daysOfSupply": float(days_of_supply),
        "threshold": THRESHOLD,
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }

    send_event(event)
    log_event(event, status="SUCCESS")

    insert_alert(
        alert_type="LOW_STOCK",
        severity="HIGH",
        current_stock=current_stock,
        daily_consumption=daily_consumption,
        days_of_supply=days_of_supply,
        threshold=THRESHOLD
    )

    logger.info("StockMS processing completed successfully")


if __name__ == "__main__":
    main()

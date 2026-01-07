"""
StockMS - InventoryLowEvent Producer
Team 5 – Hospital-D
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
HOSPITAL_ID = "Hospital-D"
PRODUCT_CODE = "PHYSIO-SALINE-500ML"
THRESHOLD = 2.0

DB_CONFIG = {
    "host": os.environ["DB_HOST"],        #  fallback YOK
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

# --------------------------------------------
# Helpers
# --------------------------------------------
def get_current_stock():
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
    cur.execute("""
        SELECT current_stock_units, daily_consumption_units, days_of_supply
        FROM stock
        WHERE hospital_id = %s AND product_code = %s
        ORDER BY last_updated DESC
        LIMIT 1
    """, (HOSPITAL_ID, PRODUCT_CODE))
    row = cur.fetchone()
    cur.close()
    conn.close()
    return row


def log_event(payload, status="SUCCESS"):
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO event_log (
            event_type, direction, architecture,
            payload, status
        )
        VALUES (%s, %s, %s, %s, %s)
    """, (
        "INVENTORY_EVENT_PUBLISHED",
        "OUTGOING",
        "SERVERLESS",
        json.dumps(payload),
        status
    ))
    conn.commit()
    cur.close()
    conn.close()


def send_event(event):
    """
    MOCK Event Hub producer
    (Replace with real Azure Event Hub later)
    """
    logger.warning("📤 InventoryLowEvent published (mock)")
    logger.info(json.dumps(event, indent=2))


# --------------------------------------------
# Main
# --------------------------------------------
def main():
    logger.info("Starting StockMS (InventoryLowEvent Producer)")

    stock = get_current_stock()
    if not stock:
        logger.error("No stock record found")
        return

    current_stock, daily_consumption, days_of_supply = stock

    logger.info(f"Current daysOfSupply: {days_of_supply}")

    if days_of_supply >= THRESHOLD:
        logger.info("Stock level is sufficient. No event published.")
        return

    event = {
        "eventId": f"INV-{int(time.time())}",
        "hospitalId": HOSPITAL_ID,
        "productCode": PRODUCT_CODE,
        "currentStockUnits": current_stock,
        "dailyConsumptionUnits": daily_consumption,
         "daysOfSupply": float(days_of_supply),   # Float olacak BURASI
        "threshold": THRESHOLD,
        "timestamp": datetime.utcnow().isoformat()
    }

    send_event(event)
    log_event(event)

    logger.info("InventoryLowEvent processed successfully")


if __name__ == "__main__":
    main()

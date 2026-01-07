"""
OrderMS - OrderCreationCommand Consumer
Team 5 – Hospital-D
"""

import json
import logging
from datetime import datetime
import psycopg2
import os 
# --------------------------------------------
# Config
# --------------------------------------------
HOSPITAL_ID = "Hospital-D"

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
logger = logging.getLogger("HospitalD-OrderMS")

# --------------------------------------------
# DB helpers
# --------------------------------------------
def insert_order(command):
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()

    cur.execute("""
        INSERT INTO orders (
            order_id, command_id, hospital_id,
            product_code, order_quantity, priority,
            order_status, warehouse_id, received_at
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
    """, (
        command["orderId"],
        command["commandId"],
        command["hospitalId"],
        command["productCode"],
        command["orderQuantity"],
        command["priority"],
        "RECEIVED",
        command["warehouseId"],
        datetime.utcnow()
    ))

    conn.commit()
    cur.close()
    conn.close()


def log_event(payload):
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO event_log (
            event_type, direction, architecture,
            payload, status
        )
        VALUES (%s, %s, %s, %s, %s)
    """, (
        "ORDER_RECEIVED",
        "INCOMING",
        "SERVERLESS",
        json.dumps(payload),
        "SUCCESS"
    ))
    conn.commit()
    cur.close()
    conn.close()

# --------------------------------------------
# Mock Event Consumer
# --------------------------------------------
def consume_event():
    """
    MOCK OrderCreationCommand
    (Replace with Azure Event Hub consumer later)
    """
    return {
        "commandId": "CMD-001",
        "orderId": "ORD-20240101-ABC123",
        "hospitalId": "Hospital-D",
        "productCode": "PHYSIO-SALINE-500ML",
        "orderQuantity": 270,
        "priority": "HIGH",
        "warehouseId": "CENTRAL-WAREHOUSE",
        "timestamp": datetime.utcnow().isoformat()
    }

# --------------------------------------------
# Main
# --------------------------------------------
def main():
    logger.info("Starting OrderMS (OrderCreationCommand Consumer)")

    command = consume_event()
    logger.info(f"Order command received: {command}")

    if command["hospitalId"] != HOSPITAL_ID:
        logger.info("Order is not for this hospital. Ignored.")
        return

    insert_order(command)
    log_event(command)

    logger.warning(f"Order {command['orderId']} inserted into database")
    logger.info("OrderMS processing completed successfully")


if __name__ == "__main__":
    main()

"""
OrderMS - OrderCreationCommand Consumer
Team 5 – Hospital-D
CRUD ENABLED VERSION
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
logger = logging.getLogger("HospitalD-OrderMS")

# =================================================
# CRUD OPERATIONS - ORDERS
# =================================================

# ---------- CREATE ----------
def insert_order(command):
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()

    cur.execute("""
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

    logger.info(f"Order {command['orderId']} created")


# ---------- READ ----------
def get_order(order_id):
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
    cur.execute("""
        SELECT order_id,
               order_status,
               order_quantity,
               priority,
               warehouse_id,
               created_at
        FROM orders
        WHERE order_id = %s
          AND hospital_id = %s
    """, (order_id, HOSPITAL_ID))

    order = cur.fetchone()
    cur.close()
    conn.close()
    return order


# ---------- UPDATE ----------
def update_order_status(order_id, new_status):
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()

    cur.execute("""
        UPDATE orders
        SET order_status = %s,
            actual_delivery_date = CASE
                WHEN %s = 'DELIVERED' THEN NOW()
                ELSE actual_delivery_date
            END
        WHERE order_id = %s
          AND hospital_id = %s
    """, (
        new_status,
        new_status,
        order_id,
        HOSPITAL_ID
    ))

    conn.commit()
    cur.close()
    conn.close()

    logger.info(f"Order {order_id} updated to status {new_status}")


# ---------- DELETE ----------
def delete_order(order_id):
    """
    DELETE operation included for CRUD completeness.
    Intended for test/reset or order cancellation scenarios.
    """
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()

    cur.execute("""
        DELETE FROM orders
        WHERE order_id = %s
          AND hospital_id = %s
    """, (order_id, HOSPITAL_ID))

    conn.commit()
    cur.close()
    conn.close()

    logger.warning(f"Order {order_id} deleted (test/reset operation)")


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
        "ORDER_RECEIVED",
        "INCOMING",
        "SERVERLESS",
        json.dumps(payload),
        status,
        error_message
    ))
    conn.commit()
    cur.close()
    conn.close()


# =================================================
# MOCK EVENT CONSUMER
# =================================================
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


# =================================================
# MAIN
# =================================================
def main():
    logger.info("Starting OrderMS (OrderCreationCommand Consumer)")

    command = consume_event()
    logger.info(f"Order command received: {command}")

    if command["hospitalId"] != HOSPITAL_ID:
        logger.info("Order is not for this hospital. Ignored.")
        return

    try:
        insert_order(command)
        log_event(command, status="SUCCESS")

        # Örnek CRUD kullanım senaryosu (opsiyonel)
        update_order_status(command["orderId"], "DELIVERED")
        get_order(command["orderId"])

        logger.info("OrderMS processing completed successfully")

    except Exception as e:
        logger.error(f"Order processing failed: {e}")
        log_event(command, status="FAILURE", error_message=str(e))


if __name__ == "__main__":
    main()

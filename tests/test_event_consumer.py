"""
F.2 Integration Test: Event Consumer (OrderMS)
Tests StockMS Event → Order Creation → Database persistence
SCEN-004 and SCEN-005
"""

import csv
import json
import psycopg2
from datetime import datetime, timedelta
from pathlib import Path
import uuid
import time

DB_CONFIG = {
    "host": "localhost",
    "database": "hospital_stock",
    "user": "postgres",
    "password": "postgres"
}

# ================================
# TEST SCENARIOS
# ================================
SCENARIOS = [
    {
        "scenario": "SCEN-004: Critical Shortage",
        "hospitalId": "Hospital-D",
        "productCode": "PHYSIO-SALINE-500ML",
        "currentStockUnits": 10,
        "dailyConsumptionUnits": 20,
        "daysOfSupply": 0.5,
        "expected": True
    }
] + [
    {
        "scenario": f"SCEN-005-H{i}",
        "hospitalId": f"Hospital-{i}",
        "productCode": "PHYSIO-SALINE-500ML",
        "currentStockUnits": 40,
        "dailyConsumptionUnits": 25,
        "daysOfSupply": 1.6,
        "expected": True
    } for i in range(1, 7)
]


# ================================
# HELPERS
# ================================
def connect_db():
    return psycopg2.connect(**DB_CONFIG)


def create_inventory_event(s):
    return {
        "eventId": f"INV-{uuid.uuid4()}",
        "eventType": "InventoryLow",
        "hospitalId": s["hospitalId"],
        "productCode": s["productCode"],
        "currentStockUnits": s["currentStockUnits"],
        "dailyConsumptionUnits": s["dailyConsumptionUnits"],
        "daysOfSupply": s["daysOfSupply"],
        "threshold": 2.0,
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }


def determine_priority(days):
    if days < 1.0:
        return "URGENT"
    elif days < 2.0:
        return "HIGH"
    else:
        return "NORMAL"


def process_event(event, conn):
    cur = conn.cursor()

    priority = determine_priority(event["daysOfSupply"])
    quantity = event["dailyConsumptionUnits"] * 3

    order_id = f"ORD-{uuid.uuid4()}"
    command_id = f"CMD-{uuid.uuid4()}"

    try:
        # Insert order
        cur.execute("""
            INSERT INTO orders (
                order_id,
                command_id,
                hospital_id,
                product_code,
                order_quantity,
                priority,
                order_status,
                estimated_delivery_date,
                created_at
            ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """, (
            order_id,
            command_id,
            event["hospitalId"],
            event["productCode"],
            quantity,
            priority,
            "PENDING",
            datetime.utcnow() + timedelta(days=3),
            datetime.utcnow()
        ))

        # Log event
        cur.execute("""
            INSERT INTO event_log (
                event_type,
                direction,
                architecture,
                payload,
                status,
                timestamp
            ) VALUES (%s,%s,%s,%s,%s,%s)
        """, (
            "ORDER_RECEIVED",
            "INCOMING",
            "SERVERLESS",
            json.dumps(event),
            "SUCCESS",
            datetime.utcnow()
        ))

        conn.commit()
        return True, order_id

    except Exception as e:
        conn.rollback()
        return False, str(e)


# ================================
# TEST RUNNER
# ================================
def run_tests():
    conn = connect_db()
    results = []
    passed = failed = 0

    print("=" * 80)
    print("F.2 INTEGRATION TEST – EVENT CONSUMER (OrderMS)")
    print("=" * 80)

    for s in SCENARIOS:
        start = time.time()
        event = create_inventory_event(s)

        ok, info = process_event(event, conn)

        latency = (time.time() - start) * 1000
        status = "PASS" if ok == s["expected"] else "FAIL"

        passed += status == "PASS"
        failed += status == "FAIL"

        print(f"{s['scenario']} → {status}")

        results.append({
            "Scenario": s["scenario"],
            "Hospital": s["hospitalId"],
            "OrderCreated": ok,
            "Info": info,
            "Latency_ms": f"{latency:.2f}",
            "Status": status,
            "Timestamp": datetime.utcnow().isoformat()
        })

    conn.close()

    out = Path("test_results")
    out.mkdir(exist_ok=True)
    file = out / f"F2_event_consumer_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    with open(file, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=results[0].keys())
        writer.writeheader()
        writer.writerows(results)

    print(f"\n✅ Results written to {file}")
    print(f"Passed: {passed} / {len(SCENARIOS)}")

    return failed == 0


if __name__ == "__main__":
    exit(0 if run_tests() else 1)

"""
F.1 Unit Test: Database Operations (CRUD)
✔ StockMS & OrderMS schema compliant
✔ PostgreSQL
✔ Safe test data
✔ CSV report for documentation

Team 5 – Hospital-D
"""

import csv
import psycopg2
from datetime import datetime
from pathlib import Path
from typing import Dict

# =================================================
# DATABASE CONFIG (matches docker / local)
# =================================================
DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "database": "hospitald",
    "user": "postgres",
    "password": "postgres"
}

TEST_HOSPITAL_ID = "Hospital-D"
TEST_PRODUCT_CODE = "PHYSIO-SALINE-500ML"

# =================================================
# DB CONNECTION
# =================================================
def get_db_connection():
    try:
        return psycopg2.connect(**DB_CONFIG)
    except Exception as e:
        print(f"❌ Database connection failed: {e}")
        return None

# =================================================
# TEST OPERATIONS
# =================================================
def test_insert_order(conn) -> Dict:
    cursor = conn.cursor()
    test_order_id = f"TEST-ORDER-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
    test_command_id = f"CMD-{test_order_id}"

    try:
        cursor.execute("""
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
            test_order_id,
            test_command_id,
            TEST_HOSPITAL_ID,
            TEST_PRODUCT_CODE,
            100,
            "HIGH",
            "PENDING",
            "CENTRAL-WAREHOUSE",
            datetime.utcnow()
        ))

        conn.commit()
        cursor.close()
        return {
            "success": True,
            "message": f"Order inserted ({test_order_id})",
            "order_id": test_order_id
        }

    except Exception as e:
        conn.rollback()
        cursor.close()
        return {"success": False, "message": str(e)}

def test_select_order(conn, order_id: str) -> Dict:
    cursor = conn.cursor()
    try:
        cursor.execute("""
            SELECT order_id, order_status, priority
            FROM orders
            WHERE order_id = %s
        """, (order_id,))
        row = cursor.fetchone()
        cursor.close()

        if row:
            return {"success": True, "message": f"Order retrieved: {row[0]}"}
        return {"success": False, "message": "Order not found"}

    except Exception as e:
        cursor.close()
        return {"success": False, "message": str(e)}

def test_update_order_status(conn, order_id: str) -> Dict:
    cursor = conn.cursor()
    try:
        cursor.execute("""
            UPDATE orders
            SET order_status = 'RECEIVED'
            WHERE order_id = %s
        """, (order_id,))
        conn.commit()
        cursor.close()
        return {"success": True, "message": "Order status updated to RECEIVED"}

    except Exception as e:
        conn.rollback()
        cursor.close()
        return {"success": False, "message": str(e)}

def test_event_log_insert(conn) -> Dict:
    cursor = conn.cursor()
    try:
        cursor.execute("""
            INSERT INTO event_log (
                event_type,
                direction,
                architecture,
                payload,
                status
            )
            VALUES (%s, %s, %s, %s, %s)
        """, (
            "ORDER_RECEIVED",
            "INCOMING",
            "SERVERLESS",
            '{"test": true}',
            "SUCCESS"
        ))
        conn.commit()
        cursor.close()
        return {"success": True, "message": "Event log inserted"}

    except Exception as e:
        conn.rollback()
        cursor.close()
        return {"success": False, "message": str(e)}

def test_complex_query(conn) -> Dict:
    cursor = conn.cursor()
    try:
        cursor.execute("""
            SELECT
                o.order_id,
                o.order_status,
                COUNT(el.log_id) AS event_count
            FROM orders o
            LEFT JOIN event_log el
                ON el.payload::text LIKE '%' || o.order_id || '%'
            WHERE o.hospital_id = %s
            GROUP BY o.order_id, o.order_status
            LIMIT 5
        """, (TEST_HOSPITAL_ID,))

        rows = cursor.fetchall()
        cursor.close()
        return {
            "success": True,
            "message": f"Complex query returned {len(rows)} rows"
        }

    except Exception as e:
        cursor.close()
        return {"success": False, "message": str(e)}

# =================================================
# TEST RUNNER
# =================================================
def run_tests():
    conn = get_db_connection()
    if not conn:
        return False

    results = []
    passed = failed = 0
    test_order_id = None

    tests = [
        ("DB-001", "INSERT ORDER", test_insert_order),
        ("DB-002", "SELECT ORDER", test_select_order),
        ("DB-003", "UPDATE ORDER", test_update_order_status),
        ("DB-004", "EVENT LOG INSERT", test_event_log_insert),
        ("DB-005", "COMPLEX QUERY", test_complex_query)
    ]

    print("=" * 80)
    print("F.1 UNIT TEST – DATABASE OPERATIONS")
    print("=" * 80)

    for code, name, func in tests:
        start = datetime.utcnow()

        if func == test_select_order or func == test_update_order_status:
            result = func(conn, test_order_id)
        else:
            result = func(conn)
            if "order_id" in result:
                test_order_id = result["order_id"]

        latency = (datetime.utcnow() - start).total_seconds() * 1000
        success = result["success"]

        if success:
            passed += 1
        else:
            failed += 1

        print(f"{code} – {name}")
        print(f"Result : {'PASS' if success else 'FAIL'}")
        print(f"Info   : {result['message']}")
        print(f"Latency: {latency:.2f} ms\n")

        results.append({
            "Test_ID": code,
            "Test_Name": name,
            "Status": "PASS" if success else "FAIL",
            "Message": result["message"],
            "Latency_ms": round(latency, 2),
            "Timestamp": start.isoformat()
        })

    conn.close()

    output_dir = Path("test_results")
    output_dir.mkdir(exist_ok=True)
    csv_path = output_dir / f"F1_db_ops_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=results[0].keys())
        writer.writeheader()
        writer.writerows(results)

    print("=" * 80)
    print(f"TOTAL: {passed + failed} | PASS: {passed} | FAIL: {failed}")
    print(f"CSV   : {csv_path}")
    print("=" * 80)

    return failed == 0


if __name__ == "__main__":
    exit(0 if run_tests() else 1)

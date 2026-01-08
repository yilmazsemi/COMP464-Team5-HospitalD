"""
Data Validation Script
Team 5 - Hospital-D
D.3.4: Validate database data integrity
"""

import psycopg2
import os
from datetime import datetime
import sys

DB_CONFIG = {
    "host": os.environ.get("DB_HOST", "localhost"),
    "database": os.environ.get("DB_NAME", "hospitald"),
    "user": os.environ.get("DB_USER", "postgres"),
    "password": os.environ.get("DB_PASSWORD", "postgres")
}

HOSPITAL_ID = "Hospital-D"
PRODUCT_CODE = "PHYSIO-SALINE-500ML"

def validate_stock():
    """D.3.4: Validate stock table"""
    print("\n" + "="*60)
    print("📊 VALIDATING STOCK TABLE")
    print("="*60)
    
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
    
    errors = []
    
    # Check if stock record exists
    cur.execute("""
        SELECT current_stock_units, daily_consumption_units, 
               days_of_supply, reorder_threshold, max_stock_level
        FROM stock
        WHERE hospital_id = %s AND product_code = %s
    """, (HOSPITAL_ID, PRODUCT_CODE))
    
    row = cur.fetchone()
    
    if not row:
        errors.append("❌ No stock record found")
        cur.close()
        conn.close()
        return errors
    
    current_stock, daily_consumption, days_supply, threshold, max_stock = row
    
    # Validation 1: All required fields filled?
    if current_stock is None or daily_consumption is None:
        errors.append("❌ Missing required fields")
    else:
        print(f"✅ All required fields present")
    
    # Validation 2: Numeric values positive?
    if current_stock < 0:
        errors.append(f"❌ Negative stock: {current_stock}")
    else:
        print(f"✅ Current stock positive: {current_stock}")
    
    if daily_consumption < 0:
        errors.append(f"❌ Negative consumption: {daily_consumption}")
    else:
        print(f"✅ Daily consumption positive: {daily_consumption}")
    
    # Validation 3: Days of supply calculation correct?
    expected_days = round(current_stock / daily_consumption, 2) if daily_consumption > 0 else 0
    if abs(days_supply - expected_days) > 0.01:
        errors.append(f"❌ Days of supply mismatch: {days_supply} vs {expected_days}")
    else:
        print(f"✅ Days of supply correct: {days_supply}")
    
    # Validation 4: Threshold reasonable?
    if threshold != 2.0:
        errors.append(f"⚠️  Threshold not 2.0: {threshold}")
    else:
        print(f"✅ Threshold correct: {threshold}")
    
    # Validation 5: Max stock reasonable?
    expected_max = daily_consumption * 10
    if max_stock != expected_max:
        errors.append(f"⚠️  Max stock not 10x daily: {max_stock} vs {expected_max}")
    else:
        print(f"✅ Max stock correct: {max_stock}")
    
    cur.close()
    conn.close()
    return errors


def validate_orders():
    """D.3.4: Validate orders table"""
    print("\n" + "="*60)
    print("📦 VALIDATING ORDERS TABLE")
    print("="*60)
    
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
    
    errors = []
    
    # Check for orders
    cur.execute("""
        SELECT COUNT(*), 
               COUNT(CASE WHEN order_quantity <= 0 THEN 1 END) as invalid_qty,
               COUNT(CASE WHEN priority NOT IN ('URGENT', 'HIGH', 'NORMAL') THEN 1 END) as invalid_priority
        FROM orders
        WHERE hospital_id = %s
    """, (HOSPITAL_ID,))
    
    total, invalid_qty, invalid_priority = cur.fetchone()
    
    print(f"📊 Total orders: {total}")
    
    if invalid_qty > 0:
        errors.append(f"❌ {invalid_qty} orders with invalid quantity")
    else:
        print(f"✅ All order quantities valid")
    
    if invalid_priority > 0:
        errors.append(f"❌ {invalid_priority} orders with invalid priority")
    else:
        print(f"✅ All priorities valid")
    
    # Check for duplicate order_ids
    cur.execute("""
        SELECT order_id, COUNT(*) as cnt
        FROM orders
        WHERE hospital_id = %s
        GROUP BY order_id
        HAVING COUNT(*) > 1
    """, (HOSPITAL_ID,))
    
    duplicates = cur.fetchall()
    if duplicates:
        errors.append(f"❌ Duplicate order IDs: {len(duplicates)}")
        for dup in duplicates:
            print(f"   - {dup[0]}: {dup[1]} occurrences")
    else:
        print(f"✅ No duplicate order IDs")
    
    cur.close()
    conn.close()
    return errors


def validate_event_log():
    """D.3.4: Validate event log"""
    print("\n" + "="*60)
    print("📝 VALIDATING EVENT LOG")
    print("="*60)
    
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
    
    errors = []
    
    # Check event counts
    cur.execute("""
        SELECT event_type, COUNT(*) as cnt
        FROM event_log
        GROUP BY event_type
        ORDER BY cnt DESC
    """)
    
    events = cur.fetchall()
    
    if not events:
        errors.append("⚠️  No events logged yet")
    else:
        print("📊 Event counts:")
        for event_type, count in events:
            print(f"   - {event_type}: {count}")
    
    # Check for events with errors
    cur.execute("""
        SELECT COUNT(*) as error_count
        FROM event_log
        WHERE status = 'FAILURE'
    """)
    
    error_count = cur.fetchone()[0]
    if error_count > 0:
        print(f"⚠️  {error_count} failed events (review required)")
    else:
        print(f"✅ No failed events")
    
    cur.close()
    conn.close()
    return errors


def validate_consumption_history():
    """D.3.4: Validate consumption history"""
    print("\n" + "="*60)
    print("📈 VALIDATING CONSUMPTION HISTORY")
    print("="*60)
    
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
    
    errors = []
    
    # Check consumption records
    cur.execute("""
        SELECT COUNT(*),
               MIN(consumption_date) as earliest,
               MAX(consumption_date) as latest,
               COUNT(CASE WHEN units_consumed < 0 THEN 1 END) as negative_consumption
        FROM consumption_history
        WHERE hospital_id = %s
    """, (HOSPITAL_ID,))
    
    total, earliest, latest, negative = cur.fetchone()
    
    print(f"📊 Total records: {total}")
    
    if total == 0:
        print("⚠️  No consumption history yet")
    else:
        print(f"📅 Date range: {earliest} to {latest}")
        
        if negative > 0:
            errors.append(f"❌ {negative} records with negative consumption")
        else:
            print(f"✅ No negative consumption values")
    
    cur.close()
    conn.close()
    return errors


def validate_alerts():
    """D.3.4: Validate alerts"""
    print("\n" + "="*60)
    print("🚨 VALIDATING ALERTS")
    print("="*60)
    
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
    
    errors = []
    
    # Check alerts
    cur.execute("""
        SELECT alert_type, COUNT(*) as cnt
        FROM alerts
        WHERE hospital_id = %s
        GROUP BY alert_type
    """, (HOSPITAL_ID,))
    
    alerts = cur.fetchall()
    
    if not alerts:
        print("📊 No alerts yet")
    else:
        print("📊 Alert counts:")
        for alert_type, count in alerts:
            print(f"   - {alert_type}: {count}")
    
    # Check unacknowledged
    cur.execute("""
        SELECT COUNT(*) as unack_count
        FROM alerts
        WHERE hospital_id = %s AND acknowledged = FALSE
    """, (HOSPITAL_ID,))
    
    unack = cur.fetchone()[0]
    if unack > 0:
        print(f"⚠️  {unack} unacknowledged alerts")
    
    cur.close()
    conn.close()
    return errors


def validate_indexes():
    """Check if all required indexes exist"""
    print("\n" + "="*60)
    print("🔍 VALIDATING INDEXES")
    print("="*60)
    
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
    
    required_indexes = [
        'idx_stock_hospital_product',
        'idx_orders_hospital_status',
        'idx_event_log_timestamp',
        'idx_event_log_type',
        'idx_consumption_date_hospital',
        'idx_alerts_created_ack'
    ]
    
    errors = []
    
    for idx_name in required_indexes:
        cur.execute("""
            SELECT COUNT(*)
            FROM pg_indexes
            WHERE indexname = %s
        """, (idx_name,))
        
        exists = cur.fetchone()[0] > 0
        if exists:
            print(f"✅ {idx_name}")
        else:
            errors.append(f"❌ Missing index: {idx_name}")
    
    cur.close()
    conn.close()
    return errors


def main():
    """Run all validations"""
    print("="*60)
    print("🏥 HOSPITAL-D DATABASE VALIDATION")
    print("="*60)
    print(f"Database: {DB_CONFIG['database']}")
    print(f"Hospital: {HOSPITAL_ID}")
    print(f"Timestamp: {datetime.utcnow().isoformat()}")
    
    all_errors = []
    
    try:
        # Run validations
        all_errors.extend(validate_stock())
        all_errors.extend(validate_orders())
        all_errors.extend(validate_event_log())
        all_errors.extend(validate_consumption_history())
        all_errors.extend(validate_alerts())
        all_errors.extend(validate_indexes())
        
        # Summary
        print("\n" + "="*60)
        print("📋 VALIDATION SUMMARY")
        print("="*60)
        
        if not all_errors:
            print("✅ ALL VALIDATIONS PASSED")
            print("="*60)
            return 0
        else:
            print(f"❌ FOUND {len(all_errors)} ISSUES:")
            for error in all_errors:
                print(f"   {error}")
            print("="*60)
            return 1
    
    except Exception as e:
        print(f"\n❌ VALIDATION FAILED: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
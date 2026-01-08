"""
F.1 Unit Test: Stock Monitoring Logic
+ F.3 Test Scenarios (Dataset-based)

✔ Days of supply calculation
✔ Threshold & alert detection (SPEC-COMPLIANT)
✔ Order trigger logic
✔ Edge cases
✔ CSV export (Excel-ready)

Team 5 – Hospital-D
"""

import csv
from datetime import datetime
from pathlib import Path

# ==============================
# TEST CASES (F.3 Scenarios)
# ==============================
test_cases = [
    {
        "scenario": "SCEN-001: Normal Replenishment",
        "hospital_id": "Hospital-A",
        "current_stock": 48,
        "daily_consumption": 30,
        "expected_days": 1.6,
        "expected_alert": "HIGH",
        "expected_order": True
    },
    {
        "scenario": "SCEN-002: Urgent Replenishment",
        "hospital_id": "Hospital-B",
        "current_stock": 20,
        "daily_consumption": 25,
        "expected_days": 0.8,
        "expected_alert": "URGENT",
        "expected_order": True
    },
    {
        "scenario": "SCEN-003: Stock Sufficient",
        "hospital_id": "Hospital-C",
        "current_stock": 200,
        "daily_consumption": 30,
        "expected_days": 6.7,
        "expected_alert": "NONE",
        "expected_order": False
    },
    {
        "scenario": "SCEN-004: Critical Shortage (Hospital-D)",
        "hospital_id": "Hospital-D",
        "current_stock": 10,
        "daily_consumption": 20,
        "expected_days": 0.5,
        "expected_alert": "URGENT",
        "expected_order": True
    },
    {
        "scenario": "EDGE-001: Zero Stock",
        "hospital_id": "Hospital-D",
        "current_stock": 0,
        "daily_consumption": 20,
        "expected_days": 0.0,
        "expected_alert": "URGENT",
        "expected_order": True
    },
    {
        "scenario": "EDGE-002: High Consumption Spike",
        "hospital_id": "Hospital-D",
        "current_stock": 100,
        "daily_consumption": 150,
        "expected_days": 0.67,
        "expected_alert": "URGENT",  # CRITICAL_STOCK → URGENT priority
        "expected_order": True
    }
]

# ==============================
# CORE BUSINESS LOGIC (SPEC)
# ==============================
THRESHOLD = 2.0

def calculate_days_of_supply(current_stock: int, daily_consumption: float) -> float:
    """Days of supply calculation"""
    if daily_consumption <= 0:
        return 999.0
    return round(current_stock / daily_consumption, 2)


def determine_alert_level(days_of_supply: float) -> str:
    """
    ALERT LOGIC (SPEC-COMPLIANT)
    <= 0        → OUT_OF_STOCK (URGENT)
    < 1.0       → CRITICAL_STOCK (URGENT)
    < 2.0       → LOW_STOCK (HIGH)
    >= 2.0      → NONE
    """
    if days_of_supply <= 0:
        return "URGENT"
    elif days_of_supply < 1.0:
        return "URGENT"
    elif days_of_supply < THRESHOLD:
        return "HIGH"
    else:
        return "NONE"


def should_trigger_order(alert_level: str) -> bool:
    """Order trigger condition"""
    return alert_level in ["URGENT", "HIGH"]

# ==============================
# TEST RUNNER
# ==============================
def run_tests():
    results = []
    passed = 0
    failed = 0

    print("=" * 80)
    print("F.1 UNIT TEST + F.3 TEST SCENARIOS")
    print("Stock Monitoring & Alert Logic")
    print("=" * 80)
    print()

    for idx, test in enumerate(test_cases, 1):
        start_time = datetime.utcnow()

        actual_days = calculate_days_of_supply(
            test["current_stock"],
            test["daily_consumption"]
        )
        actual_alert = determine_alert_level(actual_days)
        actual_order = should_trigger_order(actual_alert)

        latency_ms = (datetime.utcnow() - start_time).total_seconds() * 1000

        days_match = abs(actual_days - test["expected_days"]) < 0.1
        alert_match = actual_alert == test["expected_alert"]
        order_match = actual_order == test["expected_order"]

        test_passed = days_match and alert_match and order_match

        if test_passed:
            passed += 1
            status = "PASS"
        else:
            failed += 1
            status = "FAIL"

        print(f"Test {idx}: {test['scenario']}")
        print(f"  Hospital ID       : {test['hospital_id']}")
        print(f"  Stock / Consumption: {test['current_stock']} / {test['daily_consumption']}")
        print(f"  Days (exp/act)    : {test['expected_days']} / {actual_days}")
        print(f"  Alert (exp/act)   : {test['expected_alert']} / {actual_alert}")
        print(f"  Order (exp/act)   : {test['expected_order']} / {actual_order}")
        print(f"  Status            : {'✅ PASS' if test_passed else '❌ FAIL'}")
        print(f"  Latency           : {latency_ms:.2f} ms")
        print()

        results.append({
            "Test_Type": "F.1 Unit Test / F.3 Scenario",
            "Scenario": test["scenario"],
            "Hospital_ID": test["hospital_id"],
            "Current_Stock": test["current_stock"],
            "Daily_Consumption": test["daily_consumption"],
            "Expected_Days": test["expected_days"],
            "Actual_Days": actual_days,
            "Expected_Alert": test["expected_alert"],
            "Actual_Alert": actual_alert,
            "Expected_Order": test["expected_order"],
            "Actual_Order": actual_order,
            "Threshold": THRESHOLD,
            "Status": status,
            "Latency_ms": round(latency_ms, 2),
            "Timestamp": start_time.isoformat()
        })

    total = len(test_cases)
    print("=" * 80)
    print("TEST SUMMARY")
    print("=" * 80)
    print(f"Total Tests : {total}")
    print(f"Passed      : {passed} ({passed/total*100:.1f}%)")
    print(f"Failed      : {failed} ({failed/total*100:.1f}%)")
    print()

    output_dir = Path("test_results")
    output_dir.mkdir(exist_ok=True)

    csv_path = output_dir / f"F1_F3_stock_logic_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=results[0].keys())
        writer.writeheader()
        writer.writerows(results)

    print(f"✅ CSV report generated: {csv_path}")
    print()

    return passed == total


if __name__ == "__main__":
    success = run_tests()
    exit(0 if success else 1)

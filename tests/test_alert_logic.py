"""
F.1 Unit Test: Alert Triggering Logic
✔ Threshold breach detection
✔ Alert severity mapping
✔ Order trigger logic
✔ Boundary & edge cases
✔ CSV report (Excel-ready)

Team 5 – Hospital-D
"""

import csv
from datetime import datetime
from pathlib import Path
from typing import Dict

# ==============================
# SPEC CONSTANTS
# ==============================
THRESHOLD = 2.0

# ==============================
# TEST CASES (SPEC + EDGE)
# ==============================
alert_test_cases = [
    {
        "scenario": "ALERT-001: Critical Threshold",
        "days_of_supply": 0.5,
        "expected_alert": "URGENT",
        "expected_trigger": True
    },
    {
        "scenario": "ALERT-002: Low Threshold",
        "days_of_supply": 1.5,
        "expected_alert": "HIGH",
        "expected_trigger": True
    },
    {
        "scenario": "ALERT-003: Stock Sufficient",
        "days_of_supply": 3.0,
        "expected_alert": "NONE",
        "expected_trigger": False
    },
    {
        "scenario": "ALERT-004: No Alert Needed",
        "days_of_supply": 5.0,
        "expected_alert": "NONE",
        "expected_trigger": False
    },
    {
        "scenario": "ALERT-005: Boundary Case (exactly 1.0)",
        "days_of_supply": 1.0,
        "expected_alert": "URGENT",
        "expected_trigger": True
    },
    {
        "scenario": "ALERT-006: Boundary Case (exactly 2.0)",
        "days_of_supply": 2.0,
        "expected_alert": "NONE",
        "expected_trigger": False
    },
    {
        "scenario": "ALERT-007: Zero Days",
        "days_of_supply": 0.0,
        "expected_alert": "URGENT",
        "expected_trigger": True
    }
]

# ==============================
# CORE BUSINESS LOGIC (SPEC)
# ==============================
def determine_alert_level(days_of_supply: float) -> str:
    """
    SPEC-COMPLIANT ALERT LOGIC

    days_of_supply <= 0        → OUT_OF_STOCK → URGENT
    days_of_supply < 1.0       → CRITICAL_STOCK → URGENT
    days_of_supply < 2.0       → LOW_STOCK → HIGH
    days_of_supply >= 2.0      → NONE
    """
    if days_of_supply <= 0:
        return "URGENT"
    elif days_of_supply < 1.0:
        return "URGENT"
    elif days_of_supply < THRESHOLD:
        return "HIGH"
    else:
        return "NONE"


def should_trigger_alert(alert_level: str) -> bool:
    """Order trigger condition"""
    return alert_level in ["URGENT", "HIGH"]


def generate_alert_message(hospital_id: str, alert_level: str, days_of_supply: float) -> Dict:
    """Generate structured alert payload (integration-ready)"""
    return {
        "hospitalId": hospital_id,
        "alertType": alert_level,
        "daysOfSupply": days_of_supply,
        "threshold": THRESHOLD,
        "requiresOrder": should_trigger_alert(alert_level),
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }

# ==============================
# TEST RUNNER
# ==============================
def run_tests():
    results = []
    passed = 0
    failed = 0

    print("=" * 80)
    print("F.1 UNIT TEST – ALERT TRIGGERING LOGIC")
    print("=" * 80)
    print()

    for idx, test in enumerate(alert_test_cases, 1):
        start_time = datetime.utcnow()

        actual_alert = determine_alert_level(test["days_of_supply"])
        actual_trigger = should_trigger_alert(actual_alert)

        alert_msg = generate_alert_message(
            f"Hospital-TEST-{idx}",
            actual_alert,
            test["days_of_supply"]
        )

        latency_ms = (datetime.utcnow() - start_time).total_seconds() * 1000

        alert_match = actual_alert == test["expected_alert"]
        trigger_match = actual_trigger == test["expected_trigger"]

        test_passed = alert_match and trigger_match

        if test_passed:
            passed += 1
            status = "PASS"
        else:
            failed += 1
            status = "FAIL"

        print(f"Test {idx}: {test['scenario']}")
        print(f"  Days of Supply      : {test['days_of_supply']}")
        print(f"  Alert (exp/act)     : {test['expected_alert']} / {actual_alert}")
        print(f"  Trigger (exp/act)   : {test['expected_trigger']} / {actual_trigger}")
        print(f"  Status              : {'✅ PASS' if test_passed else '❌ FAIL'}")
        print(f"  Latency             : {latency_ms:.2f} ms")
        print()

        results.append({
            "Test_Type": "F.1 Unit Test",
            "Scenario": test["scenario"],
            "Days_of_Supply": test["days_of_supply"],
            "Expected_Alert": test["expected_alert"],
            "Actual_Alert": actual_alert,
            "Expected_Trigger": test["expected_trigger"],
            "Actual_Trigger": actual_trigger,
            "Threshold": THRESHOLD,
            "Status": status,
            "Latency_ms": round(latency_ms, 2),
            "Timestamp": start_time.isoformat()
        })

    total = len(alert_test_cases)

    print("=" * 80)
    print("TEST SUMMARY")
    print("=" * 80)
    print(f"Total Tests : {total}")
    print(f"Passed      : {passed} ({passed/total*100:.1f}%)")
    print(f"Failed      : {failed} ({failed/total*100:.1f}%)")
    print()

    output_dir = Path("test_results")
    output_dir.mkdir(exist_ok=True)

    csv_path = output_dir / f"F1_alert_logic_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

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

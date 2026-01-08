"""
F.3 Test Scenarios Runner
Dataset-driven scenario testing
Uses logic validated in F.1 and F.2
Produces CSV report for documentation
"""

import csv
from datetime import datetime
from pathlib import Path

# ===============================
# DATASET SCENARIOS (F.3)
# ===============================
SCENARIOS = [
    {
        "scenario_id": "SCEN-001",
        "description": "Normal Replenishment",
        "hospital_id": "Hospital-A",
        "current_stock": 48,
        "daily_consumption": 30,
        "expected_days": 1.6,
        "expected_priority": "HIGH",
        "expected_order": True
    },
    {
        "scenario_id": "SCEN-002",
        "description": "Urgent Replenishment",
        "hospital_id": "Hospital-B",
        "current_stock": 20,
        "daily_consumption": 25,
        "expected_days": 0.8,
        "expected_priority": "URGENT",
        "expected_order": True
    },
    {
        "scenario_id": "SCEN-003",
        "description": "Stock Sufficient",
        "hospital_id": "Hospital-C",
        "current_stock": 200,
        "daily_consumption": 30,
        "expected_days": 6.7,
        "expected_priority": "NONE",
        "expected_order": False
    },
    {
        "scenario_id": "SCEN-004",
        "description": "Critical Shortage (Hospital-D)",
        "hospital_id": "Hospital-D",
        "current_stock": 10,
        "daily_consumption": 20,
        "expected_days": 0.5,
        "expected_priority": "URGENT",
        "expected_order": True
    }
]

# ===============================
# CORE LOGIC (already tested in F.1)
# ===============================
def calculate_days_of_supply(stock, consumption):
    return round(stock / consumption, 2)

def determine_priority(days):
    if days <= 1.0:
        return "URGENT"
    elif days <= 2.0:
        return "HIGH"
    else:
        return "NONE"

def should_create_order(priority):
    return priority in ["URGENT", "HIGH"]

# ===============================
# RUN SCENARIOS
# ===============================
def run_scenarios():
    results = []
    passed = 0

    print("=" * 80)
    print("F.3 DATASET TEST SCENARIOS")
    print("=" * 80)

    for s in SCENARIOS:
        start = datetime.now()

        actual_days = calculate_days_of_supply(
            s["current_stock"],
            s["daily_consumption"]
        )
        actual_priority = determine_priority(actual_days)
        actual_order = should_create_order(actual_priority)

        end = datetime.now()
        latency_ms = (end - start).total_seconds() * 1000

        passed_test = (
            abs(actual_days - s["expected_days"]) < 0.1 and
            actual_priority == s["expected_priority"] and
            actual_order == s["expected_order"]
        )

        status = "PASS" if passed_test else "FAIL"
        passed += 1 if passed_test else 0

        print(f"{s['scenario_id']} → {status}")

        results.append({
            "Scenario_ID": s["scenario_id"],
            "Hospital": s["hospital_id"],
            "Stock": s["current_stock"],
            "Daily_Consumption": s["daily_consumption"],
            "Expected_Days": s["expected_days"],
            "Actual_Days": actual_days,
            "Expected_Priority": s["expected_priority"],
            "Actual_Priority": actual_priority,
            "Expected_Order": s["expected_order"],
            "Actual_Order": actual_order,
            "Latency_ms": f"{latency_ms:.2f}",
            "Status": status,
            "Timestamp": start.isoformat()
        })

    print("=" * 80)
    print(f"Passed: {passed}/{len(SCENARIOS)}")
    print("=" * 80)

    # Save CSV
    out_dir = Path("test_results")
    out_dir.mkdir(exist_ok=True)

    csv_path = out_dir / f"F3_test_scenarios_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=results[0].keys())
        writer.writeheader()
        writer.writerows(results)

    print(f"✅ CSV saved: {csv_path}")

    return passed == len(SCENARIOS)

if __name__ == "__main__":
    exit(0 if run_scenarios() else 1)

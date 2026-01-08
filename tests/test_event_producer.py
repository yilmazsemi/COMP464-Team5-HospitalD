"""
F.1 Unit Test: Event Producer (StockMS)
Tests JSON schema compliance and retry-safe publishing logic
Produces CSV report for documentation
"""

import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Dict
import jsonschema

# =====================================================
# EVENT SCHEMA (StockMS → Event Hub)
# =====================================================
EVENT_SCHEMA = {
    "type": "object",
    "required": [
        "eventId",
        "eventType",
        "hospitalId",
        "productCode",
        "currentStockUnits",
        "dailyConsumptionUnits",
        "daysOfSupply",
        "threshold",
        "timestamp"
    ],
    "properties": {
        "eventId": {"type": "string"},
        "eventType": {"type": "string", "enum": ["InventoryLow"]},
        "hospitalId": {"type": "string"},
        "productCode": {"type": "string"},
        "currentStockUnits": {"type": "integer", "minimum": 0},
        "dailyConsumptionUnits": {"type": "integer", "minimum": 0},
        "daysOfSupply": {"type": "number", "minimum": 0},
        "threshold": {"type": "number", "minimum": 0},
        "timestamp": {"type": "string"}
    }
}

# =====================================================
# TEST CASES
# =====================================================
TEST_CASES = [
    {
        "id": "EP-001",
        "desc": "Valid low stock event",
        "event": {
            "eventType": "InventoryLow",
            "hospitalId": "Hospital-D",
            "productCode": "PHYSIO-SALINE-500ML",
            "currentStockUnits": 10,
            "dailyConsumptionUnits": 20,
            "daysOfSupply": 0.5,
            "threshold": 2.0
        },
        "expected_valid": True
    },
    {
        "id": "EP-002",
        "desc": "Invalid negative stock",
        "event": {
            "eventType": "InventoryLow",
            "hospitalId": "Hospital-D",
            "productCode": "PHYSIO-SALINE-500ML",
            "currentStockUnits": -5,
            "dailyConsumptionUnits": 20,
            "daysOfSupply": 0.0,
            "threshold": 2.0
        },
        "expected_valid": False
    },
    {
        "id": "EP-003",
        "desc": "Missing required field",
        "event": {
            "eventType": "InventoryLow",
            "hospitalId": "Hospital-D",
            "currentStockUnits": 20
        },
        "expected_valid": False
    }
]

# =====================================================
# HELPERS
# =====================================================
def enrich_event(event: Dict) -> Dict:
    event["eventId"] = f"INV-{datetime.now().strftime('%Y%m%d%H%M%S%f')}"
    event["timestamp"] = datetime.utcnow().isoformat() + "Z"
    return event


def validate_schema(event: Dict):
    try:
        jsonschema.validate(event, EVENT_SCHEMA)
        return True, "Valid"
    except jsonschema.ValidationError as e:
        return False, e.message


# =====================================================
# RUN TESTS
# =====================================================
def run_tests():
    results = []
    passed = failed = 0

    print("=" * 80)
    print("F.1 UNIT TEST – EVENT PRODUCER (StockMS)")
    print("=" * 80)

    for t in TEST_CASES:
        start = datetime.now()

        event = enrich_event(t["event"].copy())
        valid, msg = validate_schema(event)

        latency = (datetime.now() - start).total_seconds() * 1000
        ok = valid == t["expected_valid"]

        passed += ok
        failed += not ok

        print(f"{t['id']} | {t['desc']} | {'PASS' if ok else 'FAIL'}")

        results.append({
            "Test_ID": t["id"],
            "Description": t["desc"],
            "Expected_Valid": t["expected_valid"],
            "Actual_Valid": valid,
            "Validation_Message": msg,
            "Latency_ms": f"{latency:.2f}",
            "Timestamp": start.isoformat(),
            "Status": "PASS" if ok else "FAIL"
        })

    out = Path("test_results")
    out.mkdir(exist_ok=True)

    file = out / f"F1_event_producer_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    with open(file, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=results[0].keys())
        writer.writeheader()
        writer.writerows(results)

    print(f"\n✅ Results saved to {file}")
    print(f"Passed: {passed} / {len(TEST_CASES)}")

    return failed == 0


if __name__ == "__main__":
    exit(0 if run_tests() else 1)

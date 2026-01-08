"""
F.2 Integration Test: SOAP Client (SOA Path)
Tests StockUpdateService end-to-end
"""

import csv
import requests
import psycopg2
from datetime import datetime
from pathlib import Path
import time
import xml.etree.ElementTree as ET
import json

SOAP_ENDPOINT = "http://localhost:8000/CentralServices"

DB_CONFIG = {
    "host": "localhost",
    "database": "hospital_stock",
    "user": "postgres",
    "password": "postgres"
}

SCENARIOS = [
    {
        "test_id": "SOAP-001",
        "hospitalId": "Hospital-D",
        "productCode": "PHYSIO-SALINE-500ML",
        "currentStockUnits": 10,
        "dailyConsumptionUnits": 20,
        "daysOfSupply": 0.5,
        "expected": True
    }
]


def create_soap_request(s):
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                  xmlns:hs="http://hospital-supply-chain.example.com/soap">
   <soapenv:Header/>
   <soapenv:Body>
      <hs:StockUpdateRequest>
         <hs:hospitalId>{s['hospitalId']}</hs:hospitalId>
         <hs:productCode>{s['productCode']}</hs:productCode>
         <hs:currentStockUnits>{s['currentStockUnits']}</hs:currentStockUnits>
         <hs:dailyConsumptionUnits>{s['dailyConsumptionUnits']}</hs:dailyConsumptionUnits>
         <hs:daysOfSupply>{s['daysOfSupply']}</hs:daysOfSupply>
      </hs:StockUpdateRequest>
   </soapenv:Body>
</soapenv:Envelope>
"""


def send_soap(xml):
    headers = {"Content-Type": "text/xml; charset=utf-8"}
    start = time.time()
    try:
        r = requests.post(SOAP_ENDPOINT, data=xml, headers=headers, timeout=5)
        latency = (time.time() - start) * 1000
        return r.status_code == 200, r.text, latency
    except Exception as e:
        return False, str(e), 0


def log_event(payload, latency, success, conn):
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO event_log (
            event_type,
            direction,
            architecture,
            payload,
            status,
            latency_ms,
            timestamp
        ) VALUES (%s,%s,%s,%s,%s,%s,%s)
    """, (
        "STOCK_UPDATE_SENT",
        "OUTGOING",
        "SOA",
        json.dumps(payload),
        "SUCCESS" if success else "FAILURE",
        int(latency),
        datetime.utcnow()
    ))
    conn.commit()


def run_tests():
    conn = psycopg2.connect(**DB_CONFIG)
    results = []
    passed = failed = 0

    print("=" * 80)
    print("F.2 INTEGRATION TEST – SOAP CLIENT (SOA)")
    print("=" * 80)

    for s in SCENARIOS:
        xml = create_soap_request(s)
        ok, response, latency = send_soap(xml)

        log_event(s, latency, ok, conn)

        status = "PASS" if ok == s["expected"] else "FAIL"
        passed += status == "PASS"
        failed += status == "FAIL"

        results.append({
            "Test_ID": s["test_id"],
            "Hospital": s["hospitalId"],
            "Product": s["productCode"],
            "Success": ok,
            "Latency_ms": f"{latency:.2f}",
            "Status": status,
            "Timestamp": datetime.utcnow().isoformat()
        })

        print(f"{s['test_id']} → {status} ({latency:.2f}ms)")

    conn.close()

    out = Path("test_results")
    out.mkdir(exist_ok=True)
    file = out / f"F2_soap_client_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    with open(file, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=results[0].keys())
        writer.writeheader()
        writer.writerows(results)

    print(f"\n✅ Results written to {file}")
    return failed == 0


if __name__ == "__main__":
    exit(0 if run_tests() else 1)

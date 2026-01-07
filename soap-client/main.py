import requests
import logging
import psycopg2
import os
import time
from datetime import datetime

SOAP_ENDPOINT = "http://localhost:5000/StockUpdateService"

HOSPITAL_ID = "Hospital-D"
PRODUCT_CODE = "PHYSIO-SALINE-500ML"
CURRENT_STOCK_UNITS = 80
DAILY_CONSUMPTION_UNITS = 50
DAYS_OF_SUPPLY = round(CURRENT_STOCK_UNITS / DAILY_CONSUMPTION_UNITS, 2)

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "database": "hospitald",
    "user": "postgres",
    "password": "postgres"
}

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger("HospitalD-SOAP-Client")


def log_event(event_type, status, latency_ms=None, error_message=None):
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO event_log (
            event_type, direction, architecture,
            status, latency_ms, error_message
        )
        VALUES (%s, %s, %s, %s, %s, %s)
    """, (
        event_type,
        "OUTGOING",
        "SOA",
        status,
        latency_ms,
        error_message
    ))
    conn.commit()
    cur.close()
    conn.close()


def build_soap_request():
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
               xmlns:tns="http://hospital-supply-chain.example.com/soap/stock">
    <soap:Body>
        <tns:StockUpdateRequest>
            <tns:hospitalId>{HOSPITAL_ID}</tns:hospitalId>
            <tns:productCode>{PRODUCT_CODE}</tns:productCode>
            <tns:currentStockUnits>{CURRENT_STOCK_UNITS}</tns:currentStockUnits>
            <tns:dailyConsumptionUnits>{DAILY_CONSUMPTION_UNITS}</tns:dailyConsumptionUnits>
            <tns:daysOfSupply>{DAYS_OF_SUPPLY}</tns:daysOfSupply>
            <tns:timestamp>{datetime.utcnow().isoformat()}Z</tns:timestamp>
        </tns:StockUpdateRequest>
    </soap:Body>
</soap:Envelope>
"""


def main():
    logger.info("Starting Hospital-D SOAP Client")

    xml_payload = build_soap_request()
    headers = {"Content-Type": "text/xml; charset=utf-8"}

    start = time.time()
    response = requests.post(SOAP_ENDPOINT, data=xml_payload, headers=headers)
    latency = int((time.time() - start) * 1000)

    logger.info(f"SOAP response status: {response.status_code}")
    logger.info(response.text)

    if response.status_code == 200:
        log_event("STOCK_UPDATE_SENT", "SUCCESS", latency)
    else:
        log_event("STOCK_UPDATE_SENT", "FAILURE", latency, response.text)


if __name__ == "__main__":
    main()

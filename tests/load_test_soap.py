import requests
import time
import csv
from statistics import mean, quantiles
from datetime import datetime
from pathlib import Path

SOAP_URL = "http://localhost:8000/CentralServices"
SOAP_BODY = """<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/">
<soapenv:Body>
<StockUpdateRequest>
<hospitalId>Hospital-D</hospitalId>
</StockUpdateRequest>
</soapenv:Body>
</soapenv:Envelope>"""

HEADERS = {"Content-Type": "text/xml"}
REQUESTS_PER_SECOND = [10, 50]
DURATION_SECONDS = 10

def run_load(rps):
    latencies = []
    errors = 0
    total = rps * DURATION_SECONDS

    for _ in range(total):
        t0 = time.time()
        try:
            r = requests.post(SOAP_URL, data=SOAP_BODY, headers=HEADERS, timeout=5)
            latency = (time.time() - t0) * 1000
            latencies.append(latency)
            if r.status_code != 200:
                errors += 1
        except Exception:
            errors += 1
        time.sleep(1 / rps)

    return {
        "rps": rps,
        "avg_latency_ms": mean(latencies),
        "p95_latency_ms": quantiles(latencies, n=20)[18],
        "error_rate": errors / total
    }

def main():
    results = [run_load(rps) for rps in REQUESTS_PER_SECOND]

    out = Path("test_results")
    out.mkdir(exist_ok=True)

    csv_file = out / f"F4_soap_load_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    with open(csv_file, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=results[0].keys())
        writer.writeheader()
        writer.writerows(results)

    print(f"✅ SOAP load results saved to {csv_file}")

if __name__ == "__main__":
    main()

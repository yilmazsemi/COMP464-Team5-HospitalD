import requests
import time
import csv
from statistics import mean, quantiles
from datetime import datetime
from pathlib import Path

URL = "http://localhost:8081/trigger"
REQUESTS_PER_SECOND = [10, 50, 100]
DURATION_SECONDS = 10

def run_load(rps):
    latencies = []
    errors = 0
    total_requests = rps * DURATION_SECONDS

    print(f"\n🚀 StockMS Load Test: {rps} req/sec")

    start = time.time()

    for _ in range(total_requests):
        t0 = time.time()
        try:
            r = requests.post(URL, timeout=3)
            latency = (time.time() - t0) * 1000
            latencies.append(latency)
            if r.status_code != 200:
                errors += 1
        except Exception:
            errors += 1
        time.sleep(1 / rps)

    duration = time.time() - start

    return {
        "rps": rps,
        "total_requests": total_requests,
        "avg_latency_ms": mean(latencies),
        "p95_latency_ms": quantiles(latencies, n=20)[18],
        "error_rate": errors / total_requests,
        "throughput": total_requests / duration
    }

def main():
    results = []
    for rps in REQUESTS_PER_SECOND:
        results.append(run_load(rps))

    out = Path("test_results")
    out.mkdir(exist_ok=True)

    csv_file = out / f"F4_stockms_load_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    with open(csv_file, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=results[0].keys())
        writer.writeheader()
        writer.writerows(results)

    print(f"\n✅ Results saved to {csv_file}")

if __name__ == "__main__":
    main()

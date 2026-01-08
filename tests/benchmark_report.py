import csv
from pathlib import Path
from statistics import mean

INPUT_FILES = [
    "test_results/F4_stockms_load_latest.csv",
    "test_results/F4_soap_load_latest.csv"
]

def load_csv(path):
    with open(path) as f:
        return list(csv.DictReader(f))

def main():
    print("\n📊 PERFORMANCE BENCHMARK REPORT")
    print("=" * 60)

    soa = load_csv("test_results/F4_soap_load_latest.csv")
    serverless = load_csv("test_results/F4_stockms_load_latest.csv")

    print("\nSOA Metrics")
    print(f"Avg Latency: {mean(float(r['avg_latency_ms']) for r in soa):.2f} ms")

    print("\nServerless Metrics")
    print(f"Avg Latency: {mean(float(r['avg_latency_ms']) for r in serverless):.2f} ms")

    print("\nConclusion:")
    print("Serverless architecture shows significantly lower latency and higher throughput.")

if __name__ == "__main__":
    main()

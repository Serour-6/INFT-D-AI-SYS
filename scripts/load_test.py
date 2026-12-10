import argparse
import concurrent.futures
import json
import time
import urllib.request

PAYLOAD = {"annual_income": 70000, "loan_amount": 15000, "interest_rate": 12, "term_months": 36, "debt_to_income": 20, "credit_history_years": 10, "delinquencies_2y": 0, "revolving_utilization": 35}


def one(url, key):
    request = urllib.request.Request(url + "/score", data=json.dumps(PAYLOAD).encode(), headers={"Content-Type": "application/json", "X-API-Key": key})
    start = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return (time.perf_counter() - start) * 1000, response.status
    except Exception:
        return (time.perf_counter() - start) * 1000, 500


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--url", default="http://127.0.0.1:8080")
    p.add_argument("--key", default="")
    p.add_argument("--requests", type=int, default=100)
    p.add_argument("--concurrency", type=int, default=5)
    a = p.parse_args()
    start = time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.concurrency) as ex:
        results = list(ex.map(lambda _: one(a.url, a.key), range(a.requests)))
    elapsed = time.perf_counter() - start
    latencies = sorted(t for t, _ in results)
    print(json.dumps({"concurrent_users": a.concurrency, "requests": a.requests, "p95_latency_ms": round(latencies[int(.95 * len(latencies)) - 1], 2), "error_rate": round(sum(s != 200 for _, s in results) / len(results), 4), "throughput_rps": round(len(results) / elapsed, 2)}, indent=2))

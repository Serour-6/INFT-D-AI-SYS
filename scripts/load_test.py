"""Load test for /score.

Fixed count (original behaviour):  python -m scripts.load_test --requests 100 --concurrency 5
Sustained spike for the live demo: python -m scripts.load_test --url https://<site> --key <key> --seconds 60 --concurrency 40

Rate-limited (429) and shed (503) responses are reported apart from real errors.
"""
import argparse
import concurrent.futures
import json
import threading
import time
import urllib.error
import urllib.request

PAYLOAD = {"annual_income": 70000, "loan_amount": 15000, "interest_rate": 12, "term_months": 36, "debt_to_income": 20, "credit_history_years": 10, "delinquencies_2y": 0, "revolving_utilization": 35}


def one(url, key):
    request = urllib.request.Request(url + "/score", data=json.dumps(PAYLOAD).encode(), headers={"Content-Type": "application/json", "X-API-Key": key})
    start = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return (time.perf_counter() - start) * 1000, response.status
    except urllib.error.HTTPError as e:
        return (time.perf_counter() - start) * 1000, e.code
    except Exception:
        return (time.perf_counter() - start) * 1000, 599  # timeout or connection failure


def summarize(results, elapsed, concurrency):
    served = sorted(t for t, s in results if s == 200)
    n = len(results)
    return {
        "concurrent_users": concurrency,
        "requests": n,
        "ok": len(served),
        "rate_limited_429": sum(s == 429 for _, s in results),
        "shed_503": sum(s == 503 for _, s in results),
        "errors": sum(s not in (200, 429, 503) for _, s in results),
        "p95_latency_ms": round(served[max(0, int(.95 * len(served)) - 1)], 2) if served else None,
        "error_rate": round(sum(s != 200 for _, s in results) / n, 4) if n else 0,
        "throughput_rps": round(n / elapsed, 2) if elapsed else 0,
    }


def sustained(url, key, seconds, concurrency):
    results, lock, stop = [], threading.Lock(), time.time() + seconds

    def worker():
        while time.time() < stop:
            r = one(url, key)
            with lock:
                results.append(r)

    threads = [threading.Thread(target=worker, daemon=True) for _ in range(concurrency)]
    start = time.time()
    for t in threads:
        t.start()
    last = 0
    while any(t.is_alive() for t in threads):
        time.sleep(5)
        with lock:
            chunk, last = results[last:], len(results)
        if chunk:
            ok = sorted(t for t, s in chunk if s == 200)
            p95 = f"{ok[max(0, int(.95 * len(ok)) - 1)]:.0f} ms" if ok else "-"
            print(f"[{time.time() - start:5.0f}s] {len(chunk) / 5:6.1f} req/s  p95 {p95:>8}  "
                  f"429s {sum(s == 429 for _, s in chunk):4d}  503s {sum(s == 503 for _, s in chunk):4d}  "
                  f"errors {sum(s not in (200, 429, 503) for _, s in chunk):4d}", flush=True)
    return results, time.time() - start


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--url", default="http://127.0.0.1:8080")
    p.add_argument("--key", default="")
    p.add_argument("--requests", type=int, default=100)
    p.add_argument("--concurrency", type=int, default=5)
    p.add_argument("--seconds", type=int, default=0, help="Run a sustained spike for this long instead of a fixed request count")
    a = p.parse_args()
    url = a.url.rstrip("/")
    if a.seconds:
        results, elapsed = sustained(url, a.key, a.seconds, a.concurrency)
    else:
        start = time.perf_counter()
        with concurrent.futures.ThreadPoolExecutor(max_workers=a.concurrency) as ex:
            results = list(ex.map(lambda _: one(url, a.key), range(a.requests)))
        elapsed = time.perf_counter() - start
    print(json.dumps(summarize(results, elapsed, a.concurrency), indent=2))

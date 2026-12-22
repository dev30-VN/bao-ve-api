import time
import uuid
import json
import hmac
import hashlib
import statistics
import requests
from concurrent.futures import ThreadPoolExecutor

BASE_URL = "http://127.0.0.1:8000"
UNPROTECTED_EP = "/api/v1/unprotected/transfer"
PROTECTED_EP = "/api/v1/protected/transfer"
API_KEY = "client_app_01"
SECRET_KEY = "super_secret_key_hutech_b14_2026"

PAYLOAD_STR = json.dumps({
    "from_account": "100123456",
    "to_account": "999888777",
    "amount": 100000,
    "note": "Benchmark test"
}, separators=(",", ":"))


def call_unprotected(_):
    t0 = time.perf_counter()
    res = requests.post(
        BASE_URL + UNPROTECTED_EP,
        data=PAYLOAD_STR,
        headers={"Content-Type": "application/json"}
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000
    return res.status_code, elapsed_ms


def call_protected(_):
    t0 = time.perf_counter()
    ts = str(int(time.time()))
    nonce = str(uuid.uuid4())
    canonical = f"POST\n{PROTECTED_EP}\n{ts}\n{nonce}\n{PAYLOAD_STR}"
    sig = hmac.new(SECRET_KEY.encode("utf-8"), canonical.encode("utf-8"), hashlib.sha256).hexdigest()

    headers = {
        "Content-Type": "application/json",
        "X-API-Key": API_KEY,
        "X-Timestamp": ts,
        "X-Nonce": nonce,
        "X-Signature": sig
    }
    res = requests.post(BASE_URL + PROTECTED_EP, data=PAYLOAD_STR, headers=headers)
    elapsed_ms = (time.perf_counter() - t0) * 1000
    return res.status_code, elapsed_ms


def run_benchmark(name: str, func, total_requests: int = 300, workers: int = 20):
    start_all = time.perf_counter()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(func, range(total_requests)))
    total_time = time.perf_counter() - start_all

    latencies = sorted([r[1] for r in results])
    codes = [r[0] for r in results]
    mean_ms = statistics.mean(latencies)
    p50_ms = latencies[int(total_requests * 0.50)]
    p95_ms = latencies[int(total_requests * 0.95)]
    p99_ms = latencies[int(total_requests * 0.99)]
    rps = total_requests / total_time

    print(f"\n--- KẾT QUẢ BENCHMARK: {name} ({total_requests} req, {workers} threads) ---")
    print(f"HTTP 200 OK : {codes.count(200)}/{total_requests}")
    print(f"Mean Latency: {mean_ms:.2f} ms")
    print(f"P50 Latency : {p50_ms:.2f} ms")
    print(f"P95 Latency : {p95_ms:.2f} ms")
    print(f"P99 Latency : {p99_ms:.2f} ms")
    print(f"Throughput  : {rps:.2f} req/s (RPS)")


if __name__ == "__main__":
    run_benchmark("BASELINE API (Unprotected)", call_unprotected)
    run_benchmark("PROTECTED API (HMAC + Anti-Replay + RateLimit)", call_protected)
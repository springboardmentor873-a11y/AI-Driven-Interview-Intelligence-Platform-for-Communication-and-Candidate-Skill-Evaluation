"""API response time under concurrent load. Standard library only.

python scripts/perf_check.py http://localhost:8000 [requests] [concurrency]
Set TOKEN to an access token to test signed-in endpoints (PERF_PATH picks the path).
Exits 1 if any request fails or the 95th percentile is over 1 second.
"""
import os
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

base = sys.argv[1].rstrip("/")
total = int(sys.argv[2]) if len(sys.argv) > 2 else 100
workers = int(sys.argv[3]) if len(sys.argv) > 3 else 10
url = base + os.getenv("PERF_PATH", "/api/health/")
token = os.getenv("TOKEN")


def call(_):
    request = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"} if token else {})
    start = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            response.read()
        ok = True
    except OSError:
        ok = False
    return ok, time.perf_counter() - start


with ThreadPoolExecutor(workers) as pool:
    results = list(pool.map(call, range(total)))
times = sorted(t for _, t in results)
failed = sum(not ok for ok, _ in results)
p95 = times[int(0.95 * (len(times) - 1))]
print(f"{url}: {total} requests, {workers} at once, {failed} failed, median {times[len(times)//2]*1000:.0f} ms, p95 {p95*1000:.0f} ms")
sys.exit(1 if failed or p95 > 1 else 0)

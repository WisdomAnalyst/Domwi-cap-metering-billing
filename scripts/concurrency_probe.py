import concurrent.futures
import uuid

import httpx

URL = "http://localhost:8000/generate"
KEY = f"race-{uuid.uuid4().hex[:12]}"
HEADERS = {"Idempotency-Key": KEY}
BODY = {"tenant_id": "acme-analytics", "api_calls": 1, "input_tokens": 0,
        "cached_input_tokens": 0, "output_tokens": 0, "reasoning_tokens": 0}

with concurrent.futures.ThreadPoolExecutor(max_workers=20) as pool:
    results = list(pool.map(
        lambda _: httpx.post(URL, json=BODY, headers=HEADERS), range(20)
    ))

print("key:", KEY)
print("statuses:", sorted({r.status_code for r in results}))
print("distinct bodies:", len({r.text for r in results}))

"""Run only against the loopback synthetic demo."""

import asyncio
import json
from collections import Counter
from time import perf_counter
from uuid import uuid4

import httpx

from resolveai.config import Settings


async def run():
    cfg = Settings()
    if cfg.profile != "demo" or not cfg.demo_agent_password:
        raise ValueError("Demo profile required")
    async with httpx.AsyncClient(
        base_url="http://127.0.0.1:8100/api/v1/",
        trust_env=False,
        timeout=15,
        limits=httpx.Limits(max_connections=10),
    ) as client:
        login = await client.post(
            "sessions",
            json={
                "email": "agent@resolveai.test",
                "password": cfg.demo_agent_password.get_secret_value(),
            },
        )
        client.headers["X-CSRF-Token"] = login.raise_for_status().json()["csrf_token"]

        def key():
            return {"Idempotency-Key": uuid4().hex}

        created = await client.post(
            "tickets",
            headers=key(),
            json={"subject": "Synthetic load", "message": "Where is my order?"},
        )
        path = "tickets/" + created.raise_for_status().json()["ticket"]["id"]

        async def lane(submit, count):
            results = []
            for _ in range(count):
                start = perf_counter()
                try:
                    if submit:
                        res = await client.post(
                            path + "/jobs",
                            headers=key(),
                            json={"kind": "analyze", "input_revision": 1},
                        )
                    else:
                        res = await client.get(path)
                    status = str(res.status_code)
                except httpx.HTTPError as exc:
                    status = type(exc).__name__
                results.append((status, (perf_counter() - start) * 1000))
            return results

        report = {"clients": 10}
        for submit, name in [(False, "ticket_read"), (True, "analysis_submit")]:
            for count, phase in [(2, "warmup"), (20, "measured")]:
                batches = await asyncio.gather(
                    *(lane(submit, count) for _ in range(10))
                )
                rows = [row for batch in batches for row in batch]
                failures = sum(s != ("202" if submit else "200") for s, _ in rows)
                p95 = sorted(t for _, t in rows)[len(rows) * 95 // 100 - 1]
                report[name + "_" + phase] = {
                    "status": dict(Counter(s for s, _ in rows)),
                    "failures": failures,
                    "p95_ms": round(p95, 2),
                    "passed": not failures and p95 < 500,
                }
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    asyncio.run(run())

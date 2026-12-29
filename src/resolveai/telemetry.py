"""Structured events accept only server-defined fields."""

import json
from time import perf_counter


def event(
    stage,
    started,
    *,
    request_id=None,
    job_id=None,
    status=None,
    revision=None,
    error=None,
):
    payload = {
        "stage": stage,
        "duration_ms": round(1000 * (perf_counter() - started), 2),
        "request_id": request_id,
        "job_id": str(job_id) if job_id else None,
        "status": status,
        "model_revision": revision,
        "error": error,
    }
    print(json.dumps(payload, separators=(",", ":")), flush=True)

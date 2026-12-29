import hmac
from collections.abc import Callable
from typing import Annotated

from fastapi import Header, Request
from fastapi.encoders import jsonable_encoder
from psycopg.types.json import Jsonb
from sqlalchemy import text

from .errors import Problem

Key = Annotated[
    str,
    Header(alias="Idempotency-Key", min_length=1, max_length=128, pattern=r"^[!-~]+$"),
]


def replay(request: Request, conn, actor, key, body, create: Callable):
    secret = request.app.state.settings.session_secret.get_secret_value().encode()

    def digest(data):
        return hmac.new(secret, data, "sha256").hexdigest()

    params = {
        "actor": actor.user,
        "route": request.url.path,
        "key": digest(key.encode()),
    }
    checksum = digest(
        body if isinstance(body, bytes) else body.model_dump_json().encode()
    )
    conn.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:value,0))"),
        {"value": str(actor.user) + params["route"] + params["key"]},
    )
    match = "actor_id=:actor AND route=:route AND key=:key"
    conn.execute(
        text("DELETE FROM request_keys WHERE " + match + " AND expires_at<=now()"),
        params,
    )
    cached = (
        conn.execute(text("SELECT * FROM request_keys WHERE " + match), params)
        .mappings()
        .first()
    )
    if cached:
        if checksum != cached.body_digest:
            raise Problem(
                409, "key_reused", "Use a new idempotency key for changed input."
            )
        return cached.response_json
    result = jsonable_encoder(create())
    conn.execute(
        text("""
        INSERT INTO request_keys(actor_id,route,key,body_digest,response_json)
        VALUES(:actor,:route,:key,:checksum,:result)
    """),
        {**params, "checksum": checksum, "result": Jsonb(result)},
    )
    return result


def audit(request, conn, actor, action, entity_id, kind="ticket", **metadata):
    conn.execute(
        text("""
        INSERT INTO audit_events(actor_id,action,entity_kind,entity_id,request_id,metadata_redacted)
        VALUES(:actor,:action,:kind,:entity,:request,:data)
    """),
        {
            "actor": actor.user,
            "action": action,
            "kind": kind,
            "entity": entity_id,
            "request": request.state.request_id,
            "data": Jsonb(metadata),
        },
    )

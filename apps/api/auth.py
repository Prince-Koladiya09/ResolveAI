import hashlib
import hmac
import secrets
from functools import lru_cache
from typing import Literal
from uuid import UUID

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Depends, Request, Response
from itsdangerous import BadSignature, URLSafeTimedSerializer
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import text

from .errors import Problem

router = APIRouter(prefix="/api/v1")
hasher = PasswordHasher()
ttl = 8 * 3600


@lru_cache
def dummy_hash():
    return hasher.hash(secrets.token_urlsafe())


class Login(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=1, max_length=254)
    password: SecretStr = Field(min_length=1, max_length=512)


class Identity(BaseModel):
    user: UUID
    email: str
    role: Literal["agent", "admin"]
    csrf_token: str


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def signer(request):
    return URLSafeTimedSerializer(
        request.app.state.settings.session_secret.get_secret_value(),
        salt="resolveai-session",
    )


def csrf(request, token):
    return hmac.new(
        request.app.state.settings.session_secret.get_secret_value().encode(),
        ("csrf:" + token).encode(),
        "sha256",
    ).hexdigest()


def transaction(request: Request):
    with request.app.state.engine.begin() as conn:
        yield conn


DB = Depends(transaction, scope="function")


def principal(request: Request, conn=DB):
    token = request.cookies.get("desk", "")
    unauthorized = Problem(401, "unauthorized", "Sign in to continue.")
    try:
        signer(request).loads(token, max_age=ttl)
    except BadSignature:
        raise unauthorized from None
    row = (
        conn.execute(
            text("""
        SELECT u.id AS "user",u.email,u.role,s.csrf_digest FROM sessions s
        JOIN users u ON u.id=s.user_id
        WHERE token_digest=:digest AND expires_at>now() AND revoked_at IS NULL AND u.active
    """),
            {"digest": digest(token)},
        )
        .mappings()
        .first()
    )
    if not row:
        raise unauthorized
    key = csrf(request, token)
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        submitted = request.headers.get("x-csrf-token", "")
        if not hmac.compare_digest(row["csrf_digest"], digest(submitted)):
            raise Problem(403, "csrf", "Refresh your session and retry.")
    return Identity(**row, csrf_token=key)


Authenticated = Depends(principal)


def admin(actor: Identity = Authenticated):
    if actor.role != "admin":
        raise Problem(403, "forbidden", "Administrator access required.")
    return actor


def limit_login(request, email):
    peer = request.client.host if request.client else "unknown"
    with request.app.state.engine.begin() as conn:
        for name, limit in (("peer:" + peer, 60), ("email:" + email, 8)):
            attempts = conn.scalar(
                text("""
                INSERT INTO login_limits(bucket) VALUES(:bucket)
                ON CONFLICT (bucket) DO UPDATE SET
                attempts=CASE WHEN login_limits.created_at < now()-interval '5 minutes'
                    THEN 1 ELSE login_limits.attempts+1 END,
                created_at=CASE WHEN login_limits.created_at < now()-interval '5 minutes'
                    THEN now() ELSE login_limits.created_at END
                RETURNING attempts
            """),
                {"bucket": digest(name)},
            )
            if attempts > limit:
                raise Problem(429, "rate_limited", "Try signing in later.")


@router.post("/sessions")
def login(body: Login, request: Request, response: Response) -> Identity:
    email = body.email.strip().lower()
    limit_login(request, email)
    with request.app.state.engine.begin() as conn:
        user = (
            conn.execute(
                text("SELECT * FROM users WHERE email=:email AND active"),
                {"email": email},
            )
            .mappings()
            .first()
        )
        fallback = dummy_hash()
        try:
            hasher.verify(
                user["password_hash"] if user else fallback,
                body.password.get_secret_value(),
            )
        except VerifyMismatchError:
            user = None
        if not user:
            raise Problem(401, "invalid_credentials", "Email or password is incorrect.")
        conn.execute(
            text(
                "UPDATE sessions SET revoked_at=now() WHERE token_digest=:old AND revoked_at IS NULL"
            ),
            {"old": digest(request.cookies.get("desk", ""))},
        )
        token = signer(request).dumps(secrets.token_urlsafe(32))
        key = csrf(request, token)
        conn.execute(
            text("""
            INSERT INTO sessions(user_id,token_digest,csrf_digest,expires_at)
            VALUES(:uid,:token,:csrf,now()+interval '8 hours')
        """),
            {"uid": user["id"], "token": digest(token), "csrf": digest(key)},
        )
        conn.execute(
            text("DELETE FROM login_limits WHERE bucket=:bucket"),
            {"bucket": digest("email:" + email)},
        )
    response.set_cookie(
        "desk",
        token,
        max_age=ttl,
        httponly=True,
        samesite="strict",
        secure=request.app.state.settings.profile == "production",
    )
    return Identity(user=user["id"], role=user["role"], email=email, csrf_token=key)


@router.get("/me")
def me(actor: Identity = Authenticated) -> Identity:
    return actor


@router.delete("/sessions/current", status_code=204)
def logout(
    request: Request, response: Response, actor: Identity = Authenticated, conn=DB
):
    conn.execute(
        text("UPDATE sessions SET revoked_at=now() WHERE token_digest=:token"),
        {"token": digest(request.cookies["desk"])},
    )
    response.delete_cookie(
        "desk",
        httponly=True,
        samesite="strict",
        secure=request.app.state.settings.profile == "production",
    )

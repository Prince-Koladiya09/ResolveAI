from sqlalchemy import text

sessions = "/api/v1/sessions"
me = "/api/v1/me"


def test_login_rotation_and_revocation(client, account):
    credentials = account()
    assert client.get(me).status_code == 401
    bad = client.post(sessions, json={**credentials, "password": "bad"})
    assert bad.status_code == 401
    assert bad.json()["request_id"] == bad.headers["X-Request-ID"]
    assert credentials["email"] not in bad.text
    first = client.post(sessions, json=credentials)
    assert first.status_code == 200
    assert "HttpOnly" in first.headers["set-cookie"]
    old = client.cookies["desk"]
    identity = client.post(sessions, json=credentials).json()
    current = client.cookies["desk"]
    assert current != old
    assert client.get(me).json() == identity
    assert client.get("/admin-test").status_code == 403
    assert client.delete(sessions + "/current").status_code == 403
    assert (
        client.delete(
            sessions + "/current", headers={"X-CSRF-Token": identity["csrf_token"]}
        ).status_code
        == 204
    )
    for token in (old, current):
        client.cookies.clear()
        client.cookies.set("desk", token)
        assert client.get(me).status_code == 401


def test_expiration(client, account):
    credentials = account("admin")
    assert client.post(sessions, json=credentials).status_code == 200
    assert client.get("/admin-test").status_code == 200
    with client.app.state.engine.begin() as conn:
        conn.execute(
            text(
                "UPDATE sessions SET expires_at=now() WHERE user_id=(SELECT id FROM users WHERE email=:email)"
            ),
            {"email": credentials["email"]},
        )
    assert client.get(me).status_code == 401


def test_limit_and_validation(client, account):
    credentials = account()
    bad = client.post(sessions, json={**credentials, "role": "admin"})
    assert bad.status_code == 422 and credentials["password"] not in bad.text
    for _ in range(8):
        assert (
            client.post(sessions, json={**credentials, "password": "bad"}).status_code
            == 401
        )
    assert client.post(sessions, json=credentials).status_code == 429

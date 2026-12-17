"""The level 2 regression suite.

These tests describe how the API is supposed to behave. They must pass both
before and after the level is patched, so they only ever use credentials and
tokens the application itself issued.

The token helper below deliberately signs with a key that is not the product's
default. It is used to prove that a wrong signature is refused, which is true
before the patch and must stay true after it.
"""

import base64
import hashlib
import hmac
import json
import time

WRONG_KEY = b"a-key-the-server-does-not-use"


def _encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _decode(segment: str) -> bytes:
    return base64.urlsafe_b64decode(segment + "=" * (-len(segment) % 4))


def sign(claims: dict, key: bytes = WRONG_KEY) -> str:
    header = {"alg": "HS256", "typ": "JWT"}
    segments = [
        _encode(json.dumps(header, separators=(",", ":")).encode("utf-8")),
        _encode(json.dumps(claims, separators=(",", ":")).encode("utf-8")),
    ]
    signing_input = ".".join(segments).encode("ascii")
    signature = hmac.new(key, signing_input, hashlib.sha256).digest()
    segments.append(_encode(signature))
    return ".".join(segments)


def bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def rewrite_claims(token: str, changes: dict) -> str:
    """Change a token's payload without touching its signature."""
    header, payload, signature = token.split(".")
    claims = json.loads(_decode(payload))
    claims.update(changes)
    return ".".join([header, _encode(json.dumps(claims, separators=(",", ":")).encode("utf-8")), signature])


# ------------------------------------------------------------------ the token endpoint


def test_the_api_index_is_available(client):
    response = client.get("/api/v1/")

    assert response.status_code == 200
    assert response.get_json()["service"] == "LumenDesk API"


def test_valid_credentials_return_a_token(client, owner_credentials):
    response = client.post("/api/v1/auth/token", json=owner_credentials)

    assert response.status_code == 200
    body = response.get_json()
    assert body["token_type"] == "Bearer"
    assert body["access_token"].count(".") == 2, "a token has three segments"


def test_a_wrong_password_is_refused(client, owner_credentials):
    response = client.post(
        "/api/v1/auth/token",
        json={"username": owner_credentials["username"], "password": "not-the-password"},
    )

    assert response.status_code == 401


def test_an_unknown_account_is_refused(client):
    response = client.post(
        "/api/v1/auth/token",
        json={"username": "nobody.in.particular", "password": "whatever"},
    )

    assert response.status_code == 401


# ------------------------------------------------------------------------- reading tickets


def test_a_customer_sees_their_own_tenants_tickets(client, fetch_token, owner_credentials, own_ticket_id):
    token = fetch_token(**owner_credentials)

    response = client.get("/api/v1/tickets", headers=bearer(token))

    assert response.status_code == 200
    visible = {row["id"] for row in response.get_json()["tickets"]}
    assert own_ticket_id in visible


def test_a_customer_cannot_see_another_tenants_tickets_in_the_list(
    client, fetch_token, owner_credentials, foreign_ticket_id
):
    token = fetch_token(**owner_credentials)

    response = client.get("/api/v1/tickets", headers=bearer(token))

    assert response.status_code == 200
    visible = {row["id"] for row in response.get_json()["tickets"]}
    assert foreign_ticket_id not in visible, "a tenant's tickets must stay its own"


def test_a_customer_cannot_open_another_tenants_ticket(
    client, fetch_token, owner_credentials, foreign_ticket_id
):
    token = fetch_token(**owner_credentials)

    response = client.get(f"/api/v1/tickets/{foreign_ticket_id}", headers=bearer(token))

    assert response.status_code == 404


def test_a_customer_can_open_their_own_ticket(client, fetch_token, owner_credentials, own_ticket_id):
    token = fetch_token(**owner_credentials)

    response = client.get(f"/api/v1/tickets/{own_ticket_id}", headers=bearer(token))

    assert response.status_code == 200
    assert response.get_json()["ticket"]["id"] == own_ticket_id


def test_an_agent_sees_every_tenant(
    client, fetch_token, agent_credentials, own_ticket_id, foreign_ticket_id
):
    """Support staff are supposed to see everything. That must keep working."""
    token = fetch_token(**agent_credentials)

    response = client.get("/api/v1/tickets", headers=bearer(token))

    assert response.status_code == 200
    visible = {row["id"] for row in response.get_json()["tickets"]}
    assert own_ticket_id in visible
    assert foreign_ticket_id in visible


# ---------------------------------------------------------------------- bad tokens


def test_a_request_without_a_token_is_refused(client):
    response = client.get("/api/v1/tickets")

    assert response.status_code == 401


def test_a_token_with_a_broken_signature_is_refused(client, owner_credentials):
    now = int(time.time())
    claims = {
        "sub": owner_credentials["username"],
        "role": "customer",
        "customer_id": 9101,
        "display_name": "API Fixture Owner",
        "iat": now,
        "exp": now + 3600,
    }

    response = client.get("/api/v1/tickets", headers=bearer(sign(claims)))

    assert response.status_code == 401


def test_a_token_with_altered_claims_is_refused(client, fetch_token, owner_credentials):
    """Raising your own role in the payload must invalidate the token."""
    token = fetch_token(**owner_credentials)
    tampered = rewrite_claims(token, {"role": "agent"})

    response = client.get("/api/v1/tickets", headers=bearer(tampered))

    assert response.status_code == 401


def test_a_malformed_token_is_refused(client):
    for token in ("", "not-a-token", "a.b", "a.b.c.d"):
        response = client.get("/api/v1/tickets", headers=bearer(token))
        assert response.status_code == 401, f"{token!r} should be refused"


# ------------------------------------------------------------------- the web application


def test_the_web_interface_still_lists_your_own_tickets(lab, owner_credentials):
    """The API work must not disturb the application it sits beside."""
    web = lab.test_client()
    web.post("/login", data=owner_credentials)

    response = web.get("/tickets")

    assert response.status_code == 200

"""The LumenDesk JSON API.

Owned by level 2. The application registers these routes only while this level
is enabled, which is what lets the level be removed without leaving corrected
token handling behind. See docs/design/levels.md.

The API authenticates callers with a bearer token. Tickets are scoped to the
customer named in the token, and support agents see everything, which mirrors
how the ticket list behaves in the web application.
"""

import base64
import hashlib
import hmac
import json
import os
import time
from functools import wraps

from flask import Blueprint, g, jsonify, request
from werkzeug.security import check_password_hash

from app.db import get_db

bp = Blueprint("api_v1", __name__, url_prefix="/api/v1")

API_VERSION = "2.4"
TOKEN_TTL_SECONDS = 3600

TICKET_FIELDS = "id, customer_id, subject, status, priority, created_at"

# The signing key the product ships with. Deployments may override it with the
# LUMENDESK_API_KEY environment variable.
DEFAULT_SIGNING_KEY = "LumenDesk-Dev-Key-2026"


def signing_key() -> bytes:
    """The key tokens are signed and verified with."""
    return os.environ.get("LUMENDESK_API_KEY", DEFAULT_SIGNING_KEY).encode("utf-8")


# ------------------------------------------------------------------- JSON Web Tokens


def _encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _decode(segment: str) -> bytes:
    padding = "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode(segment + padding)


def issue_token(claims: dict) -> str:
    """Sign a set of claims into a token."""
    header = {"alg": "HS256", "typ": "JWT"}
    segments = [
        _encode(json.dumps(header, separators=(",", ":")).encode("utf-8")),
        _encode(json.dumps(claims, separators=(",", ":")).encode("utf-8")),
    ]
    signing_input = ".".join(segments).encode("ascii")
    signature = hmac.new(signing_key(), signing_input, hashlib.sha256).digest()
    segments.append(_encode(signature))
    return ".".join(segments)


def read_token(token: str):
    """The claims in a token, or None if it is not a valid, unexpired token.

    The signature is always recomputed with a key the server holds, so a token
    carrying a different algorithm header cannot skip the check.
    """
    parts = token.split(".")
    if len(parts) != 3:
        return None

    signing_input = (parts[0] + "." + parts[1]).encode("ascii")
    expected = hmac.new(signing_key(), signing_input, hashlib.sha256).digest()
    try:
        supplied = _decode(parts[2])
    except (ValueError, TypeError):
        return None
    if not hmac.compare_digest(expected, supplied):
        return None

    try:
        claims = json.loads(_decode(parts[1]))
    except (ValueError, TypeError):
        return None
    if not isinstance(claims, dict):
        return None
    expires = claims.get("exp")
    if expires is not None and expires < time.time():
        return None
    return claims


def request_claims():
    """The claims of the token on the current request, or None."""
    header = request.headers.get("Authorization", "")
    scheme, _, value = header.partition(" ")
    if scheme.lower() != "bearer" or not value.strip():
        return None
    return read_token(value.strip())


def requires_token(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        claims = request_claims()
        if claims is None:
            response = jsonify({"error": "authentication required"})
            response.status_code = 401
            response.headers["WWW-Authenticate"] = 'Bearer realm="lumendesk"'
            return response
        g.api_claims = claims
        return view(*args, **kwargs)

    return wrapped


# ------------------------------------------------------------------------- routes


@bp.route("/", methods=["GET"])
def index():
    """What this API offers. Unauthenticated, as service indexes usually are."""
    return jsonify(
        {
            "service": "LumenDesk API",
            "version": API_VERSION,
            "endpoints": [
                "POST /api/v1/auth/token",
                "GET /api/v1/tickets",
                "GET /api/v1/tickets/<id>",
            ],
        }
    )


@bp.route("/auth/token", methods=["POST"])
def create_token():
    payload = request.get_json(silent=True) or {}
    username = str(payload.get("username", "")).strip()
    password = str(payload.get("password", ""))

    user = get_db().execute(
        "SELECT * FROM users WHERE username = ?", (username,)
    ).fetchone()

    if user is None or not check_password_hash(user["password_hash"], password):
        response = jsonify({"error": "invalid credentials"})
        response.status_code = 401
        return response

    issued = int(time.time())
    claims = {
        "sub": user["username"],
        "role": user["role"],
        "customer_id": user["customer_id"],
        "display_name": user["display_name"],
        "iat": issued,
        "exp": issued + TOKEN_TTL_SECONDS,
    }
    return jsonify(
        {
            "access_token": issue_token(claims),
            "token_type": "Bearer",
            "expires_in": TOKEN_TTL_SECONDS,
        }
    )


def _visible_tickets(claims):
    db = get_db()
    if claims.get("role") == "agent":
        return db.execute(
            f"SELECT {TICKET_FIELDS} FROM tickets ORDER BY id"
        ).fetchall()
    return db.execute(
        f"SELECT {TICKET_FIELDS} FROM tickets WHERE customer_id = ? ORDER BY id",
        (claims.get("customer_id"),),
    ).fetchall()


@bp.route("/tickets", methods=["GET"])
@requires_token
def list_tickets():
    claims = g.api_claims
    rows = _visible_tickets(claims)
    return jsonify(
        {
            "tickets": [dict(row) for row in rows],
            "count": len(rows),
        }
    )


@bp.route("/tickets/<int:ticket_id>", methods=["GET"])
@requires_token
def ticket_detail(ticket_id):
    claims = g.api_claims
    row = get_db().execute(
        f"SELECT {TICKET_FIELDS}, body FROM tickets WHERE id = ?", (ticket_id,)
    ).fetchone()

    if row is None:
        response = jsonify({"error": "not found"})
        response.status_code = 404
        return response

    if claims.get("role") != "agent" and row["customer_id"] != claims.get("customer_id"):
        response = jsonify({"error": "not found"})
        response.status_code = 404
        return response

    return jsonify({"ticket": dict(row)})


def register(app):
    app.register_blueprint(bp)

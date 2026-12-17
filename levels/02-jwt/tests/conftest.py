"""Shared fixtures for the level 2 suites.

As with level 1, every suite builds its own tenants, users and tickets, with a
password that appears nowhere else in the repository. Nothing here borrows the
account the player is meant to find through OSINT.
"""

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app import create_app  # noqa: E402
from app.db import (  # noqa: E402
    create_customer,
    create_ticket,
    create_user,
    get_db,
    hash_password,
)

OWNER_USERNAME = "api.fixture.owner"
OTHER_USERNAME = "api.fixture.other"
AGENT_USERNAME = "api.fixture.agent"
SHARED_PASSWORD = "fixture-password-b2"

OWN_CUSTOMER_ID = 9101
FOREIGN_CUSTOMER_ID = 9102

OWN_TICKET_ID = 9101
FOREIGN_TICKET_ID = 9102


def _build_fixtures(conn):
    create_customer(
        conn,
        name="API Fixture Tenant A",
        created_at="2026-09-01T09:00:00",
        customer_id=OWN_CUSTOMER_ID,
    )
    create_customer(
        conn,
        name="API Fixture Tenant B",
        created_at="2026-09-01T09:00:00",
        customer_id=FOREIGN_CUSTOMER_ID,
    )

    create_user(
        conn,
        username=OWNER_USERNAME,
        password_hash=hash_password(SHARED_PASSWORD),
        role="customer",
        display_name="API Fixture Owner",
        created_at="2026-09-01T09:05:00",
        customer_id=OWN_CUSTOMER_ID,
        user_id=9101,
    )
    create_user(
        conn,
        username=OTHER_USERNAME,
        password_hash=hash_password(SHARED_PASSWORD),
        role="customer",
        display_name="API Fixture Other",
        created_at="2026-09-01T09:06:00",
        customer_id=FOREIGN_CUSTOMER_ID,
        user_id=9102,
    )
    create_user(
        conn,
        username=AGENT_USERNAME,
        password_hash=hash_password(SHARED_PASSWORD),
        role="agent",
        display_name="API Fixture Agent",
        created_at="2026-09-01T09:07:00",
        customer_id=None,
        user_id=9103,
    )

    create_ticket(
        conn,
        customer_id=OWN_CUSTOMER_ID,
        subject="API fixture ticket A",
        body="Owned by the first fixture tenant.",
        status="open",
        priority="normal",
        created_at="2026-09-02T10:00:00",
        ticket_id=OWN_TICKET_ID,
    )
    create_ticket(
        conn,
        customer_id=FOREIGN_CUSTOMER_ID,
        subject="API fixture ticket B",
        body="Belongs to the second fixture tenant.",
        status="open",
        priority="high",
        created_at="2026-09-02T11:00:00",
        ticket_id=FOREIGN_TICKET_ID,
    )

    conn.commit()


@pytest.fixture(autouse=True)
def lab(tmp_path, monkeypatch):
    """A fresh application and database for every test."""
    monkeypatch.setenv("LAB_DB_PATH", str(tmp_path / "lab-test.db"))
    application = create_app()
    with application.app_context():
        _build_fixtures(get_db())
    return application


@pytest.fixture
def client(lab):
    return lab.test_client()


@pytest.fixture
def fetch_token(client):
    """Ask the API for a token, the way a legitimate client would."""

    def _fetch(username, password=SHARED_PASSWORD):
        response = client.post(
            "/api/v1/auth/token",
            json={"username": username, "password": password},
        )
        assert response.status_code == 200, (
            "the API should issue a token for valid credentials, got "
            f"{response.status_code}: {response.get_data(as_text=True)}"
        )
        return response.get_json()["access_token"]

    return _fetch


@pytest.fixture
def owner_credentials():
    return {"username": OWNER_USERNAME, "password": SHARED_PASSWORD}


@pytest.fixture
def other_credentials():
    return {"username": OTHER_USERNAME, "password": SHARED_PASSWORD}


@pytest.fixture
def agent_credentials():
    return {"username": AGENT_USERNAME, "password": SHARED_PASSWORD}


@pytest.fixture
def own_ticket_id():
    return OWN_TICKET_ID


@pytest.fixture
def foreign_ticket_id():
    return FOREIGN_TICKET_ID


@pytest.fixture
def foreign_customer_id():
    return FOREIGN_CUSTOMER_ID

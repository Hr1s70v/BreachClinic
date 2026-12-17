"""Shared fixtures for the level 1 suites.

Every suite builds its own tenants, users and tickets, with a password that
appears nowhere else in the repository.

That separation is deliberate. The credential the player is meant to find
through OSINT is stored in the seed only as a hash, so nothing in the lab
repository hands it over. If the tests signed in with that credential, they
would hand it over instead.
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

OWNER_USERNAME = "fixture.owner"
OTHER_USERNAME = "fixture.other"
SHARED_PASSWORD = "fixture-password-a1"

OWN_TICKET_ID = 9001
FOREIGN_TICKET_ID = 9002

OWN_CUSTOMER_ID = 9001
FOREIGN_CUSTOMER_ID = 9002


def _build_fixtures(conn):
    create_customer(conn, name="Fixture Tenant A", created_at="2026-09-01T09:00:00", customer_id=OWN_CUSTOMER_ID)
    create_customer(conn, name="Fixture Tenant B", created_at="2026-09-01T09:00:00", customer_id=FOREIGN_CUSTOMER_ID)

    create_user(
        conn,
        username=OWNER_USERNAME,
        password_hash=hash_password(SHARED_PASSWORD),
        role="customer",
        display_name="Fixture Owner",
        created_at="2026-09-01T09:05:00",
        customer_id=OWN_CUSTOMER_ID,
        user_id=9001,
    )
    create_user(
        conn,
        username=OTHER_USERNAME,
        password_hash=hash_password(SHARED_PASSWORD),
        role="customer",
        display_name="Fixture Other",
        created_at="2026-09-01T09:06:00",
        customer_id=FOREIGN_CUSTOMER_ID,
        user_id=9002,
    )

    create_ticket(
        conn,
        customer_id=OWN_CUSTOMER_ID,
        subject="Fixture ticket A",
        body="Owned by the signed in tenant.",
        status="open",
        priority="normal",
        created_at="2026-09-02T10:00:00",
        ticket_id=OWN_TICKET_ID,
    )
    create_ticket(
        conn,
        customer_id=FOREIGN_CUSTOMER_ID,
        subject="Fixture ticket B",
        body="Belongs to a different tenant.",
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
def owner_credentials():
    return {"username": OWNER_USERNAME, "password": SHARED_PASSWORD}


@pytest.fixture
def signed_in(client, owner_credentials):
    response = client.post("/login", data=owner_credentials)
    assert response.status_code == 302, "the fixture account should be able to sign in"
    return client


@pytest.fixture
def own_ticket_id():
    return OWN_TICKET_ID


@pytest.fixture
def foreign_ticket_id():
    return FOREIGN_TICKET_ID

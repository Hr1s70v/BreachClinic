"""Shared fixtures for the level 3 suites.

As with levels 1 and 2, every suite builds its own tenants, users and tickets,
with a password that appears nowhere else in the repository. Nothing here
borrows the account the player is meant to find through OSINT.

The ticket set is deliberately three wide rather than two. Level 3's weakness is
in a filter, so the fixtures have to give the filter something to be wrong about:
two tenants, and inside one of them a ticket that the status dropdown is
supposed to hide.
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

OWNER_USERNAME = "search.fixture.owner"
OTHER_USERNAME = "search.fixture.other"
AGENT_USERNAME = "search.fixture.agent"
SHARED_PASSWORD = "fixture-password-c3"

# The write up names password hashes as the thing a customer has no business
# reading. The exploit suite proves it by looking for one of these, so they are
# built once here and handed out as fixtures rather than recomputed per test: a
# fresh hash of the same password is a different string, and an assertion
# against the wrong one would pass for the wrong reason.
OWNER_PASSWORD_HASH = hash_password(SHARED_PASSWORD)
OTHER_PASSWORD_HASH = hash_password(SHARED_PASSWORD)
AGENT_PASSWORD_HASH = hash_password(SHARED_PASSWORD)

OWN_CUSTOMER_ID = 9201
FOREIGN_CUSTOMER_ID = 9202

OWN_OPEN_TICKET_ID = 9201
FOREIGN_OPEN_TICKET_ID = 9202
OWN_CLOSED_TICKET_ID = 9203


def _build_fixtures(conn):
    create_customer(
        conn,
        name="Search Fixture Tenant A",
        created_at="2026-10-01T09:00:00",
        customer_id=OWN_CUSTOMER_ID,
    )
    create_customer(
        conn,
        name="Search Fixture Tenant B",
        created_at="2026-10-01T09:00:00",
        customer_id=FOREIGN_CUSTOMER_ID,
    )

    create_user(
        conn,
        username=OWNER_USERNAME,
        password_hash=OWNER_PASSWORD_HASH,
        role="customer",
        display_name="Search Fixture Owner",
        created_at="2026-10-01T09:05:00",
        customer_id=OWN_CUSTOMER_ID,
        user_id=9201,
    )
    create_user(
        conn,
        username=OTHER_USERNAME,
        password_hash=OTHER_PASSWORD_HASH,
        role="customer",
        display_name="Search Fixture Other",
        created_at="2026-10-01T09:06:00",
        customer_id=FOREIGN_CUSTOMER_ID,
        user_id=9202,
    )
    create_user(
        conn,
        username=AGENT_USERNAME,
        password_hash=AGENT_PASSWORD_HASH,
        role="agent",
        display_name="Search Fixture Agent",
        created_at="2026-10-01T09:07:00",
        customer_id=None,
        user_id=9203,
    )

    create_ticket(
        conn,
        customer_id=OWN_CUSTOMER_ID,
        subject="Search fixture alpha",
        body="Opened against the first fixture tenant.",
        status="open",
        priority="normal",
        created_at="2026-10-02T10:00:00",
        ticket_id=OWN_OPEN_TICKET_ID,
    )
    create_ticket(
        conn,
        customer_id=FOREIGN_CUSTOMER_ID,
        subject="Search fixture beta",
        body="Belongs to the second fixture tenant.",
        status="open",
        priority="high",
        created_at="2026-10-02T11:00:00",
        ticket_id=FOREIGN_OPEN_TICKET_ID,
    )
    create_ticket(
        conn,
        customer_id=OWN_CUSTOMER_ID,
        subject="Search fixture gamma",
        body="Closed, and meant to stay out of an open-only search.",
        status="closed",
        priority="low",
        created_at="2026-10-03T09:30:00",
        ticket_id=OWN_CLOSED_TICKET_ID,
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
def other_credentials():
    return {"username": OTHER_USERNAME, "password": SHARED_PASSWORD}


@pytest.fixture
def agent_credentials():
    return {"username": AGENT_USERNAME, "password": SHARED_PASSWORD}


@pytest.fixture
def signed_in(client, owner_credentials):
    response = client.post("/login", data=owner_credentials)
    assert response.status_code == 302, "the fixture account should be able to sign in"
    return client


@pytest.fixture
def agent_signed_in(client, agent_credentials):
    response = client.post("/login", data=agent_credentials)
    assert response.status_code == 302, "the fixture agent should be able to sign in"
    return client


@pytest.fixture
def own_open_ticket_id():
    return OWN_OPEN_TICKET_ID


@pytest.fixture
def own_closed_ticket_id():
    return OWN_CLOSED_TICKET_ID


@pytest.fixture
def foreign_open_ticket_id():
    return FOREIGN_OPEN_TICKET_ID


@pytest.fixture
def other_username():
    return OTHER_USERNAME


@pytest.fixture
def agent_username():
    return AGENT_USERNAME


@pytest.fixture
def owner_username():
    return OWNER_USERNAME


@pytest.fixture
def owner_password_hash():
    return OWNER_PASSWORD_HASH


@pytest.fixture
def agent_password_hash():
    return AGENT_PASSWORD_HASH

"""Shared fixtures for the level 2 suites.

As with level 1, every suite builds its own tenants, users and tickets, with a
password that appears nowhere else in the repository. Nothing here borrows the
account the player is meant to find through OSINT.

The tenants are described once, in WORLD below, and inserted by `testsupport`.
The ids, the usernames and the password stay here, because they belong to this
level alone: an account named in one level's conftest must not turn up in
another's.
"""

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from testsupport import Customer, Ticket, User, World, build_lab  # noqa: E402

OWNER_USERNAME = "api.fixture.owner"
OTHER_USERNAME = "api.fixture.other"
AGENT_USERNAME = "api.fixture.agent"
SHARED_PASSWORD = "fixture-password-b2"

OWN_CUSTOMER_ID = 9101
FOREIGN_CUSTOMER_ID = 9102

OWN_TICKET_ID = 9101
FOREIGN_TICKET_ID = 9102

WORLD = World(
    customers=[
        Customer(id=OWN_CUSTOMER_ID, name="API Fixture Tenant A", created_at="2026-09-01T09:00:00"),
        Customer(
            id=FOREIGN_CUSTOMER_ID,
            name="API Fixture Tenant B",
            created_at="2026-09-01T09:00:00",
        ),
    ],
    users=[
        User(
            id=9101,
            username=OWNER_USERNAME,
            password=SHARED_PASSWORD,
            role="customer",
            display_name="API Fixture Owner",
            created_at="2026-09-01T09:05:00",
            customer_id=OWN_CUSTOMER_ID,
        ),
        User(
            id=9102,
            username=OTHER_USERNAME,
            password=SHARED_PASSWORD,
            role="customer",
            display_name="API Fixture Other",
            created_at="2026-09-01T09:06:00",
            customer_id=FOREIGN_CUSTOMER_ID,
        ),
        User(
            id=9103,
            username=AGENT_USERNAME,
            password=SHARED_PASSWORD,
            role="agent",
            display_name="API Fixture Agent",
            created_at="2026-09-01T09:07:00",
        ),
    ],
    tickets=[
        Ticket(
            id=OWN_TICKET_ID,
            customer_id=OWN_CUSTOMER_ID,
            subject="API fixture ticket A",
            body="Owned by the first fixture tenant.",
            status="open",
            priority="normal",
            created_at="2026-09-02T10:00:00",
        ),
        Ticket(
            id=FOREIGN_TICKET_ID,
            customer_id=FOREIGN_CUSTOMER_ID,
            subject="API fixture ticket B",
            body="Belongs to the second fixture tenant.",
            status="open",
            priority="high",
            created_at="2026-09-02T11:00:00",
        ),
    ],
)


@pytest.fixture(autouse=True)
def lab(tmp_path, monkeypatch):
    """A fresh application and database for every test."""
    return build_lab(tmp_path, monkeypatch, WORLD)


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

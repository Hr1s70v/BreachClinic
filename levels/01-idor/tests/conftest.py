"""Shared fixtures for the level 1 suites.

Every suite builds its own tenants, users and tickets, with a password that
appears nowhere else in the repository.

That separation is deliberate. The credential the player is meant to find
through OSINT is stored in the seed only as a hash, so nothing in the lab
repository hands it over. If the tests signed in with that credential, they
would hand it over instead.

The tenants are described once, in WORLD below, and inserted by `testsupport`.
What stays here is everything a level of its own: the ids, the usernames and the
password, which no other level may borrow.
"""

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from testsupport import Customer, Ticket, User, World, build_lab  # noqa: E402

OWNER_USERNAME = "fixture.owner"
OTHER_USERNAME = "fixture.other"
SHARED_PASSWORD = "fixture-password-a1"

OWN_TICKET_ID = 9001
FOREIGN_TICKET_ID = 9002

OWN_CUSTOMER_ID = 9001
FOREIGN_CUSTOMER_ID = 9002

WORLD = World(
    customers=[
        Customer(id=OWN_CUSTOMER_ID, name="Fixture Tenant A", created_at="2026-09-01T09:00:00"),
        Customer(id=FOREIGN_CUSTOMER_ID, name="Fixture Tenant B", created_at="2026-09-01T09:00:00"),
    ],
    users=[
        User(
            id=9001,
            username=OWNER_USERNAME,
            password=SHARED_PASSWORD,
            role="customer",
            display_name="Fixture Owner",
            created_at="2026-09-01T09:05:00",
            customer_id=OWN_CUSTOMER_ID,
        ),
        User(
            id=9002,
            username=OTHER_USERNAME,
            password=SHARED_PASSWORD,
            role="customer",
            display_name="Fixture Other",
            created_at="2026-09-01T09:06:00",
            customer_id=FOREIGN_CUSTOMER_ID,
        ),
    ],
    tickets=[
        Ticket(
            id=OWN_TICKET_ID,
            customer_id=OWN_CUSTOMER_ID,
            subject="Fixture ticket A",
            body="Owned by the signed in tenant.",
            status="open",
            priority="normal",
            created_at="2026-09-02T10:00:00",
        ),
        Ticket(
            id=FOREIGN_TICKET_ID,
            customer_id=FOREIGN_CUSTOMER_ID,
            subject="Fixture ticket B",
            body="Belongs to a different tenant.",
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

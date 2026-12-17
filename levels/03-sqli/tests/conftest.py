"""Shared fixtures for the level 3 suites.

As with levels 1 and 2, every suite builds its own tenants, users and tickets,
with a password that appears nowhere else in the repository. Nothing here
borrows the account the player is meant to find through OSINT.

The ticket set is deliberately three wide rather than two. Level 3's weakness is
in a filter, so the fixtures have to give the filter something to be wrong about:
two tenants, and inside one of them a ticket that the status dropdown is
supposed to hide.

The write up names password hashes as the thing a customer has no business
reading. The exploit suite proves it by looking for one of these, so they are
built once, when WORLD is built, and handed out from there rather than derived
again per test: a fresh hash of the same password is a different string, and an
assertion against the wrong one would pass for the wrong reason.
"""

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from testsupport import Customer, Ticket, User, World, build_lab  # noqa: E402

OWNER_USERNAME = "search.fixture.owner"
OTHER_USERNAME = "search.fixture.other"
AGENT_USERNAME = "search.fixture.agent"
SHARED_PASSWORD = "fixture-password-c3"

OWN_CUSTOMER_ID = 9201
FOREIGN_CUSTOMER_ID = 9202

OWN_OPEN_TICKET_ID = 9201
FOREIGN_OPEN_TICKET_ID = 9202
OWN_CLOSED_TICKET_ID = 9203

WORLD = World(
    customers=[
        Customer(
            id=OWN_CUSTOMER_ID,
            name="Search Fixture Tenant A",
            created_at="2026-10-01T09:00:00",
        ),
        Customer(
            id=FOREIGN_CUSTOMER_ID,
            name="Search Fixture Tenant B",
            created_at="2026-10-01T09:00:00",
        ),
    ],
    users=[
        User(
            id=9201,
            username=OWNER_USERNAME,
            password=SHARED_PASSWORD,
            role="customer",
            display_name="Search Fixture Owner",
            created_at="2026-10-01T09:05:00",
            customer_id=OWN_CUSTOMER_ID,
            share_password_hash=True,
        ),
        User(
            id=9202,
            username=OTHER_USERNAME,
            password=SHARED_PASSWORD,
            role="customer",
            display_name="Search Fixture Other",
            created_at="2026-10-01T09:06:00",
            customer_id=FOREIGN_CUSTOMER_ID,
        ),
        User(
            id=9203,
            username=AGENT_USERNAME,
            password=SHARED_PASSWORD,
            role="agent",
            display_name="Search Fixture Agent",
            created_at="2026-10-01T09:07:00",
            share_password_hash=True,
        ),
    ],
    tickets=[
        Ticket(
            id=OWN_OPEN_TICKET_ID,
            customer_id=OWN_CUSTOMER_ID,
            subject="Search fixture alpha",
            body="Opened against the first fixture tenant.",
            status="open",
            priority="normal",
            created_at="2026-10-02T10:00:00",
        ),
        Ticket(
            id=FOREIGN_OPEN_TICKET_ID,
            customer_id=FOREIGN_CUSTOMER_ID,
            subject="Search fixture beta",
            body="Belongs to the second fixture tenant.",
            status="open",
            priority="high",
            created_at="2026-10-02T11:00:00",
        ),
        Ticket(
            id=OWN_CLOSED_TICKET_ID,
            customer_id=OWN_CUSTOMER_ID,
            subject="Search fixture gamma",
            body="Closed, and meant to stay out of an open-only search.",
            status="closed",
            priority="low",
            created_at="2026-10-03T09:30:00",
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
    return WORLD.password_hash(OWNER_USERNAME)


@pytest.fixture
def agent_password_hash():
    return WORLD.password_hash(AGENT_USERNAME)

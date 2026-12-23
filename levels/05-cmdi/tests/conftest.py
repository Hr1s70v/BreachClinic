"""Shared fixtures for the level 5 suites.

The shape is the one levels 3 and 4 established: every suite builds its own
tenants and users, with a password that appears nowhere else in the repository,
and nothing here borrows the account the player is meant to find through OSINT.

Two things are different from level 4, and both come from this level being the
first one whose subject is a program rather than a screen.

The first is that there is no stub. Level 4's suite had to *be* an address the
estate would fetch, because the weakness was about where the estate connected.
This level's weakness is about what the estate runs, and the estate runs the
probe it has always run, against a host it is given. So the suite gives it a
host — loopback, which is a host in the estate like any other — and reads what
came back. Nothing in this directory impersonates anything.

The second is that the suite needs the estate's probe to exist on the machine
running it, because the console shells out to it. The image installs it (see the
Dockerfile, where level 5 is the reason), and CI installs it for the same reason.
`probe_binary` below fails loudly and early when it is missing rather than
letting a dozen tests report the wrong thing: without the probe, a console that
works and a console that has been removed look identical from the outside, and
the suite would say the level was still vulnerable when the truth was that the
machine could not run it.
"""

import shutil
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from testsupport import Customer, User, World, build_lab  # noqa: E402

CUSTOMER_ID = 9501
OTHER_CUSTOMER_ID = 9502

CUSTOMER_USERNAME = "diagnostics.fixture.customer"
AGENT_USERNAME = "diagnostics.fixture.agent"
SHARED_PASSWORD = "fixture-password-c5"

CUSTOMER_USER_ID = 9501
AGENT_USER_ID = 9502

# The host the console's ordinary case probes. Loopback is reachable from the
# portal wherever it runs, which is what makes it the one host a suite can use
# without the estate being up.
LOOPBACK = "127.0.0.1"

WORLD = World(
    customers=[
        Customer(
            id=CUSTOMER_ID,
            name="Diagnostics Fixture Tenant",
            created_at="2026-10-01T09:00:00",
        ),
        Customer(
            id=OTHER_CUSTOMER_ID,
            name="Diagnostics Fixture Other Tenant",
            created_at="2026-10-01T09:00:00",
        ),
    ],
    users=[
        User(
            id=CUSTOMER_USER_ID,
            username=CUSTOMER_USERNAME,
            password=SHARED_PASSWORD,
            role="customer",
            display_name="Diagnostics Fixture Customer",
            created_at="2026-10-01T09:05:00",
            customer_id=CUSTOMER_ID,
        ),
        User(
            id=AGENT_USER_ID,
            username=AGENT_USERNAME,
            password=SHARED_PASSWORD,
            role="agent",
            display_name="Diagnostics Fixture Agent",
            created_at="2026-10-01T09:06:00",
        ),
    ],
)


@pytest.fixture(scope="session", autouse=True)
def probe_binary():
    """The estate's reachability probe has to be on this machine.

    See the module docstring: the console runs the probe as a program, so the
    suites can only tell a fixed console from a removed one if the program is
    there to be run. Failing here is the honest outcome — it says the machine is
    not the estate, which is a fact about the machine and not about the level.
    """
    if shutil.which("ping") is None:
        pytest.fail(
            "level 5's console runs the estate's reachability probe, and `ping`"
            " is not on this machine's PATH. The image installs it (Dockerfile)"
            " and CI installs it; install `iputils-ping` to run these suites"
            " locally.",
            pytrace=False,
        )
    return shutil.which("ping")


@pytest.fixture(autouse=True)
def lab(tmp_path, monkeypatch):
    """A fresh portal application and database for every test."""
    return build_lab(tmp_path, monkeypatch, WORLD, application="portal")


@pytest.fixture
def client(lab):
    return lab.test_client()


@pytest.fixture
def signed_in_as(client):
    """Set the session the way the shared LumenDesk cookie would.

    The portal has no sign-in of its own, so a caller's identity arrives in the
    request rather than being established by the estate. This is that identity,
    without the browser in the middle.
    """

    def sign_in(user_id):
        with client.session_transaction() as session:
            session["user_id"] = user_id
        return client

    return sign_in


@pytest.fixture
def loopback():
    return LOOPBACK


@pytest.fixture
def customer_id():
    return CUSTOMER_ID


@pytest.fixture
def other_customer_id():
    return OTHER_CUSTOMER_ID


@pytest.fixture
def customer_user_id():
    return CUSTOMER_USER_ID


@pytest.fixture
def agent_user_id():
    return AGENT_USER_ID


@pytest.fixture
def agent_username():
    return AGENT_USERNAME

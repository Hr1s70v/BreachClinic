"""Shared fixtures for the level 4 suites.

As with the levels before it, every suite builds its own tenants and users, with
a password that appears nowhere else in the repository. Nothing here borrows the
account the player is meant to find through OSINT.

Two things are new, and both come from the level being the first one that is not
about a screen the player can already reach.

The first is that the suites talk to LumenPortal rather than to LumenDesk, so
`build_lab` is asked for the `portal` application. The portal has no sign-in of
its own, which is the estate's design; a test that needs a caller with an
identity sets the session directly, the way the shared cookie would.

The second is the stub. The weakness is that the estate will fetch an address
the caller chooses, so the suite has to *be* an address the estate can fetch. In
the container that address is the portal's own `/internal/` API, reached over
loopback; here it is a throwaway server on a loopback port, which is a different
implementation of the same contract. The lab's internal API and this stub are
not the same thing, and the suites are written so that neither has to be the
other for the level to be checkable.
"""

import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.db import get_db  # noqa: E402
from testsupport import Customer, User, World, build_lab  # noqa: E402

CUSTOMER_ID = 9201
OTHER_CUSTOMER_ID = 9202

CUSTOMER_USERNAME = "integration.fixture.customer"
AGENT_USERNAME = "integration.fixture.agent"
SHARED_PASSWORD = "fixture-password-c4"

CUSTOMER_USER_ID = 9201
AGENT_USER_ID = 9202

WORLD = World(
    customers=[
        Customer(
            id=CUSTOMER_ID,
            name="Integration Fixture Tenant",
            created_at="2026-10-01T09:00:00",
        ),
        Customer(
            id=OTHER_CUSTOMER_ID,
            name="Integration Fixture Other Tenant",
            created_at="2026-10-01T09:00:00",
        ),
    ],
    users=[
        User(
            id=CUSTOMER_USER_ID,
            username=CUSTOMER_USERNAME,
            password=SHARED_PASSWORD,
            role="customer",
            display_name="Integration Fixture Customer",
            created_at="2026-10-01T09:05:00",
            customer_id=CUSTOMER_ID,
        ),
        User(
            id=AGENT_USER_ID,
            username=AGENT_USERNAME,
            password=SHARED_PASSWORD,
            role="agent",
            display_name="Integration Fixture Agent",
            created_at="2026-10-01T09:06:00",
        ),
    ],
)


class Stub:
    """A throwaway HTTP server on a loopback port.

    Answers whatever the suite told it to answer, and remembers what was asked
    for, so that a test can assert the estate made the request rather than
    inferring it from the screen.
    """

    def __init__(self):
        self.routes = {}
        self.hits = []
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), self._handler())
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def serve(self, path, body, status=200, headers=None):
        """Answer `path` with `body`."""
        self.routes[path] = (status, headers or {}, body)
        return self.url(path)

    def url(self, path="/"):
        return f"http://127.0.0.1:{self.server.server_address[1]}{path}"

    def close(self):
        self.server.shutdown()
        self.server.server_close()

    def _handler(self):
        routes, hits = self.routes, self.hits

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                hits.append(self.path)
                status, headers, body = routes.get(self.path, (404, {}, "no such path"))
                payload = body.encode("utf-8")
                self.send_response(status)
                for name, value in headers.items():
                    self.send_header(name, value)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                # Keep the suite's output to the suite's assertions.
                return

        return Handler


@pytest.fixture(autouse=True)
def lab(tmp_path, monkeypatch):
    """A fresh portal application and database for every test."""
    return build_lab(tmp_path, monkeypatch, WORLD, application="portal")


@pytest.fixture
def client(lab):
    return lab.test_client()


@pytest.fixture
def stub():
    server = Stub()
    yield server
    server.close()


@pytest.fixture
def registered_endpoint(stub, lab):
    """Point the fixture customer's stored endpoint at the stub.

    The address a customer has on file is data, so a suite sets it the way the
    application would: in the database. The port is the stub's, which is why
    this cannot live in the seed file.
    """
    endpoint = stub.serve("/webhook", "fixture endpoint answered")
    with lab.app_context():
        conn = get_db()
        conn.execute(
            "INSERT OR REPLACE INTO notification_endpoints"
            " (customer_id, endpoint, updated_at) VALUES (?, ?, ?)",
            (CUSTOMER_ID, endpoint, "2026-10-31T09:00:00"),
        )
        conn.commit()
    return endpoint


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

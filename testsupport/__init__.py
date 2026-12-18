"""Fixture machinery shared by the level test suites.

Every level's suites need the same thing before they can assert anything: an
application pointed at a database of its own, holding tenants, users and tickets
whose ids the tests can name. This package builds that from a description.

The description is the level's own. A level writes down its customers, its users
and its tickets as `Customer`, `User` and `Ticket` rows with explicit ids, and
`build_lab` turns them into a fresh temporary database. Nothing here knows any
level's usernames or passwords, and nothing here is worth reusing between two
levels: a suite that signed in as another level's fixture account would be
testing that account rather than its own.

Password hashes are computed once, when the `World` is built, and the same
strings are exposed back to the level and written into the database. Hashing the
same password twice produces two different strings, so a fixture that derived a
hash of its own would hand a test a value the database never held, and an
assertion against it would pass for the wrong reason.

This is a plain importable package rather than a pytest plugin. A plugin would
have to be registered through `pytest_plugins`, which modern pytest only allows
from the root directory's conftest, and the fixtures here are not the point: the
level's conftest is what names them.
"""

from dataclasses import dataclass, field

from app import create_app, create_portal_app
from app.db import create_customer, create_ticket, create_user, get_db, hash_password


@dataclass(frozen=True)
class Customer:
    """A tenant, as one row of `customers`."""

    id: int
    name: str
    created_at: str


@dataclass(frozen=True)
class User:
    """A user, as one row of `users`.

    `share_password_hash` is set by a level whose suites assert against a stored
    hash. It is off by default because most hashes exist only to be read back by
    the login route, and handing one out to a test that has no use for it would
    invite an assertion the level never meant to make.
    """

    id: int
    username: str
    password: str
    role: str
    display_name: str
    created_at: str
    customer_id: int | None = None
    share_password_hash: bool = False


@dataclass(frozen=True)
class Ticket:
    """A ticket, as one row of `tickets`."""

    id: int
    customer_id: int
    subject: str
    body: str
    status: str
    priority: str
    created_at: str


@dataclass(frozen=True)
class World:
    """One level's fixtures, ready to be inserted.

    A world is built once, at import of the level's conftest, and inserted once
    per test into an empty database. It holds no state that a test can change,
    so the same object can serve every test in the suite.
    """

    customers: tuple[Customer, ...] = ()
    users: tuple[User, ...] = ()
    tickets: tuple[Ticket, ...] = ()

    hashes: dict[str, str] = field(init=False, repr=False, compare=False)
    shared: frozenset[str] = field(init=False, repr=False, compare=False)

    def __post_init__(self):
        object.__setattr__(
            self,
            "hashes",
            {user.username: hash_password(user.password) for user in self.users},
        )
        object.__setattr__(
            self,
            "shared",
            frozenset(user.username for user in self.users if user.share_password_hash),
        )

    def password_hash(self, username: str) -> str:
        """The hash stored for `username`, as it was written to the database.

        Only users built with `share_password_hash` can be asked for. The rest
        exist so that a route has something to authenticate against, and a level
        that asserted against one of their hashes would be asserting against a
        fixture it never declared.
        """
        if username not in self.shared:
            raise KeyError(f"{username} did not ask for its password hash to be shared")
        return self.hashes[username]

    def insert(self, conn):
        """Write every row into `conn`, using the ids the level named."""
        for customer in self.customers:
            create_customer(
                conn,
                name=customer.name,
                created_at=customer.created_at,
                customer_id=customer.id,
            )

        for user in self.users:
            create_user(
                conn,
                username=user.username,
                password_hash=self.hashes[user.username],
                role=user.role,
                display_name=user.display_name,
                created_at=user.created_at,
                customer_id=user.customer_id,
                user_id=user.id,
            )

        for ticket in self.tickets:
            create_ticket(
                conn,
                customer_id=ticket.customer_id,
                subject=ticket.subject,
                body=ticket.body,
                status=ticket.status,
                priority=ticket.priority,
                created_at=ticket.created_at,
                ticket_id=ticket.id,
            )

        conn.commit()


def build_lab(tmp_path, monkeypatch, world: World, application: str = "core"):
    """A fresh application holding `world`, and nothing the player can see.

    LAB_DB_PATH is redirected at a path under `tmp_path`, which is what keeps a
    suite's fixtures out of the database the player is running the lab against.
    The variable is set through `monkeypatch` so it is undone with the test.

    `application` picks which of the two is built: `"core"` for LumenDesk, which
    is what levels 1 to 3 are played against, or `"portal"` for the internal
    estate. A level's suite builds the one its `level.json` names, because the
    suite has to talk to the same application the player does.
    """
    monkeypatch.setenv("LAB_DB_PATH", str(tmp_path / "lab-test.db"))
    built = create_portal_app() if application == "portal" else create_app()
    with built.app_context():
        world.insert(get_db())
    return built

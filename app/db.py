"""SQLite storage for LumenDesk.

The schema and the row helpers live here. Seed data does not: it belongs to the
levels, and reaches this module through `bootstrap`.
"""

import sqlite3
from pathlib import Path

from flask import g
from werkzeug.security import generate_password_hash

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS customers (
    id         INTEGER PRIMARY KEY,
    name       TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY,
    username      TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL,
    customer_id   INTEGER REFERENCES customers (id),
    display_name  TEXT NOT NULL,
    created_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tickets (
    id          INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers (id),
    subject     TEXT NOT NULL,
    body        TEXT NOT NULL,
    status      TEXT NOT NULL,
    priority    TEXT NOT NULL,
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ticket_comments (
    id         INTEGER PRIMARY KEY,
    ticket_id  INTEGER NOT NULL REFERENCES tickets (id),
    author     TEXT NOT NULL,
    body       TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def init_app(app):
    app.teardown_appcontext(close_db)


def connect(path) -> sqlite3.Connection:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = connect(config.db_path())
    return g.db


def close_db(exc=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def hash_password(password: str) -> str:
    return generate_password_hash(password)


# Row helpers. Used by seeding and by the test fixtures, so that test data is
# built the same way real data is.


def create_customer(conn, name, created_at, customer_id=None):
    conn.execute(
        "INSERT INTO customers (id, name, created_at) VALUES (?, ?, ?)",
        (customer_id, name, created_at),
    )


def create_user(
    conn,
    username,
    password_hash,
    role,
    display_name,
    created_at,
    customer_id=None,
    user_id=None,
):
    conn.execute(
        "INSERT INTO users"
        " (id, username, password_hash, role, customer_id, display_name, created_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        (user_id, username, password_hash, role, customer_id, display_name, created_at),
    )


def create_ticket(conn, customer_id, subject, body, status, priority, created_at, ticket_id=None):
    conn.execute(
        "INSERT INTO tickets"
        " (id, customer_id, subject, body, status, priority, created_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        (ticket_id, customer_id, subject, body, status, priority, created_at),
    )


def create_comment(conn, ticket_id, author, body, created_at, comment_id=None):
    conn.execute(
        "INSERT INTO ticket_comments (id, ticket_id, author, body, created_at)"
        " VALUES (?, ?, ?, ?, ?)",
        (comment_id, ticket_id, author, body, created_at),
    )


def is_populated(conn) -> bool:
    table = conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'users'"
    ).fetchone()
    if table is None:
        return False
    return conn.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"] > 0


def apply_seed(conn, seed):
    """Insert one level's seed data.

    Seed files carry password hashes, never plaintext passwords, so that the lab
    repository does not hand out a credential the player is meant to find
    through OSINT.
    """
    for row in seed.get("customers", []):
        create_customer(
            conn,
            name=row["name"],
            created_at=row["created_at"],
            customer_id=row.get("id"),
        )

    for row in seed.get("users", []):
        create_user(
            conn,
            username=row["username"],
            password_hash=row["password_hash"],
            role=row["role"],
            display_name=row["display_name"],
            created_at=row["created_at"],
            customer_id=row.get("customer_id"),
            user_id=row.get("id"),
        )

    for row in seed.get("tickets", []):
        create_ticket(
            conn,
            customer_id=row["customer_id"],
            subject=row["subject"],
            body=row["body"],
            status=row["status"],
            priority=row["priority"],
            created_at=row["created_at"],
            ticket_id=row.get("id"),
        )

    for row in seed.get("comments", []):
        create_comment(
            conn,
            ticket_id=row["ticket_id"],
            author=row["author"],
            body=row["body"],
            created_at=row["created_at"],
            comment_id=row.get("id"),
        )


def bootstrap(seeds):
    """Create the schema and load seed data, if the database is still empty.

    Returns True when it built the database, False when it left an existing one
    alone.
    """
    conn = get_db()
    if is_populated(conn):
        return False

    conn.executescript(SCHEMA)
    for seed in seeds:
        apply_seed(conn, seed)
    conn.commit()
    return True

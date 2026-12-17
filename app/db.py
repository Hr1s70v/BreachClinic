"""SQLite storage for LumenDesk.

The core schema and the row helpers live here. Seed data does not: it belongs to
the levels, and reaches this module through `bootstrap`, along with any tables a
level declares of its own. The core's four tables are core-owned — a level adds
to them, it does not alter them.
"""

import re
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

    The four friendly keys cover the core's tables, which is all most levels
    need. A level that owns a table of its own seeds it through `rows`, keyed by
    table name, with the seed file's own column names — see `insert_rows`.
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

    for table, rows in seed.get("rows", {}).items():
        insert_rows(conn, table, rows)


# A table or column name goes into the statement as text, since SQLite has no
# placeholder for an identifier. Names come from a level's own seed file rather
# than from a request, so this is not an injection route — but a lab that teaches
# where untrusted text may go should not paste unchecked text into SQL anywhere,
# including here.
IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def insert_rows(conn, table, rows):
    """Insert rows into a table the core helpers do not know about.

    The seed file names the columns, so a level can seed a table it declared in
    its own `schema.sql` without the core learning what that table is. Values are
    bound; only the names are pasted in, and only after being checked.
    """
    if not IDENTIFIER.match(table):
        raise ValueError(f"seed names a table that is not an identifier: {table!r}")

    for row in rows:
        columns = list(row)
        for column in columns:
            if not IDENTIFIER.match(column):
                raise ValueError(
                    f"seed for {table} names a column that is not an identifier: {column!r}"
                )
        conn.execute(
            f"INSERT INTO {table} ({', '.join(columns)})"
            f" VALUES ({', '.join('?' for _ in columns)})",
            tuple(row[column] for column in columns),
        )


def apply_schema(conn, path):
    """Run a level's own schema file, after the core schema.

    A level that needs a table of its own declares it beside its routes rather
    than editing this module, which is what keeps a level removable: delete the
    directory and the table it would have created is never created. See
    CONTRACT.md §7 and docs/design/levels.md.
    """
    conn.executescript(Path(path).read_text(encoding="utf-8"))


def bootstrap(contributions):
    """Create the schema and load seed data, if the database is still empty.

    Each contribution is one level's share of the database:

        {"schema": Path | None, "seed": dict | None}

    Tables go in first, every level's, then the rows. Two passes rather than one
    so that a level's rows may reference a table another level declared — the
    core's tables and the levels' tables all exist before anything is inserted.

    Returns True when it built the database, False when it left an existing one
    alone.
    """
    conn = get_db()
    if is_populated(conn):
        return False

    conn.executescript(SCHEMA)

    for contribution in contributions:
        schema = contribution.get("schema")
        if schema:
            apply_schema(conn, schema)

    for contribution in contributions:
        seed = contribution.get("seed")
        if seed:
            apply_seed(conn, seed)

    conn.commit()
    return True

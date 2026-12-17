"""Ticket search for LumenDesk.

Owned by level 3. The application registers these routes only while this level
is enabled, which is what lets the level be removed without leaving a corrected
query builder behind. See docs/design/levels.md.

Search is the newest part of the ticket interface and the only part of it that
assembles its query by hand. It reuses the accounts and the tickets Level 1
already seeded, and so declares no seed data of its own.

The blueprint carries its own template folder: the templates under `app/` belong
to the application core, and a level that ships a screen should ship the markup
for it too, so that removing the level removes the screen.
"""

from pathlib import Path

from flask import Blueprint, render_template, request

from app.auth import current_user, login_required
from app.db import get_db
from app import nav

# Spelled absolutely on purpose. The core loads a level's module from its file
# path rather than by importing it, so a blueprint built here cannot rely on
# resolving its template folder against the working directory the way one
# written inside `app/` would.
TEMPLATE_DIR = Path(__file__).resolve().parent / "templates"

bp = Blueprint("level03_search", __name__, template_folder=str(TEMPLATE_DIR))

# The statuses the dropdown offers, and the only ones the query accepts.
STATUSES = ("open", "pending", "closed")

SEARCH_FIELDS = (
    "t.id, t.customer_id, t.subject, t.status, t.priority, t.created_at,"
    " c.name AS customer_name"
)

SEARCH_FROM = " FROM tickets t JOIN customers c ON c.id = t.customer_id"


def build_search(user, term, status):
    """The query behind the search, for one caller.

    A customer is scoped to their own tickets, the same way the ticket list
    scopes them; an agent sees everything.

    The conditions are collected in the order the form asks for them: the free
    text box first, then the status dropdown, which was added a release later.
    """
    conditions, parameters = [], []

    if user["role"] != "agent":
        conditions.append("t.customer_id = ?")
        parameters.append(user["customer_id"])

    if term:
        conditions.append(f"(t.subject LIKE '%{term}%' OR t.body LIKE '%{term}%')")

    if status:
        conditions.append("t.status = ?")
        parameters.append(status)

    where = f" WHERE {' AND '.join(conditions)}" if conditions else ""

    # Assembled as a single line, as it always has been: this is the statement
    # that reaches the driver.
    sql = f"SELECT {SEARCH_FIELDS}{SEARCH_FROM}{where} ORDER BY t.created_at DESC"
    return sql, parameters


def search_tickets(term, status):
    """Run the search for the signed in user and return the matching rows."""
    user = current_user()
    sql, parameters = build_search(user, term, status)
    return user, get_db().execute(sql, parameters).fetchall()


@bp.route("/tickets/search", methods=["GET"])
@login_required
def search():
    term = request.args.get("q", "").strip()
    status = request.args.get("status", "").strip()
    if status not in STATUSES:
        status = ""

    user, tickets = search_tickets(term, status)

    return render_template(
        "search.html",
        user=user,
        tickets=tickets,
        term=term,
        status=status,
        statuses=STATUSES,
    )


def register(app):
    app.register_blueprint(bp)
    # The way in to this screen, from the ticket list. Registered rather than
    # written into the core template, so that disabling the level removes the
    # link along with the screen it points at.
    nav.add(app, "Search", "/tickets/search")

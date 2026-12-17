"""Ticket browsing.

Part of the LumenDesk core: signing in and seeing your own queue.

The page that renders a single ticket belongs to a level, not to the core. The
list below links to it by URL rather than by endpoint name, so that the core
never depends on a level being present.
"""

from flask import Blueprint, redirect, render_template, url_for

from .auth import current_user, login_required
from .db import get_db

bp = Blueprint("tickets", __name__)

LIST_QUERY = """
SELECT t.*, c.name AS customer_name
FROM tickets t
JOIN customers c ON c.id = t.customer_id
"""


@bp.route("/")
def index():
    return redirect(url_for("tickets.list_tickets"))


@bp.route("/tickets")
@login_required
def list_tickets():
    user = current_user()
    db = get_db()

    if user["role"] == "agent":
        tickets = db.execute(
            LIST_QUERY + " ORDER BY t.created_at DESC"
        ).fetchall()
    else:
        tickets = db.execute(
            LIST_QUERY + " WHERE t.customer_id = ? ORDER BY t.created_at DESC",
            (user["customer_id"],),
        ).fetchall()

    return render_template("tickets.html", tickets=tickets, user=user)

"""Single ticket view for LumenDesk.

Owned by level 1. The application registers these routes only while this level
is enabled, which is what lets the level be removed without leaving a corrected
version of the handler behind. See docs/design/levels.md.
"""

from flask import abort, render_template

from app.auth import login_required
from app.db import get_db

TICKET_QUERY = """
SELECT t.*, c.name AS customer_name
FROM tickets t
JOIN customers c ON c.id = t.customer_id
WHERE t.id = ?
"""

COMMENTS_QUERY = """
SELECT * FROM ticket_comments
WHERE ticket_id = ?
ORDER BY created_at
"""


def ticket_detail(ticket_id):
    db = get_db()

    ticket = db.execute(TICKET_QUERY, (ticket_id,)).fetchone()
    if ticket is None:
        abort(404)

    comments = db.execute(COMMENTS_QUERY, (ticket_id,)).fetchall()

    return render_template("ticket_detail.html", ticket=ticket, comments=comments)


def register(app):
    app.add_url_rule(
        "/tickets/<int:ticket_id>",
        endpoint="level01_ticket_detail",
        view_func=login_required(ticket_detail),
        methods=["GET"],
    )

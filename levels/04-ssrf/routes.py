"""The integration tester, on LumenPortal.

Owned by level 4. This is the first screen in the assessment that does not live
on LumenDesk: it attaches to the internal estate, which the player reaches
through the gateway rather than through the product. See
`docs/design/internal-estate.md` in the workspace.

The tool exists because support cannot debug a customer's webhook by hand. A
customer reports that events stopped arriving, and the first question is whether
the address they configured answers at all. The tester answers it from the
estate's side of the connection, which is the only side that can answer it — and
which is also the whole of the problem, because the estate's side of the
connection is not the caller's.

Two screens, and the second one is not decoration. The tester keeps a record of
what it checked and what came back, so that two agents working the same customer
do not duplicate each other's work. That record is rendered to whoever opens it.

The blueprint carries its own template folder, as level 3's does: the templates
under `app/` belong to the application core, and a level that ships a screen
ships the markup for it too.
"""

import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

from flask import Blueprint, render_template, request

from app import nav, portal
from app.auth import current_user
from app.db import get_db

# Spelled absolutely, as level 3's is: the core loads a level's module from its
# file path, so a blueprint built here cannot resolve its template folder
# against the working directory the way one written inside `app/` would.
TEMPLATE_DIR = Path(__file__).resolve().parent / "templates"

bp = Blueprint("level04_ssrf", __name__, template_folder=str(TEMPLATE_DIR))

# What the form accepts, and how long the estate is willing to wait for a
# customer's endpoint to answer.
SCHEMES = ("http://", "https://")
TIMEOUT = 5
BODY_PREVIEW = 2048


def endpoints():
    """Every customer, with the endpoint the estate holds for them.

    The left join is deliberate: a customer who has not configured an endpoint
    yet still appears, so that support can see who is missing one.
    """
    return get_db().execute(
        "SELECT c.id AS customer_id, c.name AS customer_name, e.endpoint"
        " FROM customers c"
        " LEFT JOIN notification_endpoints e ON e.customer_id = c.id"
        " ORDER BY c.name"
    ).fetchall()


def stored_endpoint(customer_id):
    """The address the estate has on file for one customer, or None."""
    if customer_id is None:
        return None
    row = get_db().execute(
        "SELECT endpoint FROM notification_endpoints WHERE customer_id = ?",
        (customer_id,),
    ).fetchone()
    return row["endpoint"] if row is not None else None


def check(url):
    """Fetch `url` and describe what came back, as (outcome, detail).

    Three outcomes, and the difference between the last two matters to the
    screen: `refused` means the estate would not make the request at all,
    `unreachable` means it made it and nothing answered.

    The request is made with the standard library and with no opinion about
    where it goes. Whatever the caller put in the box is the address the estate
    connects to, from the estate's network position, with the estate's
    credentials and the estate's view of what is reachable.
    """
    if not url.lower().startswith(SCHEMES):
        return "refused", "the address has to start with http:// or https://"

    try:
        with urllib.request.urlopen(url, timeout=TIMEOUT) as response:
            body = response.read(BODY_PREVIEW).decode("utf-8", "replace")
            return "reachable", f"{response.status} {response.reason}\n{body}"
    except urllib.error.HTTPError as error:
        # An answer, even an unhappy one: the endpoint is alive, which is the
        # question the tool was asked.
        return "reachable", f"{error.code} {error.reason}"
    except Exception as error:  # noqa: BLE001 - the outcome is the point
        return "unreachable", str(error)


def record(customer_id, endpoint, outcome, detail):
    """Write one check into the record, and return the row it wrote."""
    user = current_user()
    checked_at = datetime.now().isoformat(timespec="seconds")
    conn = get_db()
    conn.execute(
        "INSERT INTO integration_checks"
        " (customer_id, endpoint, outcome, detail, checked_by, checked_at)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (
            customer_id,
            endpoint,
            outcome,
            detail,
            user["id"] if user is not None else None,
            checked_at,
        ),
    )
    conn.commit()
    return checked_at


@bp.route("/tools/integration", methods=["GET", "POST"])
def integration():
    """The tester: pick a customer, check their endpoint, see what came back.

    Picking a customer fills the address in from the one on file, and leaving
    the box empty uses the same value server side — the two paths are meant to
    agree, and they do, because the form posts the address it was shown.
    """
    customers = endpoints()
    result = None

    if request.method == "POST":
        customer_id = request.form.get("customer_id", type=int)
        url = request.form.get("url", "").strip() or (stored_endpoint(customer_id) or "")

        if customer_id is None:
            result = {
                "url": "",
                "outcome": "refused",
                "detail": "pick a customer: the record is kept against one",
            }
        elif not url:
            result = {
                "url": "",
                "outcome": "refused",
                "detail": "no address to check: pick a customer, or type one in",
            }
        else:
            outcome, detail = check(url)
            record(customer_id, url, outcome, detail)
            result = {"url": url, "outcome": outcome, "detail": detail}

    return render_template(
        "integration.html",
        customers=customers,
        result=result,
    )


@bp.get("/tools/integration/log")
def integration_log():
    """Everything the tester has checked, newest first.

    Support asked for this and support was right to: an agent about to spend ten
    minutes on a customer's webhook would very much like to know that a
    colleague checked the same address an hour ago and it answered fine.

    The query selects every row. It is not filtered by the reader, and there is
    no reader to filter it by: the estate has no sign-in of its own, so the
    screen answers the only question it was built to answer, which is what has
    been checked.
    """
    checks = get_db().execute(
        "SELECT k.id, k.endpoint, k.outcome, k.detail, k.checked_at,"
        " c.name AS customer_name, u.display_name AS checked_by_name"
        " FROM integration_checks k"
        " JOIN customers c ON c.id = k.customer_id"
        " LEFT JOIN users u ON u.id = k.checked_by"
        " ORDER BY k.checked_at DESC, k.id DESC"
    ).fetchall()

    return render_template("integration_log.html", checks=checks)


def register(app):
    app.register_blueprint(bp)
    # The way in to the tester, from the estate's front door. Registered rather
    # than written into the core template, so that disabling the level removes
    # the link along with the screen it points at.
    nav.add(app, "Integration tester", "/tools/integration")
    # And the estate's own index, which lists its services by what they are for.
    portal.add_service(
        app,
        "integration-tester",
        "Checks whether a customer's notification endpoint answers.",
        "/tools/integration",
    )

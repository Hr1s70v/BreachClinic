"""The internal estate: LumenSoft's staff portal.

Levels 1 to 3 are played against LumenDesk, the product the company sells. This
is the other half of the company: the systems it runs for itself, which the
assessment reaches in level 4 and stays inside for the rest of the block. See
`docs/design/internal-estate.md` in the workspace.

Two kinds of route live here, and the difference between them is the point.

The **portal** is what the gateway forwards. It is the frame the estate's tools
are reached through.

The **internal API**, under `/internal/`, is what the estate's own services call
each other on. The gateway refuses it, so a browser cannot open it — and the
application can, because from inside the container it is a loopback address and
no proxy is involved. That gap is level 4. It is also how a real internal API is
kept internal: not by a secret, by not being routed.

The core names no level's screen here either. The home page renders the links
levels registered through `app/nav.py`, and the internal index renders the
services levels registered through `add_service`, so a disabled level leaves no
link and no entry behind.
"""

from flask import Blueprint, current_app, jsonify, render_template

bp = Blueprint("portal", __name__)

SERVICES = "portal_services"

# What the estate runs whatever the levels do. A level adds its own services on
# top; these are the ones the portal itself is made of, and they are described
# the way an internal index describes them — by what they are for, not by what
# they are.
CORE_SERVICES = [
    {
        "name": "portal",
        "description": "Staff portal. The estate's front door and the tools below.",
        "path": "/",
    },
    {
        "name": "gateway",
        "description": "Reverse proxy. Routes the portal, refuses everything else.",
        "path": "/internal/gateway",
    },
]


def init_app(app):
    """Give the application somewhere to keep the estate's service index."""
    app.extensions.setdefault(SERVICES, [])


def add_service(app, name, description, path):
    """Register one service in the internal index. Called by a level.

    A level's tooling is a service of the estate like any other, so it is listed
    the same way. The level writes its own description: the core does not know
    what the tool is, and a core that had to be edited for each new one would be
    the coupling CONTRACT.md §7 forbids.
    """
    # Appended to the level's own list rather than to `services(app)`, which
    # concatenates and so returns a copy: a level's entry would go into the copy
    # and be gone by the time anything rendered the index.
    app.extensions.setdefault(SERVICES, []).append(
        {"name": name, "description": description, "path": path}
    )


def services(app):
    """Every service the estate runs, the core's first."""
    return CORE_SERVICES + app.extensions.setdefault(SERVICES, [])


def _app():
    """The application this blueprint is registered on.

    A blueprint carries no reference to its app, and the estate's index is
    per-application state. It is read from the current request rather than kept
    in a module global, which would be shared between the two applications and
    between the test suites.
    """
    return current_app._get_current_object()


@bp.get("/")
def home():
    """The estate's front door: what it runs, and the tools registered on it.

    There is no sign-in, and that is the estate's design rather than an omission.
    LumenPortal was built on the assumption that the network is the door: it is
    not published, it is not advertised, and anything that reaches it must
    already be inside. Level 4 is what makes that assumption false, and the
    findings document is where the argument about it lives.
    """
    return render_template("portal/home.html", services=services(_app()))


# ---------------------------------------------------------------- internal API
#
# Everything below is what the estate's own services call each other on. None of
# it asks who is calling, and that is not an oversight: the estate's position is
# that these paths are unreachable from outside, so anything that reaches them
# must already be a service. The gateway is what makes that true from a browser,
# and level 4 is what makes it false from the application.


@bp.get("/internal/services")
def internal_services():
    """The internal index.

    This is the endpoint level 4 reaches, and the reason it is worth reaching: it
    is the estate describing itself, to a caller it assumes is another service.
    """
    return jsonify({"services": services(_app())})


@bp.get("/internal/gateway")
def internal_gateway():
    """What the gateway is configured to do, for the services behind it.

    An internal endpoint that exists so the estate can be asked a question about
    itself. It reports the routing rules rather than the proxy's own state,
    because the proxy is a stock image and holds no project code.
    """
    return jsonify(
        {
            "proxy": "nginx",
            "published": ["/"],
            "refused": ["/internal/"],
            "note": "internal callers use the loopback address, not the gateway",
        }
    )

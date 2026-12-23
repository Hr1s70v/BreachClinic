"""The diagnostics console, on LumenPortal.

Owned by level 5. Level 4 reached the estate; this is the first level played
entirely inside it. See `docs/design/internal-estate.md` in the workspace.

An estate that runs itself has to be able to ask itself whether it is up. Before
this console, the answer came out of a terminal: somebody who could reach the
estate network ran a probe at a host and read what came back. The console is
that habit with a screen on it — an operator picks one of the estate's hosts, or
types one in, the portal runs the probe, and the output is shown on the page.

The tool does what the terminal did, and that is where its problem is. It is not
the probe. It is that the console hands the operator a shell.

The blueprint carries its own template folder, as levels 3 and 4 do: the
templates under `app/` belong to the core, and a level that ships a screen ships
the markup for it too.
"""

import subprocess
from pathlib import Path

from flask import Blueprint, render_template, request

from app import nav, portal

# Spelled absolutely, as levels 3 and 4 spell it: the core loads a level's module
# from its file path, so a blueprint built here cannot resolve its template
# folder against the working directory the way one written inside `app/` would.
TEMPLATE_DIR = Path(__file__).resolve().parent / "templates"

bp = Blueprint("level05_cmdi", __name__, template_folder=str(TEMPLATE_DIR))

# The two hosts the estate's own services answer to. These are the names
# `docker-compose.yml` gives those services and the names the gateway migration
# guide prints, which is what makes them the names a console inside the estate
# would probe. See the Level 5 sync rule in `docs/design/osint-map.md`: this is
# one fact stored in several places, and the places move together.
ESTATE_HOSTS = ("gateway", "lumenportal")

# The estate's reachability probe, as the console runs it. The image installs
# `ping` for this; see the Dockerfile.
PROBE = "ping -c 1 -W 2 {host}"

# How long the console waits before it calls a host silent. The probe carries its
# own deadline and this is the backstop for a host that never answers at all, so
# that a screen cannot be used to make the portal sit and wait.
TIMEOUT = 10

# How much of the probe's output the screen shows. A probe is a handful of lines;
# anything much longer is not the probe talking.
OUTPUT_PREVIEW = 4096


def probe(host):
    """Run the estate's reachability probe against `host`.

    Returns `(outcome, output)`: what the screen shows as the verdict, and what
    the probe said, which is the part an operator actually reads — the probe's
    own lines are what tells them a name did not resolve rather than a host being
    down.

    The console is what a terminal used to be, and it runs the probe the way the
    terminal did, with the host in the line. That is deliberate and it is written
    down here because it is the whole of the level: the command is assembled and
    handed to a shell, so the string the operator typed is read as part of the
    command rather than as the name of a host to check.
    """
    command = PROBE.format(host=host)

    try:
        completed = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        return "unreachable", f"no answer within {TIMEOUT} seconds"

    output = "\n".join(
        part.strip() for part in (completed.stdout, completed.stderr) if part.strip()
    )[:OUTPUT_PREVIEW]

    outcome = "reachable" if completed.returncode == 0 else "unreachable"
    return outcome, output or "(the probe said nothing)"


@bp.route("/tools/diagnostics", methods=["GET", "POST"])
def diagnostics():
    """The console: probe one of the estate's hosts, or one typed in.

    Picking a host from the list fills the box in; the box is what gets probed
    either way, so the list is a convenience rather than a list of what is
    allowed. An operator who has an address that is not on the list is the case
    this screen was built for — a host that has just been added, or one the index
    has not caught up with yet.
    """
    host = ""
    result = None

    if request.method == "POST":
        host = request.form.get("host", "").strip()

        if not host:
            result = {
                "host": "",
                "outcome": "refused",
                "detail": "no host to check: pick one of the estate's, or type one in",
            }
        else:
            outcome, detail = probe(host)
            result = {"host": host, "outcome": outcome, "detail": detail}

    return render_template(
        "diagnostics.html",
        hosts=ESTATE_HOSTS,
        host=host,
        result=result,
    )


def register(app):
    app.register_blueprint(bp)
    # The way in, from the estate's front door. Registered rather than written
    # into the core template, so that disabling the level removes the link along
    # with the screen it points at.
    nav.add(app, "Service diagnostics", "/tools/diagnostics")
    # And the estate's own index, which is where level 4's write-up says the
    # tooling of this block is named.
    portal.add_service(
        app,
        "diagnostics",
        "Checks whether a host in the estate answers.",
        "/tools/diagnostics",
    )

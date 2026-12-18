"""Entry point for the lab applications.

Which one runs is chosen by `LAB_APP`, so the same image and the same tree serve
both without a second Dockerfile:

    LAB_APP=core     LumenDesk, the customer support platform   (default)
    LAB_APP=portal   LumenPortal, the internal estate

The reloader is on so that edits to the source tree take effect without
restarting the container. The interactive debugger is deliberately off: a
Werkzeug console would hand out remote code execution and let a player skip
every level. See CONTRACT.md §9.
"""

import os

from app import create_app, create_portal_app

BUILDERS = {
    "core": create_app,
    "portal": create_portal_app,
}

app = BUILDERS[os.environ.get("LAB_APP", "core")]()

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "8000")),
        debug=False,
        use_reloader=True,
    )

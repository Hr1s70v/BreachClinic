"""Entry point for the lab application.

The reloader is on so that edits to the source tree take effect without
restarting the container. The interactive debugger is deliberately off: a
Werkzeug console would hand out remote code execution and let a player skip
every level. See CONTRACT.md §9.
"""

from app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=False, use_reloader=True)

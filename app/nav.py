"""Navigation entries a level may add.

The ticket list is the application's front door, so a level that owns a screen
reaches it from there. The core cannot name that screen itself: a link written
into a core template points at a page that is not there once the level owning it
is disabled, and CONTRACT.md §7 says a level has to be removable without leaving
anything behind.

So the link is registered rather than written down. A level adds an entry while
it is being loaded, and the template renders whatever is registered — which also
means the front door lists exactly the doors that exist.

Only the link itself is shared. A level's own styling lives in the level's own
template: the core stylesheet describes the application's elements, and a rule
in it that only one level needs is the same coupling in a different file.
"""

ENTRIES = "level_nav_entries"


def init_app(app):
    """Give the application somewhere to keep entries, and a way to render them."""
    app.extensions.setdefault(ENTRIES, [])

    @app.context_processor
    def inject_nav():
        return {"nav_entries": entries(app)}


def add(app, label, url):
    """Register one entry. Called by a level, while it is being loaded.

    The URL is written by the level, not resolved from an endpoint name: the
    entry exists because that level's screen exists.
    """
    entries(app).append({"label": label, "url": url})


def entries(app):
    """The registered entries, in the order their levels were loaded."""
    return app.extensions.setdefault(ENTRIES, [])

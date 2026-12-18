"""BreachClinic lab application core.

Two applications are built from this package, and they share everything except
their screens.

`create_app()` is LumenDesk, the customer support platform levels 1 to 3 are
played against. `create_portal_app()` is LumenPortal, LumenSoft's internal
estate, which level 4 reaches and levels 5 and 6 stay inside.

`db.py`, `auth.py`, `nav.py`, `portal.py`, the level loader and `levelmeta.py`
are not forked. The two factories differ in which blueprints they register and
in nothing else, which is what keeps a level's contract the same on both sides
of the estate. See `docs/design/internal-estate.md` in the workspace.
"""

from flask import Flask

from . import auth, config, db, levels, levelmeta, nav, portal, tickets


def create_app():
    """LumenDesk: the product the company sells."""
    app = Flask(__name__)
    app.register_blueprint(auth.bp)
    app.register_blueprint(tickets.bp)
    return _prepare(app, levelmeta.CORE_APPLICATION)


def create_portal_app():
    """LumenPortal: the estate the company runs for itself."""
    app = Flask(__name__)
    app.register_blueprint(portal.bp)
    return _prepare(app, levelmeta.PORTAL_APPLICATION)


def _prepare(app, application):
    """Everything both applications do, in the same order.

    The database is bootstrapped by whichever application starts first, from
    every enabled level's contribution rather than from its own — see
    `levels.enabled_level_contributions`.
    """
    app.config["SECRET_KEY"] = config.ensure_secret_key()

    db.init_app(app)
    nav.init_app(app)
    portal.init_app(app)

    levels.load_levels(app, application)

    with app.app_context():
        db.bootstrap(levels.enabled_level_contributions())

    return app

"""BreachClinic lab application core."""

from flask import Flask

from . import auth, config, db, levels, nav, tickets


def create_app():
    app = Flask(__name__)
    app.config["SECRET_KEY"] = config.ensure_secret_key()

    db.init_app(app)
    nav.init_app(app)

    app.register_blueprint(auth.bp)
    app.register_blueprint(tickets.bp)

    levels.load_levels(app)

    with app.app_context():
        db.bootstrap(levels.enabled_level_contributions())

    return app

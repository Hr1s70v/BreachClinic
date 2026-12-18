"""Level discovery and loading.

A level is a directory under `levels/` holding a `level.json` and the code and
data it owns. Enabled levels attach their own routes to the application.

Discovery, the dependency chain and validation live in `app/levelmeta.py`, which
`lab` reads too, so that the application and the command line agree on what a
level is and on which levels are in play. This module is the half that needs the
application: importing a level's code and handing it the app.

The core imports nothing from a level, and a level never reaches into the core
beyond the shared storage and authentication helpers. That is what lets a level
be disabled, or deleted, without touching anything else. See
docs/design/levels.md.
"""

import importlib.util
import json
import sys

from . import config, levelmeta


def all_levels():
    """Every level on disk, enabled or not, ordered by id."""
    return levelmeta.load(config.LEVELS_DIR)


def enabled_levels():
    """Enabled levels whose whole dependency chain is enabled, in order.

    A level whose prerequisite is switched off is left out rather than
    half-loaded: its screens would attach to an application holding none of the
    data they read. CONTRACT.md §7 requires the application to start with any
    level disabled, so a broken chain is reported and skipped, never raised.
    """
    return levelmeta.loadable(all_levels())


def find_level(level_id):
    return levelmeta.find(all_levels(), level_id)


def _import_from_level(level_dir, relative_path):
    """Load a module from inside a level directory.

    The module is registered in `sys.modules` and given the level directory as
    its search path, so a level is a package rather than a single file: a level
    with a service layer can write `from .helpers import thing`, and a level whose
    routes file is imported twice gets the same module back rather than a second
    copy of it.
    """
    path = level_dir / relative_path
    module_name = "lab_level_" + level_dir.name.replace("-", "_")

    spec = importlib.util.spec_from_file_location(
        module_name,
        path,
        submodule_search_locations=[str(level_dir)],
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def load_levels(app, application=levelmeta.CORE_APPLICATION):
    """Attach the enabled levels that belong to one application.

    The chain is evaluated over every level on disk, not over the levels of one
    application: level 4 attaches to the portal and requires level 3, which
    attaches to the core, and a chain that could only be satisfied inside a
    single application would call that level stranded.
    """
    levels = all_levels()

    for meta, missing in levelmeta.stranded(levels):
        app.logger.warning(
            "leaving out %s: it needs level %s, which is disabled",
            levelmeta.label(meta),
            ", ".join(str(level_id) for level_id in missing),
        )

    for meta in levelmeta.for_application(levelmeta.loadable(levels), application):
        module = _import_from_level(meta["_dir"], meta["routes"])
        module.register(app)

        # A level declares the blueprint it registers so that two levels claiming
        # the same name can be caught without importing either of them. This is
        # the half of that check that needs the import: a declaration that does
        # not match what the level actually did.
        declared = meta.get("blueprint")
        if declared and declared not in app.blueprints:
            app.logger.warning(
                "%s declares the blueprint %r, but registering it added no such blueprint",
                levelmeta.label(meta),
                declared,
            )


def _level_file(meta, name):
    """A file a level names, if it names one and it is there.

    A level that adds nothing of a kind either omits the field or sets it to
    null; both mean the same thing.
    """
    if not name:
        return None
    path = meta["_dir"] / name
    return path if path.is_file() else None


def enabled_level_contributions():
    """Each enabled level's share of the database, in level order.

    A level contributes its own tables and its own rows. The core's four tables
    stay core-owned: a level adds rows to them through the friendly keys in
    `db.apply_seed`, and a level that needs a table of its own declares it in a
    `schema.sql` beside its routes. Either way the table arrives with the level
    and leaves with it. See docs/design/levels.md.

    Every enabled level contributes, whichever application it attaches to. The
    two applications share one database, and the database is built once — by
    whichever of them starts first. A contribution list filtered by application
    would leave the other application's tables uncreated, and the failure would
    depend on the order the two containers happened to come up in.
    """
    contributions = []
    for meta in enabled_levels():
        seed_path = _level_file(meta, meta.get("seed"))
        seed = None
        if seed_path is not None:
            with seed_path.open(encoding="utf-8") as handle:
                seed = json.load(handle)
        contributions.append({
            "schema": _level_file(meta, meta.get("schema")),
            "seed": seed,
        })
    return contributions

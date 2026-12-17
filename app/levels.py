"""Level discovery and loading.

A level is a directory under `levels/` holding a `level.json` and the code and
data it owns. Enabled levels attach their own routes to the application.

The core imports nothing from a level, and a level never reaches into the core
beyond the shared storage and authentication helpers. That is what lets a level
be disabled, or deleted, without touching anything else. See
docs/design/levels.md.
"""

import importlib.util
import json

from . import config


def level_dirs():
    if not config.LEVELS_DIR.is_dir():
        return []
    return sorted(p for p in config.LEVELS_DIR.iterdir() if p.is_dir())


def load_meta(level_dir):
    meta_path = level_dir / "level.json"
    if not meta_path.is_file():
        return None
    with meta_path.open(encoding="utf-8") as handle:
        return json.load(handle)


def all_levels():
    """Every level on disk, enabled or not, ordered by id."""
    found = []
    for level_dir in level_dirs():
        meta = load_meta(level_dir)
        if meta is None:
            continue
        meta["_dir"] = level_dir
        found.append(meta)
    return sorted(found, key=lambda meta: meta["id"])


def enabled_levels():
    return [meta for meta in all_levels() if meta.get("enabled")]


def find_level(level_id):
    for meta in all_levels():
        if meta["id"] == level_id:
            return meta
    return None


def _import_from_level(level_dir, relative_path):
    """Load a module from inside a level directory."""
    path = level_dir / relative_path
    module_name = "lab_level_" + level_dir.name.replace("-", "_")
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_levels(app):
    """Attach every enabled level's routes to the application."""
    for meta in enabled_levels():
        module = _import_from_level(meta["_dir"], meta["routes"])
        module.register(app)


def enabled_level_seeds():
    """Seed data contributed by the enabled levels, in level order.

    A level that adds no data of its own either omits the field or sets it to
    null; both mean the same thing.
    """
    seeds = []
    for meta in enabled_levels():
        seed_name = meta.get("seed")
        if not seed_name:
            continue
        seed_path = meta["_dir"] / seed_name
        if seed_path.is_file():
            with seed_path.open(encoding="utf-8") as handle:
                seeds.append(json.load(handle))
    return seeds

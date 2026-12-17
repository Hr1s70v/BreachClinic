"""The level framework, exercised by a level that does not ship.

This is not a level's suite. It is the check that the machinery a level depends
on still works when nobody is adding one: a level directory is built here, in a
temporary place, and driven through the same path a real level takes — validated,
imported as a package, given its own table and its own rows, and asked to answer
a request. Then it is thrown away.

It exists because every other suite in this repository tests a level, and a level
that was written before a framework change keeps passing whether or not the
change broke the framework for the next one. Nothing else would notice.

The level's own suites are deliberately not run here: the three shipped levels'
suites already run in the same CI job, on both supported Pythons, and they are
the real exercise of `testsupport`. What is unique to this file is the framework
underneath them, which the shipped levels happen not to touch: a level-owned
table, a seed written through the generic `rows` key, a sibling module, and a
declared blueprint.
"""

import json
import sys
from pathlib import Path

from app import config, levelmeta
from testsupport import World, build_lab

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

LEVEL_DIR_NAME = "90-scaffold"

ROUTES = '''
"""Routes of a throwaway level."""

from flask import Blueprint, jsonify

from app.db import get_db

from .helpers import count_notes

bp = Blueprint("level90_scaffold", __name__)


def register(app):
    app.register_blueprint(bp)


@bp.route("/scaffold/notes")
def notes():
    return jsonify({"count": count_notes(get_db())})
'''

HELPERS = '''
"""A sibling module, reached by a relative import."""


def count_notes(conn):
    return conn.execute("SELECT COUNT(*) AS n FROM scaffold_notes").fetchone()["n"]
'''

SCHEMA = """
CREATE TABLE IF NOT EXISTS scaffold_notes (
    id   INTEGER PRIMARY KEY,
    body TEXT NOT NULL
);
"""

SEED = {"rows": {"scaffold_notes": [{"id": 1, "body": "seeded through the rows key"}]}}


def level_metadata():
    return {
        "id": 90,
        "slug": "scaffold",
        "name": "Scaffold check",
        "vulnerability": "none",
        "enabled": True,
        "requires": None,
        "routes": "routes.py",
        "blueprint": "level90_scaffold",
        "schema": "schema.sql",
        "seed": "seed.json",
        "story": "story.md",
        "findings": "findings.md",
        "tests": {
            "exploit": "tests/test_exploit.py",
            "regression": "tests/test_regression.py",
        },
    }


def build_level(root):
    """Write a complete level into `root`, and return the directory it is in."""
    level_dir = root / LEVEL_DIR_NAME
    (level_dir / "tests").mkdir(parents=True)

    (level_dir / "level.json").write_text(
        json.dumps(level_metadata(), indent=2) + "\n", encoding="utf-8"
    )
    (level_dir / "routes.py").write_text(ROUTES, encoding="utf-8")
    (level_dir / "helpers.py").write_text(HELPERS, encoding="utf-8")
    (level_dir / "schema.sql").write_text(SCHEMA, encoding="utf-8")
    (level_dir / "seed.json").write_text(json.dumps(SEED, indent=2) + "\n", encoding="utf-8")
    (level_dir / "story.md").write_text("# Scaffold check\n\nA throwaway brief.\n", encoding="utf-8")
    (level_dir / "findings.md").write_text("# Scaffold check\n\nA throwaway write up.\n", encoding="utf-8")
    (level_dir / "tests" / "test_exploit.py").write_text("def test_placeholder():\n    pass\n", encoding="utf-8")
    (level_dir / "tests" / "test_regression.py").write_text("def test_placeholder():\n    pass\n", encoding="utf-8")

    return level_dir


def test_a_new_level_validates(tmp_path):
    """A level written the documented way satisfies the contract."""
    levels_dir = tmp_path / "levels"
    build_level(levels_dir)

    assert levelmeta.validate(levels_dir) == []


def test_validation_notices_a_broken_level(tmp_path):
    """The validator reads the level, rather than approving the shape of it."""
    levels_dir = tmp_path / "levels"
    level_dir = build_level(levels_dir)

    metadata = level_metadata()
    metadata["tests"]["exploit"] = "tests/test_not_here.py"
    (level_dir / "level.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")

    problems = levelmeta.validate(levels_dir)

    assert len(problems) == 1
    assert "tests.exploit" in problems[0]
    assert LEVEL_DIR_NAME in problems[0]


def test_a_new_level_loads_and_answers(tmp_path, monkeypatch):
    """A level's table, its rows and its sibling module all arrive with it."""
    levels_dir = tmp_path / "levels"
    build_level(levels_dir)
    monkeypatch.setattr(config, "LEVELS_DIR", levels_dir)

    application = build_lab(tmp_path, monkeypatch, World())

    assert "level90_scaffold" in application.blueprints

    response = application.test_client().get("/scaffold/notes")

    assert response.status_code == 200
    # The count comes from the level's own table, seeded through `rows`, read by
    # a function in a sibling module reached with a relative import.
    assert response.get_json() == {"count": 1}

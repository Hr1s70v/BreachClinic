"""Level metadata, read without an application behind it.

Discovery and validation of `levels/*/level.json` live here, so that there is one
answer to "what does a level look like". The application reads this to decide
which levels to attach; `lab` reads it to report progress and to diagnose a level
that is malformed. Two readers, one definition, no drift.

Nothing here imports Flask, and nothing here imports `app.config`. `lab` loads
this module by file path — the same way the level loader loads a level's routes —
so that `./lab status` runs with no virtualenv and no application behind it. That
is why LEVELS_DIR is derived from this file's own location rather than from
`app/config.py`, which would drag the application in.

The contract enforced here is written down in docs/design/levels.md.
"""

import json
import re
from pathlib import Path

LEVELS_DIR = Path(__file__).resolve().parent.parent / "levels"

# A level directory is named for its number and its slug: 03-sqli.
DIRECTORY_PATTERN = re.compile(r"^(\d{2})-(.+)$")
SLUG_PATTERN = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")

# Files a level names, and whether the contract requires them.
REQUIRED_FILES = ("routes", "story", "findings")
REQUIRED_TEST_SUITES = ("exploit", "regression")
OPTIONAL_FILES = ("seed", "schema")

# Which application a level attaches to. `core` is LumenDesk, the product the
# company sells; `portal` is LumenPortal, the internal estate levels 4 to 6 are
# played against. A level that names neither gets `core`, which is what every
# level written before the estate existed does.
CORE_APPLICATION = "core"
PORTAL_APPLICATION = "portal"
APPLICATIONS = (CORE_APPLICATION, PORTAL_APPLICATION)


# ------------------------------------------------------------------- discovery


def level_dirs(levels_dir=LEVELS_DIR):
    """Every directory under `levels/`, in name order."""
    if not levels_dir.is_dir():
        return []
    return sorted(path for path in levels_dir.iterdir() if path.is_dir())


def read_meta(level_dir):
    """A level's `level.json` as a dict, or None when it cannot be read."""
    path = level_dir / "level.json"
    if not path.is_file():
        return None
    try:
        meta = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None
    if not isinstance(meta, dict):
        return None
    return meta


def load(levels_dir=LEVELS_DIR):
    """Every level on disk with readable metadata, ordered by id.

    A directory that holds no readable `level.json` is left out rather than
    guessed at; `validate` is what reports it.
    """
    found = []
    for directory in level_dirs(levels_dir):
        meta = read_meta(directory)
        if meta is None:
            continue
        meta["_dir"] = directory
        found.append(meta)
    return sorted(found, key=lambda meta: meta.get("id") or 0)


def enabled(levels):
    """The levels whose flag is set. Says nothing about their prerequisites."""
    return [meta for meta in levels if meta.get("enabled")]


def find(levels, level_id):
    for meta in levels:
        if meta.get("id") == level_id:
            return meta
    return None


def by_id(levels):
    """Levels keyed by number. The first of a duplicated number wins.

    Duplicates are a problem `validate` reports, but they must not make the
    answer to "what is level 1" depend on dictionary insertion order.
    """
    index = {}
    for meta in levels:
        if isinstance(meta.get("id"), int):
            index.setdefault(meta["id"], meta)
    return index


def label(meta):
    """How a level is named in output: its directory, which is its identity.

    `01-idor` rather than `1. IDOR`, because the directory name is what the
    player types, what the documents point at, and what appears in a git diff.
    """
    return meta["_dir"].name


def application(meta):
    """Which application a level attaches to. Defaults to the core one."""
    value = meta.get("app")
    return value if isinstance(value, str) and value else CORE_APPLICATION


def for_application(levels, name):
    """The levels that attach to one application, in order.

    A level is loaded by the application it names and by no other. The two
    applications share the core, but not their screens: a level that registered
    its routes on both would be reachable at an address its brief does not
    mention, which is a puzzle rather than a level.
    """
    return [meta for meta in levels if application(meta) == name]


# ------------------------------------------------------------------- the chain


def prerequisite_ids(meta, index):
    """The ids a level needs before it, oldest first, excluding itself.

    A chain is walked rather than copied down, so a level that names a
    prerequisite which itself names one gets both, in order. A cycle is broken
    rather than followed for ever, which keeps a mistyped `requires` from
    hanging `lab status`.
    """
    ids, seen = [], set()
    requires = meta.get("requires")

    while isinstance(requires, int) and requires not in seen:
        seen.add(requires)
        ids.append(requires)
        parent = index.get(requires)
        requires = parent.get("requires") if parent else None

    return list(reversed(ids))


def unmet(meta, index, completed):
    """Prerequisites of a level that the player has not finished, oldest first."""
    return [level_id for level_id in prerequisite_ids(meta, index) if level_id not in completed]


def loadable(levels):
    """Enabled levels whose whole chain is also enabled, in order.

    A level whose prerequisite is switched off would attach a screen to an
    application holding none of the data that screen depends on — a search box
    over an empty database is not a level, it is a dead end. So it is left out
    and reported, rather than half-loaded. See `stranded`.
    """
    index = by_id(levels)
    live = {meta["id"] for meta in enabled(levels)}
    return [
        meta
        for meta in enabled(levels)
        if all(level_id in live for level_id in prerequisite_ids(meta, index))
    ]


def stranded(levels):
    """Enabled levels left out of the application, and why.

    Each entry is (level, missing ids): the ids in its chain that are not
    enabled. Disabling a level is a supported thing to do, so this is a
    reportable condition rather than an error — but it is never silent, because
    a level that quietly stops existing is a level nobody can finish.
    """
    index = by_id(levels)
    live = {meta["id"] for meta in enabled(levels)}
    stuck = []
    for meta in enabled(levels):
        missing = [level_id for level_id in prerequisite_ids(meta, index) if level_id not in live]
        if missing:
            stuck.append((meta, missing))
    return stuck


# ---------------------------------------------------------------- validation


def validate(levels_dir=LEVELS_DIR):
    """Every problem found on disk, as printable lines.

    An empty list means every level satisfies the contract in
    docs/design/levels.md. Read by `./lab doctor`, which CI runs, so that a
    malformed level fails a build rather than a player's `check`.
    """
    problems = []

    for directory in level_dirs(levels_dir):
        if read_meta(directory) is None:
            problems.append(f"{directory.name}: no readable level.json")

    levels = load(levels_dir)
    problems.extend(_validate_levels(levels))

    return problems


def _validate_levels(levels):
    problems = []
    index = {}
    blueprints = {}

    for meta in levels:
        name = meta["_dir"].name
        problems.extend(_validate_one(meta, name))

        level_id = meta.get("id")
        if isinstance(level_id, int):
            if level_id in index:
                problems.append(
                    f"{name}: id {level_id} is already used by {index[level_id]['_dir'].name}"
                )
            else:
                index[level_id] = meta

        blueprint = meta.get("blueprint")
        if isinstance(blueprint, str) and blueprint:
            if blueprint in blueprints:
                problems.append(
                    f"{name}: blueprint {blueprint!r} is already used by {blueprints[blueprint]}"
                )
            else:
                blueprints[blueprint] = name

    for meta in levels:
        name = meta["_dir"].name
        requires = meta.get("requires")

        if requires is not None and not isinstance(requires, int):
            problems.append(f"{name}: 'requires' must be a level number or null")
        elif isinstance(requires, int) and requires not in index:
            problems.append(f"{name}: 'requires' names level {requires}, which is not on disk")
        elif isinstance(requires, int) and requires == meta.get("id"):
            problems.append(f"{name}: 'requires' names itself")

    return problems


def _validate_one(meta, name):
    """The checks that need only the level's own metadata and files."""
    problems = []
    directory = meta["_dir"]

    level_id = meta.get("id")
    if not isinstance(level_id, int) or level_id < 1:
        problems.append(f"{name}: 'id' must be a positive whole number")

    slug = meta.get("slug")
    if not isinstance(slug, str) or not SLUG_PATTERN.match(slug):
        problems.append(f"{name}: 'slug' must be lowercase words joined by dashes")

    if not isinstance(meta.get("name"), str) or not meta.get("name").strip():
        problems.append(f"{name}: 'name' must be a non-empty string")

    if not isinstance(meta.get("enabled"), bool):
        problems.append(f"{name}: 'enabled' must be true or false")

    problems.extend(_validate_vulnerability(meta.get("vulnerability"), name))
    problems.extend(_validate_directory_name(directory.name, level_id, slug, name))

    for field in REQUIRED_FILES:
        problems.extend(_validate_file(directory, meta.get(field), field, name, required=True))

    tests = meta.get("tests")
    if not isinstance(tests, dict):
        problems.append(f"{name}: 'tests' must name the exploit and regression suites")
    else:
        for suite in REQUIRED_TEST_SUITES:
            problems.extend(
                _validate_file(directory, tests.get(suite), f"tests.{suite}", name, required=True)
            )

    for field in OPTIONAL_FILES:
        problems.extend(_validate_file(directory, meta.get(field), field, name, required=False))

    blueprint = meta.get("blueprint")
    if blueprint is not None and (not isinstance(blueprint, str) or not blueprint):
        problems.append(f"{name}: 'blueprint' must be a name, or left out")

    app = meta.get("app")
    if app is not None and app not in APPLICATIONS:
        problems.append(
            f"{name}: 'app' must be one of {', '.join(APPLICATIONS)}, or left out"
        )

    return problems


def _validate_vulnerability(value, name):
    """One weakness, or a primary with secondaries.

    A level may carry more than one weakness. The simple form is a single name;
    the long form names the primary and lists the others, so that a level's
    findings and its exploit suite can be read against the same list.
    """
    if isinstance(value, str) and value:
        return []
    if isinstance(value, dict):
        primary = value.get("primary")
        secondary = value.get("secondary", [])
        problems = []
        if not isinstance(primary, str) or not primary:
            problems.append(f"{name}: 'vulnerability.primary' must be a name")
        if not isinstance(secondary, list) or not all(
            isinstance(item, str) and item for item in secondary
        ):
            problems.append(f"{name}: 'vulnerability.secondary' must be a list of names")
        return problems
    return [f"{name}: 'vulnerability' must name the weakness, or name a primary and its secondaries"]


def _validate_directory_name(directory_name, level_id, slug, name):
    """`03-sqli` must agree with id 3 and slug "sqli".

    The directory name is what a player sees in `lab status` and what every
    document points at, so a level whose directory disagrees with its metadata
    is a level whose write-up and whose code are about different numbers.
    """
    match = DIRECTORY_PATTERN.match(directory_name)
    if match is None:
        return [f"{name}: the directory should be named NN-slug, as in 01-idor"]

    number, directory_slug = match.groups()
    problems = []
    if isinstance(level_id, int) and int(number) != level_id:
        problems.append(f"{name}: the directory says level {int(number)}, 'id' says {level_id}")
    if isinstance(slug, str) and directory_slug != slug:
        problems.append(f"{name}: the directory says {directory_slug!r}, 'slug' says {slug!r}")
    return problems


def _validate_file(directory, value, field, name, required):
    """A named file must be there, and an optional one may be null or absent."""
    if value is None:
        if required:
            return [f"{name}: '{field}' names no file"]
        return []
    if not isinstance(value, str):
        return [f"{name}: '{field}' must name a file, or be null"]
    if not (directory / value).is_file():
        return [f"{name}: '{field}' names {value}, which is not there"]
    return []

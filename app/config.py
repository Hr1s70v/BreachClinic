"""Application configuration.

Paths are derived from the project root so the application behaves the same
whether it runs under Docker or from a local virtual environment.
"""

import os
import secrets
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
LEVELS_DIR = PROJECT_ROOT / "levels"
STATE_DIR = PROJECT_ROOT / ".lab"


def db_path() -> Path:
    """Location of the SQLite database.

    LAB_DB_PATH overrides it, which is how the test suites keep their fixtures
    away from the player's running lab.
    """
    override = os.environ.get("LAB_DB_PATH")
    if override:
        return Path(override)
    return DATA_DIR / "lumendesk.db"


def ensure_secret_key() -> str:
    """Return a persistent, locally generated session key.

    Generated once and stored beside the database rather than committed, so a
    session cannot be forged by anyone who has read the source, and so that
    sessions survive the reloader restarting the process.
    """
    key_path = db_path().parent / ".secret"
    key_path.parent.mkdir(parents=True, exist_ok=True)
    if key_path.is_file():
        existing = key_path.read_text(encoding="utf-8").strip()
        if existing:
            return existing

    value = secrets.token_hex(32)
    key_path.write_text(value, encoding="utf-8")
    return value

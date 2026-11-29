"""Bounded, offline checks for the read-only demo release preflight."""

from pathlib import Path
import sqlite3

import pytest

from scripts.check_demo_release import PreflightError, check_database, loopback_base_url


def test_database_check_does_not_create_missing_database(tmp_path: Path) -> None:
    database = tmp_path / "missing.db"

    with pytest.raises(PreflightError, match="does not exist"):
        check_database(f"sqlite+aiosqlite:///{database}")

    assert not database.exists()


def test_database_check_rejects_stale_migration_read_only(tmp_path: Path) -> None:
    database = tmp_path / "stale.db"
    with sqlite3.connect(database) as connection:
        connection.execute("CREATE TABLE alembic_version (version_num TEXT NOT NULL)")
        connection.execute("INSERT INTO alembic_version VALUES ('stale_revision')")

    with pytest.raises(PreflightError, match="Database migration"):
        check_database(f"sqlite+aiosqlite:///{database}")

    with sqlite3.connect(database) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone() == ("stale_revision",)


@pytest.mark.parametrize(
    "url",
    [
        "http://example.com:8000",
        "https://127.0.0.1:8000",
        "http://user:pass@127.0.0.1:8000",
        "http://127.0.0.1:8000/generate",
    ],
)
def test_health_check_rejects_nonlocal_or_nonbase_url(url: str) -> None:
    with pytest.raises(PreflightError, match="loopback"):
        loopback_base_url(url)

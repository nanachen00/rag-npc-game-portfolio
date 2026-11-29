#!/usr/bin/env python3
"""Read-only preflight for the private 2D demo.

This command never starts services, upgrades a database, builds the frontend,
or sends a model inference request. Optional URL checks make only one GET to
each existing loopback service. Use --strict for a complete release preflight.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
from urllib.parse import quote, urlsplit
from urllib.request import urlopen

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy.exc import ArgumentError
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.content.characters import CHARACTER_PROFILES  # noqa: E402
from backend.content.items import ITEMS  # noqa: E402
from backend.content.scenes import SCENES  # noqa: E402

NPC_IDS = {"alan", "andre", "dasso", "menmesvento", "seth", "syra", "veta", "vidalia"}


class PreflightError(ValueError):
    pass


def asset_path(url: str, *, root: Path = ROOT) -> Path:
    """Resolve a game URL under public/ without allowing path traversal."""

    if not url.startswith("/") or url.startswith("//"):
        raise PreflightError(f"Invalid asset URL: {url}")
    parts = Path(url.lstrip("/")).parts
    if not parts or any(part in {"", ".", ".."} for part in parts):
        raise PreflightError(f"Invalid asset URL: {url}")
    return root / "frontend" / "public" / Path(*parts)


def check_assets(*, root: Path = ROOT) -> str:
    """Check authoritative scene, portrait and item references and manifest hashes."""

    public = root / "frontend" / "public"
    referenced = {
        url
        for scene in SCENES.values()
        for url in (scene.background_url, scene.horizon_url, scene.tilemap_url)
    }
    referenced.update(profile.portrait_url for profile in CHARACTER_PROFILES.values())
    referenced.update(item.image_url for item in ITEMS.values())
    for url in sorted(referenced):
        path = asset_path(url, root=root)
        if not path.is_file() or path.stat().st_size == 0:
            raise PreflightError(f"Missing or empty fixed asset: {url}")
    for scene in SCENES.values():
        map_path = asset_path(scene.tilemap_url, root=root)
        tilemap = json.loads(map_path.read_text(encoding="utf-8"))
        if tilemap.get("width", 0) <= 0 or tilemap.get("height", 0) <= 0:
            raise PreflightError(f"Invalid Tiled map: {scene.tilemap_url}")

    manifests = (
        (public / "game" / "scenes" / "manifest.json", "scene_id"),
        (public / "game" / "items" / "manifest.json", "item_id"),
    )
    checked_hashes = 0
    for manifest_path, id_field in manifests:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for entry in manifest["assets"]:
            url = entry["file"]
            if id_field == "item_id":
                item = ITEMS.get(entry[id_field])
                if item is None or Path(item.image_url).name != url:
                    raise PreflightError(f"Item manifest disagrees with backend: {entry[id_field]}")
                url = item.image_url
            else:
                scene = SCENES.get(entry[id_field])
                if scene is None or scene.background_url != url:
                    raise PreflightError(f"Scene manifest disagrees with backend: {entry[id_field]}")
            with asset_path(url, root=root).open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            if digest != entry["sha256"]:
                raise PreflightError(f"Fixed asset hash mismatch: {url}")
            checked_hashes += 1
    return f"{len(SCENES)} scenes, {len(CHARACTER_PROFILES)} portraits, {len(ITEMS)} items; {checked_hashes} hashes"


def check_database(database_url: str, *, root: Path = ROOT) -> str:
    """Compare an existing SQLite database to Alembic head without opening it for write."""

    url = make_url(database_url)
    if not url.drivername.startswith("sqlite") or not url.database or url.database == ":memory:":
        raise PreflightError("Database preflight accepts an existing SQLite file only")
    path = Path(url.database).expanduser()
    if not path.is_absolute():
        path = root / path
    path = path.resolve()
    if not path.is_file():
        raise PreflightError(f"Database does not exist: {path}")
    config = Config(str(root / "alembic.ini"))
    config.set_main_option("script_location", str(root / "migrations"))
    heads = set(ScriptDirectory.from_config(config).get_heads())
    if len(heads) != 1:
        raise PreflightError(f"Expected one migration head, found {len(heads)}")
    uri = "file:" + quote(str(path), safe="/") + "?mode=ro"
    try:
        with sqlite3.connect(uri, uri=True) as connection:
            revisions = {row[0] for row in connection.execute("SELECT version_num FROM alembic_version")}
    except sqlite3.DatabaseError as exc:
        raise PreflightError(f"Cannot read migration version: {path}") from exc
    if revisions != heads:
        raise PreflightError(f"Database migration is {sorted(revisions)}, expected {sorted(heads)}")
    return f"migration {next(iter(heads))} at {path}"


def check_frontend_build(*, root: Path = ROOT) -> str:
    """Validate an existing production build without running Next.js."""

    frontend = root / "frontend"
    build_id = frontend / ".next" / "BUILD_ID"
    if not build_id.is_file() or not build_id.read_text(encoding="utf-8").strip():
        raise PreflightError("No existing Next.js production BUILD_ID")
    sources = [frontend / "package.json", frontend / "package-lock.json", frontend / "next.config.ts"]
    for folder in ("app", "components", "lib"):
        sources.extend(path for path in (frontend / folder).rglob("*") if path.is_file())
    if max(path.stat().st_mtime for path in sources) > build_id.stat().st_mtime:
        raise PreflightError("Frontend source is newer than the production build")
    return "existing production build is newer than frontend source"


def loopback_base_url(value: str) -> str:
    parsed = urlsplit(value)
    if (parsed.scheme != "http" or parsed.hostname not in {"localhost", "127.0.0.1", "::1"}
            or parsed.username or parsed.password or parsed.path not in {"", "/"}
            or parsed.query or parsed.fragment):
        raise PreflightError("Health checks require an HTTP loopback base URL without credentials")
    return value.rstrip("/")


def check_http_service(base_url: str, kind: str) -> str:
    """One read-only GET; never call /generate, /narrate or a game turn."""

    base = loopback_base_url(base_url)
    endpoint = base + ("/" if kind == "frontend" else "/health")
    with urlopen(endpoint, timeout=5) as response:
        if response.status != 200:
            raise PreflightError(f"{kind} returned HTTP {response.status}")
        if kind == "frontend":
            if "text/html" not in response.headers.get("Content-Type", ""):
                raise PreflightError("Frontend did not return HTML")
            return "HTTP 200 HTML"
        payload = json.load(response)
    expected_status = "ok" if kind == "backend" else "ready"
    if payload.get("status") != expected_status:
        raise PreflightError(f"{kind} health is not {expected_status}")
    if kind == "gateway":
        routes = payload.get("npc_routes") or {}
        if not NPC_IDS.issubset(routes) or any(routes[npc_id] != f"{npc_id}-lora" for npc_id in NPC_IDS):
            raise PreflightError("Gateway lacks a dedicated route for one of the eight NPCs")
        return "ready; eight dedicated NPC routes"
    return "healthy"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database-url", help="Existing SQLite URL; checked read-only")
    parser.add_argument("--backend-url", help="Existing loopback backend base URL")
    parser.add_argument("--frontend-url", help="Existing loopback frontend base URL")
    parser.add_argument("--gateway-url", help="Existing loopback Gateway base URL")
    parser.add_argument("--check-build", action="store_true", help="Check existing production build; do not build")
    parser.add_argument("--strict", action="store_true", help="Require database, build and all three live health checks")
    args = parser.parse_args(argv)

    checks = [("fixed assets", lambda: check_assets())]
    optional = {
        "database": (args.database_url or os.getenv("DATABASE_URL"), lambda value: check_database(value)),
        "frontend build": (args.check_build or args.strict, lambda _: check_frontend_build()),
        "backend": (args.backend_url, lambda value: check_http_service(value, "backend")),
        "frontend": (args.frontend_url, lambda value: check_http_service(value, "frontend")),
        "gateway": (args.gateway_url, lambda value: check_http_service(value, "gateway")),
    }
    failures = 0
    passed = 0
    for name, (value, check) in optional.items():
        if value:
            checks.append((name, lambda value=value, check=check: check(value)))
        elif args.strict:
            print(f"FAIL {name}: required for strict preflight")
            failures += 1
        else:
            print(f"SKIP {name}: no check requested")
    for name, check in checks:
        try:
            print(f"OK   {name}: {check()}")
            passed += 1
        except (OSError, ValueError, KeyError, TypeError, sqlite3.DatabaseError, ArgumentError) as exc:
            print(f"FAIL {name}: {exc}")
            failures += 1
    print(f"Preflight: {passed} checks passed, {failures} failed")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())

from __future__ import annotations

import json
import shutil
from dataclasses import replace
from pathlib import Path

import duckdb

from .config import Settings
from .snapshot import PUBLISHED_TABLES
from .validate import run_validation


# Public runtime contract. A new local file never widens the published surface.
RUNTIME_FILES = (
    "app.py", "application.py", "factory.py", "Procfile", "wsgi.py",
    "LICENSE", "DATA_LICENSE.md",
    "app/__init__.py", "app/callbacks.py", "app/components.py", "app/figures.py",
    "app/i18n.py", "app/layout.py", "app/metric_definitions.py", "app/repository.py",
    "app/decision_briefs.py", "app/tabler_ui.py", "app/workspace_tools.py",
    "assets/logo.svg", "assets/styles.css", "assets/tabler-components.css", "assets/workspace-tools.css",
    "assets/vendor/tabler/TABLER-LICENSE.txt", "assets/vendor/tabler/BOOTSTRAP-LICENSE.txt",
    "assets/icons/alert.svg", "assets/icons/customers.svg", "assets/icons/delivery.svg",
    "assets/icons/metric.svg", "assets/icons/orders.svg", "assets/icons/repeat.svg",
    "assets/icons/revenue.svg", "assets/icons/star.svg", "assets/icons/ticket.svg",
    "pipeline/__init__.py", "pipeline/config.py",
)
SNAPSHOT_NAME = "commerce_app.duckdb"


def _copy_file(base: Path, name: str, target: Path) -> None:
    source = base / name
    if source.resolve() != base.resolve() / name or source.is_symlink():
        raise ValueError(f"Package inputs cannot be links: {name}")
    if not source.is_file():
        raise FileNotFoundError(f"Required package input missing: {name}")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)


def _prepare(settings: Settings, stage: Path) -> None:
    for name in RUNTIME_FILES:
        _copy_file(settings.root, name, stage / name)
    _copy_file(settings.root, "requirements-runtime.txt", stage / "requirements.txt")
    _copy_file(settings.root, "app/plotly-cloud.toml", stage / "plotly-cloud.toml")
    processed = stage / "data" / "processed"
    snapshot = processed / SNAPSHOT_NAME
    if settings.duckdb_path.resolve() != (settings.processed_dir / SNAPSHOT_NAME).resolve():
        raise ValueError(f"Packaging requires the published snapshot in processed_dir: {SNAPSHOT_NAME}")
    _copy_file(settings.processed_dir, SNAPSHOT_NAME, snapshot)

    # Recheck the bytes that will actually ship, not a report from another build.
    with duckdb.connect(str(snapshot), read_only=True) as db:
        objects = set(db.execute(
            "SELECT table_schema, table_name, table_type FROM information_schema.tables"
        ).fetchall())
    if objects != {("main", name, "BASE TABLE") for name in PUBLISHED_TABLES}:
        raise ValueError("Staged database does not match the published table allowlist")
    # The canonical manifest and four Parquets stay outside the runtime bundle.
    # This compares the staged DB against both their fingerprints and their rows.
    report = run_validation(replace(settings, duckdb_path=snapshot), write_report=False)
    (processed / "quality_report.json").write_text(
        json.dumps(report, indent=2, default=str) + "\n", encoding="utf-8"
    )


def build_deploy_package(settings: Settings) -> Path:
    """Prepare a local directory only; this never publishes to a service."""
    target = settings.root / "deploy"
    workspace = settings.root / ".mercora-package"
    # Exclusive creation also protects interrupted promotions from another run.
    try:
        workspace.mkdir()
    except FileExistsError as exc:
        raise RuntimeError(f"Packaging in progress or interrupted: {workspace}") from exc

    stage, previous = workspace / "next", workspace / "previous"
    try:
        if target.is_symlink() or (target.exists() and not target.is_dir()):
            raise ValueError("The deploy destination must be a regular directory")
        stage.mkdir()
        _prepare(settings, stage)
        if target.exists():
            target.rename(previous)
        try:
            stage.rename(target)
        except OSError:
            if previous.exists():
                previous.rename(target)
            raise
        if previous.exists():
            shutil.rmtree(previous)
    finally:
        # Keep a recoverable backup if the OS could not restore or clean it.
        if not previous.exists():
            shutil.rmtree(workspace)
    print(f"Local deployment package created: {target}")
    return target

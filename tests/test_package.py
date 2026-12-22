from __future__ import annotations

import json
import shutil
from dataclasses import replace
from pathlib import Path

import duckdb
import pytest

from pipeline import package
from pipeline.config import Settings


@pytest.fixture
def settings(tmp_path):
    # No test packages into the user's real deploy directory.
    source = Settings.load()
    for name in (*package.RUNTIME_FILES, "app/plotly-cloud.toml", "requirements-runtime.txt"):
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source.root / name, target)
    return replace(source, root=tmp_path)


def test_local_package_only_ships_approved_runtime(settings):
    root = settings.root
    (root / "app" / "new_draft.txt").write_text("unreleased")
    (root / "assets" / "working-notes.txt").write_text("for review")
    (root / "assets" / ".cache").mkdir()
    (root / "assets" / ".cache" / "preview.svg").touch()
    (root / "deploy").mkdir()
    (root / "deploy" / "obsolete").touch()
    target = package.build_deploy_package(settings)
    files = {p.relative_to(target).as_posix() for p in target.rglob("*") if p.is_file()}
    assert files == set(package.RUNTIME_FILES) | {
        "requirements.txt", "plotly-cloud.toml", "data/processed/commerce_app.duckdb",
        "data/processed/quality_report.json",
    }
    assert "pytest" not in (target / "requirements.txt").read_text()
    assert "CC BY-NC-SA 4.0" in (target / "DATA_LICENSE.md").read_text()
    quality = json.loads((target / "data/processed/quality_report.json").read_text())
    assert quality["status"] == "passed" and quality["metrics"]["orders"] > 0
    assert not (root / ".mercora-package").exists()


def test_missing_source_leaves_last_package_intact(settings):
    target = settings.root / "deploy"
    target.mkdir()
    (target / "working").write_text("last good")
    (settings.root / "assets" / "logo.svg").unlink()
    with pytest.raises(FileNotFoundError, match="logo.svg"):
        package.build_deploy_package(settings)
    assert (target / "working").read_text() == "last good"
    assert not (settings.root / ".mercora-package").exists()


def test_wrong_snapshot_does_not_replace_prior_package(settings):
    processed = settings.root / "wrong-data"
    processed.mkdir()
    with duckdb.connect(str(processed / package.SNAPSHOT_NAME)) as db:
        db.execute("CREATE TABLE unfinished(x INTEGER)")
    target = settings.root / "deploy"
    target.mkdir()
    (target / "working").touch()
    with pytest.raises(ValueError, match="published table allowlist"):
        package.build_deploy_package(replace(settings, processed_dir=processed, duckdb_path=processed / package.SNAPSHOT_NAME))
    assert (target / "working").is_file()


def test_failed_promotion_restores_old_package(settings, monkeypatch):
    target = settings.root / "deploy"
    target.mkdir()
    (target / "working").touch()
    original = Path.rename

    def fail_swap(path, destination):
        if path.name == "next":
            raise PermissionError("busy")
        return original(path, destination)

    monkeypatch.setattr(package, "_prepare", lambda *_: None)
    monkeypatch.setattr(Path, "rename", fail_swap)
    with pytest.raises(PermissionError, match="busy"):
        package.build_deploy_package(settings)
    assert (target / "working").is_file()
    assert not (settings.root / ".mercora-package").exists()


def test_stale_workspace_is_not_discarded(settings):
    previous = settings.root / ".mercora-package" / "previous"
    previous.mkdir(parents=True)
    (previous / "working").touch()
    with pytest.raises(RuntimeError, match="in progress or interrupted"):
        package.build_deploy_package(settings)
    assert (previous / "working").is_file()

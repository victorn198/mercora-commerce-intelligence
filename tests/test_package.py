from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from dataclasses import replace
from hashlib import sha256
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
    # These are the original MIT notices for the pinned Tabler 1.8.5 release
    # and its Bootstrap rules. Updating either upstream requires reviewing both.
    for notice, expected in (
        ("TABLER-LICENSE.txt", "4f88a82d13be3c5c63a12c5631eae914aa4381b6dc17641bf1ab85f3f8f6c8a5"),
        ("BOOTSTRAP-LICENSE.txt", "4620c84ad5ce8602ff65640ed6b7c8b78ebb9e036584f0ebc1ccc88206a4bb51"),
    ):
        notice_bytes = (target / "assets/vendor/tabler" / notice).read_bytes().replace(b"\r\n", b"\n")
        assert sha256(notice_bytes).hexdigest() == expected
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


def test_packaged_dashboard_boots_without_checkout_or_external_assets(settings):
    """Exercise the WSGI entrypoint from a standalone artifact, not the project."""
    target = package.build_deploy_package(settings)
    # Do not inherit a dev DATA_DIR or app module via PYTHONPATH; doing so can
    # hide missing runtime files in an otherwise healthy-looking checkout.
    env = os.environ.copy()
    for k in ("DATA_DIR", "DUCKDB_PATH", "PYTHONPATH"):
        env.pop(k, None)
    smoke = r"""
import json, sys
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit
sys.path.insert(0, str(Path.cwd()))
from wsgi import server
class LinkedAssets(HTMLParser):
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        ref = a.get("src") if tag in ("script", "img") else a.get("href") if tag == "link" else None
        if ref:
            self.refs.append(ref)
client = server.test_client()
index = client.get("/")
assert index.status_code == 200
links = LinkedAssets(); links.refs = []; links.feed(index.get_data(as_text=True))
assert client.get("/health").get_json()["status"] == "ok"
assert client.get("/_dash-layout").is_json
assert client.get("/_dash-dependencies").is_json
assert links.refs
for ref in links.refs:
    url = urlsplit(ref)
    assert not url.netloc and not url.scheme, ref
    response = client.get(ref)
    assert response.status_code == 200 and response.mimetype != "text/html", ref
print(json.dumps([urlsplit(r).path for r in links.refs]))
"""
    completed = subprocess.run([sys.executable, "-I", "-B", "-c", smoke], cwd=target,
                               env=env, capture_output=True, text=True, timeout=60)
    assert completed.returncode == 0, completed.stderr
    referenced = set(json.loads(completed.stdout.strip().splitlines()[-1]))
    for name in ("assets/styles.css", "assets/tabler-components.css", "assets/workspace-tools.css"):
        assert "/" + name in referenced, f"{name} is missing from the delivered dashboard"

from __future__ import annotations

import hashlib
import io
import json
import os
import zipfile
from dataclasses import replace

import duckdb
import pytest

from pipeline import build, download, publish
from pipeline.config import Settings
from pipeline.snapshot import MARTS, make_manifest
from pipeline.validate import run_validation


def at(tmp_path):
    root = Settings.load().root
    out = tmp_path / "products"
    return Settings(
        root,
        tmp_path,
        tmp_path / "raw",
        out,
        out / "working.duckdb",
        out / "public.duckdb",
    )


def test_runtime_config_does_not_create_directories(monkeypatch, tmp_path):
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "absent"))
    monkeypatch.delenv("DUCKDB_PATH", raising=False)
    settings = Settings.load()
    assert not settings.data_dir.exists()
    assert settings.duckdb_path.parent == settings.processed_dir


@pytest.fixture
def archive_contract(monkeypatch):
    files = {name: f"id,name\n1,{name}\n".encode() for name in download.SOURCE_FILES}
    monkeypatch.setattr(
        download,
        "SOURCE_FILES",
        {k: (len(v), hashlib.sha256(v).hexdigest()) for k, v in files.items()},
    )
    return files


def make_archive(files):
    result = io.BytesIO()
    with zipfile.ZipFile(result, "w") as z:
        for name, content in files.items():
            z.writestr(name, content)
    return result.getvalue()


def mock_download(monkeypatch, content):
    calls = []

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def raise_for_status(self):
            pass

        def iter_content(self, chunk_size):
            return iter([content])

    def get(*args, **kwargs):
        calls.append(args)
        return Response()

    monkeypatch.setattr(download.requests, "get", get)
    return calls


def test_partial_and_tampered_cache_never_qualify(
    monkeypatch, tmp_path, archive_contract
):
    files = archive_contract
    s = at(tmp_path)
    s.raw_dir.mkdir()
    order = s.raw_dir / "olist_orders_dataset.csv"
    order.write_bytes(files[order.name])
    calls = mock_download(monkeypatch, make_archive(files))
    download.download_dataset(s)
    assert download.source_is_complete(s.raw_dir) and len(calls) == 1
    download.download_dataset(s)
    assert len(calls) == 1
    order.write_bytes(b"X" * len(files[order.name]))
    assert not download.source_is_complete(s.raw_dir)
    download.download_dataset(s)  # offline repair from the verified original archive
    assert download.source_is_complete(s.raw_dir) and len(calls) == 1


@pytest.mark.parametrize(
    "problem", ["missing", "changed", "unlisted_path", "duplicate"]
)
def test_bad_download_leaves_last_good_source_intact(
    monkeypatch, tmp_path, archive_contract, problem
):
    files = dict(archive_contract)
    s = at(tmp_path)
    s.raw_dir.mkdir()
    for k, v in files.items():
        (s.raw_dir / k).write_bytes(v)
    name = next(iter(files))
    if problem == "missing":
        del files[name]
    if problem == "changed":
        files[name] = b"X" * len(files[name])
    if problem == "unlisted_path":
        files["../outside"] = b"ignored"
    archive = make_archive(files)
    if problem == "duplicate":
        result = io.BytesIO(archive)
        with zipfile.ZipFile(result, "a") as z, pytest.warns(UserWarning):
            z.writestr(name, files[name])
        archive = result.getvalue()
    mock_download(monkeypatch, archive)
    with pytest.raises(ValueError):
        download.download_dataset(s, force=True)
    assert download.source_is_complete(s.raw_dir)
    assert not (tmp_path / "outside").exists()
    assert {p.name for p in s.raw_dir.iterdir()} == set(archive_contract)


def test_failed_stage_leaves_previous_snapshot(monkeypatch, tmp_path):
    s = at(tmp_path)
    s.processed_dir.mkdir()
    for path in (
        s.duckdb_path,
        s.build_duckdb_path,
        s.processed_dir / "build_manifest.json",
    ):
        path.write_bytes(b"previous")
    monkeypatch.setattr(build, "source_is_complete", lambda *args: True)

    def fail(stage):
        assert stage.duckdb_path != s.duckdb_path
        stage.duckdb_path.write_bytes(b"incomplete")
        (stage.processed_dir / "build_manifest.json").write_bytes(b"wrong")
        raise ValueError("bad SQL")

    monkeypatch.setattr(build, "_build_staged", fail)
    with pytest.raises(ValueError, match="bad SQL"):
        build.build_database(s)
    assert {p.name: p.read_bytes() for p in s.processed_dir.iterdir()} == {
        s.duckdb_path.name: b"previous",
        s.build_duckdb_path.name: b"previous",
        "build_manifest.json": b"previous",
    }


def test_publish_failure_rolls_back_missing_and_existing_destinations(
    monkeypatch, tmp_path
):
    old, stage = tmp_path / "old", tmp_path / "new"
    old.mkdir()
    stage.mkdir()
    names = ["one", "two", "three"]
    for name in names:
        (stage / name).write_text("new")
    (old / "one").write_text("old")
    (old / "three").write_text("old")
    original = os.replace

    def fail(src, dst):
        if src == stage / "three":
            raise OSError("simulated failed rename")
        return original(src, dst)

    monkeypatch.setattr(publish.os, "replace", fail)
    with pytest.raises(OSError, match="failed rename"):
        publish.publish_files([(stage / n, old / n) for n in names])
    assert {f.name: f.read_text() for f in old.iterdir()} == {
        "one": "old",
        "three": "old",
    }


def test_existing_lock_excludes_second_writer(tmp_path):
    path = tmp_path / ".lock"
    with (
        publish.writer_lock(path),
        pytest.raises(RuntimeError, match="writer"),
        publish.writer_lock(path),
    ):
        pytest.fail("second writer acquired lock")
    assert not path.exists()


def staged_snapshot(tmp_path):
    source = Settings.load()
    for t in MARTS:
        name = f"{t}.parquet"
        (tmp_path / name).write_bytes((source.processed_dir / name).read_bytes())
    s = replace(source, processed_dir=tmp_path)
    with duckdb.connect(str(s.duckdb_path), read_only=True) as con:
        (tmp_path / "build_manifest.json").write_text(json.dumps(make_manifest(con, s)))
    return s


@pytest.mark.parametrize(
    "failure",
    [
        "manifest",
        "all_parquets",
        "altered",
        "wrong_schema",
        "corrupt",
        "wrong_manifest",
        "absolute_path",
    ],
)
def test_artifact_gate_blocks_bad_snapshot(tmp_path, failure):
    s = staged_snapshot(tmp_path)
    manifest_path = tmp_path / "build_manifest.json"
    target = tmp_path / "mart_cohorts.parquet"
    if failure == "manifest":
        manifest_path.unlink()
    elif failure == "all_parquets":
        for name in MARTS:
            (tmp_path / f"{name}.parquet").unlink()
    elif failure in {"altered", "wrong_schema"}:
        source = (
            "select * replace (active_customers+1 as active_customers) from mart_cohorts"
            if failure == "altered"
            else "select active_customers as wrong_name from mart_cohorts"
        )
        with duckdb.connect(str(s.duckdb_path), read_only=True) as con:
            con.execute(f"copy ({source}) to ? (format parquet)", [str(target)])
            # Even a manifest regenerated from the bad files must not pass content QA.
            manifest_path.write_text(json.dumps(make_manifest(con, s)))
    elif failure == "corrupt":
        target.write_bytes(b"not parquet")
    else:
        m = json.loads(manifest_path.read_text())
        if failure == "wrong_manifest":
            m["tables"]["fact_orders"] -= 1
        if failure == "absolute_path":
            m["published_database"] = "D:\\cache\\public.duckdb"
        manifest_path.write_text(json.dumps(m))
    report = run_validation(s, fail_on_error=False, write_report=False)
    assert report["status"] == "failed"
    assert not (tmp_path / "quality_report.json").exists()
    if failure in {"altered", "wrong_schema", "corrupt", "all_parquets"}:
        assert not report["checks"]["mart_cohorts_parquet_matches"]
    if failure not in {"altered", "wrong_schema"}:
        assert not report["checks"]["manifest_matches_snapshot"]


def test_historical_macro_required_even_when_manifest_matches(tmp_path):
    """An incomplete published DuckDB must not pass while the dashboard's past-date route fails."""
    s = staged_snapshot(tmp_path)
    snapshot = tmp_path / s.duckdb_path.name
    snapshot.write_bytes(s.duckdb_path.read_bytes())
    s = replace(s, duckdb_path=snapshot)
    with duckdb.connect(str(snapshot)) as conn:
        conn.execute("drop macro if exists cohorts_at")
    with duckdb.connect(str(snapshot), read_only=True) as conn:
        (tmp_path / "build_manifest.json").write_text(
            json.dumps(make_manifest(conn, s))
        )
        with pytest.raises(duckdb.CatalogException):
            conn.execute("select * from cohorts_at(date '2018-03-31') limit 1")
    report = run_validation(s, fail_on_error=False, write_report=False)
    assert report["status"] == "failed", (
        "published app query fails but validator passes"
    )

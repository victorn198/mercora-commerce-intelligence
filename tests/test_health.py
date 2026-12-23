"""Exercise readiness against the snapshot used by the actual Dash server."""

from shutil import copyfile

import duckdb
import pytest

from application import create_dashboard
from pipeline.config import Settings


@pytest.fixture
def readiness_app(tmp_path, monkeypatch):
    original = Settings.load().duckdb_path
    snapshot = tmp_path / "published.duckdb"
    copyfile(original, snapshot)
    monkeypatch.setenv("DUCKDB_PATH", str(snapshot))
    return create_dashboard().server.test_client(), snapshot


def test_readiness_checks_live_metadata(readiness_app):
    client, path = readiness_app
    with duckdb.connect(str(path)) as db:
        db.execute("update build_metadata set analysis_end_date = date '2018-06-10'")
    result = client.get("/health")
    assert result.status_code == 200
    assert result.json == {"status": "ok", "source_end_date": "2018-06-10"}
    assert result.headers["Cache-Control"] == "no-store"


@pytest.mark.parametrize("failure", ["missing", "empty_mart", "bad_schema"])
def test_failed_snapshot_after_startup_is_unready_without_path_disclosure(readiness_app, failure):
    client, path = readiness_app
    if failure == "missing":
        path.unlink()
    else:
        with duckdb.connect(str(path)) as db:
            if failure == "empty_mart":
                db.execute("delete from mart_sales_lines")
            else:
                db.execute("drop table mart_customer_orders")
    result = client.get("/health")
    assert result.status_code == 503
    assert result.json == {"status": "unavailable"}
    assert result.headers["Cache-Control"] == "no-store"
    if failure == "missing":
        assert not path.exists()

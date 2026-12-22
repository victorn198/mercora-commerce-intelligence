"""A deployed Data Trust page must read the report of the configured dataset."""
import json

from application import create_dashboard
from pipeline.config import Settings


def test_uses_configured_quality_report_in_real_dash_callback(tmp_path, monkeypatch):
    database = Settings.load().duckdb_path
    processed = tmp_path / "processed"
    processed.mkdir()
    (processed / "quality_report.json").write_text(json.dumps({
        "status": "failed", "checks": {"external_dataset_gate": False}, "metrics": {"orders": 41}
    }), encoding="utf-8")
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DUCKDB_PATH", str(database))
    dashboard = create_dashboard()
    key, callback = next((k, v) for k, v in dashboard.callback_map.items() if "page-content.children" in k)
    values = {
        "page-store": "trust", "as-of": "2018-08-31", "window": 30, "category-drill-store": {},
        "language-store": "en",
    }
    response = dashboard.server.test_client().post("/_dash-update-component", json={
        "output": key,
        "outputs": [{"id": obj.component_id, "property": obj.component_property} for obj in callback["output"]],
        "inputs": [{**item, "value": values.get(item["id"], [])} for item in callback["inputs"]],
        "changedPropIds": ["page-store.data"], "state": [],
    })
    assert response.status_code == 200
    content = response.get_json()["response"]["page-content"]["children"]
    assert "External Dataset Gate" in json.dumps(content)

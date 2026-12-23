"""Mutation proofs against real data. Never alter the committed snapshot/Parquets."""
import json
import shutil
from pathlib import Path

import duckdb
import pytest

from audit.source_oracle import CONTRACT, HERE, verify_raw
from audit.verify import Mismatch, audit_products, make_state, same, window_actual
from app.repository import AnalyticsRepository

SOURCE=HERE.parent/'data'/'processed'/'commerce_app.duckdb'
GOLD=json.loads((HERE/'source-witness.json').read_text())


def test_unchanged_row_count_one_cent_corruption_fails_exact_row_witness(tmp_path):
    local=tmp_path/SOURCE.name
    shutil.copyfile(SOURCE,local)
    with duckdb.connect(str(local)) as db:
        before=db.execute("select count(*) from mart_orders").fetchone()
        db.execute("update mart_orders set item_revenue=item_revenue+0.01 where order_id=(select min(order_id) from mart_orders)")
        assert db.execute("select count(*) from mart_orders").fetchone()==before
    # The first check is the actual DuckDB artifact. A refreshed count/manifest
    # cannot manufacture a new independent Olist oracle.
    with pytest.raises(Mismatch, match="duckdb/mart_orders"):
        audit_products(tmp_path,GOLD,{})


@pytest.mark.parametrize("scope,metric,mutant",[
    ("one_itemless","orders","delete from mart_orders where item_lines=0"),
    ("close30","on_time_orders","update mart_orders set is_on_time=delivered_at<=estimated_delivery_at where delivered_at is not null"),
    ("close30","cancelled_orders","update mart_orders set is_cancelled=(order_status='canceled')"),
])
def test_past_definition_mistakes_would_fail_source_replay(tmp_path,scope,metric,mutant):
    local=tmp_path/SOURCE.name
    shutil.copyfile(SOURCE,local)
    state=make_state(CONTRACT["scopes"][scope]); repo=AnalyticsRepository(local)
    expected=GOLD["scopes"][scope][metric]
    same(metric,expected,window_actual(repo,state)[metric])
    with duckdb.connect(str(local)) as db:
        db.execute(mutant)
    got=window_actual(repo,state)[metric]
    with pytest.raises(Mismatch,match=f"{metric}: expected from Olist="):
        same(metric,expected,got)
    print(f"mutation detected [{scope}/{metric}] correct={expected}, mutated={got}")


def test_missing_official_sources_never_fall_back_to_offline(tmp_path):
    with pytest.raises(ValueError,match="missing/modified official input:"):
        verify_raw(tmp_path)

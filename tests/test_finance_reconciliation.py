"""Finance extension: one-order grain, independently pinned raw witness, real xlsx cells."""
from pathlib import Path
import json
import duckdb
import openpyxl
import pytest

ROOT = Path(__file__).resolve().parents[1]
GOLD = ROOT / 'audit/finance-source-witness.json'
BOOK = ROOT / 'docs/finance/conferencia-pedidos.xlsx'
DB = ROOT / 'data/processed/commerce_app.duckdb'


def test_reconciliation_separate_grains_and_presence():
    from tools.finance_reconciliation import query_orders
    with duckdb.connect() as db:
        db.execute("""create table fact_orders(order_id varchar, purchase_date date, order_status varchar);
        insert into fact_orders values ('a', '2018-01-01', 'delivered'), ('b','2018-01-02','unavailable'),
        ('c','2018-01-03','created'), ('d','2018-01-04','delivered');
        create table fact_order_items(order_id varchar, order_item_id integer, price double, freight_value double);
        insert into fact_order_items values ('a',1,1.10,.20),('a',2,2.30,.40),('c',1,1.00,0),('d',1,0,0);
        create table fact_payments(order_id varchar,payment_sequential integer,payment_value double);
        insert into fact_payments values ('a',1,2.00),('a',2,2.01),('b',1,5),('d',1,0);""")
        rows = {r[0]: r for r in query_orders(db)}
        # Grain: aggregate two items and two payments once, +1 cent, not +2.
        assert rows['a'][3:11] == (2,2,340,60,401,1,1,'positive')
        # Missing is not an observed zero; book delta intentionally contributes to whole-universe totals.
        assert rows['b'][3:11] == (0,1,None,None,500,500,None,'no_items')
        assert rows['c'][3:11] == (1,0,100,0,None,-100,None,'no_payments')
        assert rows['d'][3:11] == (1,1,0,0,0,0,0,'match')
        db.execute("insert into fact_payments values ('a',2,2.01)")
        with pytest.raises(ValueError,match='payment.*key'):
            query_orders(db)


def test_production_order_projection_and_total():
    from tools.finance_reconciliation import query_orders, verify_rows, summary
    expected = json.loads(GOLD.read_text())
    with duckdb.connect(str(DB), read_only=True) as db:
        rows = query_orders(db)
    verify_rows(rows, expected)
    s = summary(rows)
    assert s['orders'] == 99441
    assert s['item_lines'] == 112650 and s['payment_lines'] == 103886
    assert s['net_cents'] == 16531888
    assert s['positive_cents'] + s['negative_cents'] == s['net_cents']
    # Same row counts and total, but offsetting one-cent corruption at two orders.
    altered = list(rows)
    for i, delta in ((0, 1), (1,-1)):
        row = list(altered[i]); row[7] += delta; row[8] += delta
        if row[9] is not None: row[9] += delta
        altered[i] = tuple(row)
    assert sum(r[8] for r in altered) == s['net_cents']
    with pytest.raises(ValueError, match='projection'):
        verify_rows(altered, expected)


def test_shipped_workbook_and_cases():
    from tools.finance_reconciliation import query_orders, verify_workbook
    expected=json.loads(GOLD.read_text())
    with duckdb.connect(str(DB), read_only=True) as db:
        rows=query_orders(db)
    verify_workbook(BOOK, rows, expected, full=False)
    wb=openpyxl.load_workbook(BOOK, data_only=False)
    assert 'tblExcecoes' in wb['Exceções'].tables
    assert wb['Exceções']['I5'].data_type == 'f'
    assert len(expected['cases']) == 3


def test_workbook_mutation_rejected_despite_cached_correct_value(tmp_path):
    from zipfile import ZipFile
    from tools.finance_reconciliation import query_orders, verify_workbook
    dst=tmp_path / 'corrupt.xlsx'
    # Change one actual Excel formula but keep its old cached numeric value exactly.
    with ZipFile(BOOK) as src, ZipFile(dst,'w') as out:
        hits=0
        for entry in src.infolist():
            data=src.read(entry.filename)
            if entry.filename=='xl/worksheets/sheet3.xml':
                before=b'N(H5)-N(F5)-N(G5)'
                assert data.count(before)==1
                data=data.replace(before,b'N(H5)-N(F5)+N(G5)')
                hits+=1
            out.writestr(entry,data)
        assert hits==1
    with duckdb.connect(str(DB),read_only=True) as db: rows=query_orders(db)
    with pytest.raises(ValueError,match='workbook detail'):
        verify_workbook(dst,rows,json.loads(GOLD.read_text()),full=False)

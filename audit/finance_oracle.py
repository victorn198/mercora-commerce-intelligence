"""Independent standard-library replay of bytes pinned in source-release.json.

No DuckDB, marts, workbook or builder imports. Only aggregates, a canonical
projection digest, and monetary/sequence fields for three anonymized cases leave it.
"""
import argparse
import csv
import json
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

from .source_oracle import HERE, digest_rows, digest_file, verify_raw


def money(value):
    v = Decimal(value) * 100
    if not v.is_finite() or v < 0 or v != v.to_integral_value():
        raise ValueError("invalid source centavo amount")
    return int(v)


def source_rows(raw):
    def read(name):
        with (raw / f'olist_{name}_dataset.csv').open(newline='',encoding='utf-8') as f:
            yield from csv.DictReader(f)
    orders = {}
    for row in read('orders'):
        oid = row['order_id']
        if not oid or oid in orders:
            raise ValueError('duplicate or missing source order key')
        orders[oid] = (row['order_purchase_timestamp'][:10],row['order_status'])
    it, pay = defaultdict(dict), defaultdict(dict)
    for row in read('order_items'):
        oid, seq = row['order_id'], int(row['order_item_id'])
        if oid not in orders or seq in it[oid]:
            raise ValueError('orphan or duplicate item key')
        it[oid][seq] = (money(row['price']), money(row['freight_value']))
    for row in read('order_payments'):
        oid, seq = row['order_id'], int(row['payment_sequential'])
        if oid not in orders or seq in pay[oid]:
            raise ValueError('orphan or duplicate payment key')
        pay[oid][seq] = (money(row['payment_value']),row['payment_type'])
    rows=[]
    for oid,(day,status) in sorted(orders.items()):
        items = it.get(oid,{})
        payments = pay.get(oid,{})
        # Build separately, at order grain, never use a line/payment join.
        i = sum(v[0] for v in items.values()) if items else None
        f = sum(v[1] for v in items.values()) if items else None
        p = sum(v[0] for v in payments.values()) if payments else None
        delta = (p or 0) - (i or 0) - (f or 0)
        cmp = delta if items and payments else None
        if not items and not payments: label='no_both'
        elif not items: label='no_items'
        elif not payments: label='no_payments'
        elif delta > 0: label='positive'
        elif delta < 0: label='negative'
        else: label='match'
        rows.append((oid,day,status,len(items),len(payments),i,f,p,delta,cmp,label))
    # Three actual review patterns: multiple item/payment rows, no item rows, negative comparison.
    selected = [
        min((r for r in rows if r[3]>1 and r[4]>1 and r[8]>0),key=lambda r:(-r[8],r[0])),
        min((r for r in rows if r[10]=='no_items'),key=lambda r:(-r[8],r[0])),
        min((r for r in rows if r[10]=='negative'),key=lambda r:(r[8],r[0])),
    ]
    cases = []
    for r in selected:
        oid = r[0]
        cases.append({'order':list(r), 'items':[[seq,*v] for seq,v in sorted(it[oid].items())],
                      'payments':[[seq,*v] for seq,v in sorted(pay[oid].items())]})
    return rows,cases


def independent_totals(rows):
    # Separate direct summations, signed components and completeness counts.
    return {
        'orders':len(rows), 'start':min(r[1] for r in rows),'end':max(r[1] for r in rows),
        'item_lines':sum(r[3] for r in rows),'payment_lines':sum(r[4] for r in rows),
        'item_cents':sum(r[5] for r in rows if r[5] is not None),
        'freight_cents':sum(r[6] for r in rows if r[6] is not None),
        'payment_cents':sum(r[7] for r in rows if r[7] is not None),
        'net_cents':sum(r[8] for r in rows),
        'positive_cents':sum(r[8] for r in rows if r[8]>0),
        'negative_cents':sum(r[8] for r in rows if r[8]<0),
        'positive_orders':sum(r[8]>0 for r in rows),
        'negative_orders':sum(r[8]<0 for r in rows),
        'match_orders':sum(r[10]=='match' for r in rows),
        'no_items':sum(r[3]==0 for r in rows),
        'no_payments':sum(r[4]==0 for r in rows),
        'exceptions':sum(r[10]!='match' for r in rows),
        'comparable_orders':sum(r[9] is not None for r in rows),
        'comparable_net_cents':sum(r[9] for r in rows if r[9] is not None),
        'noncomparable_net_cents':sum(r[8] for r in rows if r[9] is None),
    }


def evidence(raw):
    verify_raw(raw)  # all nine official files, exact byte lengths and hashes
    rows,cases=source_rows(raw)
    by_period=defaultdict(list)
    for r in rows: by_period[(r[1][:7],r[2])].append(r)
    return {
        'contract':'finance-order-reconciliation-v1',
        'source_release_sha256':digest_file(HERE/'source-release.json'),
        'projection':digest_rows(rows),
        'summary':independent_totals(rows),
        'period_status':[{'month':k[0],'status':k[1],**independent_totals(v)} for k,v in sorted(by_period.items())],
        'cases':cases
    }


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--raw',type=Path,required=True)
    args=p.parse_args()
    print(json.dumps(evidence(args.raw), ensure_ascii=False, indent=2))

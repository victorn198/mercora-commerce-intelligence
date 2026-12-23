"""Compare actual shipped artifacts and dashboard to an independent raw-derived witness."""
import argparse
import json
import sys
from datetime import date
from pathlib import Path
import duckdb
from .source_oracle import CONTRACT, HERE, digest_file, digest_rows

ROOT=HERE.parent
class Mismatch(AssertionError): pass

def same(label,expected,actual):
    if actual!=expected:
        raise Mismatch(f"{label}: expected from Olist={str(expected)[:230]}, observed={str(actual)[:230]}")

# Deliberately compare exposed mart fields rather than importing the production transformation.
COLUMNS={
    'orders':"order_id,customer_key,cast(purchase_date as varchar),order_status,is_on_time::integer,is_cancelled::integer,item_lines,round(item_revenue*100)::bigint,round(freight_value*100)::bigint,round(payment_value*100)::bigint,round(review_score,6)",
    'lines':"order_id,order_item_id,customer_key,cast(purchase_date as varchar),product_id,seller_id,category_pt,seller_state,round(item_revenue*100)::bigint,round(freight_value*100)::bigint",
    'customers':"customer_key,cast(first_purchase_date as varchar),cast(last_purchase_date as varchar),lifetime_orders,round(lifetime_revenue*100)::bigint,recency_days,r_score,f_score,m_score,rfm_segment",
    'cohorts':"strftime(cohort_month,'%Y-%m'),month_number,active_customers,cohort_customers"
}
KEYS={'orders':'order_id','lines':'order_id,order_item_id','customers':'customer_key','cohorts':'cohort_month,month_number'}
TABLES={'orders':'mart_orders','lines':'mart_sales_lines','customers':'mart_customers','cohorts':'mart_cohorts'}

def fingerprint(db,kind,relation,params=()):
    cur=db.execute(f"select {COLUMNS[kind]} from {relation} order by {KEYS[kind]}",params)
    def rows():
        while batch:=cur.fetchmany(2048):
            yield from batch
    return digest_rows(rows())

def audit_products(folder, expected, checked):
    with duckdb.connect(str(folder/'commerce_app.duckdb'),read_only=True) as db:
        for kind,table in TABLES.items():
            golden=(expected['projections'][kind] if kind in expected['projections'] else expected['history'][CONTRACT['as_of']][kind])
            for asset,relation,params in [('duckdb',table,()),('parquet','read_parquet(?)',(str(folder/f'{table}.parquet'),))]:
                label=f'{asset}/{table}'
                same(label,golden,fingerprint(db,kind,relation,params))
                checked[label]=golden['rows']
        for cutoff,kinds in expected['history'].items():
            for kind in ('customers','cohorts'):
                golden=kinds[kind]
                label=f'history/{cutoff}/{kind}'
                same(label,golden,fingerprint(db,kind,f'{kind}_at(?::date)',(cutoff,)))
                checked[label]=golden['rows']

def make_state(config):
    from app.repository import FilterState
    return FilterState(date.fromisoformat(config['end']), config['days'],
                       **{k:tuple(v) for k,v in config.items() if k not in ('end','days')})

def window_actual(repo, state):
    k=repo.kpis(state)
    values={f:int(k[f]) for f in ('orders','active_customers','returning_customers','delivery_evaluable','reviews_evaluable','on_time_orders','cancelled_orders')}
    values['without_prior_eligible']=values['active_customers']-values['returning_customers']
    values['revenue_cents']=int(round(k['revenue']*100))
    for f,den in [('average_ticket','orders'),('repeat_share','active_customers'),('on_time_rate','delivery_evaluable'),('cancellation_rate','orders'),('review_score','reviews_evaluable')]:
        values[f]=round(k[f],8) if k[den] else None
    values['payment_cents']={r.dimension:int(round(100*r.value)) for r in repo.payment_mix(state).itertuples()}
    values['category_cents']={r.dimension:int(round(100*r.revenue)) for r in repo.breakdown(state,'category',9999).itertuples()}
    return values

def audit_priority(repo,state,pool):
    got=repo.action_queue(state)
    same('queue size',min(8,len(pool)),len(got))
    same('queue unique categories',len(got),got['dimension'].nunique())
    scores=[]
    for r in got.itertuples():
        if r.dimension not in pool: raise Mismatch('queue: category outside eligible pool')
        actual=[round(r.priority,8),r.signal];same('queue/'+r.dimension,pool[r.dimension],actual);scores.append(actual[0])
    same('top category scores',sorted((v[0] for v in pool.values()),reverse=True)[:8],scores)

def descendants(node):
    if isinstance(node,(tuple,list)):
        for child in node: yield from descendants(child)
    else:
        yield node
        if hasattr(node,'children'): yield from descendants(node.children)

def text(node):
    return ''.join(x for x in descendants(node) if isinstance(x,str))

def cards(tree):
    def with_class(node,name):
        return (x for x in descendants(node) if name in str(getattr(x,'className','')).split())
    return {text(next(with_class(x,'kpi-label'))).strip():text(next(with_class(x,'kpi-value'))).strip()
            for x in with_class(tree,'kpi-card')}

LABELS={
    'command':[('Receita','Revenue','revenue_cents','money'),('Pedidos','Orders','orders','int'),('Clientes ativos','Active customers','active_customers','int'),('Ticket médio','Average order value','average_ticket','cash'),('Clientes recorrentes','Repeat customers','repeat_share','pct'),('Entrega no prazo','On-time delivery','on_time_rate','pct')],
    'revenue':[('Receita','Revenue','revenue_cents','money'),('Pedidos','Orders','orders','int'),('Ticket médio','Average order value','average_ticket','cash'),('Cancelamentos','Cancellations','cancellation_rate','pct')],
    'retention':[('Clientes ativos','Active customers','active_customers','int'),('Sem compra elegível anterior','No earlier eligible purchase','without_prior_eligible','int'),('Recorrentes','Repeat customers','returning_customers','int'),('Participação recorrente','Repeat customer share','repeat_share','pct'),('Entrega no prazo','On-time delivery','on_time_rate','pct'),('Avaliação média','Average rating','review_score','score')]
}

def spelled(v,fmt,lang):
    if v is None: return '—'
    if fmt in ('money','cash','int'):
        s=f"{v/100 if fmt=='money' else v:,.0f}"
        if lang=='pt': s=s.replace(',','.')
        return ('R$ ' if fmt!='int' else '')+s
    s=f'{v:.1%}' if fmt=='pct' else f'{v:.2f}'
    return s.replace('.',',') if lang=='pt' else s

def audit_cards(repo,state,golden,lang,page):
    from app.callbacks import _command_page,_revenue_page,_retention_page,_localize
    fn={'command':_command_page,'revenue':_revenue_page,'retention':_retention_page}[page]
    got=cards(_localize(fn(repo,state,lang=lang),lang))
    for pt,en,key,fmt in LABELS[page]:
        label={'pt':pt,'en':en}[lang]
        if label not in got: raise Mismatch(f'{page}/{lang}/{label}: label missing; observed {list(got)}')
        same(f'card/{page}/{lang}/{label}',spelled(golden[key],fmt,lang),got[label])
    return len(got)

def verify(raw=None,folder=None,artifact=None):
    from app.repository import AnalyticsRepository
    folder=folder or ROOT/'data/processed'
    witness=json.loads((HERE/'source-witness.json').read_text())
    same('contract/version',CONTRACT['version'],witness['contract'])
    same('contract/hash',digest_file(HERE/'contracts.json'),witness['contract_sha256'])
    same('pins/hash',digest_file(HERE/'source-release.json'),witness['source_release_sha256'])
    if raw is not None:
        from .freeze import from_official
        same('full raw re-computation',witness,from_official(raw))
    report={'mode':('official CSV hash check + recomputation' if raw is not None else 'offline replay of committed official-source witness; raw CSVs NOT re-read'),'contract':CONTRACT['version'],'witness_sha256':digest_file(HERE/'source-witness.json'),'artifact_row_checks':{},'scope_checks':{},'rendered_card_values':0,'limitations':['Not an audit of source-provider truth, every arbitrary filter combination, or live hosted browser state.','Only the documented canonical projections and scope matrix are compared; personal case narratives, chart labels, translation and geolocation are not exhaustively audited.']}
    audit_products(folder,witness,report['artifact_row_checks'])
    repo=AnalyticsRepository(folder/'commerce_app.duckdb')
    quality=json.loads((folder/'quality_report.json').read_text())['metrics']
    official_totals={k:quality[k] for k in ('orders','customers')}
    official_totals.update({k+'_cents':round(quality[k]*100) for k in ('item_revenue','payments','freight')})
    same('Data Trust report, whole population',witness['all_orders'],official_totals)
    for cutoff,values in witness['history'].items():
        state=make_state({'end':cutoff,'days':30})
        recovery=repo.customer_table(state,limit=12,segments=('Em risco','Hibernando'))
        same('recovery queue/'+cutoff,values['recovery'],digest_rows((r.customer_key,round(r.lifetime_revenue*100)) for r in recovery.itertuples()))
        cases=[]
        for r in repo.customer_table(state,limit=2).itertuples():
            order_cents=[round(x*100) for x in repo.customer_orders(r.customer_key,state.as_of)['item_revenue']]
            cases.append((r.customer_key,len(order_cents),sum(order_cents),max(order_cents)))
        same('case history/'+cutoff,values['cases'],digest_rows(cases))
    report['individual_case_and_recovery_cutoffs']=sorted(witness['history'])
    report['whole_population_metrics']=official_totals
    for scope,config in CONTRACT['scopes'].items():
        state=make_state(config); golden=witness['scopes'][scope]
        actual=window_actual(repo,state)
        audit_priority(repo,state,golden['category_priority_pool'])
        same(scope+'/metric inventory',sorted(set(golden)-{'category_priority_pool'}),sorted(actual))
        for key in sorted(actual): same(scope+'/'+key,golden[key],actual[key])
        report['scope_checks'][scope]=len(golden)
        if scope in ('close30','one_itemless','no_orders','observed_zero','no_reviews'):
            for lang in ('pt','en'):
                for page in LABELS:
                    report['rendered_card_values']+=audit_cards(repo,state,golden,lang,page)
    if artifact: Path(artifact).write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    return report

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--raw',type=Path,help='Strict mode: verify all nine CSVs and rederive the witness')
    parser.add_argument('--report',type=Path)
    a=parser.parse_args()
    try: print(json.dumps(verify(a.raw,artifact=a.report),indent=2,ensure_ascii=False))
    except (Mismatch,ValueError) as err: sys.exit(f'FAIL independent metric gate: {err}')

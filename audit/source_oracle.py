"""Expectation engine: standard library + SQLite; no dashboard, pipeline, marts or DuckDB imports.

Only aggregate numbers and one digest per sorted table projection leave this process.
"""
import csv
import hashlib
import json
import sqlite3
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONTRACT = json.loads((HERE/'contracts.json').read_text())
PINS = json.loads((HERE/'source-release.json').read_text())
def digest_file(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def verify_raw(raw):
    for name, pin in PINS['files'].items():
        path = raw / name
        if not path.is_file() or path.is_symlink() or path.stat().st_size != pin['bytes'] or digest_file(path) != pin['sha256']:
            raise ValueError(f"missing/modified official input: {name}")

def digest_rows(rows):
    h = hashlib.sha256()
    count = 0
    for row in rows:
        h.update((json.dumps(list(row), separators=(',', ':'), ensure_ascii=False,allow_nan=False)+'\n').encode())
        count += 1
    return {'rows':count, 'sha256':h.hexdigest()}

def cents(value):
    return int(Decimal(value) * 100)

def load(raw, db):
    verify_raw(raw)
    def stream(file, fields, transforms=()):
        with (raw / ('olist_'+file+'_dataset.csv')).open(encoding='utf-8',newline='') as f:
            for row in csv.DictReader(f):
                fields_ = [row[k] for k in fields.split()]
                for pos, fn in transforms:
                    fields_[pos] = fn(fields_[pos])
                yield fields_
    def put(name, schema, rows):
        db.execute(f'create table {name} ({schema})')
        n=len(schema.split(','))
        db.executemany(f"insert into {name} values ({','.join('?'*n)})",rows)
    put('customers','id text primary key,k text,state text',stream('customers','customer_id customer_unique_id customer_state',[(1,lambda s:hashlib.sha256(s.encode()).hexdigest()[:12])]))
    put('products','id text primary key,category text',stream('products','product_id product_category_name',[(1,lambda s:s or 'sem_categoria')]))
    put('sellers','id text primary key,state text',stream('sellers','seller_id seller_state'))
    put('purchases','id text primary key,customer text,status text,day text,arrived text,promised text',stream('orders','order_id customer_id order_status order_purchase_timestamp order_delivered_customer_date order_estimated_delivery_date',[(i,lambda s:s[:10] or None) for i in (3,4,5)]))
    put('lines','id text,seq integer,product text,seller text,amount integer,freight integer',stream('order_items','order_id order_item_id product_id seller_id price freight_value',[(4,cents),(5,cents)]))
    put('payments','id text,method text,amount integer',stream('order_payments','order_id payment_type payment_value',[(2,cents)]))
    put('reviews','id text,score integer',stream('order_reviews','order_id review_score'))
    db.executescript("""
      create index ix_l on lines(id); create index ix_p on payments(id); create index ix_r on reviews(id);
      create table order_book as
      select p.id,c.k,c.state,p.day,p.status, (p.arrived<=p.promised) as timely,
        case when p.status in ('canceled','unavailable') then 1 else 0 end as bad,
        coalesce(l.amount,0) as amount, coalesce(l.freight,0) as freight,coalesce(l.n,0) as items,
        coalesce(v.amount,0) as paid,r.score
      from purchases p join customers c on p.customer=c.id
      left join (select id,sum(amount) amount,sum(freight) freight,count(*) n from lines group by id) l using(id)
      left join (select id,sum(amount) amount from payments group by id) v using(id)
      left join (select id,avg(score) score from reviews group by id) r using(id);
      create unique index ix_o on order_book(id); create index ix_d on order_book(day);
      create table first_purchase as select k,min(day) first_day from order_book where bad=0 group by k;
      create unique index ix_first on first_purchase(k);
    """)

def window_rows(db, config):
    """Integer-cent summation; Python conditions implement order membership, unlike production SQL."""
    end=date.fromisoformat(config['end'])
    start=(end-timedelta(days=config['days']-1)).isoformat()
    def accept(field, value):
        return not config.get(field) or value in config[field]
    sql='select o.id,k,state,day,status,timely,bad,amount,score,first_day from order_book o left join first_purchase using(k) where day between ? and ?'
    scoped={r[0]:r for r in db.execute(sql,(start,end.isoformat())) if accept('statuses',r[4]) and accept('customer_states',r[2])}
    groups={}
    amounts={}
    if scoped:
        for oid,category,region,amt in db.execute("""select l.id,c.category,s.state,l.amount from lines l
           join products c on c.id=l.product join sellers s on s.id=l.seller join order_book o on o.id=l.id where o.day between ? and ?""",(start,end.isoformat())):
            if oid in scoped and accept('categories',category) and accept('seller_states',region):
                amounts[oid]=amounts.get(oid,0)+amt
                groups.setdefault(oid,[]).append((category,amt))
    if config.get('categories') or config.get('seller_states'):
        scoped={k:v for k,v in scoped.items() if k in amounts}
    pay={}
    for oid,method,amt in db.execute('select p.id,p.method,p.amount from payments p join order_book o on o.id=p.id where o.day between ? and ?',(start,end.isoformat())):
        if oid in scoped: pay.setdefault(oid,[]).append((method,amt))
    if config.get('payment_types'):
        scoped={k:v for k,v in scoped.items() if any(accept('payment_types',x[0]) for x in pay.get(k,()))}
    n=len(scoped); buyers={r[1] for r in scoped.values()}
    returning={r[1] for r in scoped.values() if r[-1] is not None and r[-1]<start}
    observed=[r[5] for r in scoped.values() if r[5] is not None]
    scores=[r[8] for r in scoped.values() if r[8] is not None]
    revenue=sum(amounts.get(k,0) for k in scoped)
    mix,categories={},{}
    for k in scoped:
        for label,amt in pay.get(k,()):
            mix[label]=mix.get(label,0)+amt
        for label,amt in groups.get(k,()):
            categories[label]=categories.get(label,0)+amt
    # Within a category, weight each order once even when it contributes several lines.
    population={}
    for oid,lines in groups.items():
        if oid not in scoped: continue
        for label in {x[0] for x in lines}:
            population.setdefault(label,[]).append(scoped[oid])
    by_revenue=sorted(categories,key=lambda label:(-categories[label],label))[:20]
    dim={}
    def mean(xs): return sum(xs)/len(xs) if xs else None
    for label in by_revenue:
        records=population[label]
        dim[label]=(categories[label],mean([r[5] for r in records if r[5] is not None]),mean([r[8] for r in records if r[8] is not None]))
    def ranks(column,missing,reverse):
        v={k:(row[column] if row[column] is not None else missing) for k,row in dim.items()}
        series=sorted(v.values(),reverse=reverse)
        return {k:(series.index(x)+1+(series.count(x)-1)/2)/len(series) for k,x in v.items()}
    rr,rt,rs=ranks(0,0,False),ranks(1,1,True),ranks(2,5,True)
    def priority(label): return round(.35*rr[label]+.4*rt[label]+.25*rs[label],8)
    # Store all qualifying scores. The consumer checks monotonic order and the top-8 threshold;
    # within a mathematical tie, the interface promises no specific category order.
    priority_pool={k:[priority(k),('Atraso' if dim[k][1] is not None and dim[k][1]<.85 else 'Avaliação' if dim[k][2] is not None and dim[k][2]<4 else 'Monitorar')] for k in dim}
    def frac(a,b): return round(a/b,8) if b else None
    return dict(orders=n, active_customers=len(buyers), returning_customers=len(returning), without_prior_eligible=len(buyers)-len(returning),
               delivery_evaluable=len(observed), reviews_evaluable=len(scores), on_time_orders=sum(observed), cancelled_orders=sum(r[6] for r in scoped.values()),
               revenue_cents=revenue, average_ticket=frac(revenue/100,n), repeat_share=frac(len(returning),len(buyers)),
               on_time_rate=frac(sum(observed),len(observed)), cancellation_rate=frac(sum(r[6] for r in scoped.values()),n),
               review_score=frac(sum(scores),len(scores)), payment_cents=mix, category_cents=categories, category_priority_pool=priority_pool)

def histories(db, end):
    from collections import Counter, defaultdict
    from bisect import bisect_left
    buyers={}; active=defaultdict(set); sizes=Counter()
    for k,day,amount in db.execute('select k,day,amount from order_book where day<=? and bad=0 order by k,day,id',(end,)):
        if k not in buyers:
            buyers[k]=[day, day, 0, 0]
            sizes[day[:7]]+=1
        b=buyers[k]; b[1]=day; b[2]+=1; b[3]+=amount
        cohort=b[0][:7]
        active[cohort,day[:7]].add(k)
    last=sorted(b[1] for b in buyers.values()); money=sorted(b[3] for b in buyers.values())
    def score(a,x): return min(5,1+(5*bisect_left(a,x))//max(1,len(a)-1))
    def customers():
        for k,(f,l,n,v) in sorted(buyers.items()):
            r,fs,m=score(last,l),min(5,n),score(money,v)
            segment=('Campeões' if r>=4 and fs>=3 and m>=4 else 'Leais' if r>=3 and fs>=2 else
                     'Novos' if r>=4 and fs==1 else 'Em risco' if r<=2 and fs>=2 else 'Hibernando' if r<=2 and fs==1 else 'Potenciais')
            yield (k,f,l,n,v,(date.fromisoformat(end)-date.fromisoformat(l)).days,r,fs,m,segment)
    def monthi(s):
        return int(s[:4])*12+int(s[5:7])-1
    def cohorts():
        for c,total in sorted(sizes.items()):
            for i in range(monthi(end)-monthi(c)+1):
                ref=monthi(c)+i
                yield (c,i,len(active[c,f'{ref//12:04d}-{ref%12+1:02d}']),total)
    recovery=sorted((r for r in customers() if r[-1] in ('Em risco','Hibernando')), key=lambda row:(-row[4],row[0]))[:12]
    top=sorted(buyers,key=lambda k:(-buyers[k][3],k))[:2]
    cases=[]
    for k in top:
        count,total,largest=db.execute('select count(*),sum(amount),max(amount) from order_book where k=? and bad=0 and day<=?',(k,end)).fetchone()
        cases.append((k,count,total,largest))
    return {'customers':digest_rows(customers()),'cohorts':digest_rows(cohorts()),
            'recovery':digest_rows((r[0],r[4]) for r in recovery),'cases':digest_rows(cases)}

def evidence(raw, db):
    load(raw,db)
    table_rows={
      'orders': """select id,k,day,status,timely,bad,items,amount,freight,paid,round(score,6) from order_book order by id""",
      'lines': """select l.id,l.seq,b.k,b.day,l.product,l.seller,p.category,s.state,l.amount,l.freight from lines l join order_book b on b.id=l.id left join products p on p.id=l.product left join sellers s on s.id=l.seller order by l.id,l.seq"""
    }
    close=db.execute('select count(*),count(distinct k),sum(amount),sum(paid),sum(freight) from order_book').fetchone()
    return {'all_orders':dict(zip(('orders','customers','item_revenue_cents','payments_cents','freight_cents'),close)),'contract':CONTRACT['version'],'contract_sha256':digest_file(HERE/'contracts.json'),
            'source_release_sha256':digest_file(HERE/'source-release.json'),
            'projections':{k:digest_rows(db.execute(query)) for k,query in table_rows.items()},
            'history':{day:histories(db,day) for day in ('2017-05-15','2018-08-15',CONTRACT['as_of'])},
            'scopes':{k:window_rows(db,s) for k,s in CONTRACT['scopes'].items()}}

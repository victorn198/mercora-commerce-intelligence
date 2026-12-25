"""Create or check Mercora's offline Excel close-review workpaper."""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import duckdb
import openpyxl
import xlsxwriter

from audit.source_oracle import digest_file, digest_rows

ROOT = Path(__file__).resolve().parents[1]
SQL = ROOT / 'sql/05_finance_reconciliation.sql'
WITNESS = ROOT / 'audit/finance-source-witness.json'
BOOK = ROOT / 'docs/finance/conferencia-pedidos.xlsx'
SOURCE = ROOT / 'data/processed/commerce_app.duckdb'
DETAIL_HEADERS = ['Pedido Olist','Data compra','Status fonte','Linhas itens','Linhas pagamentos',
                  'Itens (ct)','Frete (ct)','Pagamentos (ct)','Diferença base (ct)',
                  'Diferença comparável (ct)','Classe de revisão','Diferença base (R$)']
PERIOD_FIELDS = ['orders','no_items','no_payments','exceptions','item_lines','payment_lines',
                 'item_cents','freight_cents','payment_cents','positive_cents','negative_cents',
                 'net_cents','comparable_net_cents','noncomparable_net_cents']
PERIOD_HEADERS = ['Mês compra','Status fonte','Pedidos','Sem itens','Sem pagamentos','Exceções',
                  'Linhas itens','Linhas pagamentos','Itens (ct)','Frete (ct)','Pagamentos (ct)',
                  'Positivas (ct)','Negativas (ct)','Diferença base (ct)','Comparável (ct)',
                  'Não comparável (ct)','Controle (ct)']


def query_orders(db):
    """Reject key/scale/parent corruption; null amounts on present facts never coerce to zero."""
    def bad(q): return db.execute(q).fetchone()[0]
    if bad("select count(*) from fact_orders where order_id is null or purchase_date is null or order_status is null"):
        raise ValueError('missing order key, date or status')
    if bad("select count(*)-count(distinct order_id) from fact_orders"):
        raise ValueError('duplicate order key')
    for table,seq,label,amounts in (
        ('fact_order_items','order_item_id','item',('price','freight_value')),
        ('fact_payments','payment_sequential','payment',('payment_value',)),
    ):
        if bad(f"select count(*) from {table} where order_id is null or {seq} is null") or bad(
            f"select count(*)-count(distinct (order_id,{seq})) from {table}"
        ):
            raise ValueError(f'invalid {label} key: missing or duplicate')
        if bad(f"select count(*) from {table} x anti join fact_orders o using(order_id)"):
            raise ValueError(f'orphan {label} key')
        for field in amounts:
            if bad(f"select count(*) from {table} where {field} is null or not isfinite({field}) "
                   f"or {field}<0 or abs({field}*100-round({field}*100))>0.00001"):
                raise ValueError(f'invalid {label} monetary field {field}')
    rows=db.execute(SQL.read_text(encoding='utf-8')).fetchall()
    if len(rows)!=bad("select count(*) from fact_orders"):
        raise ValueError('projection lost or duplicated order keys')
    return rows


def summary(rows):
    def s(col): return sum(r[col] or 0 for r in rows)
    return {
        'orders':len(rows),'start':min(r[1] for r in rows),'end':max(r[1] for r in rows),
        'item_lines':s(3),'payment_lines':s(4),
        'item_cents':s(5),'freight_cents':s(6),'payment_cents':s(7),'net_cents':s(8),
        'positive_cents':sum(max(0,r[8]) for r in rows),
        'negative_cents':sum(min(0,r[8]) for r in rows),
        'positive_orders':sum(r[8]>0 for r in rows),'negative_orders':sum(r[8]<0 for r in rows),
        'match_orders':sum(r[10]=='match' for r in rows),'no_items':sum(not r[3] for r in rows),
        'no_payments':sum(not r[4] for r in rows),'exceptions':sum(r[10]!='match' for r in rows),
        'comparable_orders':sum(r[3]>0 and r[4]>0 for r in rows),
        'comparable_net_cents':s(9),'noncomparable_net_cents':sum(r[8] for r in rows if r[9] is None),
    }


def periods(rows):
    groups=defaultdict(list)
    for r in rows: groups[(r[1][:7],r[2])].append(r)
    return [{'month':m,'status':s,**summary(group)} for (m,s),group in sorted(groups.items())]


def verify_rows(rows,witness):
    if witness['source_release_sha256']!=digest_file(ROOT/'audit/source-release.json'):
        raise ValueError('source release changed; review finance contract')
    if witness['projection']!=digest_rows(rows):
        raise ValueError('projection does not match independent Olist rows')
    s=summary(rows)
    if s!=witness['summary'] or periods(rows)!=witness['period_status']:
        raise ValueError('summary/period controls do not match independent Olist rows')
    if s['net_cents']!=s['payment_cents']-s['item_cents']-s['freight_cents'] or        s['net_cents']!=s['positive_cents']+s['negative_cents'] or        s['net_cents']!=s['comparable_net_cents']+s['noncomparable_net_cents']:
        raise ValueError('non-additive reconciliation')
    by_id={r[0]:r for r in rows}
    for c in witness['cases']:
        r=by_id[c['order'][0]]
        if list(r)!=c['order'] or len(c['items'])!=r[3] or len(c['payments'])!=r[4]:
            raise ValueError('case projection changed')
        if (sum(v[1] for v in c['items']) if c['items'] else None)!=r[5] or            (sum(v[2] for v in c['items']) if c['items'] else None)!=r[6] or            (sum(v[1] for v in c['payments']) if c['payments'] else None)!=r[7]:
            raise ValueError('case source amounts changed')
    return s


def detail(rows,full):
    if full: return rows
    # Review queue: all non-comparable records first, then absolute differences.
    return sorted((r for r in rows if r[10]!='match'),
                  key=lambda r:(r[9] is not None, -abs(r[8]), r[0]))


def detail_formula(n):
    return (f'=N(H{n})-N(F{n})-N(G{n})',
            f'=IF(AND(D{n}>0,E{n}>0),I{n},"")',
            f'=I{n}/100')


def period_formula(n):
    return (f'=K{n}-I{n}-J{n}',f'=ABS(L{n}+M{n}-N{n})+ABS(N{n}-O{n}-P{n})')


def summary_specs(last):
    # Key, human label, cached integer-cent (or count) calculation from period table.
    columns=[
      ('orders','Pedidos no universo','C',False),
      ('item_lines','Linhas de itens','G',False),
      ('payment_lines','Linhas de pagamentos','H',False),
      ('item_cents','Itens registrados','I',True),
      ('freight_cents','Frete registrado','J',True),
      ('payment_cents','Pagamentos registrados','K',True),
      ('net_cents','Diferença base assinada','N',True),
      ('positive_cents','Soma diferenças positivas','L',True),
      ('negative_cents','Soma diferenças negativas','M',True),
      ('comparable_net_cents','Diferença: ambos presentes','O',True),
      ('noncomparable_net_cents','Diferença: fonte ausente','P',True),
      ('exceptions','Pedidos na fila de revisão','F',False),
      ('no_items','Pedidos sem linha de item','D',False),
      ('no_payments','Pedidos sem linha de pagamento','E',False),
    ]
    return [(k,label,f'=SUM(Fechamento!{c}5:{c}{last})'+('/100' if money else ''),money)
            for k,label,c,money in columns]


def create_workbook(path, rows, witness, full=False):
    s=verify_rows(rows,witness)
    data=detail(rows,full); groups=periods(rows)
    path.parent.mkdir(parents=True,exist_ok=True)
    wb=xlsxwriter.Workbook(path)
    wb.set_properties({'title':'Mercora | Conferência de pedidos Olist',
                       'comments':'Estudo não comercial; dados Olist CC BY-NC-SA 4.0. Não é conciliação bancária.',
                       'created':datetime(2026,12,25)})
    wb.set_calc_mode('auto')
    fmt=lambda **kw: wb.add_format(kw)
    dark='#14293D'; teal='#087F8C'; pale='#E8F5F4'; text='#26374A'; gray='#53677C'
    title=fmt(font_size=20,bold=True,font_color='white',bg_color=dark,valign='vcenter')
    sub=fmt(font_size=11,font_color=gray,text_wrap=True,valign='vcenter')
    note=fmt(font_size=11,font_color=text,text_wrap=True,valign='vcenter')
    label=fmt(font_size=11,font_color=text,bold=True)
    integer=fmt(num_format='#,##0;[Red](#,##0);0')
    brl=fmt(num_format='"R$" #,##0.00;[Red]("R$" #,##0.00); "R$" 0.00',font_color=text)
    money_kpi=fmt(bold=True,font_size=13,num_format='"R$" #,##0.00;[Red]("R$" #,##0.00); "R$" 0.00',
                  bg_color=pale,font_color=dark)
    count_kpi=fmt(bold=True,font_size=13,num_format='#,##0',bg_color=pale,font_color=dark)
    heading=fmt(bold=True,font_color='white',bg_color=teal,text_wrap=True,valign='vcenter')
    warning=fmt(font_color='#A34806',bg_color='#FFF1D7',bold=True)
    bad=fmt(font_color='#B3261E',bg_color='#FCE8E6')
    ok=fmt(font_color='#0C6144',bg_color='#E6F4EA')
    def page(name,hdr,desc,last):
        ws=wb.add_worksheet(name); ws.hide_gridlines(2); ws.set_zoom(90)
        ws.merge_range(0,0,0,last,hdr,title); ws.set_row(0,34)
        ws.merge_range(1,0,1,last,desc,sub); ws.set_row(1,33)
        ws.set_landscape(); ws.fit_to_pages(1,0)
        ws.set_footer('&LMercora | Olist • CC BY-NC-SA 4.0&R&P / &N')
        return ws
    home=page('Resumo','Mercora  /  Revisão de fechamento','Histórico Olist: estudo independente, sem conciliação de banco/repasse.',5)
    home.set_column('A:A',42);home.set_column('B:B',23);home.set_column('C:F',22)
    home.merge_range('A3:F3',f"Escopo: {s['start']} a {s['end']} • todos os status, sem filtros • valores em BRL",note)
    home.set_row(2,26)
    home.write('A4','Controle do universo',heading);home.write('B4','Valor observado',heading)
    specs=summary_specs(4+len(groups))
    for idx,(key,caption,formula,is_money) in enumerate(specs,4):
        home.write(idx,0,caption,label)
        home.write_formula(idx,1,formula,money_kpi if is_money else count_kpi,
                           s[key]/100 if is_money else s[key])
        home.set_row(idx,25)
    home.merge_range('C5:F6','01  |  Decisão',heading)
    home.merge_range('C7:F9','Priorizar documentos e regras de fechamento dos pedidos sem linhas de uma das fontes; só depois analisar diferenças entre registros comparáveis.',note)
    home.merge_range('C10:F11','02  |  Por que?',heading)
    local_amount=f"{s['noncomparable_net_cents']/100:,.2f}".replace(',', '~').replace('.', ',').replace('~','.')
    home.merge_range('C12:F15',f"R$ {local_amount} da diferença assinada está em pedidos sem itens ou pagamentos registrados. A fila tem {s['exceptions']} pedidos; sinal positivo não significa dinheiro a receber.",note)
    home.merge_range('C16:F17','03  |  Próximo passo',heading)
    home.merge_range('C18:F20','Filtre Exceções pela classe, localize o ID nos CSVs e confira documentos de venda, estorno e liquidação. Olist não fornece extrato bancário nem prova da causa.',note)
    home.merge_range('A22:F23',('Detalhe completo: aba Pedidos, além da fila de revisão.' if full else
       'Edição leve: Exceções contém toda a fila. Os pedidos sem diferença comparável não são impressos individualmente. A versão detalhada de todos os pedidos é gerada pelo script.')+
       ' Fechamento cobre o universo inteiro.',sub)
    home.merge_range('A24:F25','A diferença base usa zero apenas como convenção de soma para ausências. A diferença comparável fica em branco quando uma fonte não tem linhas. Não é perda, fraude, lucro ou cobrança.',warning)
    home.set_row(23,25);home.set_row(24,25)
    home.print_area('A1:F25');home.fit_to_pages(1,1);home.freeze_panes(4,0)
    close=page('Fechamento','Fechamento  /  Mês e status','Todas as linhas de origem em centavos (ct); controle deve ser zero em cada grupo.',16)
    close.set_column('A:B',15);close.set_column('C:H',15,integer);close.set_column('I:Q',21,integer)
    close.freeze_panes(4,2);close.set_row(3,32)
    close.add_table(3,0,3+len(groups),len(PERIOD_HEADERS)-1,
                    {'name':'tblFechamento','style':'Table Style Medium 2',
                     'columns':[{'header':h} for h in PERIOD_HEADERS]})
    for row,g in enumerate(groups,4):
        close.write_row(row,0,[g['month'],g['status'],*(g[k] for k in PERIOD_FIELDS)])
        f1f2=period_formula(row+1)
        close.write_formula(row,13,f1f2[0],integer,g['net_cents'])
        close.write_formula(row,16,f1f2[1],integer,0)
    close.conditional_format(4,16,3+len(groups),16,{'type':'cell','criteria':'!=','value':0,'format':bad})

    def detail_sheet(name,table,arr):
        ws=page(name, f"{name}  /  Um registro por pedido",
                'Filtre classe de revisão e status. Branco = sem registro. Valores em centavos; última coluna em BRL.',11)
        ws.set_column('A:A',36);ws.set_column('B:C',15);ws.set_column('D:E',16,integer)
        ws.set_column('F:J',22,integer);ws.set_column('K:K',20);ws.set_column('L:L',24,brl)
        ws.set_row(3,37);ws.freeze_panes(4,3)
        ws.add_table(3,0,3+len(arr),len(DETAIL_HEADERS)-1,
            {'name':table,'style':'Table Style Medium 2','columns':[{'header':h} for h in DETAIL_HEADERS]})
        for n,r in enumerate(arr,4):
            ws.write_row(n,0,r[:8])
            f1,f2,f3=detail_formula(n+1)
            ws.write_formula(n,8,f1,integer,r[8])
            ws.write_formula(n,9,f2,integer,r[9] if r[9] is not None else '')
            ws.write(n,10,r[10]);ws.write_formula(n,11,f3,brl,r[8]/100)
        ws.conditional_format(4,10,3+len(arr),10,{'type':'text','criteria':'containing','value':'no_','format':warning})
        ws.conditional_format(4,8,3+len(arr),8,{'type':'cell','criteria':'<','value':0,'format':bad})
    detail_sheet('Exceções','tblExcecoes',detail(rows,False))
    if full: detail_sheet('Pedidos','tblPedidos',data)

    cases=page('Casos','Rastreio  /  Três casos reais','IDs anonimizados da Olist permitem conferir os mesmos pedidos. Nenhum dado de cliente.',7)
    cases.set_column('A:A',36);cases.set_column('B:B',18);cases.set_column('C:G',22);cases.set_column('H:H',32)
    cases.write_row(3,0,['ID pedido','Classe','Itens (ct)','Frete (ct)','Pagamentos (ct)','Diferença base (ct)','Comparável (ct)','Ação sugerida'],heading)
    recommendations=['Conferir itens e meios de pagamento separadamente, sem multiplicar linhas.',
                     'Solicitar evidência de venda/estorno; fonte de itens não contém o pedido.',
                     'Conferir ajuste, desconto, estorno ou divergência documental; causa não comprovada.']
    for row,(c,action) in enumerate(zip(witness['cases'],recommendations),4):
        r=c['order']
        cases.write_row(row,0,[r[0],r[10],r[5],r[6],r[7],r[8],r[9]])
        cases.write(row,7,action,note);cases.set_row(row,50)
    cases.merge_range('A10:H10','Linhas-fonte: apenas sequência, tipo e valores monetários dos três pedidos',heading)
    cases.write_row(10,0,['ID pedido','Fonte','Sequência','Preço (ct)','Frete (ct)','Pagamento (ct)','Meio',''],heading)
    row=11
    for c in witness['cases']:
        oid=c['order'][0]
        for seq,amount,freight in c['items']:
            cases.write_row(row,0,[oid,'items',seq,amount,freight,None,None]);row+=1
        for seq,amount,method in c['payments']:
            cases.write_row(row,0,[oid,'payments',seq,None,None,amount,method]);row+=1
    rules=page('Regras','Contrato de negócio','Definições suficientes para refazer a conta e não confundir registro de venda com fluxo de caixa.',3)
    rules.set_column('A:A',31);rules.set_column('B:D',33)
    entries=[
        ('Fonte / licença','Olist Brazilian E-Commerce Public Dataset, CC BY-NC-SA 4.0. Caso de portfólio não comercial, sem afiliação à Olist.'),
        ('Escopo','Todos os pedidos da fonte histórica por data de compra, 04/09/2016–17/10/2018. Inclui cancelados, indisponíveis e pedidos de outubro que o dashboard comercial não usa.'),
        ('Grão','1 linha por order_id. Itens: order_id + order_item_id. Pagamentos: order_id + payment_sequential. Somar os dois grupos separadamente antes do JOIN.'),
        ('Moeda / unidade','BRL; valores de origem convertidos em centavos inteiros por linha. R$ = ct / 100. Não arredondar cada subtotal após JOIN.'),
        ('Chaves e integridade','Rejeitar IDs nulos, duplicatas de chave, órfãos e quantias nulas, fracionárias de centavo ou inválidas em linhas presentes.'),
        ('Ausência / zero','Sem linha de item ou pagamento: células vazias para o componente e flag de presença via número de linhas. Um pagamento registrado com valor zero é observado, não ausente.'),
        ('Diferença base','Pagamentos - itens - frete. Para reconciliar totais de registros no universo, um componente sem linhas só contribui com zero à aritmética, não vira zero observado.'),
        ('Diferença comparável','Mesmo cálculo somente com >=1 linha de item e >=1 de pagamento; em caso contrário branco. Todos os status.'),
        ('Fila','Cada pedido com diferença base !=0 OU sem uma fonte. Classificar ausência antes de positivo/negativo. Positivo ou negativo não prova um valor exigível.'),
        ('Fechamento','Mês da compra e status de origem. Os subtotais assinados são aditivos; positivos + negativos = diferença base = comparável + não comparável.'),
        ('Limite','Não inclui comprovantes, banco, taxas de cartão, estornos efetivos, tributos nem custo de aquisição. Não interpreta sinal como fraude, lucro, dívida ou perda.'),
        ('Reprodução','A testemunha audit/finance-source-witness.json veio dos CSVs oficiais (9 hashes), via Python padrão. SQL DuckDB e workbook comparados separadamente.'),
        ('Power Query','Arquivo Reconciliacao.m e instruções README deste diretório. Nenhuma conexão PQ embutida, tabela dinâmica ou execução Excel Desktop atestada.'),
        ('Atualizar','Gere novamente com python -m tools.finance_reconciliation --raw data/raw após pipeline download. Use --full --workbook CAMINHO para detalhe integral. Não substitua a testemunha para mascarar divergências.')
    ]
    for idx,(k,v) in enumerate(entries,3):
        rules.write(idx,0,k,label);rules.merge_range(idx,1,idx,3,v,note);rules.set_row(idx,49)
    rules.write_url(18,0,'https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce',string='Origem Olist')
    rules.write_url(19,0,'https://creativecommons.org/licenses/by-nc-sa/4.0/',string='Licença dos dados')
    config=page('Parâmetro','Origem para importar no Power Query','Opcional: selecione a célula B4 e informe a pasta dos três CSVs originais (sem aspas). Veja README.md.',3)
    config.set_column('A:A',30);config.set_column('B:D',35)
    config.write('A4','PastaDados',label);config.write_blank('B4',None,note)
    wb.define_name('PastaDados', "='Parâmetro'!$B$4")
    config.merge_range('A6:D7','Este arquivo abre offline com valores e fórmulas. O parâmetro não atualiza sozinho; use a consulta M fornecida e valide os controles. A atualização reexecutada em Python é o caminho comprovado.',note)
    wb.close()


def verify_workbook(path,rows,witness,full=False):
    expected=verify_rows(rows,witness)
    groups=periods(rows)
    wb=openpyxl.load_workbook(path,read_only=True,data_only=True)
    forms=openpyxl.load_workbook(path,read_only=True,data_only=False)
    try:
        first=wb['Resumo']
        if first['A1'].value!='Mercora  /  Revisão de fechamento': raise ValueError('wrong workbook')
        for i,(key,_,formula,is_money) in enumerate(summary_specs(4+len(groups)),5):
            v=first[f'B{i}'].value
            if v is None or (round(v*100) if is_money else v)!=expected[key] or forms['Resumo'][f'B{i}'].value!=formula:
                raise ValueError(f'workbook summary {key} mismatch')
        for idx,(record,g) in enumerate(zip(wb['Fechamento'].iter_rows(min_row=5,values_only=True),groups,strict=True),5):
            if tuple(record)!=(g['month'],g['status'],*(g[k] for k in PERIOD_FIELDS),0):
                raise ValueError(f'workbook period/status {idx} mismatch')
        for idx,r in enumerate(forms['Fechamento'].iter_rows(min_row=5,values_only=True),5):
            if (r[13],r[16])!=period_formula(idx): raise ValueError(f'workbook period formula {idx}')
        for name,arr in [('Exceções',detail(rows,False))]+([('Pedidos',detail(rows,True))] if full else []):
            actual=wb[name].iter_rows(min_row=5,values_only=True)
            formula_rows=forms[name].iter_rows(min_row=5,values_only=True)
            for n,(r,v,f) in enumerate(zip(arr,actual,formula_rows,strict=True),5):
                if tuple(v[:11])!=r or round(v[11]*100)!=r[8] or (f[8],f[9],f[11])!=detail_formula(n):
                    raise ValueError(f'workbook detail {name} line {n} mismatch')
        # Three actual case IDs and all source line amounts, not merely labels.
        for n,c in enumerate(witness['cases'],5):
            got=[wb['Casos'].cell(n,col).value for col in range(1,8)]
            r=c['order']
            if got!=[r[0],r[10],r[5],r[6],r[7],r[8],r[9]]:
                raise ValueError('workbook case mismatch')
        records=[]
        for c in witness['cases']:
            oid=c['order'][0]
            records += [(oid,'items',seq,a,f,None,None,None) for seq,a,f in c['items']]
            records += [(oid,'payments',seq,None,None,a,m,None) for seq,a,m in c['payments']]
        got=list(wb['Casos'].iter_rows(min_row=12,values_only=True))
        if got!=records: raise ValueError('workbook case source records mismatch')
    finally:
        wb.close();forms.close()
    return expected


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--db',type=Path,default=SOURCE)
    p.add_argument('--workbook',type=Path,default=BOOK)
    p.add_argument('--raw',type=Path,help='strict replay of all nine pinned source CSVs')
    p.add_argument('--full',action='store_true',help='include all 99,441 order rows as a separate worksheet')
    p.add_argument('--verify-only',action='store_true')
    a=p.parse_args()
    if a.full and a.workbook.resolve()==BOOK.resolve(): p.error('--full requires a separate --workbook path')
    expected=json.loads(WITNESS.read_text(encoding='utf-8'))
    if a.raw:
        from audit.finance_oracle import evidence
        if evidence(a.raw)!=expected: raise ValueError('raw finance witness mismatch')
    with duckdb.connect(str(a.db),read_only=True) as db: rows=query_orders(db)
    if not a.verify_only: create_workbook(a.workbook,rows,expected,a.full)
    s=verify_workbook(a.workbook,rows,expected,a.full)
    print(json.dumps({'mode':'official raw replay' if a.raw else 'offline pinned source witness',
                      'workbook':a.workbook.name,'xlsx_verified':True,'native_excel_ui_verified':False,
                      'contained_full_detail':a.full,'projection':expected['projection'],
                      'summary':s,'period_status_groups':len(expected['period_status']),
                      'cases_verified':len(expected['cases'])},indent=2,ensure_ascii=False))


if __name__=='__main__':
    main()

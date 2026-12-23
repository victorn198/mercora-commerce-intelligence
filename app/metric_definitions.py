METRICS = {
    "revenue": {
        "label": "Receita de itens",
        "definition": "Soma do preço dos itens selecionados, sem frete.",
        "formula": "SUM(fact_order_items.price)",
        "grain": "Item do pedido",
        "source": "olist_order_items_dataset.csv",
    },
    "orders": {
        "label": "Pedidos",
        "definition": "Inclui pedidos sem itens, exceto quando o filtro de categoria ou vendedor exige um item correspondente.",
        "formula": "COUNT(DISTINCT order_id)",
        "grain": "Pedido",
        "source": "olist_orders_dataset.csv + olist_order_items_dataset.csv",
    },
    "active_customers": {
        "label": "Clientes ativos",
        "definition": "Clientes anonimizados com ao menos um pedido no recorte.",
        "formula": "COUNT(DISTINCT customer_key)",
        "grain": "Cliente",
        "source": "olist_customers_dataset.csv + olist_orders_dataset.csv",
    },
    "average_ticket": {
        "label": "Ticket médio",
        "definition": "Receita de itens dividida pelos pedidos distintos.",
        "formula": "Receita de itens / Pedidos",
        "grain": "Período filtrado",
        "source": "mart_orders",
    },
    "repeat_share": {
        "label": "Participação recorrente",
        "definition": "Parcela dos clientes ativos cuja primeira compra ocorreu antes da janela atual.",
        "formula": "Clientes recorrentes / Clientes ativos",
        "grain": "Cliente por janela",
        "source": "mart_customer_orders",
    },
    "on_time_rate": {
        "label": "Entrega no prazo",
        "definition": "Pedidos entregues até o dia prometido, entre os pedidos com datas de entrega real e estimada.",
        "formula": "Pedidos no prazo / Pedidos com ambas as datas",
        "grain": "Pedido",
        "source": "olist_orders_dataset.csv",
    },
    "cancellation_rate": {
        "label": "Taxa de cancelamento",
        "definition": "Pedidos cancelados ou indisponíveis sobre os pedidos do recorte.",
        "formula": "(Pedidos cancelados + indisponíveis) / Pedidos",
        "grain": "Pedido",
        "source": "olist_orders_dataset.csv",
    },
    "review_score": {
        "label": "Avaliação média",
        "definition": "Média das avaliações disponíveis, calculada uma vez por pedido.",
        "formula": "AVG(review_score por order_id)",
        "grain": "Pedido avaliado",
        "source": "olist_order_reviews_dataset.csv",
    },
}


def calculation_notes(page, lang="pt", state=None, current=None):
    """Human-readable rules beside the chart. Reuse the displayed KPI scope, never a second query."""
    from dash import html

    en = lang == "en"
    def t(pt, english):
        return english if en else pt

    def number(value, digits=0):
        value = f"{value:,.{digits}f}"
        return value if en else value.translate(str.maketrans(",.", ".,"))

    def ratio(a, b, unit):
        if not b:
            return "—"
        return (f"{number(100 * a / b, 2)}%" if unit == "%" else f"R$ {number(a / b, 2)}")

    def entry(title, text):
        return html.Div([html.Dt(title), html.Dd(text)])

    window = page in ("command", "revenue", "retention", "trust")
    historical = page in ("retention", "customers", "trust")
    notes = []
    if window:
        notes += [
            entry(t("Ponto de partida", "Which purchases count?"),
                  t("A compra entra pela data do pedido, incluindo as duas pontas da janela. Comparações usam os dias imediatamente anteriores, em igual quantidade, com os mesmos filtros. Pagamento seleciona o pedido; categoria e UF do vendedor exigem itens correspondentes e restringem a receita a esses itens.",
                    "The purchase date determines inclusion; both ends of the window count. Comparisons use the immediately preceding, equally long window and identical filters. Payment selects orders; category and seller state require matching items and limit revenue to those items.")),
            entry(t("Receita e ticket · R$", "Revenue and order value · BRL"),
                  t("Receita = soma dos preços dos itens, sem frete. Não é lucro, pagamento recebido ou receita líquida. Ticket = receita ÷ pedidos distintos. Um pedido sem itens vale um pedido e R$ 0, salvo se um filtro exigir um item. Sem pedidos, o ticket não existe (—).",
                    "Revenue sums item prices, excluding freight. It is not profit, cash collected or net sales. Average order value = item revenue ÷ distinct orders. An order without items contributes one order and BRL 0 unless an item filter excludes it. Without orders, the average is undefined (—).")),
            entry(t("Qualidade do pedido", "Order outcomes"),
                  t("Pontualidade = pedidos com dia de entrega ≤ dia prometido ÷ pedidos com ambas as datas. Cancelamento = pedidos cancelados ou indisponíveis ÷ todos os pedidos selecionados. A nota média (1–5) pondera cada pedido avaliado uma vez; se há várias notas de um pedido, calculamos primeiro a média delas. Sem base, mostramos —; nenhuma ocorrência em base não vazia é 0%.",
                    "On time = orders delivered on or before the promised calendar day ÷ orders with both dates. Cancellation = canceled or unavailable orders ÷ all selected orders. Average review (1–5) weights each reviewed order once, averaging multiple reviews for the same order first. No denominator is —; no occurrences in a nonempty denominator is 0%.")),
            entry(t("Recorrência não é número de pedidos", "Repeat share is not an order count"),
                  t("Clientes ativos = pessoas anonimizadas distintas com pedido no recorte. Recorrência = ativos cuja primeira compra elegível é anterior ao início da janela ÷ ativos. O grupo sem compra elegível anterior pode incluir quem só teve pedidos cancelados: não é uma contagem de clientes novos pagantes.",
                    "Active customers are distinct pseudonymous buyers with an order in scope. Repeat share = active buyers whose first eligible purchase predates the window ÷ active buyers. Buyers with no earlier eligible purchase can include buyers with only canceled orders; this is not a count of newly paying customers.")),
        ]
    if page in ("command", "trust"):
        notes.append(entry(t("O que explica a variação de receita?", "How is the revenue change split?"),
            t("Efeito do volume = diferença de pedidos × média dos dois tickets. Efeito do ticket = diferença dos tickets × média das duas contagens de pedidos. Os dois efeitos somam a diferença de receita sem arredondar. Sem pedidos em uma das janelas, não há decomposição. É uma identidade matemática, não prova de causa.",
              "Volume effect = difference in order counts × average of the two order values. Ticket effect = difference in average order values × average of the two order counts. Before rounding, both effects sum to the revenue change. If either window has no orders, there is no split. This is arithmetic, not evidence of cause.")))
        notes.append(entry(t("Por que uma categoria aparece na fila?", "Why is a category in the queue?"),
            t("Entre até 20 categorias por receita, priorizamos 35% posição por receita + 40% por baixa pontualidade + 25% por baixa avaliação. Mostramos até 8. Pontualidade <85% sinaliza atraso; senão, nota <4 sinaliza avaliação. Sem dados, a ordenação não penaliza: usa 100% e nota 5 somente para calcular o ranking. São alertas, não causas.",
              "Across up to 20 categories by revenue, priority combines percentile ranks: 35% high revenue + 40% low on-time rate + 25% low review. Up to 8 are shown. On-time below 85% flags delay; otherwise a review below 4 flags rating. Missing data are not penalized: 100% and 5 are used only for ranking. These are signals, not causes.")))
    if page in ("revenue", "trust"):
        notes.append(entry(t("Pagamento ≠ receita", "Payments ≠ revenue"),
            t("O mix soma o valor de todos os registros de pagamento dos pedidos selecionados; um pedido pode ter mais de um meio. Categoria/UF do vendedor limita os itens da receita, não rateia o pagamento. Um pedido pode contribuir em mais de uma categoria: não some seus totais de pedidos ou clientes.",
              "The mix sums all recorded payments on selected orders. An order can use multiple methods. Category/seller filters narrow item revenue, not the allocation of payments. Orders can appear in multiple categories; do not add their order or customer counts.")))
    if historical:
        notes += [
            entry(t("Quem entra no histórico?", "Which orders enter history?"),
                  t("Até a data operacional inclusive, sem pedidos cancelados ou indisponíveis. A janela e os filtros do painel não reduzem a população histórica de clientes e coortes. “Elegível” significa não cancelado nem indisponível, não necessariamente entregue. Notas e entregas são resultados finais observados, não os que já eram conhecidos naquela data.",
                    "Through the operating date inclusive, excluding canceled and unavailable orders. The dashboard window and filters do not narrow customer or cohort history. Eligible means neither canceled nor unavailable, not necessarily delivered. Reviews and delivery use final recorded outcomes, not what was known at the historical cutoff.")),
            entry(t("Coorte · cliente/mês", "Cohort · customer/month"),
                  t("A coorte é o mês da primeira compra elegível. No mês N, retenção = compradores distintos ativos da coorte ÷ tamanho observado da coorte. M0 é 100% por construção. Mês já iniciado sem retorno vale 0%; mês futuro fica vazio. O mês do corte pode estar parcial.",
                    "The cohort is the month of a customer's first eligible order. At month N, retention = distinct active cohort buyers ÷ observed cohort size. M0 is 100% by definition. An observed month without a repeat is 0%; future months stay blank. The cutoff month can be partial.")),
            entry(t("Segmentos RFM · regra, não previsão", "RFM segments · a rule, not a forecast"),
                  t("R mede dias desde a última compra; F conta pedidos elegíveis; M soma o valor dos itens em reais. R e M pontuam a posição relativa de 1 a 5, com empates juntos; F = mínimo(5, pedidos). Regras em ordem: Campeões R≥4/F≥3/M≥4; Leais R≥3/F≥2; Novos R≥4/F=1; Em risco R≤2/F≥2; Hibernando R≤2/F=1; demais, Potenciais. A fila mostra até 12 clientes Em risco ou Hibernando, por receita histórica decrescente; não estima perdas.",
                    "R measures days since last purchase; F counts eligible orders; M sums item revenue in BRL. R and M rank customers on a 1–5 scale, keeping ties together; F = min(5, orders). In order: Champions R≥4/F≥3/M≥4; Loyal R≥3/F≥2; New R≥4/F=1; At risk R≤2/F≥2; Hibernating R≤2/F=1; otherwise Potential. The queue shows at most 12 At risk or Hibernating customers ranked by lifetime revenue; it does not forecast losses.")),
        ]
    if current is not None:
        n = current
        def sample(label, a, b, unit):
            lhs = ("R$ " + number(a, 2)) if unit == "BRL" else number(a)
            return html.Li([html.Strong(label + ": "), f"{lhs} ÷ {number(b)} = {ratio(a, b, unit)}"])
        pattern = "%Y-%m-%d" if en else "%d/%m/%Y"
        examples = html.Div([
            html.H4(t("Confira neste recorte", "Check this selection")),
            html.P(f"{state.start_date.strftime(pattern)} → {state.as_of.strftime(pattern)}"),
            html.Ul([sample(t("Ticket médio", "Average order value"), n["revenue"], n["orders"], "BRL"),
                     sample(t("Pontualidade", "On-time delivery"), n["on_time_orders"], n["delivery_evaluable"], "%"),
                     sample(t("Cancelamento", "Cancellation"), n["cancelled_orders"], n["orders"], "%"),
                     sample(t("Recorrência", "Repeat share"), n["returning_customers"], n["active_customers"], "%")]),
        ], className="rule-examples")
    else:
        examples = None
    source = ("fact_orders · fact_order_items · fact_payments · fact_reviews · mart_orders" if window else "")
    if historical:
        source += (" · " if source else "") + "mart_customer_orders · customers_at · cohorts_at"
    return html.Details([
        html.Summary(t("Como calculamos estes números", "How these numbers are calculated")),
        html.Div([examples, html.Dl(notes),
                  html.P([html.Strong(t("Fonte: ", "Source: ")), html.A("Olist Brazilian E-Commerce Public Dataset", href="https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce", target="_blank", rel="noopener noreferrer"), " · ", source],
                         className="rule-source")], className="rule-body"),
    ], className="calculation-notes", id=f"calculation-notes-{page}")

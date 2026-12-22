# Dicionário de métricas

| Métrica | Definição | Granularidade e fonte |
|---|---|---|
| Receita | Soma de `price` dos itens comprados no período. Frete não integra a receita. | Item, `fact_order_items` / `mart_sales_lines` |
| Pedidos | Contagem distinta de `order_id`, inclusive pedidos sem itens, salvo quando um filtro de categoria ou UF do vendedor exige um item correspondente. | Pedido, `fact_orders` / `mart_orders` |
| Clientes ativos | Clientes anônimos distintos com pedido no período. | Cliente-período, `mart_orders` |
| Ticket médio | Receita dividida pela quantidade de pedidos. | Período filtrado |
| Clientes recorrentes | Participação dos clientes ativos cuja primeira compra ocorreu antes do início da janela. | Cliente-período, `mart_customers` + `mart_orders` |
| Entrega no prazo | Pedidos com dia da entrega menor ou igual ao dia prometido, divididos pelos pedidos com ambas as datas. O horário não antecipa o vencimento para meia-noite; a falta de uma das datas não é atraso. | Pedido entregue, `mart_orders` |
| Avaliação média | Média da nota de avaliação associada ao pedido. | Pedido, `fact_reviews` / `mart_orders` |
| Receita por pagamento | Soma de `payment_value`; exibida como mix de cobrança e não como receita contábil. | Pagamento, `fact_payments` |
| Coorte | Mês da primeira compra do cliente. | Cliente, `mart_customers` |
| Retenção da coorte | Clientes distintos ativos da coorte no mês N sobre o tamanho observado dessa coorte até a data escolhida. | Coorte-mês, `mart_cohorts` |
| Recência | Dias entre a data escolhida e a última compra até essa data. | Cliente, `mart_customers` |
| Frequência | Quantidade de pedidos elegíveis até a data escolhida. | Cliente, `mart_customers` |
| Valor | Receita dos itens dos pedidos elegíveis até a data escolhida. | Cliente, `mart_customers` |

As métricas respeitam data operacional, janela e filtros aplicáveis. Nenhum percentual exibido no aplicativo é digitado manualmente no layout.

## O que muda com a data e com os filtros?

- **Indicadores de janela:** data de compra, UF do cliente, status e pagamento selecionam pedidos, inclusive pedidos sem itens. Categoria e UF do vendedor restringem aos pedidos com itens que atendem a ambos os filtros; somente esses itens contribuem para a receita. Sem esses filtros de item, um pedido sem itens vale um pedido e zero de receita de itens. O mix de pagamento soma os pagamentos registrados dos pedidos selecionados, não a receita dos itens nem o valor líquido após reembolso. A participação recorrente conta clientes ativos cuja primeira compra elegível precede o primeiro dia da janela. Uma segunda compra dentro da própria janela não transforma um cliente adquirido nela em recorrente nesse indicador.
- **Histórico de clientes, segmentos e coortes:** usam todos os pedidos não cancelados nem indisponíveis, do início da base até o dia selecionado, inclusive. A janela e os filtros de item/pagamento não redefinem essa população. No histórico de cliente, UF e cidade correspondem ao pedido elegível mais recente. Notas e entregas são os desfechos finais registrados para os pedidos selecionados; não é uma reconstrução do status conhecido pelo atendimento naquele dia.
- **Coorte mensal:** o mês corrente é parcial, inclusive o denominador do mês zero. Um mês que já começou sem recompra vale 0%; um mês futuro não tem observação (não vale 0%). M0 é 100% por definição.
- **Segmentação RFM:** R e M usam a posição relativa da última compra e da receita total em centavos na população do corte (cinco faixas; empates ficam juntos). F é a contagem de pedidos limitada a 5. “Campeões” exige R≥4, F≥3 e M≥4; “Leais” exige R≥3 e F≥2 dentre os demais. “Novos” têm R≥4 e um pedido; “Em risco”, R≤2 e ao menos dois pedidos; “Hibernando”, R≤2 e um pedido; os demais são “Potenciais”. São regras de priorização, não previsões individuais.

As duas consultas de histórico têm uma [definição SQL comum](../sql/03_history.sql). O [snapshot de encerramento](../sql/04_snapshot.sql) materializa essas consultas para o último dia da análise. [Testes de reconciliação](../tests/test_historical_metrics.py) cobrem dias intermediários e o fechamento.

# Mercora: roteiro de decisão / decision walkthrough

**PT · 90 segundos na revisão local**
1. Abra Visão geral em 31/08/2018, 30 dias. A receita de itens caiu R$ 74.400. O texto separa a variação associada ao ticket daquela associada ao volume, sem sugerir causalidade. Compare os dois períodos; baixe o CSV para reproduzir a conta.
2. Entre em Receita. A categoria líder representa cerca de 14% da receita no recorte padrão. Abra a categoria por teclado ou pelo gráfico; volte e filtre uma UF para conferir como o recorte muda.
3. Entre em Retenção: a janela responde quem já havia comprado; a coorte mostra quem voltou em meses posteriores. Abra as contagens e confira os compradores ativos sobre o total da coorte.
4. Selecione um cliente da fila de recuperação; veja os pedidos até aquela data e volte à fila, preservando idioma, data e filtros. Em Clientes, busque e selecione outro identificador. Não são nomes de pessoas ou previsões de comportamento.
5. Em Data Trust, consulte os testes do snapshot e a fórmula de uma taxa. Uma taxa sem população avaliável aparece como **—** nos indicadores; uma taxa observada de zero continua zero.

**EN · 90 seconds in the local review**
1. Open Overview, August 31, 2018, last 30 days. Inspect the R$74,400 fall in item revenue, its arithmetic volume/value decomposition, and the adjacent date ranges. Download the scoped comparison.
2. Explore Revenue: drill from a category into products, go back, and filter a customer state. Item prices and recorded payment amounts are separate measures.
3. Explore Retention: distinguish existing customers in the selected window from cohort repurchases. Read the counts behind the heatmap without relying on color or hover.
4. Open a queued customer, inspect the eligible orders and return to the same scope. Search and switch to a different anonymized customer.
5. Open Data Trust, inspect the snapshot checks and switch metric definitions. An unavailable denominator is not an observed zero.

## Perguntas de entrevista

### Por que DuckDB?

Ele permite uma camada analitica SQL reproduzivel, rapida e portatil, sem exigir infraestrutura de servidor para esta escala de portfolio. Em producao, os mesmos marts poderiam migrar para um warehouse gerenciado.

### Como voce garantiu que a receita nao fosse duplicada?

A receita e calculada no grao de item e agregada antes de qualquer combinacao com pagamentos ou outras relacoes de um-para-muitos. O pipeline inclui reconciliacao automatica entre fatos e marts.

### O que e dado real e o que e simulado?

Os registros vem da base publica anonimizada da Olist. A empresa Mercora e o contexto operacional sao ficticios. Nenhuma data historica e apresentada como atual.

### Qual decisao o dashboard suporta?

Ele ajuda a priorizar desvios de receita, entrega e retencao; identificar categorias, vendedores e localidades responsaveis; e chegar ao detalhe necessario para uma acao operacional.

### Como voce validaria isso em producao?

Alem dos testes existentes, eu definiria donos de metricas, SLAs de atualizacao, alertas de qualidade, controle de acesso, observabilidade do pipeline e validacao periodica com usuarios de negocio.

## Interview questions

### Why DuckDB?

It provides a fast, portable, and reproducible SQL analytics layer without requiring server infrastructure at portfolio scale. The marts could later move to a managed warehouse.

### How did you prevent duplicated revenue?

Revenue is calculated at item grain and aggregated before joining payments or other one-to-many relationships. Automated reconciliation checks compare facts and marts.

### What is real and what is simulated?

Records come from the public anonymized Olist dataset. Mercora and its operating context are fictional. Historical dates are never presented as current.

### What decision does the application support?

It helps prioritize revenue, delivery, and retention deviations; identify the categories, sellers, and locations responsible; and reach actionable operational detail.

### How would you productionize it?

I would add metric ownership, refresh SLAs, data-quality alerts, access control, pipeline observability, and recurring validation with business users.

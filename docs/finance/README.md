# Conferência de pedidos e recebimentos registrados | Mercora

**[Baixar a planilha Excel](conferencia-pedidos.xlsx)** · [Consulta SQL](../../sql/05_finance_reconciliation.sql) · [Arquivo M](Reconciliacao.m) · [Testemunha independente](../../audit/finance-source-witness.json)

**Pergunta de negócio:** que diferenças entre pedidos, itens/frete e pagamentos registrados devem ser investigadas no fechamento? Este estudo usa dados históricos anonimizados públicos da Olist, não registros bancários, sistema contábil de cliente, saldos a receber ou extratos de cartão.

## Decisão para a área financeira

A diferença assinada observada no universo bruto é **R$ 165.318,88**. Ela não representa prejuízo, fraude, desconto, saldo devedor, custo ou dinheiro efetivamente recebido. A maior parte vem de pedidos sem alguma das fontes: **R$ 162.448,49 (98,26% da diferença líquida assinada)** em 776 pedidos não comparáveis. Os 98.665 pedidos com ambas as fontes têm diferença líquida de **R$ 2.870,39**.

Investigue primeiro os pedidos sem documentação registrada, depois as diferenças comparáveis: solicite confirmação de venda, estornos, taxas, repasses e regras de fechamento à equipe responsável. Nenhum desses documentos foi fornecido na Olist, portanto não é possível demonstrar a causa, o impacto contábil ou uma recuperação financeira.

| Controle da fonte inteira | Observado |
|---|---:|
| Período de compra, todos os status | 04/09/2016–17/10/2018 |
| Pedidos distintos | 99.441 |
| Linhas de itens / pagamento | 112.650 / 103.886 |
| Itens / frete | R$ 13.591.643,70 / R$ 2.251.909,54 |
| Pagamentos registrados | R$ 16.008.872,12 |
| Diferenças positivas / negativas | R$ 165.663,12 / −R$ 344,24 |
| Diferença base (pagamentos − itens − frete) | R$ 165.318,88 |
| Pedidos com saldo não zero | 1.349 |
| Pedidos sem linha de item / pagamento | 775 / 1 |
| Fila de exceções | 1.352 |
| Correspondência comparável exata | 98.089 |

A fila não é a soma simples das contagens: diferenças e ausências se sobrepõem. Três registros de fonte ausente contribuem com diferença base zero, mas não são correspondências comparáveis. O período **não** é o recorte comercial do dashboard Mercora que termina em 31/08/2018.

### Três registros localizáveis nos CSVs

| Pedido (order_id) | Padrão | Resultado em centavos |
|---|---|---:|
| `fbf352b18a26c6a86a53cca922facd25` | 2 itens, 2 pagamentos; agrega cada lado uma vez | 16.080 − 10.980 − 4.174 = **+926** |
| `fc20b8e282da6f3fbcdd3a3cedecb723` | indisponível, 0 itens, 1 pagamento | 378.219 base; comparável **ausente** |
| `262118ce178bb3e4590a3adcf6d62e6b` | 2 itens, 1 pagamento | 12.612 − 11.980 − 5.794 = **−5.162** |

A aba **Casos** disponibiliza os centavos e sequências de cada linha-fonte. Na consulta original, localize pelo order_id em `olist_order_items_dataset.csv` e `olist_order_payments_dataset.csv`, e confirme a data/status em `olist_orders_dataset.csv`. Os IDs são pseudônimos de pedidos da base pública; não há dados de clientes no workbook. A primeira diferença seria duplicada para 1.852 ct se alguém somasse os dois lados de um JOIN direto de 2×2 linhas.

## Abra e use a planilha

O arquivo versionado é uma revisão leve, inteiramente offline, com:
- **Resumo:** células com fórmulas e resultados armazenados, controles de fechamento e próximos passos.
- **Fechamento:** 136 combinações mês × status com todos os pedidos da fonte. Tabela filtrável nativa do Excel.
- **Exceções:** todos os 1.352 pedidos que têm diferença ou fonte ausente, ordenados para revisar ausência primeiro e depois magnitude absoluta. Filtros de tabela, campos inteiros em centavos, residual em fórmula e apresentação em R$. Ausência permanece em branco.
- **Casos** e **Regras:** três reconciliações rastreáveis, critérios, unidades, grão, licença e limitações.
- **Parâmetro:** célula opcional `PastaDados` (sem caminho de máquina incorporado).

O arquivo abre sem conexão, sem macros e sem fórmulas externas. Ele **não** contém consultas Power Query incorporadas nem Tabelas Dinâmicas; a tabela nativa, fórmulas e caches foram verificadas no arquivo .xlsx com Python/OpenXML, não na interface do Excel Desktop. O detalhe completo, por pedido, é reproduzível na versão ampliada abaixo.

### Versão completa e reprodução verificável

Na raiz do mesmo repositório:

```bash
pip install -r requirements.txt
# Conferir a versão entregue sem rede; fonte esperada foi derivada dos CSVs.
python -m tools.finance_reconciliation --verify-only

# Conferir os 9 CSVs oficiais de ponta a ponta e regenerar a planilha leve.
python -m pipeline download
python -m tools.finance_reconciliation --raw data/raw

# Gerar também a aba Pedidos: todos os 99.441 IDs, inclusive correspondências.
python -m tools.finance_reconciliation --raw data/raw --full --workbook conferencia-pedidos-completa.xlsx
```

A rotina aborta em qualquer erro de chave/valor ou diferença contra a testemunha, **sem ajustar o esperado para o observado**. A testemunha contém agregados, hash de projeção integral e três casos. Os nove CSVs brutos são baixados localmente, verificados pelos hashes da distribuição e ignorados pelo Git. A fonte do SQL é o snapshot analítico já publicado; o modo `--raw` verifica que ele coincide com a leitura independente da fonte. O recorte leve é apenas uma apresentação, não uma redução da população auditada.

### Atualização opcional via Power Query (Excel Desktop)

1. Baixe os arquivos públicos com `python -m pipeline download`; o script valida nove hashes e coloca os CSVs em `data/raw`.
2. Abra uma cópia do workbook no Excel Desktop, acesse **Parâmetro** e insira em B4 o caminho da pasta local contendo os CSVs.
3. Em **Dados → Obter Dados → De Outras Fontes → Consulta Nula**, abra o **Editor Avançado**, cole o conteúdo de [Reconciliacao.m](Reconciliacao.m) e nomeie a consulta `ConferenciaOlist`. Autorize apenas os arquivos locais. Carregue em uma **nova** aba, não em Resumo/Fechamento/Exceções.
4. Confira 99.441 linhas, soma `book_delta_cents` = 16.531.888 e 1.352 linhas com `review_class <> "match"`. Valores vazios devem continuar vazios em `comparable_delta_cents` para a fonte ausente. Depois, se desejar, use Inserir → Tabela Dinâmica com mês/status e soma dos campos em centavos.

**A receita M não foi executada no Excel Desktop neste ambiente.** Ela é legível/editável; a atualização da planilha versionada depende da regeneração Python, não de um botão fictício. Não confunda o resultado da consulta manual em uma nova aba com a atualização dos resumos já entregues. A validação independente está em Python/SQL e no gate CI.

## Auditoria e atribuição

[SQL de produção](../../sql/05_finance_reconciliation.sql) agrega itens e pagamentos por pedido antes de unir. [Oráculo](../../audit/finance_oracle.py) lê a distribuição original usando biblioteca padrão, Decimal e estruturas Python independentes; não importa a produção, DuckDB nem planilha. Confere 99.441 linhas (SHA-256 canônico), 136 grupos mês/status, totais, três casos e cada célula monetária do workbook. Os testes rejeitam mistura de grãos e centavos trocados entre dois pedidos sem alterar total.

Fonte: [Olist Brazilian E-Commerce Public Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Caso não comercial de portfólio, sem afiliação à Olist. Derivados da base (xlsx e testemunha) mantêm a licença e atribuição; código MIT do projeto permanece separado. A revisão acrescenta uma conferência ao Mercora, não outro aplicativo.

# Onde conferir os números do Mercora

Uma mesma conta escrita quatro vezes pode repetir o mesmo erro. Por isso, o valor esperado **não** é derivado de outra consulta do dashboard. `source_oracle.py` verifica os hashes dos nove CSVs oficiais Olist, lê os arquivos de comércio necessários com a biblioteca padrão do Python, acumula dinheiro em centavos inteiros e usa SQLite separado. Ele não importa DuckDB nem código do aplicativo ou do pipeline. Só publica contagens, agregados e impressões digitais de conjuntos ordenados, nunca as linhas brutas, chaves de clientes ou avaliações.

**Fonte → compromisso → produto**: [fonte e hashes](source-release.json) → [contratos e recortes](contracts.json) → [referência derivada](source-witness.json) → [verificador](verify.py). O valor observado vem do DuckDB, de quatro Parquets, das consultas de produção e dos mesmos componentes PT/EN que geram os cartões. Os hashes das linhas usam JSON canônico com a ordem de colunas definida em `verify.COLUMNS`; um único centavo alterado na projeção reprova a reconciliação.

### Reproduzir

Na raiz do repositório, com as dependências de `requirements.txt`:

```sh
# Todo PR, sem rede e sem dados privados: comparação com a referência previamente derivada.
python -m audit.verify --report source-audit.json

# Fonte completa: baixar pelo mecanismo oficial do projeto, ou usar o diretório existente.
python -m pipeline download
python -m audit.verify --raw data/raw --report source-audit.json
python -m pytest tests/test_independent_audit.py -q -s
```

O [relatório de fonte completa desta revisão](verified-full-source.json) registra o hash da referência e os grupos comparados. O modo completo falha se faltar um CSV ou se algum byte mudar. O normal **não baixa nem relê a fonte**; o JSON de evidência traz explicitamente o modo executado. O workflow de CI exige o gate antes de avançar à suíte; a opção manual **official_csv_rebuild** faz a leitura integral. O relatório é um artefato do workflow. Proteção da branch/review obrigatório é uma configuração do GitHub, distinta desse gate de CI.

### O que confere

| Parte do produto | Prova e limites |
|---|---|
| Receita, pedidos, ticket, recorrência, cancelamento, pontualidade e notas | Dez recortes, com numeradores, denominadores e ausência de base; contém o último dia sem itens, um estado vazio, atraso observado, nota ausente, filtros de itens/pagamentos/status e períodos históricos. Receita, taxa e contagem não compartilham a mesma unidade. Em cinco recortes há também 160 comparações de valores nos componentes em PT e EN. Os seis testes de navegador exercitam fluxos interativos; isso não diz que foram conferidos 160 números por pixels. |
| Pagamentos, participação e fila de categorias | Valor por categoria e meio de pagamento reconciliado em centavos. O oráculo calcula os três percentis e sinal de cada categoria elegível, confronta o tamanho da fila e a ordem das pontuações do top 8. Empates matemáticos não exigem uma ordem arbitrária entre nomes. |
| Data Trust | A base inteira soma pedidos, clientes distintos, valores dos itens, frete e pagamentos nos mesmos universos do relatório. **96.096** compradores com qualquer pedido no arquivo não são os **94.990** compradores com compra elegível até 31/08. |
| Produtos publicados | Projeções de todas as **99.441** linhas da tabela de pedidos, **112.650** itens, **94.990** históricos elegíveis e **278** células de coorte, no DuckDB **e** nos quatro Parquets. Não são hashes simples do arquivo nem comparação de um derivado com outro: o esperado vem dos arquivos-fonte. |
| RFM, meses e clientes | Todos os clientes, escores/segmentos e células existentes em 15/05/2017, 15/08/2018 e 31/08/2018. Projeções incluem compras, recência, valor e meses futuros ausentes. Compara ainda os 12 casos de recuperação e os dois maiores históricos por corte, inclusive valor máximo de um pedido. |
| Storytelling | A UI distingue “sem compra elegível anterior” de cliente novo pagante. A decomposição volume/ticket tem um teste aritmético separado em `test_decision_briefs.py`; a narração, todos os produtos possíveis, dados geográficos, idioma de cada frase, e todos os filtros imagináveis **não** são cobertos pelo oráculo independente. |

**Por que daria vermelho?** Em cópias descartáveis da base real, excluir pedidos sem itens muda o pedido de 31/08 de 1 para 0; comparar timestamps em vez de dias muda entregas pontuais de **5.681 para 5.425**; ignorar status indisponível muda cancelamentos de **88 para 82**. Alterar um centavo em um único pedido sem mudar a contagem também falha. A suíte mantém os quatro controles negativos. Esses exemplos não são inseridos no produto.

### Alterar uma definição legitimamente

Revise primeiro o significado de negócio: grão, recorte, filtros, numerador, denominador, nulo e unidade. Atualize o contrato com uma nova versão, gere o candidato com `python -m audit.freeze --raw data/raw > candidato.json` e inspecione quais valores mudaram e por quê. Só depois substitua a referência em uma alteração revisada. O verificador **nunca corrige sozinho** um resultado inesperado. Geolocalização e tradução estão incluídas nos hashes da distribuição original, mas não entram nas fórmulas monetárias.

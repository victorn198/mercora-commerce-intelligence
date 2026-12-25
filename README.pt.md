<p align="center">
  <img src="assets/logo.svg" width="54" alt="Mercora Commerce Intelligence">
</p>

<h1 align="center">Mercora Commerce Intelligence</h1>

<p align="center">
  Produto analítico para decisões de receita, retenção, entrega e confiança nos dados.
</p>

<p align="center">
  <a href="https://ba9ba428-78e2-4e6e-ac79-8a6dfe44fc99.plotly.app/?lang=pt"><strong>Versão pública anterior</strong></a>
  · <a href="README.md">English</a>
  · <a href="docs/DEMO_GUIDE.md">Roteiro de 90 segundos</a>
</p>

![Command Center da Mercora](docs/images/pt/command.png)

## O que mudou nesta revisão

A primeira tela mostra **o que mudou nas vendas**, não apenas seis números. Em 31/08/2018, na janela de 30 dias, a receita de itens ficou R$ 74.400 abaixo da janela anterior. Abra **Comparar períodos** para conferir os dois intervalos e baixar o CSV com os filtros usados. A decomposição por volume e ticket é aritmética; não atribui intenção a compradores.

As cinco telas adaptam componentes reais do [Tabler 1.8.5](docs/TABLER_PROVENANCE.md). De Receita, abra uma categoria até chegar aos produtos. Em Retenção, leia as contagens por coorte sem passar o mouse; abra um cliente da fila e retorne sem perder a data. Em Clientes, selecione um dos resultados para ver seus pedidos. Em Data Trust, confira o denominador e a origem da métrica antes de interpretar um zero.

**Estado desta edição:** as capturas abaixo são desta revisão local; o link público continua apontando à versão publicada anteriormente. Para a interação completa, execute a aplicação localmente.

## Extensão financeira: conferência de fechamento em Excel e SQL

[Abra a planilha Excel](docs/finance/conferencia-pedidos.xlsx) · [Caso de negócio, regras e reprodução](docs/finance/README.md). A revisão por pedido da fonte Olist inteira separa ausências de registros e diferenças assinadas, com três casos e verificação independente nos CSVs. Não é conciliação bancária nem valor de prejuízo. Não foi certificado o Excel Desktop/Power Query.

## O desafio de negócio

Líderes de comércio precisam descobrir **o que mudou, quais parcelas explicam a diferença numérica e o que investigar**. Isso é difícil nos arquivos operacionais porque receita, pagamentos, entregas, avaliações e clientes possuem granularidades diferentes.

A Mercora transforma a base anonimizada da Olist em um produto diário que responde:

- Quais categorias, vendedores e regiões estão movendo a receita?
- Atrasos estão prejudicando a experiência do cliente?
- Quais grupos de clientes devem entrar na fila de recuperação?
- É possível confiar nos números e rastrear o cálculo de cada métrica?

## O que a análise encontrou

| Descoberta | Implicação para o negócio |
|---|---|
| Pedidos no prazo têm nota média **4,29**, contra **2,27** nos atrasados | Priorizar categorias de alta receita com piora na entrega antes de ampliar aquisição |
| **2.887 de 94.990 clientes elegíveis (3,04%)** compraram mais de uma vez | Criar jornadas pós-compra entre 30 e 75 dias depois da entrega |
| São Paulo gerou **R$ 5,20 milhões** em receita histórica de itens | Comparar regiões por eficiência e experiência, não apenas por volume |
| Cinco categorias lideram o mix de receita | Monitorar entrega, avaliação e recompra dessas categorias separadamente |

Para conferir, abra Retention em 15/05/2017: a coorte de maio tem 1.665 clientes até aquele dia, não os 3.541 que terá no fim do mês. Meses futuros ficam em branco, não em zero. Consulte a [análise completa](docs/INSIGHTS.md).

## Fluxo de decisão

1. **Command Center** identifica desvios e prioridades.
2. **Revenue Explorer** encontra responsáveis por categoria, geografia, vendedor e pagamento.
3. **Retention** separa aquisição de recorrência usando coortes e RFM.
4. **Customer Explorer** chega ao detalhe anonimizado de cliente e pedido.
5. **Data Trust** apresenta origem, granularidade, reconciliação e definição das métricas.

<p align="center">
  <img src="docs/images/pt/revenue.png" width="49%" alt="Análise de receita">
  <img src="docs/images/pt/retention.png" width="49%" alt="Análise de retenção">
</p>

## Arquitetura e modelagem

```mermaid
flowchart LR
    A[Arquivos CSV da Olist] --> B[Validação em Python]
    B --> C[(Fatos e dimensões no DuckDB)]
    C --> D[Marts analíticos em SQL]
    D --> E[Aplicação Dash e Plotly]
    C --> F[Controles e reconciliação do snapshot]
```

Pedidos, itens e pagamentos permanecem em fatos separados. A receita de itens é agregada antes dos relacionamentos de um-para-muitos, impedindo que parcelas ou múltiplos itens multipliquem valores.

**Cobertura do snapshot:** 99.441 pedidos, 96.096 clientes anonimizados e 112.650 itens na base de origem. A visão de clientes considera pedidos não cancelados e não indisponíveis até a data de compra selecionada, com corte final em 31 de agosto de 2018. Entrega e nota refletem o desfecho registrado, não o que já se sabia naquela data.

## Evidências de engenharia

- Pipeline reproduzível de download, construção, validação e execução.
- Modelo analítico no DuckDB e marts SQL com granularidade explícita.
- Controles de unicidade, integridade, reconciliação, datas e privacidade.
- Testes automatizados para métricas, filtros, drill-down, idiomas, empacotamento e inicialização.
- Interface em português e inglês com idioma persistente e links diretos.
- Marts publicados com identificadores pseudonimizados; CSVs brutos e dados locais não entram no Git.

Consulte o [modelo de dados](docs/DATA_MODEL.md), [dicionário de métricas](docs/METRIC_DICTIONARY.md), [relatório de qualidade](docs/QA.md) e [guia de publicação](docs/DEPLOYMENT.md).

## Executar localmente

```powershell
git clone https://github.com/victorn198/mercora-commerce-intelligence.git
cd mercora-commerce-intelligence
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy .env.example .env
run.cmd -m pipeline validate
run.cmd app.py
```

Acesse `http://127.0.0.1:8050`. O repositório inclui o snapshot analítico anonimizado necessário para a demonstração.

## Dados e licença

A fonte analítica é o [Olist Brazilian E-Commerce Public Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), licenciado sob CC BY-NC-SA 4.0. Este portfólio não comercial não possui vínculo com a Olist. O código usa licença MIT; os artefatos derivados continuam sujeitos à licença da fonte.

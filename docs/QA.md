# Verificar o snapshot e a jornada de demonstração

Mercora é um estudo de portfólio com dados públicos históricos da Olist. A aplicação, as recomendações e as possíveis ações não são evidência de vendas adicionais, de usuários reais ou de uso em produção.

## Conferir o mesmo número no banco e na tela

1. Rode `python -m pipeline validate` para verificar o snapshot e consulte o [relatório de qualidade](../data/processed/quality_report.json). O total de receita dos itens não inclui pagamentos ou frete.
2. Abra o Command Center em português com a data **31/08/2018**. Em 30 dias, a soma dos preços dos itens é **R$ 814.132,53**; em sete dias, **R$ 29.235,98**. Os cards arredondam para reais inteiros. Limpar os filtros restaura os 30 dias. Não confunda esta data de análise com a data da última movimentação de todos os arquivos.
3. A jornada [em Chrome](../tests/test_browser.py) calcula sua expectativa diretamente em `fact_order_items` e `fact_orders`, sem reutilizar a consulta dos cards. Ela clica no filtro, redefine, troca de idioma, abre os cinco espaços e valida um link direto. Uma captura antiga ou o endpoint de saúde não substitui este teste.

## Executar

- Instale `requirements.txt` em um ambiente Python dedicado.
- Verificações sem navegador: `python -m pytest -m "not browser"`.
- Navegador: `RUN_BROWSER_E2E=1 python -m pytest -m browser` (PowerShell: `$env:RUN_BROWSER_E2E="1"; python -m pytest -m browser`). O CI executa ambos no Linux. O Selenium pode localizar o Chrome/driver; para um ambiente offline, informe os executáveis locais compatíveis em `CHROME_BIN` e `CHROMEDRIVER`. Nenhum caminho do Windows é exigido.
- A contagem de testes depende da revisão e dos marcadores selecionados. O relatório da [execução de CI](https://github.com/victorn198/mercora-commerce-intelligence/actions/workflows/ci.yml) é a fonte para uma revisão publicada. Falhas ou testes ignorados não contam como aprovados.

## Comparar custos antes de trocar a arquitetura

`python -m tools.benchmark_dashboard --rounds 7` compara a mesma soma e quantidade de linhas, com o mesmo recorte, na tabela DuckDB e diretamente no Parquet. O programa aborta se os resultados divergirem. Em seguida mede a leitura de KPIs dos dois períodos e a construção do componente Command Center. Alterna a ordem das leituras, publica mediana, mínimo e máximo após o aquecimento, versões e janela. Compare revisões no mesmo host e com o mesmo número de rodadas; estes tempos **não** incluem transporte, renderização pelo navegador, concorrência nem o serviço público. O custo de construir um componente não é o custo de abrir a página.

## Revisão visual

As [capturas PT](images/pt/) e [EN](images/en/) são exemplos do snapshot, não prova de disponibilidade do ambiente publicado. Para alterações de filtros, tradução ou layout, valide o fluxo na aplicação local e registre o tamanho da tela, ação e resultado observado.

## Fluxo de revisão usado nesta mudança

O [mapa ICM](../CONTEXT.md) determina qual parte do projeto é responsável pelo dado ou pela interface. O [PStack, revisão 8dc8b6a](https://github.com/backnotprop/pstack/tree/8dc8b6a4d148e04599f0f09ea5043e7a8f87a343/skills), orientou a execução em seis frentes: integração, métricas, pipeline, interface, pacote e verificação independente. Cada frente trabalhou numa cópia separada; a verificação final usa uma única revisão integrada.

| Decisão | O que foi verificado |
|---|---|
| Manter Dash e DuckDB em vez de trocar a stack | O benchmark alterna leituras de DuckDB e Parquet, confere a mesma receita antes de comparar tempos e separa consulta do custo de montar uma tela. |
| Reprovar uma entrega que parece saudável mas não funciona | A revisão removeu uma macro histórica numa cópia do banco: os testes antigos passavam e a consulta da interface falhava. O validador agora executa a consulta. |
| Não aceitar um relatório de outra base | Um teste enviou um callback real do Dash com `DATA_DIR` alternativo. Antes, a página ignorava o relatório selecionado. Agora ela mostra o resultado daquela base. |
| Mostrar o que a pessoa consegue fazer | A jornada de navegador confere o KPI contra a soma independente dos itens, a seleção por teclado, a troca de idioma e os estados sem pedidos. As imagens só são substituídas após renderizar as dez telas. |

As práticas aplicadas foram `session-pickup`, `architect`, `swarm`, `interrogate`, `tdd`, `benchmark-checklist` e `technical-writing`. O limite de entrega é o do `autopilot-stack`: revisão em PR, sem merge nem publicação da aplicação.


## Revisão do front-end: Tabler + histórias de decisão

A revisão local parte de `67631defa9c80fcbed31d117c471c67b5aee47dd`. As [duas licenças e a origem dos componentes](TABLER_PROVENANCE.md) acompanham o pacote. A decisão de não migrar para outro framework mantém Dash e DuckDB, inclusive a entrada WSGI. As tabelas de origem, os quatro Parquets e o banco publicado continuam iguais.

- **Paridade:** na janela padrão, R$ 814.132,53 de receita de itens e 6.201 pedidos. Uma janela de um dia sem itens ainda contém um pedido; entrega sem observações vira traço, não 0%. No recorte padrão, 5.681 de 6.045 entregas avaliáveis estavam no prazo.
- **Conteúdo:** a decomposição entre volume e ticket é simétrica e aditiva (não causal). A participação recorrente respeita a janela; a prévia da coorte usa o mês de acompanhamento completo, não o mês parcial. O CSV traz as datas das duas janelas e os filtros da exportação.
- **Leitura:** o usuário pode passar da fila de retenção para um caso e retornar sem perder o contexto; a seleção usa a chave estável, não a posição da linha. Em 390×844, o primeiro valor da Visão geral mudou de y=490 para y=439 e o tamanho da fonte de ~18px para 22px. Em desktop o resumo numérico passa a vir depois da conclusão; não há alegação de menor tempo de carregamento.
- **Entrega:** empacotamento independente com verificação dos 39 arquivos permitidos. O WSGI funciona isolado e os testes verificam status, tipo de conteúdo dos recursos do índice e licenças. Os estilos aumentam o total bruto de recursos vinculados no HTML inicial em 42.323 bytes. Não foram adicionados pacotes Python, scripts de terceiros, fontes remotas ou CDN ao runtime.
- **Reprodução:** rode `python -m pytest -m "not browser"` e, com o navegador/driver compatíveis, `RUN_BROWSER_E2E=1 python -m pytest -m browser`. Para construir localmente o bundle independente (sem publicação), use `python -m pipeline package`. Para os artefatos de revisão, `python tools/prepare_review.py DIRETORIO_DAS_CAPTURAS deploy SAIDA` espera `baseline-pt-<rota>-<largura>.png` e `final-pt-<rota>-<largura>.png` em 390 e 1440px. O tour mostra imagens; apenas o pacote local executa consultas e filtros.

### Regras de negócio dentro do produto

Em cada uma das cinco páginas, abra **Como calculamos estes números** (EN: **How these numbers are calculated**) com clique, Enter ou Espaço. As páginas de indicadores reconciliam numeradores e denominadores com os filtros atuais, sem uma segunda consulta. Regras de coorte/RFM descrevem o histórico até a data, não a janela dos cartões. Para conferir a origem, a seção indica o dataset Olist e as tabelas utilizadas. A cobertura em `tests/test_methodology.py` compara a composição com fatos de pedidos e itens e distingue ausência de base de um zero observado.

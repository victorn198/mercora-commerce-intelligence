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

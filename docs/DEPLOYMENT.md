# Publicação

## Execução local reproduzível

```powershell
run.cmd -m pipeline build
run.cmd -m pipeline validate
run.cmd -m pipeline package
run.cmd app.py
```

O endpoint `/health` confirma que o processo responde e informa a data analítica carregada na inicialização. Não reabre o banco a cada chamada nem substitui a validação dos dados ou dos filtros.

## Plotly Cloud

1. Crie uma conta gratuita no Plotly Cloud.
2. Execute `run.cmd -m pipeline validate` e `run.cmd -m pipeline package`.
3. Só para uma publicação intencional: instale o cliente com `run.cmd -m pip install -r requirements-cloud.txt` e, na raiz, execute `tool.cmd plotly app publish --project-path deploy --entrypoint-module wsgi:server`. Empacotar e testar não executam esse comando.
4. Configure `APP_ENV=production` e mantenha `DUCKDB_PATH=data/processed/commerce_app.duckdb`.
5. Publique sem autenticação e valide as cinco áreas, os dois idiomas e os links diretos em uma janela anônima.

O banco DuckDB e os marts compactados são derivados anônimos. Os CSVs brutos permanecem fora do repositório. A atribuição CC BY-NC-SA 4.0 deve continuar visível na aplicação e no README.

## Contrato do pacote local

A [lista de arquivos do runtime](../pipeline/package.py) inclui módulos específicos, CSS, ícones, licenças do código e dos dados e o banco analítico publicado. A configuração do Plotly fica na raiz do pacote. As [dependências de execução](../requirements-runtime.txt) viram `deploy/requirements.txt`; testes, navegador, ferramentas de ingestão e o cliente de publicação não são necessários no servidor. Um arquivo novo em `app/` ou `assets/` só entra após inclusão explícita na lista e revisão. Não entram CSVs brutos, Parquets, manifestos internos, notas, dotfiles, cache ou credenciais.

O comando prepara o pacote em `.mercora-package/next`, verifica o conjunto exato de tabelas e executa os testes de qualidade sobre o snapshot em staging. Só então substitui `deploy/`. A troca usa renomeações no mesmo volume, com uma breve janela entre elas; não deve ser usada para servir tráfego ao vivo. Uma falha de preparo mantém o pacote anterior intacto; uma falha ao promover o novo tenta restaurá-lo automaticamente.

Se houver interrupção abrupta, o próximo empacotamento para, sem sobrescrever `.mercora-package/`. Primeiro confirme que não há uma execução ativa. Se `deploy/` estiver ausente e existir `.mercora-package/previous/`, renomeie `previous/` para `deploy/`. Verifique o pacote recuperado antes de remover a área temporária e repetir o preparo. O teste `python -m pytest -q tests/test_package.py` usa somente destinos temporários e não altera `deploy/`.

## Publicação atual

A aplicação foi publicada e validada em 22/07/2026:

- URL pública: <https://ba9ba428-78e2-4e6e-ac79-8a6dfe44fc99.plotly.app/>
- acesso: público, sem login;
- validação: cinco áreas, links diretos, interface em português e inglês, filtros, drill-down e layout responsivo;
- ponto WSGI: `wsgi:server`.

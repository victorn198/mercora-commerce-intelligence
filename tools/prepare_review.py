"""Prepare private review artifacts; no network calls, service writes or deployment."""
from __future__ import annotations

import argparse
import base64
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

PAGES = {
    "command": ("Visão geral", "Compare as duas janelas e veja as parcelas de volume e ticket na variação de receita."),
    "revenue": ("Receita", "Parta da concentração por categoria e investigue produtos, estados e meios de pagamento."),
    "retention": ("Retenção", "Leia as contagens da coorte. Um mês futuro não é um mês com zero recompra."),
    "customers": ("Clientes", "Selecione um resultado para abrir os pedidos do cliente anônimo na data escolhida."),
    "trust": ("Data Trust", "Confira o snapshot, a fórmula e a população da métrica antes de interpretar o resultado."),
}
HTML = """<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Mercora · revisão visual</title><style>
*{box-sizing:border-box}body{margin:0 auto;max-width:1600px;font:16px/1.5 system-ui,sans-serif;color:#133c30;background:#f5f6f0;padding:clamp(12px,3vw,40px)}header{border-bottom:1px solid #bbcdbd;margin-bottom:15px}h1{font:normal clamp(34px,5vw,62px)/1.04 Georgia,serif;margin:8px 0;letter-spacing:-.055em}h2{font-size:19px}p{max-width:80ch}.tag{font:bold 11px ui-monospace,monospace;letter-spacing:.1em;color:#31614b}.sets,nav{display:flex;gap:5px;align-items:center;flex-wrap:wrap;margin-bottom:8px}button{font:inherit;font-size:14px;border:1px solid #9cb3a2;background:white;border-radius:6px;color:#1c4839;padding:7px 12px;cursor:pointer}button[aria-pressed=true]{background:#193e30;color:white}button:focus-visible{outline:3px solid #6d914b}small{font-size:13px;color:#466551}figure{margin:10px 0}img{display:block;max-width:100%;height:auto;border:1px solid #bdcabe;border-radius:9px}.device{margin-right:6px}figcaption{padding:8px 0;color:#45604d;font-size:14px}footer{font-size:12px;color:#526c5a;margin-top:22px}.hidden{display:none}@media(max-width:650px){button{padding:6px 9px;font-size:13px}}
</style><header><span class="tag">MERCORA / COMMERCE INTELLIGENCE</span><h1>As cinco telas, antes e depois.</h1><p>Capturas reais da aplicação em português. Escolha a tela, a largura e a versão. Para mudar datas, ordenar clientes ou baixar indicadores, use o aplicativo do ZIP.</p></header>
<nav aria-label="Tela">__PAGES__</nav><div class="sets" role="group" aria-label="Tamanho da tela"><small class="device">Tela:</small><button data-device="1440" aria-pressed="true">Desktop</button><button data-device="390" aria-pressed="false">Celular</button></div>
<div class="sets" role="group" aria-label="Versão"><small class="device">Versão:</small><button data-rev="candidate" aria-pressed="true">Nova interface</button><button data-rev="baseline" aria-pressed="false">Anterior</button></div>
<noscript><p>Os controles de comparação precisam de JavaScript. Abaixo está a Visão geral na nova versão para desktop.</p></noscript>
<figure><img id="shot" width="1440" height="900" src="__START__" alt="Visão geral, nova interface, desktop"><figcaption id="caption" aria-live="polite"></figcaption></figure>
<footer>Olist, histórico 2016–2018. A revisão adapta componentes de Tabler 1.8.5. Este arquivo abre sem conexão; não é uma publicação do painel.</footer>
<script type="application/json" id="images">__DATA__</script>
<script>const data=JSON.parse(document.getElementById('images').textContent);const state={page:'command',device:'1440',rev:'candidate'};function update(){for(const k of Object.keys(state)){document.querySelectorAll('[data-'+k+']').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset[k]===state[k])))}const file=state.rev+'-pt-'+state.page+'-'+state.device;const image=document.getElementById('shot');image.src=data.img[file];image.width=Number(state.device);image.height=state.device==='390'?844:900;const label=data.pages[state.page][0]+' · '+(state.rev==='candidate'?'Nova interface':'Anterior')+' · '+state.device+' px';image.alt=label;document.getElementById('caption').textContent=label+'. '+(state.rev==='candidate'?data.pages[state.page][1]:'Captura da versão anterior.');}
for(const k of Object.keys(state)){document.querySelectorAll('[data-'+k+']').forEach(b=>b.addEventListener('click',()=>{state[k]=b.dataset[k];update()}))}update();</script></html>"""

def tour(source, out):
    import json
    images = {}
    for revision in ("baseline", "candidate"):
        for page in PAGES:
            for width in (390,1440):
                name=f"{revision}-pt-{page}-{width}"
                capture = "final" if revision == "candidate" else "baseline"
                image=(source/f"{capture}-pt-{page}-{width}.png").read_bytes()
                if image[:8] != b"\x89PNG\r\n\x1a\n":
                    raise ValueError(name)
                images[name]="data:image/png;base64,"+base64.b64encode(image).decode("ascii")
    data={"pages":PAGES,"img":images}
    nav="".join(f'<button data-page="{k}" aria-pressed="{str(k=="command").lower()}">{v[0]}</button>' for k,v in PAGES.items())
    (out/"Mercora-tour.html").write_text(HTML.replace("__START__",images["candidate-pt-command-1440"]).replace("__DATA__",json.dumps(data,ensure_ascii=False)).replace("__PAGES__",nav),encoding="utf-8")

def runtime(folder, out):
    # Only the integrated, allowlisted runtime. Do not ship caches created by smoke tests.
    from sys import path
    path.insert(0,str(Path(__file__).resolve().parents[1]))
    from pipeline.package import RUNTIME_FILES
    paths=sorted((*RUNTIME_FILES,'data/processed/commerce_app.duckdb','data/processed/quality_report.json','requirements.txt','plotly-cloud.toml'))
    instructions="""MERCORA · EDIÇÃO DE REVISÃO

Extraia TODO o ZIP para uma pasta sua. Este é o aplicativo de verdade, com o
snapshot processado da Olist. Não há dados brutos, chaves nem contas a configurar.
Não é preciso alterar a aplicação pública.

WINDOWS: instale Python 3.12 (64 bits) se ainda não estiver disponível pelo
lançador py. Dê dois cliques em INICIAR-WINDOWS.cmd. Na primeira vez ele
cria .venv nesta pasta e baixa as dependências de requirements.txt. Aguarde a
indicação Running on e abra http://127.0.0.1:8050/. Depois disso pode usar
sem conexão. Para parar, feche a janela do servidor.

LINUX / macOS, com Python 3.12:
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r runtime/requirements.txt
python runtime/app.py
Abra http://127.0.0.1:8050/.

Olist é um conjunto histórico (2016–2018), não um feed em tempo real.
Dependências de terceiros e dados: consulte LICENSE, DATA_LICENSE.md e
assets/vendor/tabler/* dentro de runtime.
"""
    cmd="""@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\\Scripts\\python.exe" (
  echo Primeira execucao: criando ambiente local com Python 3.12.
  py -3.12 -m venv .venv
  if errorlevel 1 goto fail
)
if not exist ".venv\\mercora-deps-v1.ok" (
  echo Instalando as dependencias fixadas. E preciso internet nesta etapa.
  ".venv\\Scripts\\python.exe" -m pip install -r runtime\\requirements.txt
  if errorlevel 1 goto fail
  echo ok>".venv\\mercora-deps-v1.ok"
)
echo Abra http://127.0.0.1:8050 no navegador quando aparecer Running on.
".venv\\Scripts\\python.exe" runtime\\app.py
if errorlevel 1 goto fail
exit /b 0
:fail
echo Nao foi possivel iniciar. Consulte LEIA-ME.txt e o erro acima.
pause
exit /b 1
"""
    with ZipFile(out/"Mercora-app.zip","w",ZIP_DEFLATED,compresslevel=6) as z:
        z.writestr("Mercora/LEIA-ME.txt",instructions.encode("utf-8-sig"))
        z.writestr("Mercora/INICIAR-WINDOWS.cmd",cmd.replace("\n","\r\n").encode("ascii"))
        for relative in paths:
            z.write(folder/relative,"Mercora/runtime/"+relative)
        if z.testzip(): raise ValueError("archive integrity")

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("screens",type=Path)
    parser.add_argument("runtime",type=Path)
    parser.add_argument("output",type=Path)
    a=parser.parse_args();a.output.mkdir(parents=True,exist_ok=True);tour(a.screens,a.output);runtime(a.runtime,a.output)

"""API Gateway do HelpDesk TI.

É o único contêiner exposto para fora do Docker. Ele:
- serve a tela (index.html, app.js, estilo.css);
- encaminha cada rota para o serviço certo, olhando o começo do caminho;
- responde 503 com mensagem clara se o serviço estiver fora do ar;
- mostra em /saude quais serviços estão no ar;
- junta a documentação dos serviços em /docs.

Ele não confere o token: quem confere é cada serviço, antes de responder.
"""
import asyncio
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, Request, Response
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import FileResponse, JSONResponse

from comum.config import DOCS_ATIVA
from comum.seguranca_http import CabecalhosDeSeguranca

log = logging.getLogger("gateway")
WEB = Path(__file__).parent / "web"

# Nome de cada serviço e onde ele está (no Docker, pelo nome do contêiner)
SERVICOS = {
    "usuarios": ("Usuários", os.getenv("USUARIOS_URL", "http://localhost:8001")),
    "inventario": ("Inventário", os.getenv("INVENTARIO_URL", "http://localhost:8002")),
    "chamados": ("Chamados", os.getenv("CHAMADOS_URL", "http://localhost:8003")),
}

# Começo do caminho -> serviço que atende
ROTAS = {
    "auth": "usuarios",
    "usuarios": "usuarios",
    "ativos": "inventario",
    "chamados": "chamados",
    "notificacoes": "chamados",
}

TIMEOUT_SEGUNDOS = float(os.getenv("TIMEOUT_SEGUNDOS", "5"))
CABECALHOS_IDA = ("authorization", "content-type", "accept")   # só o necessário vai para o serviço
CABECALHOS_VOLTA = ("content-type", "www-authenticate")
METODOS = ["GET", "POST", "PUT", "PATCH", "DELETE"]


@asynccontextmanager
async def ciclo_de_vida(app: FastAPI):
    async with httpx.AsyncClient(timeout=TIMEOUT_SEGUNDOS) as http:
        app.state.http = http
        yield


app = FastAPI(title="HelpDesk TI · API Gateway", version="3.0.0", lifespan=ciclo_de_vida,
              docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(CabecalhosDeSeguranca)


# ---------- tela ----------

@app.get("/", include_in_schema=False)
def tela_inicial():
    return FileResponse(WEB / "index.html")


@app.get("/app.js", include_in_schema=False)
def script():
    return FileResponse(WEB / "app.js", media_type="text/javascript")


@app.get("/estilo.css", include_in_schema=False)
def estilo():
    return FileResponse(WEB / "estilo.css", media_type="text/css")


# ---------- saúde ----------

@app.get("/saude")
async def saude(request: Request):
    """Mostra se cada serviço está no ar."""
    async def conferir(base: str) -> str:
        try:
            r = await request.app.state.http.get(f"{base}/saude", timeout=2)
            return "no ar" if r.status_code == 200 else f"com erro ({r.status_code})"
        except httpx.RequestError:
            return "fora do ar"

    situacoes = await asyncio.gather(*(conferir(base) for _, base in SERVICOS.values()))
    return {"gateway": "no ar", "servicos": dict(zip(SERVICOS, situacoes))}


# ---------- documentação (junta a de todos os serviços) ----------

if DOCS_ATIVA:
    @app.get("/openapi.json", include_in_schema=False)
    async def openapi(request: Request):
        junto = {"openapi": "3.1.0", "info": {"title": "HelpDesk TI (microsserviços)", "version": "3.0.0"},
                 "paths": {}, "components": {"schemas": {}, "securitySchemes": {}}}
        for _, base in SERVICOS.values():
            try:
                parte = (await request.app.state.http.get(f"{base}/openapi.json", timeout=2)).json()
            except (httpx.RequestError, ValueError):
                continue  # serviço fora do ar: as rotas dele ficam de fora
            junto["paths"].update({caminho: v for caminho, v in parte.get("paths", {}).items() if caminho != "/saude"})
            for chave in ("schemas", "securitySchemes"):
                junto["components"][chave].update(parte.get("components", {}).get(chave, {}))
        return junto

    @app.get("/docs", include_in_schema=False)
    def docs():
        return get_swagger_ui_html(openapi_url="/openapi.json", title="HelpDesk TI · API")


# ---------- encaminhamento ----------

async def encaminhar(request: Request, servico: str) -> Response:
    nome, base = SERVICOS[servico]
    cabecalhos = {k: v for k, v in request.headers.items() if k in CABECALHOS_IDA}
    # Endereço real de quem chamou (o serviço de Usuários usa no limite de tentativas de login).
    # O valor é sempre trocado aqui, então o cliente não consegue falsificá-lo.
    cabecalhos["x-forwarded-for"] = request.client.host if request.client else ""
    try:
        resposta = await request.app.state.http.request(
            request.method, base + request.url.path, params=list(request.query_params.multi_items()),
            content=await request.body(), headers=cabecalhos,
        )
    except httpx.RequestError as erro:
        log.warning("Serviço de %s não respondeu: %s", nome, erro)
        return JSONResponse(status_code=503, content={"detail": f"O serviço de {nome} está fora do ar. Tente de novo em instantes."})
    volta = {k: v for k, v in resposta.headers.items() if k in CABECALHOS_VOLTA}
    return Response(content=resposta.content, status_code=resposta.status_code, headers=volta)


@app.api_route("/{prefixo}", methods=METODOS, include_in_schema=False)
@app.api_route("/{prefixo}/{resto:path}", methods=METODOS, include_in_schema=False)
async def rotear(prefixo: str, request: Request):
    servico = ROTAS.get(prefixo)
    if servico is None:
        return JSONResponse(status_code=404, content={"detail": "Rota não encontrada."})
    return await encaminhar(request, servico)

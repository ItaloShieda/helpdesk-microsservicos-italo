"""API Gateway do HelpDesk TI.

É o único contêiner exposto para fora do Docker. Ele:
- encaminha cada rota de API para o serviço certo, olhando o começo do caminho;
- encaminha o resto (a tela: index.html, app.js, estilo.css) para o contêiner frontend;
- responde 503 com mensagem clara se o serviço estiver fora do ar;
- usa um disjuntor (circuit breaker) para não ficar esperando por um serviço que caiu;
- mostra em /saude quais serviços estão no ar;
- junta a documentação dos serviços em /docs.

Ele não confere o token: quem confere é cada serviço, antes de responder.
"""
import asyncio
import logging
import os
import time
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request, Response
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import JSONResponse

from comum.config import DOCS_ATIVA
from comum.seguranca_http import CabecalhosDeSeguranca

log = logging.getLogger("gateway")

# Nome de cada serviço de API e onde ele está (no Docker, pelo nome do contêiner)
SERVICOS = {
    "usuarios": ("Usuários", os.getenv("USUARIOS_URL", "http://localhost:8001")),
    "inventario": ("Inventário", os.getenv("INVENTARIO_URL", "http://localhost:8002")),
    "chamados": ("Chamados", os.getenv("CHAMADOS_URL", "http://localhost:8003")),
    "notificacoes": ("Notificações", os.getenv("NOTIFICACOES_URL", "http://localhost:8004")),
}
# O contêiner da tela (Nginx com os arquivos estáticos)
FRONTEND = ("Tela", os.getenv("FRONTEND_URL", "http://localhost:8005"))
DESTINOS = {**SERVICOS, "frontend": FRONTEND}

# Começo do caminho -> serviço que atende
ROTAS = {
    "auth": "usuarios",
    "usuarios": "usuarios",
    "ativos": "inventario",
    "chamados": "chamados",
    "notificacoes": "notificacoes",
}

TIMEOUT_SEGUNDOS = float(os.getenv("TIMEOUT_SEGUNDOS", "5"))
# Conectar a um serviço da rede interna leva milissegundos: se passar de 1 s, ele está fora do ar.
# Já a resposta de um serviço no ar pode demorar mais (até TIMEOUT_SEGUNDOS).
TEMPO_LIMITE = httpx.Timeout(TIMEOUT_SEGUNDOS, connect=1.0)
TEMPO_LIMITE_SAUDE = httpx.Timeout(2.0, connect=1.0)
CABECALHOS_IDA = ("authorization", "content-type", "accept")   # só o necessário vai para o serviço
CABECALHOS_VOLTA = ("content-type", "www-authenticate", "cache-control")
METODOS = ["GET", "POST", "PUT", "PATCH", "DELETE"]

# ---------- disjuntor (circuit breaker) ----------
# Quando um serviço falha, o disjuntor "desarma": por alguns segundos, o gateway responde 503
# na hora, sem tentar falar com ele. Depois da pausa, a próxima requisição tenta de novo; se
# der certo, o disjuntor volta ao normal. Assim, ninguém fica esperando por um serviço que caiu,
# e as tentativas presas não atrasam os pedidos para os serviços que estão no ar.
PAUSA_DISJUNTOR = float(os.getenv("PAUSA_DISJUNTOR_SEGUNDOS", "5"))
fora_do_ar_ate: dict[str, float] = {}


def disjuntor_desarmado(servico: str) -> bool:
    return time.monotonic() < fora_do_ar_ate.get(servico, 0)


def registrar(servico: str, funcionou: bool) -> None:
    if funcionou:
        fora_do_ar_ate.pop(servico, None)
    else:
        fora_do_ar_ate[servico] = time.monotonic() + PAUSA_DISJUNTOR


def indisponivel(nome: str) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": f"O serviço de {nome} está fora do ar. Tente de novo em instantes."})


@asynccontextmanager
async def ciclo_de_vida(app: FastAPI):
    async with httpx.AsyncClient(timeout=TEMPO_LIMITE) as http:
        app.state.http = http
        yield


app = FastAPI(title="HelpDesk TI · API Gateway", version="3.0.0", lifespan=ciclo_de_vida,
              docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(CabecalhosDeSeguranca)


# ---------- saúde ----------

@app.get("/saude")
async def saude(request: Request):
    """Mostra se cada serviço está no ar."""
    async def conferir(servico: str, base: str) -> str:
        if disjuntor_desarmado(servico):
            return "fora do ar"
        try:
            r = await request.app.state.http.get(f"{base}/saude", timeout=TEMPO_LIMITE_SAUDE)
        except httpx.RequestError:
            registrar(servico, funcionou=False)
            return "fora do ar"
        if r.status_code == 200:
            registrar(servico, funcionou=True)
            return "no ar"
        return f"com erro ({r.status_code})"

    situacoes = await asyncio.gather(*(conferir(servico, base) for servico, (_, base) in DESTINOS.items()))
    return {"gateway": "no ar", "servicos": dict(zip(DESTINOS, situacoes))}


# ---------- documentação (junta a de todos os serviços) ----------

if DOCS_ATIVA:
    @app.get("/openapi.json", include_in_schema=False)
    async def openapi(request: Request):
        junto = {"openapi": "3.1.0", "info": {"title": "HelpDesk TI (microsserviços)", "version": "3.0.0"},
                 "paths": {}, "components": {"schemas": {}, "securitySchemes": {}}}
        for servico, (_, base) in SERVICOS.items():
            if disjuntor_desarmado(servico):
                continue
            try:
                parte = (await request.app.state.http.get(f"{base}/openapi.json", timeout=TEMPO_LIMITE_SAUDE)).json()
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
    nome, base = DESTINOS[servico]
    if disjuntor_desarmado(servico):
        return indisponivel(nome)  # caiu há pouco: responde na hora, sem esperar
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
        log.warning("Serviço de %s não respondeu: %s %s", nome, type(erro).__name__, erro)
        registrar(servico, funcionou=False)
        return indisponivel(nome)
    registrar(servico, funcionou=True)
    volta = {k: v for k, v in resposta.headers.items() if k in CABECALHOS_VOLTA}
    return Response(content=resposta.content, status_code=resposta.status_code, headers=volta)


@app.get("/", include_in_schema=False)
async def tela(request: Request):
    return await encaminhar(request, "frontend")


@app.api_route("/{prefixo}", methods=METODOS, include_in_schema=False)
@app.api_route("/{prefixo}/{resto:path}", methods=METODOS, include_in_schema=False)
async def rotear(prefixo: str, request: Request):
    servico = ROTAS.get(prefixo)
    if servico is None:
        if request.method != "GET":
            return JSONResponse(status_code=404, content={"detail": "Rota não encontrada."})
        servico = "frontend"  # o que não é API é arquivo da tela (app.js, estilo.css...)
    return await encaminhar(request, servico)

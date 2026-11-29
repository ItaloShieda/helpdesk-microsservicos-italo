import httpx
import pytest
from fastapi.testclient import TestClient

from app import main
from app.main import DESTINOS, app

# Porta de cada serviço nos endereços padrão (http://localhost:8001 etc.)
PORTAS = {httpx.URL(base).port: nome for nome, (_, base) in DESTINOS.items()}


class ServicosFalsos:
    """Faz o papel dos serviços e da tela: responde dizendo quem atendeu."""

    def __init__(self):
        self.fora_do_ar: set[str] = set()
        self.pedidos: list[httpx.Request] = []

    def __call__(self, pedido: httpx.Request) -> httpx.Response:
        self.pedidos.append(pedido)
        servico = PORTAS[pedido.url.port]
        if servico in self.fora_do_ar:
            raise httpx.ConnectError("conexão recusada", request=pedido)
        if servico == "frontend":  # o contêiner da tela devolve os arquivos estáticos
            return httpx.Response(200, text=f"arquivo {pedido.url.path}",
                                  headers={"content-type": "text/plain", "cache-control": "no-cache"})
        if pedido.url.path == "/openapi.json":
            return httpx.Response(200, json={"paths": {f"/{servico}": {}, "/saude": {}},
                                             "components": {"securitySchemes": {"HTTPBearer": {"type": "http"}}}})
        return httpx.Response(200, json={"atendido_por": servico, "caminho": pedido.url.path,
                                         "busca": str(pedido.url.query, "utf-8")})


@pytest.fixture
def servicos():
    return ServicosFalsos()


@pytest.fixture
def cliente(servicos):
    main.fora_do_ar_ate.clear()  # cada teste começa com o disjuntor armado
    with TestClient(app) as c:
        app.state.http = httpx.AsyncClient(transport=httpx.MockTransport(servicos))
        yield c

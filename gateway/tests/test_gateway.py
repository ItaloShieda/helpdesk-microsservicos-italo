from pathlib import Path

import pytest

from app import main
from tests.conftest import PORTAS


@pytest.mark.parametrize("caminho, servico", [
    ("/auth/login", "usuarios"), ("/auth/eu", "usuarios"), ("/usuarios", "usuarios"), ("/usuarios/3", "usuarios"),
    ("/ativos", "inventario"), ("/ativos/1", "inventario"),
    ("/chamados", "chamados"), ("/chamados/painel", "chamados"), ("/chamados/5/status", "chamados"),
    ("/notificacoes", "notificacoes"),
])
def test_encaminha_para_o_servico_certo(cliente, caminho, servico):
    r = cliente.get(caminho)
    assert r.json()["atendido_por"] == servico and r.json()["caminho"] == caminho


def test_repassa_metodo_corpo_busca_e_token(cliente, servicos):
    cliente.patch("/chamados/1/status?x=1", json={"status": "resolvido"}, headers={"Authorization": "Bearer abc"})
    pedido = servicos.pedidos[-1]
    assert pedido.method == "PATCH" and pedido.url.query == b"x=1"
    assert pedido.headers["authorization"] == "Bearer abc"
    assert pedido.content == b'{"status":"resolvido"}'


def test_nao_repassa_cabecalhos_desnecessarios(cliente, servicos):
    cliente.get("/chamados", headers={"Cookie": "sessao=1", "X-Forwarded-For": "1.2.3.4"})
    pedido = servicos.pedidos[-1]
    assert "cookie" not in pedido.headers
    # o X-Forwarded-For é sempre o endereço real, nunca o que o cliente mandou
    assert pedido.headers["x-forwarded-for"] != "1.2.3.4"


def test_rota_desconhecida(cliente, servicos):
    assert cliente.post("/admin").status_code == 404
    assert servicos.pedidos == []


def test_servico_fora_do_ar_responde_503(cliente, servicos):
    servicos.fora_do_ar.add("inventario")
    r = cliente.get("/ativos")
    assert r.status_code == 503 and r.json()["detail"].startswith("O serviço de Inventário está fora do ar")
    # os outros continuam funcionando
    assert cliente.get("/usuarios").status_code == 200
    assert cliente.get("/chamados").status_code == 200


def test_disjuntor_responde_na_hora_depois_de_uma_falha(cliente, servicos):
    servicos.fora_do_ar.add("inventario")
    assert cliente.get("/ativos").status_code == 503
    antes = len(servicos.pedidos)
    # nos próximos segundos, o gateway nem tenta falar com o Inventário: responde 503 na hora
    assert cliente.get("/ativos").status_code == 503
    assert cliente.get("/saude").json()["servicos"]["inventario"] == "fora do ar"
    assert not [p for p in servicos.pedidos[antes:] if PORTAS[p.url.port] == "inventario"]
    # e os outros serviços não são afetados
    assert cliente.get("/chamados").status_code == 200


def test_disjuntor_tenta_de_novo_depois_da_pausa(cliente, servicos, monkeypatch):
    monkeypatch.setattr(main, "PAUSA_DISJUNTOR", 0)  # pausa zerada: a próxima requisição já tenta de novo
    servicos.fora_do_ar.add("inventario")
    assert cliente.get("/ativos").status_code == 503
    servicos.fora_do_ar.clear()  # o serviço voltou
    assert cliente.get("/ativos").status_code == 200


def test_saude_mostra_cada_servico(cliente, servicos):
    servicos.fora_do_ar.add("inventario")
    assert cliente.get("/saude").json() == {
        "gateway": "no ar", "servicos": {"usuarios": "no ar", "inventario": "fora do ar", "chamados": "no ar",
                                         "notificacoes": "no ar", "frontend": "no ar"}}


def test_docs_junta_as_rotas_dos_servicos(cliente):
    paths = cliente.get("/openapi.json").json()["paths"]
    assert set(paths) == {"/usuarios", "/inventario", "/chamados", "/notificacoes"}


# ---------- segurança ----------

def test_requisicao_grande_demais_nem_chega_no_servico(cliente, servicos):
    r = cliente.post("/chamados", content="x" * 70000, headers={"Content-Type": "application/json"})
    assert r.status_code == 413 and servicos.pedidos == []


def test_cabecalhos_de_seguranca_na_tela(cliente):
    r = cliente.get("/")
    assert "script-src 'self'" in r.headers["content-security-policy"]
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"


def test_tela_escapa_o_html():
    js = (Path(__file__).parents[2] / "frontend" / "web" / "app.js").read_text(encoding="utf-8")
    assert "const esc =" in js and "onclick" not in js


@pytest.mark.parametrize("caminho", ["/", "/app.js", "/tema.js", "/estilo.css"])
def test_tela_vem_do_conteiner_frontend(cliente, servicos, caminho):
    r = cliente.get(caminho)
    assert r.status_code == 200 and PORTAS[servicos.pedidos[-1].url.port] == "frontend"
    assert servicos.pedidos[-1].url.path == caminho
    assert r.headers["cache-control"] == "no-cache"  # repassado: sempre a versão atual da tela
    assert "script-src 'self'" in r.headers["content-security-policy"]  # o gateway protege a tela

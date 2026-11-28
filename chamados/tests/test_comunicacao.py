"""Chamadas pela rede: token repassado, timeout e serviço fora do ar."""


def abrir(cliente, headers, ativo_id=1):
    return cliente.post("/chamados", headers=headers,
                        json={"titulo": "PC não liga", "descricao": "Nada acontece", "prioridade": "alta", "ativo_id": ativo_id})


def test_repassa_o_token_do_usuario(cliente, contas, servicos):
    abrir(cliente, contas["ana"]["headers"])
    pedido = servicos.pedidos[-1]
    assert pedido.url.path == "/ativos/1"
    assert pedido.headers["authorization"] == f"Bearer {contas['ana']['token']}"


def test_inventario_fora_do_ar_responde_503(cliente, contas, servicos):
    servicos.fora_do_ar.add("inventario")
    r = abrir(cliente, contas["ana"]["headers"])
    assert r.status_code == 503
    assert "Inventário está fora do ar" in r.json()["detail"]


def test_inventario_lento_passa_do_timeout(cliente, contas, servicos):
    servicos.lentos.add("inventario")
    assert abrir(cliente, contas["ana"]["headers"]).status_code == 503


def test_usuarios_fora_do_ar_atribuir_responde_503(cliente, contas, servicos):
    cid = abrir(cliente, contas["ana"]["headers"]).json()["id"]
    servicos.fora_do_ar.add("usuarios")
    r = cliente.patch(f"/chamados/{cid}/atribuir", headers=contas["carla"]["headers"], json={"tecnico_id": 4})
    assert r.status_code == 503 and "Usuários está fora do ar" in r.json()["detail"]
    # e o chamado não foi alterado
    assert cliente.get(f"/chamados/{cid}", headers=contas["carla"]["headers"]).json()["status"] == "aberto"


def test_com_inventario_fora_o_resto_continua_funcionando(cliente, contas, servicos):
    abrir(cliente, contas["ana"]["headers"])
    servicos.fora_do_ar.update({"inventario", "usuarios"})
    h = contas["carla"]["headers"]
    assert cliente.get("/chamados", headers=h).status_code == 200
    assert cliente.get("/chamados/painel", headers=h).json()["total"] == 1
    # chamado sem equipamento não precisa do Inventário
    r = cliente.post("/chamados", headers=contas["ana"]["headers"],
                     json={"titulo": "Sem internet", "descricao": "Não navega", "prioridade": "media"})
    assert r.status_code == 201

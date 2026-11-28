from datetime import datetime, timedelta, timezone

import jwt

ATIVO = {"patrimonio": "PAT-1", "tipo": "computador", "descricao": "Desktop", "setor": "TI"}


def test_saude(cliente):
    assert cliente.get("/saude").json()["status"] == "ok"


def test_tecnico_cadastra_ativo_e_filtra_por_setor(cliente, contas):
    h = contas["carla"]
    cliente.post("/ativos", headers=h, json={"patrimonio": "PAT-1", "tipo": "impressora", "descricao": "HP", "setor": "RH"})
    cliente.post("/ativos", headers=h, json={"patrimonio": "PAT-2", "tipo": "computador", "descricao": "Dell", "setor": "TI"})
    assert len(cliente.get("/ativos", params={"setor": "RH"}, headers=h).json()) == 1


def test_obter_ativo_por_id(cliente, contas):
    """É esta rota que o serviço de Chamados usa para conferir o equipamento."""
    aid = cliente.post("/ativos", headers=contas["carla"], json=ATIVO).json()["id"]
    assert cliente.get(f"/ativos/{aid}", headers=contas["ana"]).json()["patrimonio"] == "PAT-1"


def test_ativo_inexistente(cliente, contas):
    assert cliente.get("/ativos/999", headers=contas["ana"]).status_code == 404


def test_patrimonio_repetido(cliente, contas):
    cliente.post("/ativos", headers=contas["carla"], json=ATIVO)
    assert cliente.post("/ativos", headers=contas["carla"], json=ATIVO).status_code == 422


# ---------- segurança ----------

def test_rotas_exigem_login(cliente):
    assert cliente.get("/ativos").status_code == 401
    assert cliente.get("/ativos/1").status_code == 401
    assert cliente.post("/ativos", json=ATIVO).status_code == 401


def test_token_assinado_com_outro_segredo(cliente):
    agora = datetime.now(timezone.utc)
    falso = jwt.encode({"sub": "1", "perfil": "admin", "iss": "helpdesk-ti", "iat": agora, "exp": agora + timedelta(hours=1)},
                       "segredo-de-outra-pessoa-com-mais-de-32-caracteres", algorithm="HS256")
    assert cliente.post("/ativos", headers={"Authorization": f"Bearer {falso}"}, json=ATIVO).status_code == 401


def test_solicitante_nao_cadastra_ativo(cliente, contas):
    assert cliente.post("/ativos", headers=contas["ana"], json=ATIVO).status_code == 403


def test_campo_extra_e_recusado(cliente, contas):
    assert cliente.post("/ativos", headers=contas["carla"], json={**ATIVO, "id": 50}).status_code == 422


def test_cabecalhos_de_seguranca(cliente, contas):
    r = cliente.get("/ativos", headers=contas["ana"])
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["cache-control"] == "no-store"

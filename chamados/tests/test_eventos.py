"""Os eventos vão para a fila, e a fila fora do ar não impede o chamado."""
from datetime import datetime

from tests.test_chamados import abrir


def test_cada_passo_publica_o_seu_evento(cliente, contas, ativo, fila):
    cid = abrir(cliente, contas, ativo).json()["id"]
    tec = contas["carla"]["headers"]
    cliente.patch(f"/chamados/{cid}/atribuir", headers=tec, json={"tecnico_id": contas["carla"]["id"]})
    cliente.post(f"/chamados/{cid}/comentarios", headers=tec, json={"texto": "Troquei a fonte."})   # não gera evento
    cliente.patch(f"/chamados/{cid}/status", headers=tec, json={"status": "resolvido"})
    assert [e["tipo"] for e in fila.eventos] == ["ChamadoAberto", "ChamadoAtribuido", "ChamadoResolvido"]
    assert all(e["chamado_id"] == cid for e in fila.eventos)


def test_evento_leva_a_hora_em_que_aconteceu(cliente, contas, ativo, fila, monkeypatch):
    publicados = []
    monkeypatch.setattr(fila, "xadd", lambda nome, campos, **opcoes: publicados.append(campos))
    abrir(cliente, contas, ativo)
    assert abs((datetime.now() - datetime.fromisoformat(publicados[0]["quando"])).total_seconds()) < 5


def test_fila_fora_do_ar_o_chamado_abre_mesmo_assim(cliente, contas, ativo, fila):
    fila.fora_do_ar = True
    r = abrir(cliente, contas, ativo)
    assert r.status_code == 201
    assert cliente.get(f"/chamados/{r.json()['id']}", headers=contas["ana"]["headers"]).status_code == 200
    tec = contas["carla"]["headers"]
    r = cliente.patch(f"/chamados/{r.json()['id']}/atribuir", headers=tec, json={"tecnico_id": contas["carla"]["id"]})
    assert r.json()["status"] == "em_atendimento"
    assert fila.eventos == []

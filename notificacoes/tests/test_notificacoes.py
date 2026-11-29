"""Os eventos da fila viram avisos, cada um para a pessoa certa, sem perder nem repetir."""
import threading
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError

from app import consumidor
from app.modelos import Notificacao
from tests.conftest import FilaFalsa, evento


def avisos(sessoes) -> list[Notificacao]:
    with sessoes() as db:
        return list(db.scalars(select(Notificacao).order_by(Notificacao.id)))


def ler(fila: FilaFalsa) -> None:
    """Roda o leitor da fila até acabarem os eventos novos."""
    consumidor.rodar(fila, fila.parar)


def test_saude(cliente):
    assert cliente.get("/saude").json()["status"] == "ok"


def test_cada_evento_vira_um_aviso_para_a_pessoa_certa(sessoes):
    with sessoes() as db:
        aberto = consumidor.gravar(db, "1-0", evento("ChamadoAberto", chamado_id=7, solicitante_id=2,
                                                     prazo_sla="2026-11-28T14:00:00"))
        atribuido = consumidor.gravar(db, "2-0", evento("ChamadoAtribuido", chamado_id=7, tecnico_id=4))
        resolvido = consumidor.gravar(db, "3-0", evento("ChamadoResolvido", chamado_id=7, solicitante_id=2))
    assert (aberto.destinatario_id, aberto.mensagem) == (2, "Seu chamado #7 foi aberto. Prazo: 28/11 14:00.")
    assert (atribuido.destinatario_id, atribuido.mensagem) == (4, "O chamado #7 foi atribuído a você.")
    assert resolvido.destinatario_id == 2 and "resolvido" in resolvido.mensagem


def test_aviso_guarda_a_hora_do_evento(sessoes):
    """Se o aviso chegar atrasado (serviço fora do ar), a hora continua a de quando aconteceu."""
    with sessoes() as db:
        aviso = consumidor.gravar(db, "1-0", evento("ChamadoAtribuido", quando="2026-11-01T08:30:00", chamado_id=1, tecnico_id=4))
    assert aviso.criada_em == datetime(2026, 11, 1, 8, 30)


def test_mesmo_evento_duas_vezes_vira_um_aviso_so(sessoes):
    e = evento("ChamadoAtribuido", chamado_id=1, tecnico_id=4)
    with sessoes() as db:
        assert consumidor.gravar(db, "1-0", e) is not None
        assert consumidor.gravar(db, "1-0", e) is None
    assert len(avisos(sessoes)) == 1


def test_leitor_grava_e_confirma_os_eventos(sessoes):
    fila = FilaFalsa(threading.Event(), novos=[
        ("1-0", evento("ChamadoAberto", chamado_id=1, solicitante_id=2, prazo_sla="2026-11-28T14:00:00")),
        ("2-0", evento("ChamadoAtribuido", chamado_id=1, tecnico_id=4)),
    ])
    ler(fila)
    assert fila.confirmados == ["1-0", "2-0"]
    assert [a.tipo for a in avisos(sessoes)] == ["ChamadoAberto", "ChamadoAtribuido"]
    assert consumidor.situacao["fila"] == "lendo"


def test_evento_invalido_e_descartado_sem_travar_a_fila(sessoes):
    fila = FilaFalsa(threading.Event(), novos=[
        ("1-0", {"tipo": "ChamadoAberto", "dados": "isto não é json", "quando": "ontem"}),
        ("2-0", evento("ChamadoAtribuido", chamado_id=1, tecnico_id=4)),
    ])
    ler(fila)
    assert fila.confirmados == ["1-0", "2-0"]
    assert len(avisos(sessoes)) == 1


def test_fila_fora_do_ar_o_leitor_tenta_de_novo(sessoes):
    fila = FilaFalsa(threading.Event(), falhas=2, novos=[("1-0", evento("ChamadoAtribuido", chamado_id=1, tecnico_id=4))])
    ler(fila)
    assert fila.confirmados == ["1-0"]
    assert len(avisos(sessoes)) == 1


def test_banco_fora_do_ar_nao_confirma_e_o_evento_nao_se_perde(sessoes, monkeypatch):
    gravar_de_verdade, tentativas = consumidor.gravar, []

    def gravar_com_banco_fora_na_primeira(db, evento_id, campos):
        tentativas.append(evento_id)
        if len(tentativas) == 1:
            raise OperationalError("INSERT", {}, Exception("banco fora do ar"))
        return gravar_de_verdade(db, evento_id, campos)

    monkeypatch.setattr(consumidor, "gravar", gravar_com_banco_fora_na_primeira)
    fila = FilaFalsa(threading.Event(), novos=[("1-0", evento("ChamadoAtribuido", chamado_id=1, tecnico_id=4))])
    ler(fila)
    assert tentativas == ["1-0", "1-0"]   # foi entregue de novo, porque não tinha sido confirmado
    assert fila.confirmados == ["1-0"]
    assert len(avisos(sessoes)) == 1


# ---------- API ----------

def test_sem_token_responde_401(cliente):
    assert cliente.get("/notificacoes").status_code == 401


def test_cada_um_ve_so_as_proprias_notificacoes(cliente, sessoes, contas):
    with sessoes() as db:
        consumidor.gravar(db, "1-0", evento("ChamadoAberto", chamado_id=1, solicitante_id=2, prazo_sla="2026-11-28T14:00:00"))
    minhas = cliente.get("/notificacoes", headers=contas["ana"]).json()
    assert [a["chamado_id"] for a in minhas] == [1]
    assert cliente.get("/notificacoes", headers=contas["bia"]).json() == []


def test_avisos_ficam_em_ordem_de_chegada(cliente, sessoes, contas):
    with sessoes() as db:
        for i in range(1, 4):
            consumidor.gravar(db, f"{i}-0", evento("ChamadoAtribuido", chamado_id=i, tecnico_id=4))
        assert db.scalar(select(func.count(Notificacao.id))) == 3
    assert [a["chamado_id"] for a in cliente.get("/notificacoes", headers=contas["carla"]).json()] == [1, 2, 3]

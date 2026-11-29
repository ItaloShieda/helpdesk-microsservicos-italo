"""Lê os eventos da fila e grava os avisos.

Roda numa thread, junto com a API do serviço, usando um grupo de leitura do Redis Streams:
1. cria o grupo "notificacoes" na fila, se ainda não existir, a partir do primeiro evento;
2. relê os eventos que recebeu e não confirmou (o serviço pode ter caído no meio);
3. espera os eventos novos;
4. para cada evento, grava o aviso e só então confirma (XACK).

Se este serviço cair, os eventos ficam esperando na fila e são lidos quando ele voltar.
Se o mesmo evento chegar duas vezes, o aviso não é gravado de novo (evento_id é único).
"""
import json
import logging
import threading
from datetime import datetime

import redis
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import CONSUMIDOR
from app.database import SessionLocal
from app.modelos import Notificacao
from comum.fila import FILA

GRUPO = "notificacoes"
ESPERA_MS = 2000      # quanto tempo cada leitura espera por eventos novos
PAUSA_SEGUNDOS = 2    # espera antes de tentar de novo, se a fila ou o banco cair
log = logging.getLogger("notificacoes.consumidor")
situacao = {"fila": "sem fila configurada"}   # aparece no /saude deste serviço


def montar_aviso(tipo: str, dados: dict) -> tuple[int, str] | None:
    """Para cada tipo de evento: quem recebe o aviso e o texto."""
    cid = dados["chamado_id"]
    if tipo == "ChamadoAberto":
        prazo = datetime.fromisoformat(dados["prazo_sla"])
        return dados["solicitante_id"], f"Seu chamado #{cid} foi aberto. Prazo: {prazo:%d/%m %H:%M}."
    if tipo == "ChamadoAtribuido":
        return dados["tecnico_id"], f"O chamado #{cid} foi atribuído a você."
    if tipo == "ChamadoResolvido":
        return dados["solicitante_id"], f"Seu chamado #{cid} foi resolvido. Confirme se está tudo certo."
    return None   # tipo que não gera aviso


def gravar(db: Session, evento_id: str, campos: dict) -> Notificacao | None:
    """Grava o aviso de um evento. Devolve None se o evento não gera aviso ou se já foi gravado."""
    dados = json.loads(campos["dados"])
    aviso = montar_aviso(campos["tipo"], dados)
    if aviso is None:
        return None
    destinatario_id, mensagem = aviso
    notificacao = Notificacao(
        evento_id=evento_id, tipo=campos["tipo"], chamado_id=dados["chamado_id"], destinatario_id=destinatario_id,
        mensagem=mensagem, criada_em=datetime.fromisoformat(campos["quando"]),
    )
    db.add(notificacao)
    try:
        db.commit()
    except IntegrityError:   # o mesmo evento chegou de novo
        db.rollback()
        return None
    return notificacao


def processar(fila: redis.Redis, db: Session, entradas: list) -> None:
    for evento_id, campos in entradas:
        try:
            gravar(db, evento_id, campos)
        except (KeyError, TypeError, ValueError):
            # Evento fora do formato: tentar de novo não adianta, então ele é descartado
            log.error("Evento %s descartado (formato inválido): %s", evento_id, campos)
        fila.xack(FILA, GRUPO, evento_id)   # só confirma depois de gravar


def criar_grupo(fila: redis.Redis) -> None:
    try:
        fila.xgroup_create(FILA, GRUPO, id="0", mkstream=True)
    except redis.ResponseError as erro:
        if "BUSYGROUP" not in str(erro):   # BUSYGROUP: o grupo já existe
            raise


def rodar(fila: redis.Redis, parar: threading.Event) -> None:
    situacao["fila"] = "conectando"
    em_dia = False   # já releu os eventos que tinha recebido e não confirmado?
    while not parar.is_set():
        try:
            if not em_dia:
                criar_grupo(fila)
                pendentes = fila.xreadgroup(GRUPO, CONSUMIDOR, {FILA: "0"})   # "0": recebidos e não confirmados
                with SessionLocal() as db:
                    processar(fila, db, pendentes[0][1] if pendentes else [])
                em_dia = True
                situacao["fila"] = "lendo"
            novos = fila.xreadgroup(GRUPO, CONSUMIDOR, {FILA: ">"}, count=50, block=ESPERA_MS)   # ">": ainda não lidos
            if novos:
                with SessionLocal() as db:
                    processar(fila, db, novos[0][1])
        except (redis.RedisError, SQLAlchemyError) as erro:
            # Fila ou banco fora do ar: nada é confirmado, então nenhum evento se perde
            situacao["fila"] = "sem conexão"
            log.warning("Leitura da fila parou (%s: %s). Tentando de novo em %s s.", type(erro).__name__, erro, PAUSA_SEGUNDOS)
            em_dia = False
            parar.wait(PAUSA_SEGUNDOS)

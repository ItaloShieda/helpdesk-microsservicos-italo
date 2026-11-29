"""Eventos dos chamados (os pontos marcados com "# vira evento" no monólito).

O serviço de Chamados não grava mais os avisos: ele só publica na fila o que
aconteceu (ChamadoAberto, ChamadoAtribuido, ChamadoResolvido). Quem grava os
avisos é o serviço de Notificações, que lê a fila no tempo dele. Se ele estiver
fora do ar, os eventos esperam na fila.

Publicar não pode travar nem impedir o chamado: se a própria fila estiver fora do
ar, o chamado é gravado do mesmo jeito e o evento fica só no log.
"""
import json
import logging
from datetime import datetime

import redis
from redis.backoff import NoBackoff
from redis.retry import Retry

from app.config import FILA_URL
from comum.fila import FILA

log = logging.getLogger("chamados.eventos")

# A fila fica na rede interna: se não responder em 1 s, está fora do ar (e não tenta de novo).
fila = redis.Redis.from_url(
    FILA_URL, socket_connect_timeout=1, socket_timeout=1, retry=Retry(NoBackoff(), 0),
) if FILA_URL else None


def publicar(tipo: str, **dados) -> None:
    if fila is None:
        return
    evento = {"tipo": tipo, "dados": json.dumps(dados, default=str), "quando": datetime.now().isoformat()}
    try:
        fila.xadd(FILA, evento, maxlen=10_000, approximate=True)   # guarda os últimos ~10 mil eventos
    except redis.RedisError as erro:
        log.warning("Evento %s do chamado %s não foi publicado: %s", tipo, dados.get("chamado_id"), erro)

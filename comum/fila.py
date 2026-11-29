"""A fila de eventos entre Chamados e Notificações (Redis Streams).

O contrato entre os dois serviços é só este: o nome da fila e o formato do evento.
- Chamados publica: {"tipo": "ChamadoAberto", "dados": "<json>", "quando": "<data e hora>"}
- Notificações lê, grava o aviso e confirma (XACK).

A senha não fica no código: vem de um arquivo criado pelo contêiner `segredo`.
Sem FILA_HOST (nos testes ou sem Docker), não há fila.
"""
import os
from pathlib import Path
from urllib.parse import quote

FILA = "eventos-chamados"
TIPOS = ("ChamadoAberto", "ChamadoAtribuido", "ChamadoResolvido")


def url_da_fila() -> str | None:
    host = os.getenv("FILA_HOST")
    if not host:
        return None
    senha = Path(os.getenv("FILA_SENHA_ARQUIVO", "/segredo/fila")).read_text().strip()
    return f"redis://:{quote(senha)}@{host}:6379/0"

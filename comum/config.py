"""Configurações comuns, lidas das variáveis de ambiente."""
import logging
import os
import secrets
from pathlib import Path

log = logging.getLogger("helpdesk")


def _ler_segredo() -> str:
    """Todos os serviços precisam do MESMO segredo para conferir os tokens.

    1. Se o `.env` define JWT_SEGREDO, usa ele.
    2. Senão, lê o arquivo criado pelo contêiner `segredo` do docker compose
       (um segredo aleatório, gerado uma vez e compartilhado entre os serviços).
    3. Senão (rodando um serviço sozinho, sem Docker), gera um aleatório.
    """
    segredo = os.getenv("JWT_SEGREDO", "")
    arquivo = os.getenv("JWT_SEGREDO_ARQUIVO", "")
    if not segredo and arquivo and Path(arquivo).exists():
        segredo = Path(arquivo).read_text().strip()
    if len(segredo) < 32:
        log.warning("JWT_SEGREDO ausente ou curto; usando um segredo aleatório só para este serviço.")
        segredo = secrets.token_urlsafe(48)
    return segredo


JWT_SEGREDO = _ler_segredo()
JWT_ALGORITMO = "HS256"
JWT_EMISSOR = "helpdesk-ti"
TOKEN_MINUTOS = int(os.getenv("TOKEN_MINUTOS", "60"))

# Tamanho máximo do corpo de uma requisição (em bytes)
TAMANHO_MAXIMO_REQUISICAO = 64 * 1024

DOCS_ATIVA = os.getenv("DOCS", "1") == "1"

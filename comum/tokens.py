"""Criação e validação dos tokens JWT.

Só o serviço de Usuários CRIA tokens (no login). Os serviços de Usuários,
Inventário e Chamados LEEM tokens, usando o mesmo segredo. O gateway não
usa este arquivo: ele nem conhece o segredo.
"""
import logging
import os
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt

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
PERFIS = ("solicitante", "tecnico", "admin")


class TokenInvalido(Exception):
    pass


def criar(usuario_id: int, perfil: str) -> tuple[str, datetime]:
    agora = datetime.now(timezone.utc)
    expira = agora + timedelta(minutes=TOKEN_MINUTOS)
    dados = {"sub": str(usuario_id), "perfil": perfil, "iat": agora, "exp": expira, "iss": JWT_EMISSOR}
    return jwt.encode(dados, JWT_SEGREDO, algorithm=JWT_ALGORITMO), expira


def ler(token: str) -> tuple[int, str]:
    """Devolve (id do usuário, perfil) do token, ou lança TokenInvalido."""
    try:
        dados = jwt.decode(
            token, JWT_SEGREDO, algorithms=[JWT_ALGORITMO], issuer=JWT_EMISSOR,
            options={"require": ["exp", "iat", "sub", "iss", "perfil"]},
        )
        if dados["perfil"] not in PERFIS:
            raise TokenInvalido()
        return int(dados["sub"]), dados["perfil"]
    except (jwt.PyJWTError, ValueError) as erro:
        raise TokenInvalido() from erro

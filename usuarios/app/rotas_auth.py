"""Login. É o único lugar do sistema que cria tokens."""
import re
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator
from sqlalchemy.orm import Session

from app import limite, senhas, servico
from app.database import get_db
from app.esquemas import UsuarioSaida
from app.modelos import Usuario
from comum import tokens
from comum.autenticacao import NAO_AUTENTICADO, UsuarioLogado, usuario_atual

router = APIRouter(prefix="/auth", tags=["Autenticação"])


class Login(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr
    senha: str = Field(min_length=1, max_length=128)


class TokenSaida(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expira_em: datetime
    usuario: UsuarioSaida


@router.post("/login", response_model=TokenSaida)
def login(dados: Login, request: Request, db: Session = Depends(get_db)):
    email = dados.email.lower()
    # Atrás do gateway, o endereço real do cliente vem no cabeçalho X-Forwarded-For
    chave = f"{email}|{request.client.host if request.client else '-'}"
    if limite.bloqueado(chave):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Muitas tentativas. Tente de novo em alguns minutos.")

    usuario = servico.buscar_por_email(db, email)
    # Confere a senha mesmo sem usuário, para o tempo de resposta não revelar se o e-mail existe
    senha_ok = senhas.conferir(dados.senha, usuario.senha_hash if usuario else senhas.HASH_FALSO)
    if not usuario or not senha_ok or not usuario.ativo:
        limite.registrar_falha(chave)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "E-mail ou senha inválidos.")

    limite.limpar(chave)
    token, expira = tokens.criar(usuario.id, usuario.perfil)
    return TokenSaida(access_token=token, expira_em=expira, usuario=UsuarioSaida.model_validate(usuario))


class TrocaDeSenha(BaseModel):
    model_config = ConfigDict(extra="forbid")
    senha_atual: str = Field(min_length=1, max_length=128)
    senha_nova: str = Field(min_length=8, max_length=128)

    @field_validator("senha_nova")
    @classmethod
    def senha_forte(cls, senha: str) -> str:
        if not (re.search(r"[A-Za-z]", senha) and re.search(r"\d", senha)):
            raise ValueError("A senha precisa ter letras e números.")
        return senha


@router.patch("/senha", status_code=204)
def trocar_senha(dados: TrocaDeSenha, logado: UsuarioLogado = Depends(usuario_atual), db: Session = Depends(get_db)):
    """Cada usuário troca a própria senha, confirmando a senha atual."""
    usuario = db.get(Usuario, logado.id)
    if usuario is None or not usuario.ativo:
        raise NAO_AUTENTICADO
    if not senhas.conferir(dados.senha_atual, usuario.senha_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "A senha atual está errada.")
    usuario.senha_hash = senhas.gerar_hash(dados.senha_nova)
    db.commit()


@router.get("/eu", response_model=UsuarioSaida)
def quem_sou_eu(logado: UsuarioLogado = Depends(usuario_atual), db: Session = Depends(get_db)) -> Usuario:
    # Aqui o banco de usuários está à mão, então também confere se a conta continua ativa
    usuario = db.get(Usuario, logado.id)
    if usuario is None or not usuario.ativo:
        raise NAO_AUTENTICADO
    return usuario

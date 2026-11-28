"""Notificações dos chamados (abertura, atribuição e resolução).

Ficaram dentro do serviço de Chamados, no mesmo banco, porque só os chamados
geram avisos. "Enviar" é gravar o aviso (simula e-mail ou SMS).
"""
from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.esquemas import NotificacaoSaida
from app.modelos import Notificacao
from comum.autenticacao import UsuarioLogado, usuario_atual


def notificar(db: Session, tipo: str, destinatario_id: int, mensagem: str) -> Notificacao:
    aviso = Notificacao(tipo=tipo, destinatario_id=destinatario_id, mensagem=mensagem, criada_em=datetime.now())
    db.add(aviso)
    db.commit()
    db.refresh(aviso)
    return aviso


def listar(db: Session, destinatario_id: int) -> list[Notificacao]:
    consulta = select(Notificacao).where(Notificacao.destinatario_id == destinatario_id).order_by(Notificacao.id)
    return list(db.scalars(consulta))


router = APIRouter(prefix="/notificacoes", tags=["Notificações"])


@router.get("", response_model=list[NotificacaoSaida])
def minhas_notificacoes(usuario: UsuarioLogado = Depends(usuario_atual), db: Session = Depends(get_db)):
    """Cada usuário vê só as próprias notificações."""
    return listar(db, usuario.id)

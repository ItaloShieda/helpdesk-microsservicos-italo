from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.esquemas import NotificacaoSaida
from app.modelos import Notificacao
from comum.autenticacao import UsuarioLogado, usuario_atual

router = APIRouter(prefix="/notificacoes", tags=["Notificações"])


@router.get("", response_model=list[NotificacaoSaida])
def minhas_notificacoes(usuario: UsuarioLogado = Depends(usuario_atual), db: Session = Depends(get_db)):
    """Cada usuário vê só as próprias notificações."""
    consulta = select(Notificacao).where(Notificacao.destinatario_id == usuario.id).order_by(Notificacao.id)
    return list(db.scalars(consulta))

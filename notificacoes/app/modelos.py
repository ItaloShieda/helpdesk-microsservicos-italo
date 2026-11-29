from datetime import datetime

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Notificacao(Base):
    __tablename__ = "notificacoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Id do evento na fila. É único: se o mesmo evento chegar duas vezes, não vira dois avisos.
    evento_id: Mapped[str] = mapped_column(String(40), unique=True)
    tipo: Mapped[str] = mapped_column(String(40))
    # Ids de outros serviços (Chamados e Usuários), sem chave estrangeira
    chamado_id: Mapped[int]
    destinatario_id: Mapped[int] = mapped_column(index=True)
    mensagem: Mapped[str] = mapped_column(String(300))
    # Quando o fato aconteceu no serviço de Chamados (não quando o aviso foi gravado)
    criada_em: Mapped[datetime] = mapped_column(DateTime)

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class NotificacaoSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tipo: str
    chamado_id: int
    destinatario_id: int
    mensagem: str
    criada_em: datetime

"""Cria os chamados de exemplo quando o banco está vazio (só para aula).

Os ids de usuários e equipamentos são os que os serviços de Usuários e de
Inventário criam nos dados de exemplo deles. Aqui não há chamada HTTP, porque
na hora de subir os outros serviços podem ainda não estar no ar.
"""
from sqlalchemy.orm import Session

from app import eventos, repositorio, servico
from app.esquemas import ChamadoCriar

ANA, BRUNO, CARLA = 2, 3, 4      # ids no serviço de Usuários
COMPUTADOR, IMPRESSORA = 1, 2    # ids no serviço de Inventário


def carregar(db: Session) -> None:
    if repositorio.listar(db):
        return
    c1 = servico.registrar(db, ChamadoCriar(titulo="Computador não liga", descricao="Apertei o botão e nada acontece.",
                                            prioridade="alta", ativo_id=COMPUTADOR), ANA)
    servico.registrar(db, ChamadoCriar(titulo="Impressora atolando papel", descricao="Atola a cada 3 folhas.",
                                       prioridade="media", ativo_id=IMPRESSORA), BRUNO)
    servico.registrar(db, ChamadoCriar(titulo="Acesso ao sistema de RH", descricao="Preciso de acesso para a nova estagiária.",
                                       prioridade="baixa"), BRUNO)
    c1.tecnico_id, c1.status = CARLA, "em_atendimento"
    repositorio.salvar(db, c1)
    eventos.publicar("ChamadoAtribuido", chamado_id=c1.id, tecnico_id=CARLA)

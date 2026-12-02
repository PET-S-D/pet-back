"""
Máquina de estados do Caso (S3-01).

Define quais transições de estado cada papel pode fazer. O "papel" não é só o
perfil do usuário: depende também da relação dele com o caso — ser o
especialista da unidade de destino ou ser o criador (APS) do caso.
"""

from django.contrib.auth import get_user_model

from .models import Caso

User = get_user_model()
Estado = Caso.Estado

# Papéis reconhecidos pela máquina de estados.
ESPECIALISTA_DESTINO = "ESPECIALISTA_DESTINO"
CRIADOR = "CRIADOR"
# Convidado para a discussão: participa (vê/comenta/chat) mas não transiciona.
CONVIDADO = "CONVIDADO"

# Transições permitidas: papel -> { estado_atual: [estados_novos_permitidos] }.
TRANSICOES = {
    ESPECIALISTA_DESTINO: {
        Estado.ABERTO: [Estado.EM_DISCUSSAO, Estado.RECUSADO],
        Estado.EM_DISCUSSAO: [
            Estado.AGUARDANDO_REUNIAO,
            Estado.AGUARDANDO_COMPLEMENTO,
            Estado.ENCERRADO,
        ],
        Estado.AGUARDANDO_REUNIAO: [Estado.EM_DISCUSSAO, Estado.ENCERRADO],
        Estado.AGUARDANDO_COMPLEMENTO: [Estado.EM_DISCUSSAO],
    },
    CRIADOR: {
        # A APS que abriu o caso responde a um pedido de complemento,
        # devolvendo o caso para a discussão.
        Estado.AGUARDANDO_COMPLEMENTO: [Estado.EM_DISCUSSAO],
    },
}

# Estados novos que exigem um motivo/justificativa obrigatório (auditado).
ESTADOS_QUE_EXIGEM_MOTIVO = {
    Estado.AGUARDANDO_COMPLEMENTO,  # S3-03: solicitar complemento
    Estado.RECUSADO,  # S3-04: recusar caso
}


def papel_no_caso(user, caso):
    """Retorna o papel do usuário neste caso, ou None se não tiver papel."""
    if (
        getattr(user, "perfil", None) == User.Perfil.ESPECIALIZADO
        and user.unidade_id is not None
        and user.unidade_id == caso.unidade_destino_id
    ):
        return ESPECIALISTA_DESTINO
    if user.id == caso.criador_id:
        return CRIADOR
    # Convidado explícito para a discussão (participante pleno, sem transição).
    if caso.participantes_extra.filter(id=user.id).exists():
        return CONVIDADO
    return None


def transicoes_disponiveis(user, caso):
    """Lista os estados para os quais o usuário pode mover o caso agora."""
    papel = papel_no_caso(user, caso)
    if papel is None:
        return []
    return list(TRANSICOES.get(papel, {}).get(caso.estado, []))


def pode_transicionar(user, caso, novo_estado):
    """True se o usuário pode mover o caso para `novo_estado` a partir do atual."""
    return novo_estado in transicoes_disponiveis(user, caso)

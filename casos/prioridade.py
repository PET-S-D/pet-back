"""
Priorização de casos: SLA por estado, escore de risco e nível.

Sinais simples e explicáveis (sem "caixa-preta"):
  - tempo parado (desde a última atualização) relativo ao SLA do estado;
  - reincidência do prontuário (quando disponível no objeto).

Usado na fila/ordenção, nos badges da listagem e no painel "pendentes hoje".
"""

from django.conf import settings
from django.utils import timezone

from .models import Caso

# SLA (dias) por estado antes de "vencer". Estados finais não têm SLA.
SLA_PADRAO = {
    Caso.Estado.ABERTO: 3,
    Caso.Estado.EM_DISCUSSAO: 7,
    Caso.Estado.AGUARDANDO_COMPLEMENTO: 5,
    Caso.Estado.AGUARDANDO_REUNIAO: 10,
}

# Estados em que cada papel precisa agir (painel "pendentes hoje").
ACAO_ESPECIALIZADO = {
    Caso.Estado.ABERTO,
    Caso.Estado.EM_DISCUSSAO,
    Caso.Estado.AGUARDANDO_REUNIAO,
}
ACAO_CRIADOR = {Caso.Estado.AGUARDANDO_COMPLEMENTO}


def _sla_dias(estado):
    conf = getattr(settings, "SLA_CASOS_DIAS", None) or {}
    return conf.get(estado, SLA_PADRAO.get(estado))


def dias_parado(caso):
    """Dias desde a última atualização do caso."""
    return max((timezone.now() - caso.updated_at).days, 0)


def sla_status(caso):
    """'ok' | 'atencao' | 'vencido' conforme o tempo parado vs o SLA do estado."""
    limite = _sla_dias(caso.estado)
    if limite is None:
        return "ok"  # estados finais (encerrado/recusado)
    d = dias_parado(caso)
    if d >= limite:
        return "vencido"
    if d >= limite * 0.7:
        return "atencao"
    return "ok"


def escore(caso, reincidencia=0):
    """Escore de risco 0–100 (maior = mais urgente)."""
    limite = _sla_dias(caso.estado)
    if limite is None:
        return 0
    razao = dias_parado(caso) / max(limite, 1)
    valor = min(razao, 2.0) * 50  # 0..100 pelo tempo parado
    valor += min(reincidencia, 3) * 10  # bônus por reincidência
    return int(round(min(valor, 100)))


def nivel(escore_valor, sla):
    """'alta' | 'media' | 'baixa' a partir do escore e do SLA."""
    if sla == "vencido" or escore_valor >= 70:
        return "alta"
    if escore_valor >= 40 or sla == "atencao":
        return "media"
    return "baixa"


def resumo(caso, reincidencia=0):
    """Pacote pronto para o serializer."""
    s = sla_status(caso)
    e = escore(caso, reincidencia)
    return {
        "dias_parado": dias_parado(caso),
        "sla": s,
        "escore": e,
        "prioridade": nivel(e, s),
    }


def precisa_acao(user, caso):
    """True se o caso aguarda ação do usuário (pelo papel no caso)."""
    perfil = getattr(user, "perfil", None)
    if perfil == user.Perfil.APS and caso.criador_id == user.id:
        return caso.estado in ACAO_CRIADOR
    if (
        perfil == user.Perfil.ESPECIALIZADO
        and caso.unidade_destino_id == user.unidade_id
    ):
        return caso.estado in ACAO_ESPECIALIZADO
    return False

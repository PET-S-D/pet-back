"""
Geração automática de notificações em eventos de caso (S4-02).

Regras de destinatário:
- Caso criado    → especialistas da unidade de destino (o criador não recebe).
- Transição      → demais participantes do caso, exceto quem executou a ação.
- Comentário     → demais participantes do caso, exceto o autor.

"Participantes" = criador (APS) + especialistas da unidade de destino.
"""

from django.contrib.auth import get_user_model
from django.db.models.signals import post_save
from django.dispatch import receiver

from casos.models import CasoHistorico, Comentario

from .models import Notificacao

User = get_user_model()


def _especialistas_do_destino(caso):
    return User.objects.filter(
        perfil=User.Perfil.ESPECIALIZADO, unidade=caso.unidade_destino_id
    )


def _participantes(caso):
    ids = set(_especialistas_do_destino(caso).values_list("id", flat=True))
    ids.add(caso.criador_id)
    return User.objects.filter(id__in=ids)


def _payload_caso(caso, **extra):
    dados = {"caso_id": caso.id, "prontuario": caso.prontuario}
    dados.update(extra)
    return dados


def _criar(destinatarios, tipo, payload, excluir_id=None):
    # Cria uma a uma (em vez de bulk_create) para que o post_save de cada
    # Notificacao seja emitido — é ele que dispara o e-mail de eventos
    # críticos (S4-06), reaproveitando esta lógica de destinatários.
    for u in destinatarios:
        if u.id != excluir_id:
            Notificacao.objects.create(destinatario=u, tipo=tipo, payload=payload)


@receiver(post_save, sender=CasoHistorico)
def notificar_evento_de_estado(sender, instance, created, **kwargs):
    if not created:
        return
    caso = instance.caso

    if instance.estado_anterior == "":
        # Abertura do caso — avisa os especialistas do destino.
        payload = _payload_caso(caso, estado=instance.estado_novo)
        _criar(_especialistas_do_destino(caso), Notificacao.Tipo.CASO_CRIADO, payload)
    else:
        # Transição de estado — avisa os demais participantes.
        payload = _payload_caso(
            caso,
            estado=instance.estado_novo,
            autor=instance.autor.get_full_name() if instance.autor else "",
        )
        _criar(
            _participantes(caso),
            Notificacao.Tipo.TRANSICAO,
            payload,
            excluir_id=instance.autor_id,
        )

        # S8-02: ao encerrar, solicita avaliação à APS que abriu o caso.
        if instance.estado_novo == caso.Estado.ENCERRADO and caso.criador_id:
            Notificacao.objects.create(
                destinatario=caso.criador,
                tipo=Notificacao.Tipo.FEEDBACK,
                payload=_payload_caso(caso),
            )


@receiver(post_save, sender=Comentario)
def notificar_comentario(sender, instance, created, **kwargs):
    if not created:
        return
    caso = instance.caso
    payload = _payload_caso(
        caso,
        autor=instance.autor.get_full_name() if instance.autor else "",
        trecho=instance.texto[:80],
    )
    _criar(
        _participantes(caso),
        Notificacao.Tipo.COMENTARIO,
        payload,
        excluir_id=instance.autor_id,
    )

from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

from .models import Caso, CasoHistorico


@receiver(pre_save, sender=Caso)
def capturar_estado_anterior(sender, instance, **kwargs):
    """
    Antes de salvar, guarda no próprio objeto o estado que estava persistido
    no banco, para o post_save saber se houve transição.
    """
    if instance.pk:
        try:
            instance._estado_anterior = sender.objects.get(pk=instance.pk).estado
        except sender.DoesNotExist:
            instance._estado_anterior = None
    else:
        instance._estado_anterior = None


@receiver(post_save, sender=Caso)
def registrar_historico(sender, instance, created, **kwargs):
    """
    Cria um CasoHistorico quando o caso é aberto ou muda de estado.

    O autor da ação é lido de `instance._autor` (definido pela view que fez a
    alteração). Na abertura, usa o `criador` como autor por padrão.
    """
    autor = getattr(instance, "_autor", None)
    motivo = getattr(instance, "_motivo", "")

    if created:
        CasoHistorico.objects.create(
            caso=instance,
            estado_anterior="",
            estado_novo=instance.estado,
            autor=autor or instance.criador,
        )
        return

    anterior = getattr(instance, "_estado_anterior", None)
    if anterior is not None and anterior != instance.estado:
        CasoHistorico.objects.create(
            caso=instance,
            estado_anterior=anterior,
            estado_novo=instance.estado,
            autor=autor,
            motivo=motivo,
        )

"""Invalidação do cache de relatórios em mutações de caso (S10-05)."""

from django.db.models.signals import post_save
from django.dispatch import receiver

from casos.models import Caso, CasoHistorico

from . import cache


@receiver(post_save, sender=Caso)
@receiver(post_save, sender=CasoHistorico)
def invalidar_cache_relatorios(sender, **kwargs):
    cache.invalidar()

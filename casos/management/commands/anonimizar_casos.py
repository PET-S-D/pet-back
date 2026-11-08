"""
Anonimização de casos encerrados antigos (LGPD — S11-02).

Substitui os dados sensíveis (prontuário, descrição, parecer) de casos
encerrados há mais tempo que o prazo de retenção, preservando os metadados
para estatísticas. Idempotente e seguro para rodar periodicamente (cron/Celery).

Uso:
    python manage.py anonimizar_casos            # aplica com o prazo padrão
    python manage.py anonimizar_casos --dias 365 # sobrescreve o prazo
    python manage.py anonimizar_casos --dry-run  # apenas lista, não altera
"""

from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db.models import OuterRef, Subquery
from django.utils import timezone

from casos.models import Caso, CasoHistorico


class Command(BaseCommand):
    help = "Anonimiza casos encerrados além do prazo de retenção (LGPD)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dias",
            type=int,
            default=None,
            help="Prazo de retenção em dias (padrão: RETENCAO_CASOS_DIAS).",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Apenas relata os casos elegíveis, sem alterar.",
        )

    def handle(self, *args, **options):
        dias = options["dias"]
        if dias is None:
            dias = getattr(settings, "RETENCAO_CASOS_DIAS", 1825)
        corte = timezone.now() - timedelta(days=dias)

        # Data real do encerramento: registro ENCERRADO na trilha de auditoria
        # (mais confiável que updated_at, que muda em qualquer alteração).
        encerrado_em = (
            CasoHistorico.objects.filter(
                caso=OuterRef("pk"), estado_novo=Caso.Estado.ENCERRADO
            )
            .order_by("-created_at")
            .values("created_at")[:1]
        )

        elegiveis = (
            Caso.objects.filter(estado=Caso.Estado.ENCERRADO, anonimizado=False)
            .annotate(encerrado_em=Subquery(encerrado_em))
            .filter(encerrado_em__lt=corte)
        )
        total = elegiveis.count()

        if options["dry_run"]:
            self.stdout.write(
                f"[dry-run] {total} caso(s) elegível(is) para anonimização "
                f"(encerrados antes de {corte.date()})."
            )
            return

        for caso in elegiveis.iterator():
            caso.anonimizar()

        self.stdout.write(
            self.style.SUCCESS(
                f"{total} caso(s) anonimizado(s) (retenção: {dias} dias)."
            )
        )

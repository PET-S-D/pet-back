# -*- coding: utf-8 -*-
"""
Zera os casos de demonstração e re-semeia o piloto com dados válidos (CPF).

Para produção sem shell: roda no deploy quando a env `RESET_PILOTO` é
verdadeira. Apaga TODOS os casos (e suas reuniões/anexos/comentários/acessos em
cascata) e chama o `seed_piloto` para recriar o conjunto com CPF e coordenadas.

Atenção: apaga todos os casos. Use apenas para limpar dados de demonstração.
"""

import os

from django.core.management import call_command
from django.core.management.base import BaseCommand

from casos.models import Caso


def _verdadeiro(valor):
    return str(valor).strip().lower() in ("1", "true", "yes", "on", "sim")


class Command(BaseCommand):
    help = "Apaga casos demo e re-semeia o piloto (com CPF). Gatilho RESET_PILOTO."

    def handle(self, *args, **options):
        if not _verdadeiro(os.environ.get("RESET_PILOTO", "")):
            self.stdout.write("reset_piloto: RESET_PILOTO não habilitada — pulando.")
            return

        n = Caso.objects.count()
        Caso.objects.all().delete()
        self.stdout.write(f"reset_piloto: {n} caso(s) apagado(s).")

        # Força o seed (cria território/USFs/destinos/contas/casos com CPF).
        os.environ["SEED_PILOTO"] = "1"
        os.environ.setdefault("SEED_TEST_PASSWORD", "Matriciamente@2026")
        call_command("seed_piloto")

        self.stdout.write(self.style.SUCCESS("reset_piloto: concluído."))

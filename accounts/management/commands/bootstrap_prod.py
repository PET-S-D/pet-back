# -*- coding: utf-8 -*-
"""
Cria/atualiza um usuário administrador a partir de variáveis de ambiente.

Útil em produção onde não há acesso a shell (ex.: Render tier gratuito):
roda no deploy e garante um admin para o primeiro login. Idempotente.

Variáveis:
    DJANGO_ADMIN_EMAIL     (obrigatória p/ criar)
    DJANGO_ADMIN_PASSWORD  (obrigatória p/ criar)
    DJANGO_ADMIN_NAME      (opcional, "Nome Sobrenome")

Sem as variáveis, não faz nada (apenas avisa) — não quebra o deploy.
"""
import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

User = get_user_model()


class Command(BaseCommand):
    help = "Garante um superusuário admin a partir de variáveis de ambiente."

    def handle(self, *args, **options):
        email = os.environ.get("DJANGO_ADMIN_EMAIL", "").strip()
        senha = os.environ.get("DJANGO_ADMIN_PASSWORD", "")
        nome = os.environ.get("DJANGO_ADMIN_NAME", "").strip()

        if not email or not senha:
            self.stdout.write(
                "bootstrap_prod: DJANGO_ADMIN_EMAIL/PASSWORD ausentes — pulando."
            )
            return

        first, _, last = nome.partition(" ")
        username = email.split("@")[0]

        user, criado = User.objects.get_or_create(
            email=email,
            defaults={
                "username": username,
                "first_name": first or "Admin",
                "last_name": last or "",
                "perfil": User.Perfil.ADMIN,
            },
        )
        user.is_staff = True
        user.is_superuser = True
        user.perfil = User.Perfil.ADMIN
        if nome:
            user.first_name = first
            user.last_name = last
        user.set_password(senha)
        user.save()

        acao = "criado" if criado else "atualizado"
        self.stdout.write(
            self.style.SUCCESS(f"bootstrap_prod: admin {email} {acao}.")
        )

from django.contrib import admin

from .models import GoogleCredential, Reuniao


@admin.register(Reuniao)
class ReuniaoAdmin(admin.ModelAdmin):
    list_display = (
        "caso",
        "data_hora",
        "duracao_minutos",
        "criado_por",
        "lembrete_24h_enviado",
        "lembrete_1h_enviado",
    )
    list_filter = ("data_hora", "lembrete_24h_enviado", "lembrete_1h_enviado")
    search_fields = ("caso__prontuario", "pauta")
    filter_horizontal = ("participantes",)
    readonly_fields = ("created_at",)


@admin.register(GoogleCredential)
class GoogleCredentialAdmin(admin.ModelAdmin):
    list_display = ("usuario", "updated_at")
    readonly_fields = ("created_at", "updated_at")

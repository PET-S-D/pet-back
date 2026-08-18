from django.contrib import admin

from .models import Reuniao


@admin.register(Reuniao)
class ReuniaoAdmin(admin.ModelAdmin):
    list_display = ("caso", "data_hora", "duracao_minutos", "criado_por")
    list_filter = ("data_hora",)
    search_fields = ("caso__prontuario", "pauta")
    filter_horizontal = ("participantes",)
    readonly_fields = ("created_at",)

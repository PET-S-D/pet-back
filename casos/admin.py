from django.contrib import admin

from .models import Caso


@admin.register(Caso)
class CasoAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "prontuario",
        "estado",
        "unidade_origem",
        "unidade_destino",
        "criador",
        "created_at",
    )
    list_filter = ("estado", "unidade_origem", "unidade_destino")
    search_fields = ("prontuario", "descricao")
    readonly_fields = ("created_at", "updated_at")
    ordering = ("-created_at",)

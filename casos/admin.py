from django.contrib import admin

from .models import Anexo, Caso, CasoHistorico, Comentario, Feedback, Mensagem


class CasoHistoricoInline(admin.TabularInline):
    """Trilha de auditoria do caso, somente-leitura."""

    model = CasoHistorico
    extra = 0
    can_delete = False
    fields = ("estado_anterior", "estado_novo", "autor", "created_at")
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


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
    inlines = [CasoHistoricoInline]


@admin.register(CasoHistorico)
class CasoHistoricoAdmin(admin.ModelAdmin):
    list_display = ("caso", "estado_anterior", "estado_novo", "autor", "created_at")
    list_filter = ("estado_novo",)
    search_fields = ("caso__prontuario",)
    readonly_fields = (
        "caso",
        "estado_anterior",
        "estado_novo",
        "autor",
        "created_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Comentario)
class ComentarioAdmin(admin.ModelAdmin):
    list_display = ("caso", "autor", "created_at")
    search_fields = ("caso__prontuario", "texto")
    readonly_fields = ("created_at",)


@admin.register(Mensagem)
class MensagemAdmin(admin.ModelAdmin):
    list_display = ("caso", "autor", "created_at")
    search_fields = ("caso__prontuario", "texto")
    readonly_fields = ("created_at",)


@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    list_display = ("caso", "nota", "autor", "created_at")
    list_filter = ("nota",)
    search_fields = ("caso__prontuario", "comentario")
    readonly_fields = ("created_at",)


@admin.register(Anexo)
class AnexoAdmin(admin.ModelAdmin):
    list_display = ("nome", "caso", "enviado_por", "tamanho", "created_at")
    list_filter = ("content_type", "created_at")
    search_fields = ("nome", "caso__prontuario")
    readonly_fields = ("created_at",)

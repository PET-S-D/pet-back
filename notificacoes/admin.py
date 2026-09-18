from django.contrib import admin

from .models import Notificacao


@admin.register(Notificacao)
class NotificacaoAdmin(admin.ModelAdmin):
    list_display = ("destinatario", "tipo", "lida", "created_at")
    list_filter = ("tipo", "lida")
    search_fields = ("destinatario__email",)
    readonly_fields = ("created_at",)

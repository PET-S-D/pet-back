from rest_framework import serializers

from .models import Notificacao


class NotificacaoSerializer(serializers.ModelSerializer):
    """Serializer de notificação. Só `lida` é editável (marcar como lida)."""

    tipo_display = serializers.CharField(source="get_tipo_display", read_only=True)

    class Meta:
        model = Notificacao
        fields = [
            "id",
            "tipo",
            "tipo_display",
            "payload",
            "lida",
            "created_at",
        ]
        read_only_fields = ["tipo", "payload", "created_at"]

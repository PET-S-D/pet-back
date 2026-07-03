from rest_framework import serializers

from accounts.models import Unidade

from .models import Caso


class CasoSerializer(serializers.ModelSerializer):
    """
    Serializer do Caso.

    Na criação (S2-02) o cliente informa apenas `prontuario`, `descricao` e
    `unidade_destino`. O `criador`, a `unidade_origem` e o `estado` inicial
    são definidos pela view/model — por isso são somente-leitura aqui.
    """

    class Meta:
        model = Caso
        fields = [
            "id",
            "prontuario",
            "descricao",
            "unidade_origem",
            "unidade_destino",
            "criador",
            "estado",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "unidade_origem",
            "criador",
            "estado",
            "created_at",
            "updated_at",
        ]

    def validate_unidade_destino(self, unidade):
        """A unidade de destino precisa ser especializada (não-APS)."""
        if unidade.tipo == Unidade.Tipo.APS:
            raise serializers.ValidationError(
                "A unidade de destino deve ser especializada (CAPS ou Ambulatório)."
            )
        return unidade

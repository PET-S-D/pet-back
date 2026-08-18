from datetime import timedelta

from rest_framework import serializers

from .models import Reuniao


class ParticipanteResumoSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    nome = serializers.CharField(source="get_full_name")
    perfil = serializers.CharField()


class ReuniaoSerializer(serializers.ModelSerializer):
    participantes_detail = ParticipanteResumoSerializer(
        source="participantes", many=True, read_only=True
    )
    criado_por_nome = serializers.CharField(
        source="criado_por.get_full_name", read_only=True
    )
    caso_prontuario = serializers.CharField(source="caso.prontuario", read_only=True)
    fim = serializers.DateTimeField(read_only=True)

    class Meta:
        model = Reuniao
        fields = [
            "id",
            "caso",
            "caso_prontuario",
            "data_hora",
            "duracao_minutos",
            "fim",
            "link",
            "pauta",
            "participantes",
            "participantes_detail",
            "criado_por",
            "criado_por_nome",
            "created_at",
        ]
        read_only_fields = ["criado_por", "created_at"]

    def validate(self, attrs):
        """Impede conflito de horário para qualquer participante (RF)."""
        data_hora = attrs.get("data_hora") or getattr(self.instance, "data_hora", None)
        duracao = attrs.get("duracao_minutos") or getattr(
            self.instance, "duracao_minutos", 30
        )
        participantes = attrs.get("participantes")
        if participantes is None and self.instance:
            participantes = list(self.instance.participantes.all())

        if not data_hora or not participantes:
            return attrs

        inicio = data_hora
        fim = data_hora + timedelta(minutes=duracao)

        conflitos = Reuniao.objects.filter(participantes__in=participantes).filter(
            # sobreposição: existente.inicio < novo.fim  e  existente.fim > novo.inicio
            data_hora__lt=fim
        )
        if self.instance:
            conflitos = conflitos.exclude(pk=self.instance.pk)

        for r in conflitos.distinct():
            if r.fim > inicio:
                raise serializers.ValidationError(
                    "Conflito de horário: um dos participantes já tem reunião "
                    "nesse intervalo."
                )
        return attrs

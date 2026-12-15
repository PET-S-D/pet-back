from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.utils import timezone
from rest_framework import serializers

from .models import Reuniao

User = get_user_model()


def participantes_do_caso(caso):
    """
    Criador (APS) + especialistas da unidade de destino + convidados
    (participantes_extra) do caso. Define quem entra nas reuniões.
    """
    return User.objects.filter(
        Q(pk=caso.criador_id)
        | Q(perfil=User.Perfil.ESPECIALIZADO, unidade=caso.unidade_destino_id)
        | Q(casos_participando=caso)
    ).distinct()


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
            "modalidade",
            "data_hora",
            "duracao_minutos",
            "fim",
            "link",
            "endereco",
            "local_maps_url",
            "pauta",
            "participantes",
            "participantes_detail",
            "criado_por",
            "criado_por_nome",
            "created_at",
        ]
        read_only_fields = ["criado_por", "created_at"]
        # Se não vierem participantes, a view usa os participantes do caso.
        extra_kwargs = {"participantes": {"required": False}}

    def validate(self, attrs):
        """Valida modalidade e impede conflito de horário (RF)."""
        # Regras por modalidade: presencial exige endereço; online exige link
        # (a menos que o Google Calendar esteja ativo e gere o link do Meet).
        modalidade = attrs.get("modalidade") or getattr(
            self.instance, "modalidade", Reuniao.Modalidade.ONLINE
        )
        endereco = attrs.get("endereco", getattr(self.instance, "endereco", ""))
        link = attrs.get("link", getattr(self.instance, "link", ""))
        if modalidade == Reuniao.Modalidade.PRESENCIAL:
            if not (endereco or "").strip():
                raise serializers.ValidationError(
                    {"endereco": "Informe o endereço da reunião presencial."}
                )
        elif not (link or "").strip() and not settings.GOOGLE_CALENDAR_ENABLED:
            raise serializers.ValidationError(
                {"link": "Informe o link da reunião online."}
            )

        data_hora = attrs.get("data_hora") or getattr(self.instance, "data_hora", None)
        # Na criação, não permite agendar no passado (dado inconsistente e o
        # lembrete — que só olha o futuro — nunca dispararia).
        if self.instance is None and data_hora and data_hora < timezone.now():
            raise serializers.ValidationError(
                {"data_hora": "Não é possível agendar uma reunião no passado."}
            )
        duracao = attrs.get("duracao_minutos") or getattr(
            self.instance, "duracao_minutos", 30
        )
        participantes = attrs.get("participantes")
        if not participantes and self.instance:
            participantes = list(self.instance.participantes.all())
        # Na criação sem participantes explícitos, usa os do caso (para checar
        # conflito com a mesma lista que a view irá gravar).
        if not participantes:
            caso = attrs.get("caso")
            if caso is not None:
                participantes = list(participantes_do_caso(caso))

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

from urllib.parse import urlparse

from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from django.contrib.auth import get_user_model
from .models import Disponibilidade, Especialidade, Territorio, Unidade
from .totp import verificar as verificar_totp

User = get_user_model()


class DisponibilidadeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Disponibilidade
        fields = ["id", "dia_semana", "hora_inicio", "hora_fim"]

    def validate(self, attrs):
        inicio = attrs.get("hora_inicio")
        fim = attrs.get("hora_fim")
        if inicio and fim and fim <= inicio:
            raise serializers.ValidationError(
                "O horário de fim deve ser maior que o de início."
            )
        return attrs


# Domínios aceitos no campo maps_url (GEO-A2). Evita colar link arbitrário.
_DOMINIOS_MAPS = (
    "google.com",
    "google.com.br",
    "maps.google.com",
    "goo.gl",
    "maps.app.goo.gl",
    "openstreetmap.org",
    "osm.org",
    "waze.com",
)


def _validar_maps_url(value):
    """Garante que o link aponta para um provedor de mapas conhecido."""
    if not value:
        return value
    host = (urlparse(value).hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    if not any(host == d or host.endswith("." + d) for d in _DOMINIOS_MAPS):
        raise serializers.ValidationError(
            "Use um link do Google Maps, OpenStreetMap ou Waze."
        )
    return value


# Campos de georreferenciamento compartilhados (GEO-A1).
_CAMPOS_UNIDADE = [
    "id",
    "nome",
    "tipo",
    "municipio",
    "uf",
    "endereco",
    "cep",
    "maps_url",
    "latitude",
    "longitude",
    "telefone",
    "horario",
    "ativa",
    "area_abrangencia",
]


class TerritorioSerializer(serializers.ModelSerializer):
    class Meta:
        model = Territorio
        fields = ["id", "nome", "servicos_referencia"]


class EspecialidadeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Especialidade
        fields = ["id", "nome"]


class UnidadeSerializer(serializers.ModelSerializer):
    """Serializer da unidade (usado no diretório, no CRUD e nos embeds)."""

    # Leitura aninhada; escrita por lista de ids (especialidades_ids).
    especialidades = EspecialidadeSerializer(many=True, read_only=True)
    especialidades_ids = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Especialidade.objects.all(),
        source="especialidades",
        write_only=True,
        required=False,
    )
    # Área de cobertura.
    territorio_detail = TerritorioSerializer(source="territorio", read_only=True)
    mapa_cobertura = serializers.ImageField(read_only=True)

    class Meta:
        model = Unidade
        fields = _CAMPOS_UNIDADE + [
            "especialidades",
            "especialidades_ids",
            "territorio",
            "territorio_detail",
            "mapa_cobertura",
        ]

    def validate_maps_url(self, value):
        return _validar_maps_url(value)


class UserSerializer(serializers.ModelSerializer):
    unidade_detail = UnidadeSerializer(source="unidade", read_only=True)
    password = serializers.CharField(write_only=True, required=False, allow_blank=True)

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "perfil",
            "is_active",
            "unidade",
            "unidade_detail",
            "receber_emails",
            "otp_enabled",
            "password",
        ]
        read_only_fields = ["otp_enabled"]

    def validate_email(self, value):
        qs = User.objects.filter(email=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Este e-mail já está em uso.")
        return value

    def create(self, validated_data):
        password = validated_data.pop("password", None)
        user = User(**validated_data)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save()
        return user

    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        if password:
            instance.set_password(password)
        instance.save()
        return instance


class LoginComOTPSerializer(TokenObtainPairSerializer):
    """Login JWT que exige o segundo fator quando o usuário tem 2FA ativo."""

    def validate(self, attrs):
        codigo = (self.initial_data.get("otp") or "").strip()
        data = super().validate(attrs)  # autentica e define self.user
        if self.user.otp_enabled:
            if not codigo:
                raise serializers.ValidationError(
                    {"otp_required": True, "detail": "Código de verificação exigido."}
                )
            if not verificar_totp(self.user.otp_secret, codigo):
                raise serializers.ValidationError(
                    {"otp": "Código de verificação inválido."}
                )
        return data

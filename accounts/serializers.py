from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import Unidade

User = get_user_model()


class UnidadeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Unidade
        fields = ["id", "nome", "tipo", "municipio"]


class UserSerializer(serializers.ModelSerializer):
    unidade_detail = UnidadeSerializer(source="unidade", read_only=True)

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
        ]

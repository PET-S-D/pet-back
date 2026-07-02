from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from .serializers import UserSerializer
from rest_framework import viewsets
from django.contrib.auth import get_user_model
from .permissions import IsAdminSistema

User = get_user_model()

class UserMeView(APIView):
    """
    Retorna os dados do usuário autenticado no momento.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        serializer = UserSerializer(request.user)
        return Response(serializer.data)

class UserViewSet(viewsets.ModelViewSet):
    """
    CRUD completo de usuários. Acesso restrito a perfil ADMIN.
    """
    queryset = User.objects.all().order_by("first_name", "last_name")
    serializer_class = UserSerializer
    permission_classes = [IsAdminSistema]
from rest_framework.permissions import BasePermission


class IsAdminPerfil(BasePermission):
    """Permite acesso apenas a usuários com perfil ADMIN."""

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and getattr(request.user, "perfil", None) == "ADMIN"
        )

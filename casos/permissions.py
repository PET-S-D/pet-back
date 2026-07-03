from rest_framework.permissions import BasePermission


class IsAPS(BasePermission):
    """Permite acesso apenas a profissionais com perfil APS (RF05)."""

    message = "Apenas profissionais da APS podem realizar esta ação."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and getattr(request.user, "perfil", None) == "APS"
        )

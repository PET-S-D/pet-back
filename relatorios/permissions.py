from rest_framework.permissions import BasePermission


class IsGestorOuAdmin(BasePermission):
    """Relatórios gerenciais são restritos a GESTOR e ADMIN."""

    message = "Apenas gestores e administradores acessam os relatórios."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and getattr(request.user, "perfil", None) in ("GESTOR", "ADMIN")
        )

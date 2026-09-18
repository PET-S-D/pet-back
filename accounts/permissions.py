from rest_framework.permissions import SAFE_METHODS, BasePermission


class IsAdminPerfil(BasePermission):
    """Permite acesso apenas a usuários com perfil ADMIN."""

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and getattr(request.user, "perfil", None) == "ADMIN"
        )


class IsAdminOuGestorOuLeitura(BasePermission):
    """
    Leitura para qualquer autenticado; escrita apenas para ADMIN/GESTOR.

    Usado no CRUD de unidades (GEO-A2): a listagem alimenta seletores em
    todo o app, mas só a gestão pode abastecer os dados de localização.
    """

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if request.method in SAFE_METHODS:
            return True
        return getattr(request.user, "perfil", None) in ("ADMIN", "GESTOR")

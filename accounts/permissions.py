from rest_framework import permissions

class IsAdminSistema(permissions.BasePermission):
    """
    Permite acesso apenas para usuários com perfil ADMIN.
    """
    message = "Acesso negado. Apenas administradores do sistema podem executar esta ação."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_admin_sistema)
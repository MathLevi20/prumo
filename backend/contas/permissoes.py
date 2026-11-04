from rest_framework.permissions import BasePermission


class UsuarioAtivoComSenhaDefinitiva(BasePermission):
    """Padrão de toda a API: autenticado, ativo e já com a senha provisória trocada."""

    message = "Defina sua senha definitiva para continuar."

    def has_permission(self, request, view):
        u = request.user
        return bool(u and u.is_authenticated and u.is_active and not u.deve_trocar_senha)


class SomenteInterno(UsuarioAtivoComSenhaDefinitiva):
    message = "Disponível apenas para a equipe interna."

    def has_permission(self, request, view):
        return super().has_permission(request, view) and request.user.interno


class SomenteAdministrador(UsuarioAtivoComSenhaDefinitiva):
    message = "Disponível apenas para administradores."

    def has_permission(self, request, view):
        return super().has_permission(request, view) and request.user.administrador

from django.contrib import admin

from .models import RegistroAcesso, TentativaLogin, Usuario


@admin.register(Usuario)
class UsuarioAdmin(admin.ModelAdmin):
    list_display = ["nome", "email", "papel", "is_active", "last_login"]
    list_filter = ["papel", "is_active"]
    search_fields = ["nome", "email"]
    exclude = ["password", "groups", "user_permissions"]


@admin.register(RegistroAcesso)
class RegistroAcessoAdmin(admin.ModelAdmin):
    list_display = ["criado_em", "usuario", "ip", "metodo", "caminho", "status"]
    list_filter = ["metodo", "status"]

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register(TentativaLogin)

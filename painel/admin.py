from django.contrib import admin

from .models import Auditoria, ContaCorreio


@admin.register(ContaCorreio)
class ContaCorreioAdmin(admin.ModelAdmin):
    list_display = ("endereco", "usuario_imap")
    filter_horizontal = ("usuarios_autorizados",)


@admin.register(Auditoria)
class AuditoriaAdmin(admin.ModelAdmin):
    """Somente leitura também no /admin/."""
    list_display = ("instante", "username", "perfil", "recurso", "acao", "resultado", "correlacao")
    list_filter = ("resultado", "recurso", "perfil")
    search_fields = ("username", "acao", "correlacao", "detalhe")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

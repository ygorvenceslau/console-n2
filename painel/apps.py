from django.apps import AppConfig


class PainelConfig(AppConfig):
    name = 'painel'

    def ready(self):
        from . import auditoria, seguranca  # noqa: F401  (conecta os sinais de login/logout)

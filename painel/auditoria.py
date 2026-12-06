"""Registro de auditoria persistente (sem senhas, tokens, chaves ou corpos de mensagens)."""
import re
import uuid

from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.dispatch import receiver

from .models import Auditoria
from .permissoes import perfil_do_usuario

SEGREDO = re.compile(r"(?i)\b(pass(?:word)?|senha|pwd|secret|token|key)(\s*[=:]\s*)\S+")


def nova_correlacao():
    return str(uuid.uuid4())


def registrar(request, recurso, acao, resultado, detalhe="", correlacao=None, usuario=None):
    user = usuario if usuario is not None else getattr(request, "user", None)
    autenticado = bool(user and user.is_authenticated)
    Auditoria.objects.create(
        usuario=user if autenticado else None,
        username=(user.get_username() if autenticado else "")[:150],
        perfil=(perfil_do_usuario(user) or "") if autenticado else "",
        recurso=recurso[:60], acao=acao[:80], resultado=resultado[:20],
        correlacao=correlacao or nova_correlacao(),
        detalhe=SEGREDO.sub(lambda m: m.group(1) + m.group(2) + "***", str(detalhe))[:2000],
        origem_ip=request.META.get("REMOTE_ADDR") if request is not None else None,
    )


@receiver(user_logged_in)
def _login(sender, request, user, **kwargs):
    registrar(request, "sessao", "login", "sucesso", usuario=user)


@receiver(user_logged_out)
def _logout(sender, request, user, **kwargs):
    if user is not None:
        registrar(request, "sessao", "logout", "sucesso", usuario=user)


@receiver(user_login_failed)
def _login_falhou(sender, credentials, request=None, **kwargs):
    nome = str(credentials.get("username", ""))[:150]
    Auditoria.objects.create(username=nome, recurso="sessao", acao="login", resultado="recusado",
                             correlacao=nova_correlacao(), detalhe="credenciais inválidas",
                             origem_ip=request.META.get("REMOTE_ADDR") if request else None)

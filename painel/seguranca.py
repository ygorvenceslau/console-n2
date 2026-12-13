"""Controles de sessão e de login exigidos no item 7 do enunciado:
- limite de tentativas de login (5 falhas por usuário+IP bloqueiam por 5 min);
- expiração absoluta da sessão (8 h desde o login), além da expiração por inatividade (30 min, settings);
- auditoria das consultas (páginas abertas), além das alterações já registradas pelas views."""
import time

from django import forms
from django.conf import settings
from django.contrib.auth import logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.signals import user_logged_in
from django.core.cache import cache
from django.dispatch import receiver
from django.shortcuts import redirect, resolve_url

from . import auditoria

MAX_FALHAS = getattr(settings, "CONSOLE_LOGIN_MAX_FALHAS", 5)
BLOQUEIO_S = getattr(settings, "CONSOLE_LOGIN_BLOQUEIO_S", 300)
SESSAO_ABSOLUTA_S = getattr(settings, "CONSOLE_SESSAO_ABSOLUTA_S", 8 * 3600)


def _chave(request, username):
    ip = request.META.get("REMOTE_ADDR", "?") if request else "?"
    return f"login-falhas:{ip}:{(username or '').lower()[:150]}"


class LoginComLimiteForm(AuthenticationForm):
    error_messages = {**AuthenticationForm.error_messages,
                      "bloqueado": "Muitas tentativas sem sucesso. Aguarde alguns minutos e tente de novo."}

    def clean(self):
        username = self.cleaned_data.get("username")
        chave = _chave(self.request, username)
        if cache.get(chave, 0) >= MAX_FALHAS:
            auditoria.registrar(self.request, "sessao", "login", "recusado",
                                f"bloqueado após {MAX_FALHAS} falhas ({BLOQUEIO_S // 60} min)",
                                usuario=None)
            raise forms.ValidationError(self.error_messages["bloqueado"], code="bloqueado")
        try:
            return super().clean()
        except forms.ValidationError:
            try:
                cache.incr(chave)
            except ValueError:
                cache.set(chave, 1, BLOQUEIO_S)
            raise


@receiver(user_logged_in)
def _inicio_sessao(sender, request, user, **kwargs):
    cache.delete(_chave(request, user.get_username()))
    if request is not None and hasattr(request, "session"):
        request.session["inicio_sessao"] = int(time.time())


# rotas que não contam como "consulta": arquivos estáticos e a métrica automática de 5 em 5 s
IGNORAR = ("/static/", "/api/", "/favicon", "/admin/jsi18n")


class SegurancaMiddleware:
    """Expira a sessão 8 h após o login (mesmo com uso contínuo) e audita as consultas (GET)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            inicio = request.session.get("inicio_sessao")
            if inicio is None:
                request.session["inicio_sessao"] = int(time.time())
            elif time.time() - inicio > SESSAO_ABSOLUTA_S:
                auditoria.registrar(request, "sessao", "expiração absoluta", "sucesso",
                                    f"sessão encerrada após {SESSAO_ABSOLUTA_S // 3600} h")
                logout(request)
                return redirect(f"{resolve_url(settings.LOGIN_URL)}?next={request.path}")
        resposta = self.get_response(request)
        if (request.method == "GET" and user is not None and user.is_authenticated
                and not request.path.startswith(IGNORAR) and resposta.status_code < 500):
            partes = [p for p in request.path.split("/") if p]
            recurso = (partes[0] if partes else "visao-geral")[:60]
            resultado = "recusado" if resposta.status_code in (401, 403) else "sucesso"
            detalhe = request.get_full_path()[:300]
            auditoria.registrar(request, recurso, "consultar", resultado, detalhe)
        return resposta

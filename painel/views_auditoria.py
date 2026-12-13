"""Consulta da auditoria no painel: administrador vê tudo; operador vê só as próprias ações; leitor não acessa."""
from django.core.paginator import Paginator
from django.shortcuts import render

from .models import Auditoria
from .permissoes import ADMIN, OPERADOR, perfil_do_usuario, perfil_requerido

RESULTADOS = ["sucesso", "falha", "recusado", "parcial", "desconhecido"]


@perfil_requerido(ADMIN, OPERADOR)
def auditoria(request):
    perfil = perfil_do_usuario(request.user)
    qs = Auditoria.objects.all().order_by("-instante", "-pk")
    if perfil != ADMIN:
        qs = qs.filter(usuario=request.user)
    f = {k: request.GET.get(k, "").strip()[:60] for k in ("recurso", "resultado", "usuario", "correlacao", "acao")}
    if f["recurso"]:
        qs = qs.filter(recurso=f["recurso"])
    if f["resultado"] in RESULTADOS:
        qs = qs.filter(resultado=f["resultado"])
    if f["usuario"] and perfil == ADMIN:
        qs = qs.filter(username__icontains=f["usuario"])
    if f["correlacao"]:
        qs = qs.filter(correlacao=f["correlacao"])
    if f["acao"] == "alteracoes":
        qs = qs.exclude(acao="consultar")
    elif f["acao"] == "consultas":
        qs = qs.filter(acao="consultar")
    base = Auditoria.objects.all() if perfil == ADMIN else Auditoria.objects.filter(usuario=request.user)
    recursos = base.order_by("recurso").values_list("recurso", flat=True).distinct()
    pagina = Paginator(qs, 50).get_page(request.GET.get("p"))
    filtros = "&".join(f"{k}={v}" for k, v in f.items() if v)
    return render(request, "painel/auditoria.html", {
        "pagina": "auditoria", "eventos": pagina, "filtros": f, "query": filtros, "recursos": recursos,
        "resultados": RESULTADOS, "global": perfil == ADMIN})

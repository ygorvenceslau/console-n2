"""Telas do módulo DNS."""
from django.contrib import messages
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from . import auditoria, dns_servico, operacoes
from .integracoes import dns as dns_int
from .integracoes import logs as logs_int
from .integracoes import metricas
from .models import DnsRegistro, DnsVersao
from .permissoes import ADMIN, TODOS, perfil_do_usuario, perfil_requerido


def _form(request):
    return {k: request.POST.get(k, "") for k in ("nome", "tipo", "valor", "prioridade", "ttl")} | {
        "gerar_ptr": request.POST.get("gerar_ptr") == "on"}


def _contexto(request, **extra):
    from django.conf import settings
    ctx = {
        "pagina": "dns", "zona": dns_int.ZONA, "zona_rev": dns_int.ZONA_REV,
        "pode_alterar": perfil_do_usuario(request.user) == ADMIN,
        "registros": DnsRegistro.objects.all(),
        "versoes": DnsVersao.objects.all()[:10],
        "estado": metricas.estado_servico("named"),
        "porta": metricas.porta_aberta(settings.CONSOLE_SERVIDOR_IP, 53),
        "tipos": dns_int.TIPOS, "consulta_tipos": dns_int.CONSULTA_TIPOS,
        "form": {"tipo": "A", "ttl": 300}, "editando": None, "consulta": None,
    }
    try:
        ctx["serial"] = dns_int.serial_publicado()
    except dns_int.ErroDNS:
        ctx["serial"] = None
    try:
        ctx["logs"] = logs_int.consultar("named", 20, "24h", "")["linhas"]
    except logs_int.ErroLogs as e:
        ctx["logs_erro"] = str(e)
    ctx.update(extra)
    return ctx


@perfil_requerido(*TODOS)
def dns(request):
    extra = {}
    editar = request.GET.get("editar")
    if editar and editar.isdigit() and perfil_do_usuario(request.user) == ADMIN:
        reg = DnsRegistro.objects.filter(pk=int(editar)).first()
        if reg:
            extra["editando"] = reg.pk
            extra["form"] = reg.como_dict()
    if "q" in request.GET:
        nome, tipo = request.GET.get("q", ""), request.GET.get("qt", "A")
        try:
            extra["consulta"] = dns_int.consultar(nome, tipo)
            auditoria.registrar(request, "dns", f"consultar {tipo}", "sucesso", f"{nome[:80]} -> {extra['consulta']['status']}")
        except dns_int.ErroDNS as e:
            extra["consulta_erro"] = str(e)
    return render(request, "painel/dns.html", _contexto(request, **extra))


@require_POST
@perfil_requerido(ADMIN)
def dns_salvar(request):
    rid = request.POST.get("id")
    rid = int(rid) if rid and rid.isdigit() else None
    dados = _form(request)
    corr = auditoria.nova_correlacao()
    try:
        novo, rel = dns_servico.salvar(dados, request.user.get_username(), rid)
    except dns_int.ErroDNS as e:
        auditoria.registrar(request, "dns", "alterar registro" if rid else "criar registro", "recusado",
                            f"{dados['nome'][:60]} {dados['tipo'][:6]} {dados['valor'][:80]}: {e}", corr)
        operacoes.registrar(request, "DNS", "Salvar registro", "falha", e)
        return render(request, "painel/dns.html",
                      _contexto(request, form=dados, editando=rid, erro_form=str(e)), status=400)
    detalhe = f"{novo['nome']} {novo['tipo']} {novo['valor']} · serial {rel['serial']}"
    auditoria.registrar(request, "dns", "alterar registro" if rid else "criar registro", "sucesso", detalhe, corr)
    operacoes.registrar(request, "DNS", "Registro salvo", "concluída", detalhe)
    messages.success(request, f"✔ Registro aplicado e confirmado no servidor ({detalhe}).")
    return redirect("dns")


@require_POST
@perfil_requerido(ADMIN)
def dns_remover(request, pk):
    try:
        antigo, rel = dns_servico.remover(pk, request.user.get_username())
    except dns_int.ErroDNS as e:
        auditoria.registrar(request, "dns", "remover registro", "falha", f"id {pk}: {e}")
        messages.error(request, f"✖ {e}")
        return redirect("dns")
    detalhe = f"{antigo['nome']} {antigo['tipo']} {antigo['valor']} · serial {rel['serial']}"
    auditoria.registrar(request, "dns", "remover registro", "sucesso", detalhe)
    operacoes.registrar(request, "DNS", "Registro removido", "concluída", detalhe)
    messages.success(request, f"✔ Registro removido e confirmado no servidor ({detalhe}).")
    return redirect("dns")


@require_POST
@perfil_requerido(ADMIN)
def dns_restaurar(request, pk):
    try:
        versao, rel = dns_servico.restaurar(pk, request.user.get_username())
    except DnsVersao.DoesNotExist:
        messages.error(request, "Versão não encontrada.")
        return redirect("dns")
    except dns_int.ErroDNS as e:
        auditoria.registrar(request, "dns", "restaurar versão", "falha", f"versão {pk}: {e}")
        messages.error(request, f"✖ {e}")
        return redirect("dns")
    detalhe = f"conteúdo da versão {versao.serial} publicado como serial {rel['serial']}"
    auditoria.registrar(request, "dns", "restaurar versão", "sucesso", detalhe)
    operacoes.registrar(request, "DNS", "Versão restaurada", "concluída", detalhe)
    messages.success(request, f"✔ Restaurado: {detalhe}.")
    return redirect("dns")

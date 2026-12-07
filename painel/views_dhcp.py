"""Telas do módulo DHCP."""
from django.contrib import messages
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from . import auditoria, dhcp_servico, operacoes
from .integracoes import dhcp as dhcp_int
from .integracoes import logs as logs_int
from .integracoes import metricas
from .models import DhcpConfig, DhcpReserva, DhcpVersao
from .permissoes import ADMIN, TODOS, perfil_do_usuario, perfil_requerido


def _contexto(request, **extra):
    ctx = {"pagina": "dhcp", "pode_alterar": perfil_do_usuario(request.user) == ADMIN,
           "cfg": DhcpConfig.atual(), "reservas": DhcpReserva.objects.all(),
           "versoes": DhcpVersao.objects.all()[:10], "interface": dhcp_int.interface(),
           "estado": metricas.estado_servico("kea-dhcp4-server"), "escutando": dhcp_int.escutando(),
           "form": {}, "editando": None}
    try:
        ctx["concessoes"] = dhcp_int.concessoes()
    except dhcp_int.ErroDHCP as e:
        ctx["concessoes_erro"] = str(e)
    reservados = {r.mac: r.ip for r in ctx["reservas"]}
    for c in ctx.get("concessoes", []):
        c["reserva"] = reservados.get(c["mac"])
    try:
        ctx["logs"] = logs_int.consultar("kea", 20, "24h", "")["linhas"]
    except logs_int.ErroLogs as e:
        ctx["logs_erro"] = str(e)
    ctx.update(extra)
    return ctx


@perfil_requerido(*TODOS)
def dhcp(request):
    extra = {}
    e = request.GET.get("editar")
    if e and e.isdigit() and perfil_do_usuario(request.user) == ADMIN:
        r = DhcpReserva.objects.filter(pk=int(e)).first()
        if r:
            extra = {"editando": r.pk, "form": r.como_dict()}
    return render(request, "painel/dhcp.html", _contexto(request, **extra))


@require_POST
@perfil_requerido(ADMIN)
def dhcp_reserva_salvar(request):
    rid = request.POST.get("id")
    rid = int(rid) if rid and rid.isdigit() else None
    dados = {k: request.POST.get(k, "") for k in ("mac", "ip", "hostname")}
    acao = "alterar reserva" if rid else "criar reserva"
    try:
        nova, _ = dhcp_servico.salvar_reserva(dados, request.user.get_username(), rid)
    except dhcp_int.ErroDHCP as e:
        auditoria.registrar(request, "dhcp", acao, "recusado", f"{dados['mac'][:20]} {dados['ip'][:15]}: {e}")
        operacoes.registrar(request, "DHCP", acao, "falha", e)
        return render(request, "painel/dhcp.html",
                      _contexto(request, form=dados, editando=rid, erro_form=str(e)), status=400)
    det = f"{nova['mac']} -> {nova['ip']} {nova['hostname']}"
    auditoria.registrar(request, "dhcp", acao, "sucesso", det)
    operacoes.registrar(request, "DHCP", acao, "concluída", det)
    messages.success(request, f"✔ Reserva aplicada (kea-dhcp4 validou e o serviço reiniciou ativo): {det}. "
                              "Uma concessão já ativa só muda quando o cliente renovar.")
    return redirect("dhcp")


@require_POST
@perfil_requerido(ADMIN)
def dhcp_reserva_remover(request, pk):
    try:
        antiga, _ = dhcp_servico.remover_reserva(pk, request.user.get_username())
    except dhcp_int.ErroDHCP as e:
        auditoria.registrar(request, "dhcp", "remover reserva", "falha", f"id {pk}: {e}")
        messages.error(request, f"✖ {e}")
        return redirect("dhcp")
    det = f"{antiga['mac']} -> {antiga['ip']}"
    auditoria.registrar(request, "dhcp", "remover reserva", "sucesso", det)
    operacoes.registrar(request, "DHCP", "remover reserva", "concluída", det)
    messages.success(request, f"✔ Reserva removida ({det}). A concessão ativa não é revogada na hora: "
                              "continua válida até expirar ou o cliente renovar.")
    return redirect("dhcp")


@require_POST
@perfil_requerido(ADMIN)
def dhcp_config_salvar(request):
    dados = {k: request.POST.get(k, "") for k in ("pool_inicio", "pool_fim", "lease_s")}
    try:
        cfg, _ = dhcp_servico.salvar_config(dados, request.user.get_username())
    except dhcp_int.ErroDHCP as e:
        auditoria.registrar(request, "dhcp", "alterar parâmetros", "recusado", str(e))
        return render(request, "painel/dhcp.html", _contexto(request, erro_cfg=str(e), cfg_form=dados), status=400)
    det = f"faixa {cfg['pool_inicio']}-{cfg['pool_fim']}, concessão {cfg['lease_s']} s"
    auditoria.registrar(request, "dhcp", "alterar parâmetros", "sucesso", det)
    messages.success(request, f"✔ Parâmetros aplicados: {det}.")
    return redirect("dhcp")


@require_POST
@perfil_requerido(ADMIN)
def dhcp_restaurar(request, pk):
    try:
        v, _ = dhcp_servico.restaurar(pk, request.user.get_username())
    except DhcpVersao.DoesNotExist:
        messages.error(request, "Versão não encontrada.")
        return redirect("dhcp")
    except dhcp_int.ErroDHCP as e:
        auditoria.registrar(request, "dhcp", "restaurar versão", "falha", str(e))
        messages.error(request, f"✖ {e}")
        return redirect("dhcp")
    auditoria.registrar(request, "dhcp", "restaurar versão", "sucesso", v.motivo)
    messages.success(request, f"✔ Configuração restaurada ({v.motivo}).")
    return redirect("dhcp")

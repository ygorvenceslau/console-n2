"""Tela do serviço exclusivo: servidor de tempo (chrony)."""
from django.contrib import messages
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from . import auditoria, operacoes
from .integracoes import logs as logs_int
from .integracoes import metricas
from .integracoes import ntp as ntp_int
from .models import NtpTeste
from .permissoes import ESCRITA, TODOS, perfil_do_usuario, perfil_requerido


@perfil_requerido(*TODOS)
def ntp(request):
    ctx = {"pagina": "ntp", "estado": metricas.estado_servico("chrony"),
           "pode_testar": perfil_do_usuario(request.user) in ESCRITA,
           "testes": NtpTeste.objects.all()[:10],
           "limites": (ntp_int.LIMITE_CONSULTAS, ntp_int.LIMITE_CONCORRENCIA)}
    try:
        ctx["tracking"] = ntp_int.tracking()
        ctx["fontes"] = ntp_int.fontes()
        ctx["clientes"] = ntp_int.clientes()
    except ntp_int.ErroNTP as e:
        ctx["erro"] = str(e)
    try:
        ctx["logs"] = logs_int.consultar("chrony", 20, "24h", "")["linhas"]
    except logs_int.ErroLogs as e:
        ctx["logs_erro"] = str(e)
    return render(request, "painel/ntp.html", ctx)


@require_POST
@perfil_requerido(*ESCRITA)
def ntp_teste(request):
    try:
        consultas = int(request.POST.get("consultas", "200"))
        concorrencia = int(request.POST.get("concorrencia", "10"))
    except ValueError:
        consultas = concorrencia = 0
    obs = request.POST.get("observacao", "").strip()[:200]
    desc = f"teste de carga {consultas} consultas, concorrência {concorrencia}"
    try:
        r = ntp_int.teste_carga(consultas, concorrencia)
    except ntp_int.ErroNTP as e:
        auditoria.registrar(request, "ntp", "teste de carga", "recusado", f"{desc}: {e}")
        operacoes.registrar(request, "NTP", desc, "falha", e)
        messages.error(request, str(e))
        return redirect("ntp")
    NtpTeste.objects.create(autor=request.user.get_username(), observacao=obs, **r)
    det = (f"{desc}: {r['respondidas']} respondidas, {r['perdidas']} perdidas, p95 {r['p95_ms'] if r['p95_ms'] is not None else '—'} ms, "
           f"{r['vazao_qps']} consultas/s")
    situacao = "sucesso" if r["perdidas"] == 0 else "parcial"
    auditoria.registrar(request, "ntp", "teste de carga", situacao, det)
    operacoes.registrar(request, "NTP", desc, "concluída" if situacao == "sucesso" else "falha", det)
    (messages.success if situacao == "sucesso" else messages.warning)(request, det)
    return redirect("ntp")

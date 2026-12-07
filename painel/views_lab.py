"""Telas do laboratório virtual."""
import uuid

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from . import auditoria, lab_servico
from .integracoes import vdi
from .models import LabImagem, LabInstancia, LabPerfil
from .permissoes import ADMIN, ESCRITA, TODOS, perfil_do_usuario, perfil_requerido


@perfil_requerido(*TODOS)
def lab(request):
    perfil = perfil_do_usuario(request.user)
    instancias = LabInstancia.objects.select_related("dono", "perfil", "imagem").exclude(estado="excluída")
    if perfil != ADMIN:
        instancias = instancias.filter(dono=request.user)
    ctx = {"pagina": "lab", "pode_pedir": perfil in ESCRITA, "eh_admin": perfil == ADMIN,
           "imagens": LabImagem.objects.filter(ativa=True), "perfis": LabPerfil.objects.filter(ativo=True),
           "instancias": instancias, "operacao": str(uuid.uuid4()),
           "reservado": lab_servico.reservado(), "limites": lab_servico.limites(),
           "cota": lab_servico.cota_de(request.user), "em_uso": lab_servico.em_uso_por(request.user),
           "transitorio": any(i.estado in ("solicitada", "em criação", "iniciando", "desligando", "em exclusão")
                              for i in instancias)}
    try:
        ctx["inv"] = vdi.inventario()
        medidos = {i["nome"]: i for i in ctx["inv"]["instancias"] if i}
        for i in instancias:
            i.host = medidos.get(i.nome)
    except vdi.ErroAgente as e:
        ctx["agente_erro"] = str(e)
    if perfil == ADMIN:
        ctx["recentes"] = LabInstancia.objects.filter(estado="excluída")[:5]
    return render(request, "painel/lab.html", ctx)


@require_POST
@perfil_requerido(*ESCRITA)
def lab_solicitar(request):
    try:
        inst, nova = lab_servico.admitir(request.user, request.POST.get("imagem"), request.POST.get("perfil"),
                                         request.POST.get("operacao"))
    except lab_servico.Recusa as e:
        auditoria.registrar(request, "laboratorio", "solicitar instância", "recusado", str(e))
        messages.error(request, f"✖ {e}")
        return redirect("lab")
    if nova:
        messages.success(request, f"✔ Pedido aceito: {inst.nome} ({inst.perfil}). Capacidade reservada; acompanhe o progresso abaixo.")
    else:
        messages.info(request, f"Este pedido já tinha sido recebido ({inst.nome}); nenhuma VM nova foi criada.")
    return redirect("lab")


@require_POST
@perfil_requerido(*ESCRITA)
def lab_acao(request, pk, acao):
    inst = get_object_or_404(LabInstancia, pk=pk)
    try:
        lab_servico.executar(request.user, inst, acao)
    except lab_servico.Recusa as e:
        auditoria.registrar(request, "laboratorio", acao, "recusado", f"{inst.nome}: {e}")
        if "dono" in str(e):
            raise PermissionDenied
        messages.error(request, f"✖ {e}")
        return redirect("lab")
    auditoria.registrar(request, "laboratorio", acao, "sucesso", inst.nome)
    messages.info(request, f"⏳ {acao.capitalize()}: {inst.nome}. Acompanhe o estado abaixo.")
    return redirect("lab")


@require_POST
@perfil_requerido(ADMIN)
def lab_reconciliar(request):
    try:
        rel, _ = lab_servico.reconciliar()
    except vdi.ErroAgente as e:
        messages.error(request, f"✖ Não foi possível reconciliar: {e}")
        return redirect("lab")
    auditoria.registrar(request, "laboratorio", "reconciliar", "sucesso", " | ".join(rel)[:1500])
    messages.success(request, "✔ Reconciliação concluída: " + ("; ".join(rel) or "nada a ajustar"))
    return redirect("lab")

"""Tela do serviço exclusivo (incremento 4): alvo iSCSI com volumes e clientes autorizados."""
from django.contrib import messages
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from . import auditoria, iscsi_servico, operacoes
from .integracoes import iscsi as iscsi_int
from .integracoes import logs as logs_int
from .integracoes import metricas
from .models import IscsiVersao, IscsiVolume
from .permissoes import ADMIN, TODOS, perfil_do_usuario, perfil_requerido


def _contexto(request, **extra):
    volumes = list(IscsiVolume.objects.all())
    ctx = {"pagina": "iscsi", "pode_alterar": perfil_do_usuario(request.user) == ADMIN,
           "versoes": IscsiVersao.objects.all()[:10], "estado": metricas.estado_servico("tgt"),
           "escutando": iscsi_int.escutando(), "porta": iscsi_int.PORTA, "prefixo": iscsi_int.PREFIXO,
           "limites": {"min": iscsi_int.TAM_MIN, "max": iscsi_int.TAM_MAX, "total": iscsi_int.TOTAL_MAX,
                       "volumes": iscsi_int.MAX_VOLUMES},
           "form": {}, "editando": None}
    try:
        alvos, bruto = iscsi_int.estado()
        ctx["bruto"] = bruto
    except iscsi_int.ErroISCSI as e:
        alvos, ctx["estado_erro"] = {}, str(e)
    for v in volumes:
        a = alvos.get(iscsi_int.iqn_do_volume(v.nome))
        v.iqn = iscsi_int.iqn_do_volume(v.nome)
        v.alvo = a
        v.sessoes = a["sessoes"] if a else []
        v.acl_servidor = a["acl"] if a else []
        v.divergente = bool(a) and sorted(x for x in v.acl_servidor if x.startswith("iqn.")) != sorted(v.clientes)
    ctx["volumes"] = volumes
    ctx["total_mb"] = sum(v.tamanho_mb for v in volumes)
    ctx["sessoes"] = sum(len(v.sessoes) for v in volumes)
    try:
        ctx["logs"] = logs_int.consultar("tgt", 20, "24h", "")["linhas"]
    except logs_int.ErroLogs as e:
        ctx["logs_erro"] = str(e)
    ctx.update(extra)
    return ctx


@perfil_requerido(*TODOS)
def iscsi(request):
    extra = {}
    e = request.GET.get("editar")
    if e and e.isdigit() and perfil_do_usuario(request.user) == ADMIN:
        v = IscsiVolume.objects.filter(pk=int(e)).first()
        if v:
            d = v.como_dict()
            d["clientes"] = "\n".join(v.clientes)
            extra = {"editando": v.pk, "form": d}
    return render(request, "painel/iscsi.html", _contexto(request, **extra))


@require_POST
@perfil_requerido(ADMIN)
def iscsi_salvar(request):
    vid = request.POST.get("id")
    vid = int(vid) if vid and vid.isdigit() else None
    dados = {k: request.POST.get(k, "") for k in ("nome", "tamanho_mb", "clientes", "descricao")}
    acao = "alterar volume" if vid else "criar volume"
    try:
        novo, motivo, saida = iscsi_servico.salvar_volume(dados, request.user.get_username(), vid)
    except iscsi_int.ErroISCSI as e:
        auditoria.registrar(request, "iscsi", acao, "recusado", f"{dados['nome'][:31]}: {e}")
        operacoes.registrar(request, "iSCSI", acao, "falha", e)
        return render(request, "painel/iscsi.html",
                      _contexto(request, form=dados, editando=vid, erro_form=str(e)), status=400)
    auditoria.registrar(request, "iscsi", acao, "sucesso", motivo)
    operacoes.registrar(request, "iSCSI", acao, "concluída", motivo)
    aviso = " Atenção: " + saida if "in use" in saida.lower() or "AVISO" in saida else ""
    messages.success(request, f"✔ Aplicado no alvo iSCSI ({motivo}). Uma sessão já conectada continua até o "
                              f"cliente sair; a lista vale para os próximos logins.{aviso}")
    return redirect("iscsi")


@require_POST
@perfil_requerido(ADMIN)
def iscsi_remover(request, pk):
    try:
        antigo, saida = iscsi_servico.remover_volume(pk, request.user.get_username())
    except iscsi_int.ErroISCSI as e:
        auditoria.registrar(request, "iscsi", "remover volume", "falha", f"id {pk}: {e}")
        messages.error(request, f"✖ {e}")
        return redirect("iscsi")
    det = f"{antigo['nome']} (arquivo mantido em /srv/iscsi)"
    auditoria.registrar(request, "iscsi", "remover volume", "sucesso", det)
    operacoes.registrar(request, "iSCSI", "remover volume", "concluída", det)
    messages.success(request, f"✔ Volume removido do alvo: {det}. {saida if 'AVISO' in saida else ''}")
    return redirect("iscsi")


@require_POST
@perfil_requerido(ADMIN)
def iscsi_restaurar(request, pk):
    try:
        v, _ = iscsi_servico.restaurar(pk, request.user.get_username())
    except IscsiVersao.DoesNotExist:
        messages.error(request, "Versão não encontrada.")
        return redirect("iscsi")
    except iscsi_int.ErroISCSI as e:
        auditoria.registrar(request, "iscsi", "restaurar versão", "falha", str(e))
        messages.error(request, f"✖ {e}")
        return redirect("iscsi")
    auditoria.registrar(request, "iscsi", "restaurar versão", "sucesso", v.motivo)
    messages.success(request, f"✔ Configuração restaurada ({v.motivo}).")
    return redirect("iscsi")

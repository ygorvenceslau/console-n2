"""Laboratório virtual: admissão, provisionamento, ciclo de vida, recuperação e reconciliação.

Admissão: dentro de uma trava e de uma transação, confere cota do usuário e capacidade do host
(CPU e memória reservadas por instâncias que ainda ocupam recursos) e grava a instância como
"solicitada" ANTES de chamar o agente. O identificador da operação vem do formulário e é único:
repetir o mesmo envio devolve a instância já criada, sem clonar de novo.
O provisionamento roda numa thread de trabalho e registra cada transição no banco e na auditoria.
Desligar libera a reserva de CPU/memória; o disco só é liberado na exclusão."""
import re
import threading
import time
import uuid

from django.conf import settings
from django.db import close_old_connections, transaction
from django.utils import timezone

from .integracoes import dhcp as dhcp_int
from .integracoes import vdi
from .models import Auditoria, LabImagem, LabInstancia, LabPerfil
from .permissoes import ADMIN, perfil_do_usuario

TRAVA = threading.Lock()


class Recusa(Exception):
    """Pedido recusado pelas regras (cota, capacidade, permissão)."""


def limites():
    return {"memoria_mb": settings.CONSOLE_VDI_LIMITE_MB, "cpus": settings.CONSOLE_VDI_LIMITE_CPUS,
            "instancias": settings.CONSOLE_VDI_LIMITE_INSTANCIAS}


def reservado():
    ativas = LabInstancia.objects.filter(estado__in=LabInstancia.RESERVAM)
    return {"memoria_mb": sum(i.memoria_mb for i in ativas), "cpus": sum(i.cpus for i in ativas),
            "instancias": ativas.count()}


def cota_de(user):
    return settings.CONSOLE_VDI_COTA_ADMIN if perfil_do_usuario(user) == ADMIN else settings.CONSOLE_VDI_COTA


def em_uso_por(user):
    return LabInstancia.objects.filter(dono=user).exclude(estado="excluída").count()


def _auditar(inst, acao, resultado, detalhe=""):
    Auditoria.objects.create(usuario=inst.dono, username=inst.dono.get_username(),
                             perfil=perfil_do_usuario(inst.dono) or "", recurso="laboratorio",
                             acao=acao, resultado=resultado, correlacao=inst.operacao,
                             detalhe=f"{inst.nome}: {detalhe}"[:2000])


def _mudar(inst, estado, detalhe="", **campos):
    inst.estado, inst.detalhe = estado, detalhe[:300]
    for k, v in campos.items():
        setattr(inst, k, v)
    inst.save()
    _auditar(inst, f"estado → {estado}", "falha" if estado == "falha" else "sucesso", detalhe)


def _nome_para(user, operacao):
    base = re.sub(r"[^a-z0-9]", "", user.get_username().lower())[:12] or "u"
    return f"LAB-{base}-{operacao.replace('-', '')[:6]}"


def admitir(user, imagem_id, perfil_id, operacao):
    """Reserva capacidade e cria o registro. Devolve (instancia, nova?)."""
    try:
        operacao = str(uuid.UUID(operacao))
    except (ValueError, TypeError):
        raise Recusa("Pedido sem identificador válido; recarregue a página e tente de novo.")
    with TRAVA, transaction.atomic():
        existente = LabInstancia.objects.filter(operacao=operacao).first()
        if existente:
            if existente.dono_id != user.pk:
                raise Recusa("Identificador de operação já usado por outro usuário.")
            return existente, False
        imagem = LabImagem.objects.filter(pk=imagem_id, ativa=True).first()
        perfil = LabPerfil.objects.filter(pk=perfil_id, ativo=True).first()
        if not imagem or not perfil:
            raise Recusa("Imagem ou perfil inválido.")
        if em_uso_por(user) >= cota_de(user):
            raise Recusa(f"Cota atingida: seu perfil permite {cota_de(user)} instância(s). Exclua uma antes de pedir outra.")
        r, lim = reservado(), limites()
        if (r["instancias"] + 1 > lim["instancias"] or r["memoria_mb"] + perfil.memoria_mb > lim["memoria_mb"]
                or r["cpus"] + perfil.cpus > lim["cpus"]):
            raise Recusa(f"Sem capacidade no host agora: reservado {r['memoria_mb']} de {lim['memoria_mb']} MB, "
                         f"{r['cpus']} de {lim['cpus']} vCPU, {r['instancias']} de {lim['instancias']} instâncias. "
                         "Tente novamente quando outra instância for desligada ou excluída.")
        inst = LabInstancia.objects.create(operacao=operacao, dono=user, nome=_nome_para(user, operacao),
                                           imagem=imagem, perfil=perfil, cpus=perfil.cpus,
                                           memoria_mb=perfil.memoria_mb, estado="solicitada",
                                           detalhe="capacidade reservada; na fila")
    _auditar(inst, "solicitar instância", "sucesso", f"{perfil} · {imagem}")
    _em_segundo_plano(provisionar, inst.pk)
    return inst, True


def _em_segundo_plano(func, *args):
    def alvo():
        close_old_connections()
        try:
            func(*args)
        finally:
            close_old_connections()
    threading.Thread(target=alvo, daemon=True).start()


def _aguardar_pronta(inst, limite_s=300):
    """VM ligada não é desktop disponível: espera concessão DHCP do MAC e a porta RDP 3389 aberta."""
    inicio = time.time()
    while time.time() - inicio < limite_s:
        ip = None
        try:
            for c in dhcp_int.concessoes():
                if c["mac"] == inst.mac and c["situacao"] == "ativa":
                    ip = c["ip"]
        except dhcp_int.ErroDHCP:
            pass
        if ip and ip != inst.ip:
            inst.ip = ip
            inst.save(update_fields=["ip"])
        if ip and vdi.porta_aberta(ip):
            _mudar(inst, "disponível", f"desktop RDP respondendo em {ip}:3389", pronta_em=timezone.now())
            return True
        time.sleep(5)
    _mudar(inst, "falha", f"desktop não ficou pronto em {limite_s} s (IP {inst.ip or 'não obtido'}); use Limpar ou Iniciar de novo")
    return False


def provisionar(pk):
    inst = LabInstancia.objects.get(pk=pk)
    _mudar(inst, "em criação", "clonando a imagem-base no host")
    try:
        r = vdi.criar(inst.nome, inst.cpus, inst.memoria_mb, inst.dono.get_username(), inst.operacao)
    except vdi.ErroAgente as e:
        msg = ("resultado desconhecido: " if e.desconhecido else "") + str(e)
        _mudar(inst, "falha", msg + "; use Reconciliar antes de repetir")
        return
    inst.uuid, inst.mac = r.get("uuid") or "", r.get("mac") or ""
    if r.get("erro"):
        _mudar(inst, "falha", "provisionamento incompleto: " + r["erro"] + "; use Limpar")
        return
    _mudar(inst, "iniciando", f"VM {r.get('estado')} no host; aguardando DHCP e RDP")
    _aguardar_pronta(inst)


def _pode(user, inst):
    return perfil_do_usuario(user) == ADMIN or inst.dono_id == user.pk


def executar(user, inst, acao):
    if not _pode(user, inst):
        raise Recusa("Apenas o dono da instância (ou o administrador) pode operar nela.")
    if acao == "desligar":
        if inst.estado not in ("disponível", "iniciando", "falha"):
            raise Recusa("Só é possível desligar uma instância ligada.")
        _mudar(inst, "desligando", "pedido de desligamento ACPI enviado ao convidado")
        _em_segundo_plano(_desligar, inst.pk)
    elif acao == "iniciar":
        with TRAVA:
            if inst.estado not in ("desligada", "falha"):
                raise Recusa("Só é possível iniciar uma instância desligada.")
            r, lim = reservado(), limites()
            if r["memoria_mb"] + inst.memoria_mb > lim["memoria_mb"] or r["cpus"] + inst.cpus > lim["cpus"] \
                    or r["instancias"] + 1 > lim["instancias"]:
                raise Recusa("Sem capacidade no host para ligar agora.")
            _mudar(inst, "iniciando", "reserva refeita; ligando no host")
        _em_segundo_plano(_iniciar, inst.pk)
    elif acao in ("excluir", "limpar"):
        if inst.estado in ("excluída", "em exclusão", "em criação"):
            raise Recusa("A instância não pode ser excluída neste estado.")
        _mudar(inst, "em exclusão", "removendo a VM do host (a base e as VMs existentes não são tocadas)")
        _em_segundo_plano(_excluir, inst.pk)
    elif acao == "forcar":
        if inst.estado != "desligando":
            raise Recusa("Forçar só vale para uma instância presa em desligamento.")
        _em_segundo_plano(_forcar, inst.pk)
    else:
        raise Recusa("Ação desconhecida.")


def _desligar(pk):
    inst = LabInstancia.objects.get(pk=pk)
    try:
        vdi.acao(inst.nome, "desligar")
        for _ in range(24):
            time.sleep(5)
            r = vdi.consultar(inst.nome)
            if not r or r.get("estado") in ("poweroff", "aborted", "saved"):
                _mudar(inst, "desligada", "desligada no host; reserva de CPU/memória liberada (disco mantido)")
                return
        inst.detalhe = "o convidado não desligou em 120 s; use Forçar"
        inst.save(update_fields=["detalhe"])
    except vdi.ErroAgente as e:
        _mudar(inst, "falha", f"desligamento: {e}")


def _forcar(pk):
    inst = LabInstancia.objects.get(pk=pk)
    try:
        vdi.acao(inst.nome, "forcar")
        _mudar(inst, "desligada", "desligamento forçado no host; reserva liberada")
    except vdi.ErroAgente as e:
        _mudar(inst, "falha", f"desligamento forçado: {e}")


def _iniciar(pk):
    inst = LabInstancia.objects.get(pk=pk)
    try:
        vdi.acao(inst.nome, "iniciar")
    except vdi.ErroAgente as e:
        _mudar(inst, "falha", f"início: {e}")
        return
    _aguardar_pronta(inst)


def _excluir(pk):
    inst = LabInstancia.objects.get(pk=pk)
    try:
        vdi.excluir(inst.nome)
        _mudar(inst, "excluída", "VM e disco removidos do host; reservas liberadas", ip=None)
    except vdi.ErroAgente as e:
        _mudar(inst, "falha", f"exclusão: {e}")


def reconciliar():
    """Compara banco e host depois de reinício do backend/agente ou de timeout."""
    inv = vdi.inventario()
    no_host = {i["nome"]: i for i in inv["instancias"] if i}
    relatorio = []
    for inst in LabInstancia.objects.exclude(estado="excluída"):
        vm = no_host.pop(inst.nome, None)
        if vm is None:
            if inst.estado == "em exclusão":
                _mudar(inst, "excluída", "reconciliação: VM já ausente no host")
            elif inst.estado != "solicitada":
                _mudar(inst, "falha", "reconciliação: VM não existe no host; reserva liberada")
            relatorio.append(f"{inst.nome}: ausente no host")
            continue
        if not inst.mac and vm.get("mac"):
            inst.mac, inst.uuid = vm["mac"], vm.get("uuid") or ""
            inst.save(update_fields=["mac", "uuid"])
        ligada = vm.get("estado") == "running"
        if ligada and inst.estado in ("desligada", "falha", "em criação", "solicitada"):
            _mudar(inst, "iniciando", "reconciliação: VM ligada no host; conferindo desktop")
            _em_segundo_plano(_aguardar_pronta_pk, inst.pk)
        elif not ligada and inst.estado in ("disponível", "iniciando", "desligando"):
            _mudar(inst, "desligada", f"reconciliação: VM {vm.get('estado')} no host")
        relatorio.append(f"{inst.nome}: host {vm.get('estado')} · painel {inst.estado}")
    for nome in no_host:
        relatorio.append(f"{nome}: existe no host sem registro no painel (órfã; não foi alterada)")
    return relatorio, inv


def _aguardar_pronta_pk(pk):
    _aguardar_pronta(LabInstancia.objects.get(pk=pk))

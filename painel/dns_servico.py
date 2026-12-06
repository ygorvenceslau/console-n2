"""Regras de negócio do módulo DNS: alterar registros com versão, aplicar e restaurar."""
from django.db import transaction

from .integracoes import dns as dns_int
from .models import DnsRegistro, DnsVersao


def registros_atuais():
    return [r.como_dict() for r in DnsRegistro.objects.all()]


def _publicar(novos, autor, motivo):
    """Gera serial, aplica no BIND e grava a versão. Chamar dentro de transaction.atomic:
    se aplicar() levantar ErroDNS, a transação desfaz a mudança no banco."""
    ultimo = DnsVersao.objects.order_by("-serial").values_list("serial", flat=True).first()
    serial = dns_int.proximo_serial(ultimo)
    relatorio = dns_int.aplicar(novos, serial)
    DnsVersao.objects.create(serial=serial, autor=autor, motivo=motivo[:200], registros=novos)
    return relatorio


def _substituir_tudo(novos):
    DnsRegistro.objects.all().delete()
    DnsRegistro.objects.bulk_create([DnsRegistro(**r) for r in novos])


def salvar(dados, autor, registro_id=None):
    with transaction.atomic():
        atuais = list(DnsRegistro.objects.select_for_update().all())
        outros = [r.como_dict() for r in atuais if r.pk != registro_id]
        if registro_id is not None and not any(r.pk == registro_id for r in atuais):
            raise dns_int.ErroDNS("Registro não encontrado.")
        novo = dns_int.validar(dados, outros)
        novos = outros + [novo]
        acao = "alterar" if registro_id else "criar"
        relatorio = _publicar(novos, autor, f"{acao} {novo['nome']} {novo['tipo']} {novo['valor']}")
        _substituir_tudo(novos)
    return novo, relatorio


def remover(registro_id, autor):
    with transaction.atomic():
        atuais = list(DnsRegistro.objects.select_for_update().all())
        alvo = next((r for r in atuais if r.pk == registro_id), None)
        if alvo is None:
            raise dns_int.ErroDNS("Registro não encontrado.")
        novos = [r.como_dict() for r in atuais if r.pk != registro_id]
        relatorio = _publicar(novos, autor, f"remover {alvo.nome} {alvo.tipo} {alvo.valor}")
        _substituir_tudo(novos)
    return alvo.como_dict(), relatorio


def restaurar(versao_id, autor):
    with transaction.atomic():
        DnsRegistro.objects.select_for_update().all()
        versao = DnsVersao.objects.get(pk=versao_id)
        novos = list(versao.registros)
        relatorio = _publicar(novos, autor, f"restaurar versão {versao.serial}")
        _substituir_tudo(novos)
    return versao, relatorio

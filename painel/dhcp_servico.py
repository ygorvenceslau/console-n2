"""Regras do módulo DHCP: reservas e parâmetros com versão e restauração."""
from django.db import transaction

from .integracoes import dhcp as dhcp_int
from .models import DhcpConfig, DhcpReserva, DhcpVersao


def _publicar(cfg, reservas, autor, motivo):
    saida = dhcp_int.aplicar(cfg, reservas)
    DhcpVersao.objects.create(autor=autor, motivo=motivo[:200], config=cfg, reservas=reservas)
    return saida


def _gravar(cfg, reservas):
    c = DhcpConfig.atual()
    c.pool_inicio, c.pool_fim, c.lease_s = cfg["pool_inicio"], cfg["pool_fim"], cfg["lease_s"]
    c.save()
    DhcpReserva.objects.all().delete()
    DhcpReserva.objects.bulk_create([DhcpReserva(**r) for r in reservas])


def salvar_reserva(dados, autor, reserva_id=None):
    with transaction.atomic():
        atuais = list(DhcpReserva.objects.select_for_update().all())
        if reserva_id is not None and not any(r.pk == reserva_id for r in atuais):
            raise dhcp_int.ErroDHCP("Reserva não encontrada.")
        cfg = DhcpConfig.atual().como_dict()
        outras = [r.como_dict() for r in atuais if r.pk != reserva_id]
        nova = dhcp_int.validar_reserva(dados, outras, cfg)
        reservas = outras + [nova]
        saida = _publicar(cfg, reservas, autor, f"{'alterar' if reserva_id else 'criar'} reserva {nova['mac']} -> {nova['ip']}")
        _gravar(cfg, reservas)
    return nova, saida


def remover_reserva(reserva_id, autor):
    with transaction.atomic():
        atuais = list(DhcpReserva.objects.select_for_update().all())
        alvo = next((r for r in atuais if r.pk == reserva_id), None)
        if alvo is None:
            raise dhcp_int.ErroDHCP("Reserva não encontrada.")
        cfg = DhcpConfig.atual().como_dict()
        reservas = [r.como_dict() for r in atuais if r.pk != reserva_id]
        saida = _publicar(cfg, reservas, autor, f"remover reserva {alvo.mac} -> {alvo.ip}")
        _gravar(cfg, reservas)
    return alvo.como_dict(), saida


def salvar_config(dados, autor):
    with transaction.atomic():
        reservas = [r.como_dict() for r in DhcpReserva.objects.select_for_update().all()]
        cfg = dhcp_int.validar_config(dados)
        saida = _publicar(cfg, reservas, autor,
                          f"parâmetros: faixa {cfg['pool_inicio']}-{cfg['pool_fim']}, concessão {cfg['lease_s']} s")
        _gravar(cfg, reservas)
    return cfg, saida


def restaurar(versao_id, autor):
    with transaction.atomic():
        DhcpReserva.objects.select_for_update().all()
        v = DhcpVersao.objects.get(pk=versao_id)
        saida = _publicar(v.config, list(v.reservas), autor, f"restaurar versão de {v.criada_em:%d/%m %H:%M:%S}")
        _gravar(v.config, list(v.reservas))
    return v, saida


def aplicar_inicial(autor="instalacao"):
    with transaction.atomic():
        cfg = dhcp_int.validar_config(DhcpConfig.atual().como_dict())
        reservas = [r.como_dict() for r in DhcpReserva.objects.all()]
        return _publicar(cfg, reservas, autor, "configuração inicial")

"""Regras do módulo iSCSI: volumes e clientes autorizados, com versão e restauração."""
from django.db import transaction
from django.utils import timezone

from .integracoes import iscsi as iscsi_int
from .models import IscsiVersao, IscsiVolume


def _publicar(volumes, autor, motivo):
    saida = iscsi_int.aplicar(volumes)
    IscsiVersao.objects.create(autor=autor, motivo=motivo[:200], volumes=volumes)
    return saida


def _gravar(volumes):
    IscsiVolume.objects.all().delete()
    IscsiVolume.objects.bulk_create([IscsiVolume(**v) for v in volumes])


def salvar_volume(dados, autor, volume_id=None):
    with transaction.atomic():
        atuais = list(IscsiVolume.objects.select_for_update().all())
        original = next((v for v in atuais if v.pk == volume_id), None)
        if volume_id is not None and original is None:
            raise iscsi_int.ErroISCSI("Volume não encontrado.")
        outros = [v.como_dict() for v in atuais if v.pk != volume_id]
        novo = iscsi_int.validar_volume(dados, outros, original.como_dict() if original else None)
        volumes = outros + [novo]
        if original:
            antes, depois = set(original.clientes), set(novo["clientes"])
            partes = [f"+{c}" for c in sorted(depois - antes)] + [f"-{c}" for c in sorted(antes - depois)]
            motivo = f"alterar {novo['nome']}: " + (", ".join(partes) or "descrição")
        else:
            motivo = f"criar volume {novo['nome']} ({novo['tamanho_mb']} MB, {len(novo['clientes'])} cliente(s))"
        saida = _publicar(volumes, autor, motivo)
        _gravar(volumes)
    return novo, motivo, saida


def remover_volume(volume_id, autor):
    with transaction.atomic():
        atuais = list(IscsiVolume.objects.select_for_update().all())
        alvo = next((v for v in atuais if v.pk == volume_id), None)
        if alvo is None:
            raise iscsi_int.ErroISCSI("Volume não encontrado.")
        volumes = [v.como_dict() for v in atuais if v.pk != volume_id]
        saida = _publicar(volumes, autor, f"remover volume {alvo.nome} (arquivo mantido em /srv/iscsi)")
        _gravar(volumes)
    return alvo.como_dict(), saida


def restaurar(versao_id, autor):
    with transaction.atomic():
        IscsiVolume.objects.select_for_update().all()
        v = IscsiVersao.objects.get(pk=versao_id)
        saida = _publicar(list(v.volumes), autor, f"restaurar versão de {timezone.localtime(v.criada_em):%d/%m %H:%M:%S}")
        _gravar(list(v.volumes))
    return v, saida


def aplicar_inicial(autor="instalacao"):
    with transaction.atomic():
        if not IscsiVolume.objects.exists():
            IscsiVolume.objects.create(nome="dados", tamanho_mb=512, clientes=[],
                                       descricao="volume de teste do laboratório")
        volumes = [v.como_dict() for v in IscsiVolume.objects.all()]
        return _publicar(volumes, autor, "configuração inicial")

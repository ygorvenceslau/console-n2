from django.core.management.base import BaseCommand
from django.db import transaction

from painel import dns_servico
from painel.integracoes import dns as dns_int
from painel.models import DnsRegistro, DnsVersao

INICIAIS = [
    {"nome": "servidor", "tipo": "A", "valor": "192.168.100.10", "gerar_ptr": True},
    {"nome": "site", "tipo": "A", "valor": "192.168.100.10"},
    {"nome": "mail", "tipo": "A", "valor": "192.168.100.10"},
    {"nome": "console", "tipo": "A", "valor": "192.168.100.10"},
    {"nome": "ubuntu", "tipo": "A", "valor": "192.168.100.20", "gerar_ptr": True},
    {"nome": "www", "tipo": "CNAME", "valor": "site"},
    {"nome": "@", "tipo": "MX", "valor": "mail", "prioridade": 10},
]


class Command(BaseCommand):
    help = "Cria os registros iniciais da zona empresa.test e grava os arquivos de zona"

    def add_arguments(self, parser):
        parser.add_argument("--sem-reload", action="store_true",
                            help="só grava e valida os arquivos (antes do named conhecer as zonas)")

    def handle(self, *args, **opts):
        if DnsRegistro.objects.exists():
            self.stdout.write("Já existem registros; nada a fazer.")
            return
        validados = []
        for r in INICIAIS:
            validados.append(dns_int.validar(r, validados))
        with transaction.atomic():
            ultimo = DnsVersao.objects.order_by("-serial").values_list("serial", flat=True).first()
            serial = dns_int.proximo_serial(ultimo)
            rel = dns_int.aplicar(validados, serial, recarregar=not opts["sem_reload"])
            DnsVersao.objects.create(serial=serial, autor="instalacao", motivo="zona inicial", registros=validados)
            DnsRegistro.objects.bulk_create([DnsRegistro(**r) for r in validados])
        for linha in rel["validacao"]:
            self.stdout.write(linha)
        self.stdout.write(self.style.SUCCESS(f"Zona criada com serial {serial}"))

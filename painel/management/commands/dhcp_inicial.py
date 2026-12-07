from django.core.management.base import BaseCommand

from painel import dhcp_servico


class Command(BaseCommand):
    help = "Gera, valida e aplica a configuração inicial do Kea DHCPv4"

    def handle(self, *args, **opts):
        saida = dhcp_servico.aplicar_inicial()
        self.stdout.write(saida)
        self.stdout.write(self.style.SUCCESS("Configuração DHCP aplicada."))

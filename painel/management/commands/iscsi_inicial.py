from django.core.management.base import BaseCommand

from painel import iscsi_servico


class Command(BaseCommand):
    help = "Cria o volume inicial 'dados' (sem clientes autorizados) e aplica a configuração do tgt."

    def handle(self, *args, **opts):
        saida = iscsi_servico.aplicar_inicial()
        self.stdout.write(saida or "OK")
        self.stdout.write("Configuração iSCSI aplicada.")

from django.core.management.base import BaseCommand

from painel.models import LabImagem, LabPerfil


class Command(BaseCommand):
    help = "Cria o catálogo inicial do laboratório virtual (imagem-base e perfis)"

    def handle(self, *args, **opts):
        LabImagem.objects.get_or_create(nome="BASE-LINUX-v1", defaults={
            "snapshot": "v1", "descricao": "Ubuntu + XFCE + xrdp (identidade gerada no primeiro boot)"})
        LabPerfil.objects.get_or_create(nome="Leve", defaults={"cpus": 1, "memoria_mb": 2048})
        LabPerfil.objects.get_or_create(nome="Padrão", defaults={"cpus": 2, "memoria_mb": 3072})
        for p in LabPerfil.objects.all():
            self.stdout.write(f"perfil: {p}")
        self.stdout.write(self.style.SUCCESS("Catálogo pronto."))

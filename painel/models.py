from django.conf import settings
from django.db import models


class ContaCorreio(models.Model):
    """Conta de correio de teste que o console pode usar.
    A senha NÃO fica no banco: vem do .env (CONSOLE_EMAIL_SENHA_<USUARIO>)."""
    usuario_imap = models.CharField("usuário IMAP", max_length=50, unique=True)
    endereco = models.EmailField("endereço", unique=True)
    usuarios_autorizados = models.ManyToManyField(
        settings.AUTH_USER_MODEL, blank=True, related_name="contas_correio",
        verbose_name="usuários do console autorizados")

    class Meta:
        verbose_name = "conta de correio"
        verbose_name_plural = "contas de correio"
        ordering = ["endereco"]

    def __str__(self):
        return self.endereco


class EstadoHostname(models.Model):
    """Guarda o hostname original antes de uma alteração temporária pelo console."""
    original = models.CharField(max_length=63, blank=True)
    valor_teste = models.CharField(max_length=63, blank=True)
    alterado_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                     on_delete=models.SET_NULL, related_name="+")
    alterado_em = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "estado do hostname"
        verbose_name_plural = "estado do hostname"

    @classmethod
    def atual(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    @property
    def pendente(self):
        """True quando há uma alteração ainda não restaurada."""
        return bool(self.original)


class Auditoria(models.Model):
    """Trilha de auditoria persistente. O painel só cria registros: não há tela para editar ou excluir.
    Isso não torna o registro inviolável para quem administra o banco ou o sistema."""
    instante = models.DateTimeField(auto_now_add=True, db_index=True)
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                on_delete=models.SET_NULL, related_name="+")
    username = models.CharField(max_length=150, blank=True)
    perfil = models.CharField(max_length=20, blank=True)
    recurso = models.CharField(max_length=60)
    acao = models.CharField(max_length=80)
    resultado = models.CharField(max_length=20)       # sucesso | falha | recusado | desconhecido
    correlacao = models.CharField(max_length=36, db_index=True)
    detalhe = models.TextField(blank=True)
    origem_ip = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        verbose_name = "evento de auditoria"
        verbose_name_plural = "auditoria"
        ordering = ["-instante"]


class DnsRegistro(models.Model):
    """Registro da zona empresa.test gerenciado pelo console (fonte da verdade dos arquivos de zona)."""
    TIPOS = [("A", "A"), ("CNAME", "CNAME"), ("MX", "MX"), ("TXT", "TXT")]
    nome = models.CharField(max_length=63)                # rótulo relativo à zona ou "@"
    tipo = models.CharField(max_length=5, choices=TIPOS)
    valor = models.CharField(max_length=255)
    prioridade = models.PositiveIntegerField(null=True, blank=True)   # só MX
    ttl = models.PositiveIntegerField(default=300)
    gerar_ptr = models.BooleanField(default=False)        # só A: cria o PTR na zona reversa

    class Meta:
        ordering = ["nome", "tipo", "valor"]

    def como_dict(self):
        return {"nome": self.nome, "tipo": self.tipo, "valor": self.valor,
                "prioridade": self.prioridade, "ttl": self.ttl, "gerar_ptr": self.gerar_ptr}


class DnsVersao(models.Model):
    """Cada versão aplicada da zona (instantâneo dos registros) para consulta e restauração."""
    serial = models.BigIntegerField(unique=True)
    criada_em = models.DateTimeField(auto_now_add=True)
    autor = models.CharField(max_length=150, blank=True)
    motivo = models.CharField(max_length=200)
    registros = models.JSONField()

    class Meta:
        ordering = ["-serial"]


class DhcpReserva(models.Model):
    """Reserva de endereço fixo por MAC no Kea DHCPv4."""
    mac = models.CharField(max_length=17, unique=True)
    ip = models.GenericIPAddressField(protocol="IPv4", unique=True)
    hostname = models.CharField(max_length=63, blank=True)

    class Meta:
        ordering = ["ip"]

    def como_dict(self):
        return {"mac": self.mac, "ip": self.ip, "hostname": self.hostname}


class DhcpConfig(models.Model):
    """Parâmetros da sub-rede (linha única)."""
    pool_inicio = models.GenericIPAddressField(protocol="IPv4", default="192.168.100.100")
    pool_fim = models.GenericIPAddressField(protocol="IPv4", default="192.168.100.150")
    lease_s = models.PositiveIntegerField(default=3600)

    @classmethod
    def atual(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def como_dict(self):
        return {"pool_inicio": self.pool_inicio, "pool_fim": self.pool_fim, "lease_s": self.lease_s}


class DhcpVersao(models.Model):
    """Configuração aplicada (parâmetros + reservas) para consulta e restauração."""
    criada_em = models.DateTimeField(auto_now_add=True)
    autor = models.CharField(max_length=150, blank=True)
    motivo = models.CharField(max_length=200)
    config = models.JSONField()
    reservas = models.JSONField()

    class Meta:
        ordering = ["-criada_em", "-pk"]

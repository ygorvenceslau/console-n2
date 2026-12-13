"""Testes automatizados de autorização, validação e adaptadores (com mocks; não substituem a demonstração real).
Executar no Debian:  python manage.py test painel
"""
import socket
import struct
import threading
import time
from unittest import mock

from django.contrib.auth.models import Group, User
from django.test import TestCase, override_settings

from .integracoes import controle, metricas, ntp
from .models import Auditoria, NtpTeste
from .permissoes import ADMIN, LEITOR, OPERADOR

ESTADO_ATIVO = {"estado": "ativo", "detalhe": "active (running)"}
RESULTADO_OK = {"antes": ESTADO_ATIVO, "depois": ESTADO_ATIVO, "teste_porta": {"porta": 80, "aberta": True},
                "confirmado": True, "codigo": 0, "saida": "", "duracao_s": 0.1}

TRACKING = "C8194852,200.25.72.82,2,1733650000.0,-0.000945,-0.0012,0.0007,-3.5,0.0,0.1,0.025,0.015,64.0,Normal\n"
SOURCES = "^,*,200.25.72.82,1,6,377,54,0.006603,0.0066,0.002\n^,?,2001:db8::1,0,10,0,-,,,\n"
CLIENTS = "192.168.100.20,6,0,6,-,34,0,0,-,-\n127.0.0.1,0,0,-,-,-,3,0,-,1\n"


def chronyc_falso(cmd, **kw):
    return mock.Mock(returncode=0, stderr="", stdout={"tracking": TRACKING, "sources": SOURCES,
                                                      "clients": CLIENTS}.get(cmd[-1], ""))


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        for nome, grupo in (("adm", ADMIN), ("op", OPERADOR), ("lei", LEITOR)):
            g, _ = Group.objects.get_or_create(name=grupo)
            u = User.objects.create_user(nome, password="x")
            u.groups.add(g)

    def entrar(self, nome):
        self.client.login(username=nome, password="x")


@mock.patch.object(metricas, "estado_servico", return_value=ESTADO_ATIVO)
@mock.patch.object(metricas, "porta_aberta", return_value={"porta": 80, "aberta": True, "duracao_ms": 1, "instante": ""})
@mock.patch.object(metricas, "testar_http", return_value={"ok": True, "codigo": 200, "duracao_ms": 1})
class ControleServicosTest(Base):
    """T-SRV: iniciar/parar/reiniciar respeitam perfil, criticidade e lista fechada."""

    def post(self, unidade, acao):
        return self.client.post(f"/servicos/{unidade}/{acao}/")

    @mock.patch.object(controle, "executar", return_value=RESULTADO_OK)
    def test_admin_executa_qualquer_acao(self, ex, *_):
        self.entrar("adm")
        for unidade, acao in (("apache2", "reiniciar"), ("ssh", "reiniciar"), ("vsftpd", "parar")):
            self.assertEqual(self.post(unidade, acao).status_code, 302)
        self.assertEqual(ex.call_count, 3)
        self.assertEqual(Auditoria.objects.filter(recurso="servicos", resultado="sucesso").count(), 3)

    @mock.patch.object(controle, "executar", return_value=RESULTADO_OK)
    def test_operador_so_reinicia_nao_critico(self, ex, *_):
        self.entrar("op")
        self.assertEqual(self.post("apache2", "reiniciar").status_code, 302)
        self.assertEqual(self.post("ssh", "reiniciar").status_code, 403)        # crítico
        self.assertEqual(self.post("apache2", "parar").status_code, 403)        # parar é só do admin
        self.assertEqual(ex.call_count, 1)
        self.assertTrue(Auditoria.objects.filter(resultado="recusado", acao="parar apache2").exists())

    @mock.patch.object(controle, "executar")
    def test_leitor_nao_altera(self, ex, *_):
        self.entrar("lei")
        self.assertEqual(self.post("apache2", "reiniciar").status_code, 403)
        ex.assert_not_called()

    @mock.patch.object(controle, "executar")
    def test_fora_da_lista(self, ex, *_):
        self.entrar("adm")
        self.assertEqual(self.post("bash", "iniciar").status_code, 404)
        self.assertEqual(self.post("apache2", "apagar").status_code, 404)
        ex.assert_not_called()

    def test_get_nao_executa(self, *_):
        self.entrar("adm")
        self.assertEqual(self.client.get("/servicos/apache2/parar/").status_code, 405)


class NtpTest(Base):
    """T-NTP: leitura do chrony e experimento de carga."""

    @mock.patch("painel.integracoes.ntp.subprocess.run", side_effect=chronyc_falso)
    def test_leitura_chronyc(self, _):
        self.assertEqual(ntp.tracking()["estrato"], 2)
        f = ntp.fontes()
        self.assertTrue(f[0]["selecionada"])
        self.assertEqual(f[1]["estado"], "inutilizável")
        self.assertEqual(ntp.clientes(), [{"ip": "192.168.100.20", "pacotes": 6, "descartados": 0,
                                           "intervalo": "6", "ultimo_s": "34"}])

    def test_limites_do_teste(self):
        with self.assertRaises(ntp.ErroNTP):
            ntp.teste_carga(ntp.LIMITE_CONSULTAS + 1, 10)
        with self.assertRaises(ntp.ErroNTP):
            ntp.teste_carga(10, 0)

    def test_carga_contra_servidor_ntp_local(self):
        """Servidor NTP mínimo em 127.0.0.1 (porta livre) para validar o cálculo de atraso e deslocamento."""
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.bind(("127.0.0.1", 0))
        porta = s.getsockname()[1]

        def responder():
            while True:
                try:
                    _, origem = s.recvfrom(64)
                except OSError:
                    return
                t = time.time() + ntp.EPOCA_NTP
                seg, fr = int(t), int((t % 1) * 2 ** 32)
                s.sendto(bytes([0x24, 2, 0, 0]) + b"\0" * 28 + struct.pack("!IIII", seg, fr, seg, fr), origem)

        threading.Thread(target=responder, daemon=True).start()
        with override_settings(CONSOLE_SERVIDOR_IP="127.0.0.1"), mock.patch.object(ntp, "PORTA_NTP", porta):
            r = ntp.teste_carga(50, 5)
        s.close()
        self.assertEqual((r["respondidas"], r["perdidas"], r["estrato"]), (50, 0, 2))
        self.assertLess(abs(r["offset_medio_ms"]), 50)

    @mock.patch("painel.integracoes.ntp.subprocess.run", side_effect=chronyc_falso)
    @mock.patch.object(metricas, "estado_servico", return_value=ESTADO_ATIVO)
    def test_permissoes_da_pagina(self, *_):
        resultado = {"consultas": 10, "concorrencia": 2, "respondidas": 10, "perdidas": 0, "p50_ms": 0.1,
                     "p95_ms": 0.2, "max_ms": 0.3, "offset_medio_ms": 0.0, "duracao_s": 0.01, "vazao_qps": 1000,
                     "estrato": 2}
        with mock.patch.object(ntp, "teste_carga", return_value=resultado):
            self.entrar("lei")
            self.assertEqual(self.client.get("/ntp/").status_code, 200)
            self.assertEqual(self.client.post("/ntp/teste/", {"consultas": 10, "concorrencia": 2}).status_code, 403)
            self.entrar("op")
            self.assertEqual(self.client.post("/ntp/teste/", {"consultas": 10, "concorrencia": 2}).status_code, 302)
        self.assertEqual(NtpTeste.objects.count(), 1)
        self.assertTrue(Auditoria.objects.filter(recurso="ntp", resultado="sucesso").exists())


@override_settings(CONSOLE_VDI_LIMITE_MB=5120, CONSOLE_VDI_LIMITE_CPUS=3, CONSOLE_VDI_LIMITE_INSTANCIAS=2,
                   CONSOLE_VDI_COTA=1, CONSOLE_VDI_COTA_ADMIN=2)
@mock.patch("painel.lab_servico._em_segundo_plano")
class AdmissaoLabTest(Base):
    """T-VDI-02: repetição não duplica; cota e capacidade recusam sem criar instância."""

    def setUp(self):
        from .models import LabImagem, LabPerfil
        self.img = LabImagem.objects.create(nome="BASE-LINUX-v1", snapshot="v2", descricao="teste")
        self.leve = LabPerfil.objects.create(nome="Leve", cpus=1, memoria_mb=2048)
        self.padrao = LabPerfil.objects.create(nome="Padrão", cpus=2, memoria_mb=3072)

    def pedir(self, nome, perfil):
        import uuid
        from . import lab_servico
        return lab_servico.admitir(User.objects.get(username=nome), self.img.pk, perfil.pk, str(uuid.uuid4()))

    def test_repeticao_devolve_a_mesma(self, segundo_plano):
        from . import lab_servico
        from .models import LabInstancia
        op = "6f1c2a4e-0000-4000-8000-000000000001"
        op_user = User.objects.get(username="op")
        a, nova_a = lab_servico.admitir(op_user, self.img.pk, self.leve.pk, op)
        b, nova_b = lab_servico.admitir(op_user, self.img.pk, self.leve.pk, op)
        self.assertEqual((a.pk, nova_a, nova_b), (b.pk, True, False))
        self.assertEqual(LabInstancia.objects.count(), 1)
        self.assertEqual(segundo_plano.call_count, 1)          # provisiona uma vez só

    def test_cota_do_operador(self, _):
        from . import lab_servico
        self.pedir("op", self.leve)
        with self.assertRaisesMessage(lab_servico.Recusa, "Cota atingida"):
            self.pedir("op", self.leve)

    def test_capacidade_do_host(self, _):
        from . import lab_servico
        from .models import LabInstancia
        self.pedir("adm", self.padrao)                          # 2 vCPU / 3 GB
        with self.assertRaisesMessage(lab_servico.Recusa, "Sem capacidade"):
            self.pedir("op", self.padrao)                       # passaria de 3 vCPU e 5 GB
        self.assertEqual(LabInstancia.objects.count(), 1)

    def test_outro_usuario_nao_opera(self, _):
        from . import lab_servico
        inst, _ = self.pedir("adm", self.leve)
        with self.assertRaisesMessage(lab_servico.Recusa, "Apenas o dono"):
            lab_servico.executar(User.objects.get(username="op"), inst, "excluir")


AMOSTRA_TGT = """Target 1: iqn.2026-12.test.empresa:dados
    System information:
        Driver: iscsi
        State: ready
    I_T nexus information:
        I_T nexus: 2
            Initiator: iqn.2004-10.com.ubuntu:01:abc123 alias: UbuntuClient
            Connection: 0
                IP Address: 192.168.100.20
    LUN information:
        LUN: 0
            Type: controller
            Size: 0 MB, Block size: 1
            Backing store path: None
        LUN: 1
            Type: disk
            Size: 537 MB, Block size: 512
            Backing store type: rdwr
            Backing store path: /srv/iscsi/dados.img
    Account information:
    ACL information:
        192.168.100.0/24
        iqn.2004-10.com.ubuntu:01:abc123
"""
IQN_UBUNTU = "iqn.2004-10.com.ubuntu:01:abc123"


class IscsiTest(Base):
    """T-EXT: validação, geração aceita pelo helper, leitura do tgt-admin e permissões."""

    def test_validacao(self):
        from .integracoes import iscsi
        ok = iscsi.validar_volume({"nome": "dados", "tamanho_mb": "512", "clientes": IQN_UBUNTU + "\n"}, [])
        self.assertEqual(ok["clientes"], [IQN_UBUNTU])
        casos = [({"nome": "Dados!", "tamanho_mb": "512"}, "Nome"),
                 ({"nome": "x2", "tamanho_mb": "10"}, "Tamanho entre"),
                 ({"nome": "x2", "tamanho_mb": "512", "clientes": "nao-e-iqn"}, "IQN inválido"),
                 ({"nome": "x2", "tamanho_mb": "512", "clientes": f"{IQN_UBUNTU}\n{IQN_UBUNTU}"}, "repetido")]
        for dados, msg in casos:
            with self.assertRaisesMessage(iscsi.ErroISCSI, msg):
                iscsi.validar_volume(dados, [])
        with self.assertRaisesMessage(iscsi.ErroISCSI, "Só um cliente por volume"):
            iscsi.validar_volume({"nome": "x3", "tamanho_mb": "64",
                                  "clientes": IQN_UBUNTU + "\niqn.2004-10.com.ubuntu:01:outro"}, [])
        with self.assertRaisesMessage(iscsi.ErroISCSI, "Já existe"):
            iscsi.validar_volume({"nome": "dados", "tamanho_mb": "64"}, [ok])
        with self.assertRaisesMessage(iscsi.ErroISCSI, "passaria de"):
            iscsi.validar_volume({"nome": "grande", "tamanho_mb": "2048"},
                                 [{"nome": "a1", "tamanho_mb": 2048, "clientes": []},
                                  {"nome": "a2", "tamanho_mb": 100, "clientes": []}])
        with self.assertRaisesMessage(iscsi.ErroISCSI, "só é definido na criação"):
            iscsi.validar_volume({"nome": "dados", "tamanho_mb": "600"}, [], original=ok)

    def test_gerado_passa_no_filtro_do_helper(self):
        """A configuração gerada tem de passar no mesmo filtro de linhas que o helper aplica como root."""
        import pathlib
        import re as re_mod
        import subprocess as sp
        import tempfile as tf
        from .integracoes import iscsi
        conf = iscsi.gerar([{"nome": "dados", "tamanho_mb": 512, "clientes": [IQN_UBUNTU]},
                            {"nome": "vazio", "tamanho_mb": 64, "clientes": []}])
        self.assertIn("initiator-name " + IQN_UBUNTU, conf)
        self.assertIn("initiator-address 127.0.0.1", conf)          # sem cliente = fechado para a rede
        self.assertIn("initiator-address 192.168.100.0/24", conf)   # com cliente: só da rede interna
        helper = pathlib.Path(__file__).resolve().parent.parent / "deploy/iscsi/console-iscsi"
        texto = helper.read_text()
        prefixo = re_mod.search(r"PREFIXO='([^']+)'", texto).group(1)
        nome = re_mod.search(r"NOME='([^']+)'", texto).group(1)
        padrao = re_mod.search(r'grep -nvE "(\^.*\$)" "\$STAGE"', texto).group(1)
        padrao = padrao.replace("${PREFIXO}", prefixo).replace("${NOME}", nome).replace("${DIR}", "/srv/iscsi")
        with tf.NamedTemporaryFile("w", suffix=".conf", delete=False) as f:
            f.write(conf + "\n<target iqn.2026-12.test.empresa:x>; rm -rf /\n")
        r = sp.run(["grep", "-nvE", padrao, f.name], capture_output=True, text=True)
        self.assertEqual(r.stdout.count("\n"), 1)                    # só a linha maliciosa é rejeitada
        self.assertIn("rm -rf", r.stdout)

    def test_leitura_do_tgt_admin(self):
        from .integracoes import iscsi
        alvos = iscsi.interpretar_estado(AMOSTRA_TGT)
        a = alvos["iqn.2026-12.test.empresa:dados"]
        self.assertEqual(a["sessoes"], [{"iniciador": IQN_UBUNTU, "ip": "192.168.100.20"}])
        self.assertEqual([l["caminho"] for l in a["luns"]], ["/srv/iscsi/dados.img"])
        self.assertEqual(a["acl"], ["192.168.100.0/24", IQN_UBUNTU])

    @mock.patch.object(metricas, "estado_servico", return_value=ESTADO_ATIVO)
    def test_fluxo_pelo_painel(self, _):
        from .integracoes import iscsi
        from .models import IscsiVersao, IscsiVolume
        with mock.patch.object(iscsi, "aplicar", return_value="OK") as ap, \
                mock.patch.object(iscsi, "estado", return_value=(iscsi.interpretar_estado(AMOSTRA_TGT), AMOSTRA_TGT)), \
                mock.patch.object(iscsi, "escutando", return_value=True):
            self.entrar("op")
            self.assertEqual(self.client.get("/iscsi/").status_code, 200)
            self.assertEqual(self.client.post("/iscsi/salvar/", {"nome": "dados", "tamanho_mb": "512"}).status_code, 403)
            self.entrar("adm")
            r = self.client.post("/iscsi/salvar/", {"nome": "dados", "tamanho_mb": "512", "clientes": IQN_UBUNTU})
            self.assertEqual(r.status_code, 302)
            r = self.client.post("/iscsi/salvar/", {"nome": "ruim", "tamanho_mb": "512", "clientes": "xyz"})
            self.assertEqual(r.status_code, 400)                       # recusado, nada aplicado
            vol = IscsiVolume.objects.get(nome="dados")
            r = self.client.post("/iscsi/salvar/", {"id": vol.pk, "nome": "dados", "tamanho_mb": "512", "clientes": ""})
            self.assertEqual(r.status_code, 302)                       # revogar o cliente
            self.assertEqual(IscsiVolume.objects.get(nome="dados").clientes, [])
            primeira = IscsiVersao.objects.order_by("pk").first()
            self.assertEqual(self.client.post(f"/iscsi/versao/{primeira.pk}/restaurar/").status_code, 302)
            self.assertEqual(IscsiVolume.objects.get(nome="dados").clientes, [IQN_UBUNTU])
            self.assertEqual(ap.call_count, 3)
            pagina = self.client.get("/iscsi/").content.decode()
            self.assertIn("192.168.100.20", pagina)
        self.assertTrue(Auditoria.objects.filter(recurso="iscsi", resultado="recusado").exists())
        self.assertEqual(Auditoria.objects.filter(recurso="iscsi", resultado="sucesso").exclude(acao="consultar").count(), 3)


class SegurancaTest(Base):
    """7.1/7.3: limite de tentativas, expiração absoluta, auditoria de consultas e página de auditoria."""

    def setUp(self):
        from django.core.cache import cache
        cache.clear()

    def test_limite_de_tentativas(self):
        for _ in range(5):
            r = self.client.post("/login/", {"username": "adm", "password": "errada"})
            self.assertEqual(r.status_code, 200)
        r = self.client.post("/login/", {"username": "adm", "password": "x"})   # senha certa, mas bloqueado
        self.assertContains(r, "Muitas tentativas")
        self.assertFalse(r.wsgi_request.user.is_authenticated)
        self.assertTrue(Auditoria.objects.filter(recurso="sessao", detalhe__startswith="bloqueado").exists())

    def test_expiracao_absoluta(self):
        import time
        self.entrar("lei")
        s = self.client.session
        s["inicio_sessao"] = int(time.time()) - 9 * 3600
        s.save()
        r = self.client.get("/servicos/")
        self.assertEqual(r.status_code, 302)
        self.assertIn("/login/", r["Location"])
        self.assertTrue(Auditoria.objects.filter(acao="expiração absoluta").exists())

    @mock.patch.object(metricas, "estado_servico", return_value=ESTADO_ATIVO)
    def test_consultas_e_pagina(self, _):
        with mock.patch("painel.integracoes.iscsi.estado", return_value=({}, "")), \
                mock.patch("painel.integracoes.iscsi.escutando", return_value=True):
            self.entrar("op")
            self.client.get("/iscsi/")
            self.assertTrue(Auditoria.objects.filter(username="op", recurso="iscsi", acao="consultar").exists())
            r = self.client.get("/auditoria/")
            self.assertEqual(r.status_code, 200)
            self.assertNotContains(r, ">adm<")                     # operador só vê as próprias ações
            self.entrar("adm")
            self.client.get("/iscsi/")
            self.assertContains(self.client.get("/auditoria/?recurso=iscsi"), ">op<")
            self.entrar("lei")
            self.assertEqual(self.client.get("/auditoria/").status_code, 403)
        self.assertTrue(Auditoria.objects.filter(username="lei", recurso="auditoria", resultado="recusado").exists())

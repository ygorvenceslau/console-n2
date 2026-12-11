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

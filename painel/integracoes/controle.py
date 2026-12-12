"""Iniciar, parar e reiniciar serviços por um script fixo com sudo limitado.
Depois de cada ação o resultado é CONFIRMADO lendo o estado no systemd (e a porta, quando há porta TCP):
o console nunca anuncia sucesso só porque o comando foi aceito."""
import subprocess
import threading
import time

from django.conf import settings

from . import metricas

HELPER = "/usr/local/sbin/console-servico"
ACOES = {"iniciar": "start", "parar": "stop", "reiniciar": "restart"}

# unidade: nome exibido, porta TCP para teste (None = só UDP), crítico (só administrador opera)
UNIDADES = {
    "apache2": ("Apache · HTTP", 80, False),
    "vsftpd": ("vsftpd · FTP", 21, False),
    "postfix": ("Postfix · SMTP", 25, False),
    "dovecot": ("Dovecot · IMAP", 143, False),
    "ssh": ("OpenSSH · SSH", 22, True),
    "named": ("BIND · DNS", 53, True),
    "kea-dhcp4-server": ("Kea · DHCP", None, True),
    "tgt": ("tgt · iSCSI", 3260, False),
    "chrony": ("chrony · NTP", None, False),
}
IMPACTO = {
    "apache2": "o site e os arquivos publicados ficam fora do ar",
    "vsftpd": "envios e downloads por FTP deixam de funcionar",
    "postfix": "mensagens novas deixam de ser aceitas pelo SMTP",
    "dovecot": "as caixas de correio ficam inacessíveis por IMAP",
    "ssh": "novos acessos SSH e a alteração de hostname deixam de funcionar (sessões abertas continuam; o console pode reativá-lo, pois não depende do SSH)",
    "named": "os clientes deixam de resolver nomes de empresa.test",
    "kea-dhcp4-server": "clientes novos ou renovando não recebem endereço (concessões ativas continuam valendo até expirar)",
    "tgt": "os clientes perdem os discos iSCSI montados (escritas ficam presas até o serviço voltar)",
    "chrony": "os clientes deixam de sincronizar o relógio com o servidor",
}
_travas = {u: threading.Lock() for u in UNIDADES}


class ErroControle(Exception):
    pass


def executar(acao, unidade):
    if acao not in ACOES or unidade not in UNIDADES:
        raise ErroControle("Ação ou serviço não permitido.")
    trava = _travas[unidade]
    if not trava.acquire(blocking=False):
        raise ErroControle("Já existe uma operação em andamento neste serviço. Aguarde a conclusão.")
    try:
        antes = metricas.estado_servico(unidade)
        inicio = time.perf_counter()
        try:
            r = subprocess.run(["sudo", "-n", HELPER, ACOES[acao], unidade], capture_output=True,
                               text=True, timeout=60, check=False)
        except subprocess.TimeoutExpired:
            raise ErroControle("Tempo esgotado: o resultado é desconhecido. Consulte o estado antes de repetir.")
        saida = (r.stdout + r.stderr).strip()
        esperado = "inativo" if acao == "parar" else "ativo"
        depois = metricas.estado_servico(unidade)
        for _ in range(10):
            if depois["estado"] == esperado:
                break
            time.sleep(1)
            depois = metricas.estado_servico(unidade)
        porta = UNIDADES[unidade][1]
        teste = metricas.porta_aberta(settings.CONSOLE_SERVIDOR_IP, porta) if porta else None
        confirmado = depois["estado"] == esperado and (teste is None or teste["aberta"] == (acao != "parar"))
        return {"acao": acao, "unidade": unidade, "antes": antes, "depois": depois, "teste_porta": teste,
                "confirmado": confirmado, "codigo": r.returncode, "saida": saida[-300:],
                "duracao_s": round(time.perf_counter() - inicio, 1)}
    finally:
        trava.release()

"""Gerência do Kea DHCPv4 pelo console.

O banco guarda parâmetros e reservas. A cada alteração o console gera o JSON completo do Kea
num arquivo de preparação (/var/lib/console-dhcp/kea-dhcp4.conf) e chama, por sudo, apenas o
script fixo /usr/local/sbin/console-dhcp, que valida com `kea-dhcp4 -t`, guarda a cópia anterior,
instala e reinicia o serviço; se o reinício falhar, ele volta a configuração anterior.
As concessões são lidas do arquivo de leases do Kea pelo mesmo script (somente leitura)."""
import csv
import io
import ipaddress
import json
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path

from django.conf import settings

REDE = ipaddress.ip_network("192.168.100.0/24")
SERVIDOR = ipaddress.IPv4Address("192.168.100.10")
HELPER = "/usr/local/sbin/console-dhcp"
MAC = re.compile(r"^[0-9a-f]{2}(:[0-9a-f]{2}){5}$")
HOST = re.compile(r"^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$")


class ErroDHCP(Exception):
    """Mensagem segura para mostrar ao usuário."""


def _stage():
    return Path(getattr(settings, "CONSOLE_DHCP_STAGE", "/var/lib/console-dhcp/kea-dhcp4.conf"))


def interface():
    return getattr(settings, "CONSOLE_DHCP_INTERFACE", "enp0s8")


# ---------------------------------------------------------------- validação
def _ip(valor, campo):
    try:
        ip = ipaddress.IPv4Address((valor or "").strip())
    except ValueError:
        raise ErroDHCP(f"{campo}: endereço IPv4 inválido.")
    if ip not in REDE or ip in (REDE.network_address, REDE.broadcast_address):
        raise ErroDHCP(f"{campo}: use um endereço de host da rede {REDE}.")
    return ip


def validar_config(cfg):
    ini, fim = _ip(cfg.get("pool_inicio"), "Início da faixa"), _ip(cfg.get("pool_fim"), "Fim da faixa")
    if ini > fim:
        raise ErroDHCP("O início da faixa deve ser menor que o fim.")
    if ini <= SERVIDOR <= fim:
        raise ErroDHCP("A faixa dinâmica não pode incluir o servidor 192.168.100.10 (endereço fixo de infraestrutura).")
    if int(ipaddress.IPv4Address(ini)) < int(ipaddress.IPv4Address("192.168.100.50")):
        raise ErroDHCP("A faixa dinâmica deve começar em 192.168.100.50 ou depois (abaixo disso ficam endereços fixos).")
    try:
        lease = int(cfg.get("lease_s"))
    except (TypeError, ValueError):
        raise ErroDHCP("Duração da concessão inválida.")
    if not 300 <= lease <= 86400:
        raise ErroDHCP("A duração da concessão deve ficar entre 300 e 86400 segundos.")
    return {"pool_inicio": str(ini), "pool_fim": str(fim), "lease_s": lease}


def validar_reserva(r, outras, cfg):
    mac = (r.get("mac") or "").strip().lower().replace("-", ":")
    if not MAC.match(mac):
        raise ErroDHCP("MAC inválido. Formato: 08:00:27:aa:bb:cc.")
    if int(mac.split(":")[0], 16) & 1:
        raise ErroDHCP("MAC inválido: endereço de grupo (multicast).")
    ip = _ip(r.get("ip"), "Endereço reservado")
    if ip == SERVIDOR:
        raise ErroDHCP("192.168.100.10 é o endereço fixo do servidor e não pode ser reservado.")
    host = (r.get("hostname") or "").strip().lower()
    if host and not HOST.match(host):
        raise ErroDHCP("Nome do cliente inválido: letras minúsculas, números e hífen.")
    for o in outras:
        if o["mac"] == mac:
            raise ErroDHCP(f"Já existe reserva para o MAC {mac} ({o['ip']}).")
        if o["ip"] == str(ip):
            raise ErroDHCP(f"O endereço {ip} já está reservado para {o['mac']}.")
    return {"mac": mac, "ip": str(ip), "hostname": host}


# ---------------------------------------------------------------- geração
def gerar(cfg, reservas):
    lease = cfg["lease_s"]
    return {"Dhcp4": {
        "interfaces-config": {"interfaces": [interface()]},
        "lease-database": {"type": "memfile", "persist": True,
                           "name": "/var/lib/kea/kea-leases4.csv", "lfc-interval": 3600},
        "valid-lifetime": lease, "renew-timer": lease // 4, "rebind-timer": lease // 2,
        "authoritative": True,
        "subnet4": [{
            "id": 1, "subnet": str(REDE),
            "pools": [{"pool": f"{cfg['pool_inicio']} - {cfg['pool_fim']}"}],
            # Sem opção "routers": o Debian não roteia, a rede interna não precisa de gateway.
            "option-data": [
                {"name": "domain-name-servers", "data": str(SERVIDOR)},
                {"name": "domain-name", "data": "empresa.test"},
                {"name": "domain-search", "data": "empresa.test"},
                {"name": "ntp-servers", "data": str(SERVIDOR)},     # chrony do Debian (opção 42)
            ],
            "reservations": [
                {"hw-address": r["mac"], "ip-address": r["ip"], **({"hostname": r["hostname"]} if r["hostname"] else {})}
                for r in reservas
            ],
        }],
    }}


# ---------------------------------------------------------------- execução
def _helper(acao, timeout=30):
    try:
        r = subprocess.run(["sudo", "-n", HELPER, acao], capture_output=True, text=True, timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        raise ErroDHCP("Tempo esgotado: o resultado no servidor é desconhecido. Confira o estado antes de repetir.")
    except OSError as e:
        raise ErroDHCP(f"Não foi possível executar o script de DHCP: {e.strerror}.")
    return r.returncode, (r.stdout + r.stderr).strip()


def aplicar(cfg, reservas):
    """Escreve a preparação, valida e aplica. Levanta ErroDHCP sem trocar a configuração em uso."""
    conteudo = json.dumps(gerar(cfg, reservas), indent=2, ensure_ascii=False)
    destino = _stage()
    if not destino.parent.is_dir():
        raise ErroDHCP(f"Diretório {destino.parent} não existe (veja deploy/dhcp/instalar.sh).")
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", dir=str(destino.parent))
    with os.fdopen(fd, "w") as f:
        f.write(conteudo)
    os.chmod(tmp, 0o644)
    os.replace(tmp, destino)
    codigo, saida = _helper("validar")
    if codigo != 0:
        raise ErroDHCP("kea-dhcp4 -t recusou a configuração; a versão em uso foi mantida. " + saida[-300:])
    codigo, saida = _helper("aplicar", timeout=45)
    if codigo != 0:
        raise ErroDHCP("Falha ao aplicar: " + saida[-300:])
    return saida


def concessoes():
    """Lê o arquivo de leases (memfile CSV) e devolve a última situação de cada endereço."""
    codigo, saida = _helper("concessoes")
    if codigo != 0:
        raise ErroDHCP("Não foi possível ler as concessões: " + saida[-200:])
    agora = int(time.time())
    por_ip = {}
    for linha in csv.DictReader(io.StringIO(saida)):
        if not linha.get("address") or linha.get("address") == "address":
            continue
        por_ip[linha["address"]] = linha
    res = []
    for ip, l in sorted(por_ip.items(), key=lambda x: ipaddress.IPv4Address(x[0])):
        try:
            expira = int(l.get("expire") or 0)
        except ValueError:
            expira = 0
        estado = l.get("state", "0")
        if int(l.get("valid_lifetime") or 0) == 0 or estado == "2":
            situacao = "liberada"
        elif expira < agora:
            situacao = "expirada"
        elif estado == "1":
            situacao = "recusada (declined)"
        else:
            situacao = "ativa"
        res.append({"ip": ip, "mac": l.get("hwaddr", ""), "hostname": l.get("hostname", ""),
                    "expira": time.strftime("%d/%m %H:%M:%S", time.localtime(expira)) if expira else "—",
                    "restante_s": max(0, expira - agora), "situacao": situacao})
    return res


def escutando():
    """Confere se há socket UDP na porta 67 (ss não precisa de root para listar)."""
    try:
        r = subprocess.run(["ss", "-lunH", "sport = :67"], capture_output=True, text=True, timeout=5, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return bool(r.stdout.strip())

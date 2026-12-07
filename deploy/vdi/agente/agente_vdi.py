#!/usr/bin/env python3
"""Agente do laboratório virtual (roda no HOST físico, com a conta dona das VMs do VirtualBox).

Recebe do backend (Debian) apenas operações delimitadas sobre instâncias do projeto:
inventariar, criar (clone ligado da base), consultar, iniciar, desligar e excluir.
- Autenticação: HMAC-SHA256 do método, caminho, instante e corpo com um segredo compartilhado
  (AGENTE_TOKEN); pedidos com mais de 60 s de diferença são recusados (evita repetição).
- Nunca executa shell: chama VBoxManage com lista fixa de argumentos.
- Só mexe em VMs cujo nome começa com o prefixo do laboratório; a base e as VMs existentes
  (Debian1, UbuntuClient) nunca são alteradas nem excluídas.
Uso (no Fedora):  AGENTE_TOKEN=... python3 agente_vdi.py
"""
import hashlib
import hmac
import json
import os
import re
import shutil
import subprocess
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock

TOKEN = os.environ.get("AGENTE_TOKEN", "").encode()
ENDERECO = os.environ.get("AGENTE_ENDERECO", "0.0.0.0")
PORTA = int(os.environ.get("AGENTE_PORTA", "8765"))
BASE = os.environ.get("AGENTE_BASE", "BASE-LINUX-v1")
SNAPSHOT = os.environ.get("AGENTE_SNAPSHOT", "v1")
PREFIXO = "LAB-"
REDE_INTERNA = os.environ.get("AGENTE_REDE", "lab1")
ORIGENS = set(filter(None, os.environ.get("AGENTE_ORIGENS", "127.0.0.1").split(",")))
PROTEGIDAS = {BASE, "Debian1", "UbuntuClient"}
NOME = re.compile(r"^LAB-[a-z0-9][a-z0-9-]{2,40}$")
VBOX = shutil.which("VBoxManage") or "/usr/bin/VBoxManage"
TRAVA = Lock()            # uma operação de escrita por vez no hipervisor


class Erro(Exception):
    def __init__(self, msg, codigo=400):
        super().__init__(msg)
        self.codigo = codigo


def vbox(*args, timeout=180):
    try:
        r = subprocess.run([VBOX, *args], capture_output=True, text=True, timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        raise Erro("tempo esgotado no VBoxManage; resultado desconhecido", 504)
    return r.returncode, r.stdout, r.stderr


def info(nome):
    cod, out, _ = vbox("showvminfo", nome, "--machinereadable", timeout=30)
    if cod != 0:
        return None
    d = {}
    for linha in out.splitlines():
        if "=" in linha:
            k, v = linha.split("=", 1)
            d[k.strip('"')] = v.strip('"')
    mac = d.get("macaddress1", "")
    return {"nome": nome, "uuid": d.get("UUID"), "estado": d.get("VMState"),
            "memoria_mb": int(d.get("memory", 0) or 0), "cpus": int(d.get("cpus", 0) or 0),
            "mac": ":".join(mac[i:i + 2] for i in range(0, 12, 2)).lower() if len(mac) == 12 else "",
            "descricao": d.get("description", "")}


def validar_nome(nome):
    if not isinstance(nome, str) or not NOME.match(nome) or nome in PROTEGIDAS:
        raise Erro("nome de instância inválido ou protegido")
    return nome


def inventario():
    mem = {}
    for linha in Path("/proc/meminfo").read_text().splitlines():
        k, v = linha.split(":", 1)
        mem[k] = int(v.split()[0]) // 1024
    pasta = Path.home() / "VirtualBox VMs"
    disco = shutil.disk_usage(pasta if pasta.exists() else Path.home())
    _, lista, _ = vbox("list", "vms", timeout=30)
    _, rodando, _ = vbox("list", "runningvms", timeout=30)
    nomes = re.findall(r'^"([^"]+)"', lista, re.M)
    ativos = set(re.findall(r'^"([^"]+)"', rodando, re.M))
    _, versao, _ = vbox("--version", timeout=15)
    base = info(BASE)
    _, snaps, _ = vbox("snapshot", BASE, "list", "--machinereadable", timeout=30) if base else (1, "", "")
    return {
        "host": {"cpus": os.cpu_count(), "ram_total_mb": mem.get("MemTotal"), "ram_disponivel_mb": mem.get("MemAvailable"),
                 "disco_livre_gb": round(disco.free / 1024 ** 3, 1), "virtualbox": versao.strip(),
                 "carga_1min": round(os.getloadavg()[0], 2), "medido_em": time.strftime("%Y-%m-%dT%H:%M:%S%z")},
        "base": {"nome": BASE, "existe": base is not None, "snapshot": SNAPSHOT,
                 "snapshot_existe": f'"{SNAPSHOT}"' in snaps or f"={SNAPSHOT}" in snaps.replace('"', "")},
        "vms_ativas": sorted(ativos),
        "instancias": [info(n) for n in nomes if n.startswith(PREFIXO)],
    }


def criar(dados):
    nome = validar_nome(dados.get("nome"))
    cpus, mem = int(dados.get("cpus", 0)), int(dados.get("memoria_mb", 0))
    if not (1 <= cpus <= 4 and 1024 <= mem <= 8192):
        raise Erro("perfil fora dos limites do agente")
    dono = re.sub(r"[^a-zA-Z0-9_.@-]", "", str(dados.get("dono", "")))[:60]
    op = re.sub(r"[^a-f0-9-]", "", str(dados.get("op_id", "")))[:36]
    with TRAVA:
        atual = info(nome)
        if atual:                       # repetição do mesmo pedido: não clona de novo
            atual["repetido"] = True
            return atual
        if not info(BASE):
            raise Erro("imagem-base não encontrada no host", 409)
        cod, _, err = vbox("clonevm", BASE, "--snapshot", SNAPSHOT, "--options", "link",
                           "--name", nome, "--register", timeout=300)
        if cod != 0:
            raise Erro("falha ao clonar: " + err.strip()[-200:], 500)
        passos = [
            ("modifyvm", nome, "--cpus", str(cpus), "--memory", str(mem),
             "--nic1", "intnet", "--intnet1", REDE_INTERNA, "--macaddress1", "auto",
             "--nic2", "none", "--audio-enabled", "off", "--vrde", "off"),
            ("setextradata", nome, "console-n2/dono", dono),
            ("setextradata", nome, "console-n2/operacao", op),
            ("modifyvm", nome, "--description", f"Console N2 · dono {dono} · operação {op} · base {BASE}/{SNAPSHOT}"),
            ("startvm", nome, "--type", "headless"),
        ]
        for p in passos:
            cod, _, err = vbox(*p, timeout=120)
            if cod != 0:
                return {**(info(nome) or {"nome": nome}), "erro": f"{p[0]}: {err.strip()[-200:]}"}
        return info(nome)


def acao(nome, qual):
    validar_nome(nome)
    with TRAVA:
        atual = info(nome)
        if not atual:
            raise Erro("instância não encontrada", 404)
        if qual == "iniciar":
            if atual["estado"] != "running":
                cod, _, err = vbox("startvm", nome, "--type", "headless", timeout=120)
                if cod != 0:
                    raise Erro("falha ao iniciar: " + err.strip()[-200:], 500)
        elif qual == "desligar":
            if atual["estado"] == "running":
                vbox("controlvm", nome, "acpipowerbutton", timeout=30)
        elif qual == "forcar":
            if atual["estado"] in ("running", "paused", "stuck"):
                vbox("controlvm", nome, "poweroff", timeout=60)
        else:
            raise Erro("ação desconhecida")
        return info(nome)


def excluir(nome):
    validar_nome(nome)
    with TRAVA:
        atual = info(nome)
        if not atual:
            return {"nome": nome, "excluida": True, "ja_ausente": True}
        if atual["estado"] in ("running", "paused", "stuck"):
            vbox("controlvm", nome, "poweroff", timeout=60)
            time.sleep(2)
        cod, _, err = vbox("unregistervm", nome, "--delete", timeout=120)
        if cod != 0:
            raise Erro("falha ao excluir: " + err.strip()[-200:], 500)
        return {"nome": nome, "excluida": True}


class Handler(BaseHTTPRequestHandler):
    server_version = "AgenteVDI/1"

    def _autenticar(self, corpo):
        if self.client_address[0] not in ORIGENS:
            raise Erro("origem não autorizada", 403)
        ts, assinatura = self.headers.get("X-Instante", ""), self.headers.get("X-Assinatura", "")
        if not ts.isdigit() or abs(time.time() - int(ts)) > 60:
            raise Erro("instante inválido ou expirado", 401)
        msg = f"{self.command}\n{self.path}\n{ts}\n".encode() + corpo
        esperado = hmac.new(TOKEN, msg, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(esperado, assinatura):
            raise Erro("assinatura inválida", 401)

    def _responder(self, codigo, dados):
        corpo = json.dumps(dados, ensure_ascii=False).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def _tratar(self):
        tamanho = min(int(self.headers.get("Content-Length", 0) or 0), 10_000)
        corpo = self.rfile.read(tamanho) if tamanho else b""
        try:
            self._autenticar(corpo)
            dados = json.loads(corpo or b"{}")
            partes = [p for p in self.path.split("?")[0].split("/") if p]
            if self.command == "GET" and partes == ["saude"]:
                return self._responder(200, {"ok": True, "virtualbox": vbox("--version", timeout=15)[1].strip()})
            if self.command == "GET" and partes == ["inventario"]:
                return self._responder(200, inventario())
            if self.command == "POST" and partes == ["instancias"]:
                return self._responder(200, criar(dados))
            if len(partes) == 2 and partes[0] == "instancias":
                if self.command == "GET":
                    r = info(validar_nome(partes[1]))
                    return self._responder(200 if r else 404, r or {"erro": "instância não encontrada"})
                if self.command == "DELETE":
                    return self._responder(200, excluir(partes[1]))
            if self.command == "POST" and len(partes) == 3 and partes[0] == "instancias":
                return self._responder(200, acao(partes[1], partes[2]))
            raise Erro("rota desconhecida", 404)
        except Erro as e:
            self._responder(e.codigo, {"erro": str(e)})
        except (ValueError, json.JSONDecodeError):
            self._responder(400, {"erro": "pedido malformado"})

    do_GET = do_POST = do_DELETE = _tratar

    def log_message(self, fmt, *args):
        print(f"[{time.strftime('%H:%M:%S')}] {self.client_address[0]} {fmt % args}", flush=True)


if __name__ == "__main__":
    if len(TOKEN) < 32:
        raise SystemExit("Defina AGENTE_TOKEN com pelo menos 32 caracteres.")
    print(f"Agente VDI em {ENDERECO}:{PORTA} · base {BASE}/{SNAPSHOT} · origens {sorted(ORIGENS)}", flush=True)
    ThreadingHTTPServer((ENDERECO, PORTA), Handler).serve_forever()

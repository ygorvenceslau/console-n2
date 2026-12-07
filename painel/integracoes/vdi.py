"""Cliente do agente do laboratório virtual (roda no host físico).
Cada pedido é assinado com HMAC-SHA256 (método, caminho, instante e corpo); o segredo fica no .env."""
import hashlib
import hmac
import json
import socket
import time
import urllib.error
import urllib.request

from django.conf import settings


class ErroAgente(Exception):
    def __init__(self, msg, desconhecido=False):
        super().__init__(msg)
        self.desconhecido = desconhecido      # True quando a operação pode ter ocorrido (timeout)


def _pedir(metodo, caminho, dados=None, timeout=20):
    token = (settings.CONSOLE_VDI_TOKEN or "").encode()
    if len(token) < 32:
        raise ErroAgente("Segredo do agente (CONSOLE_VDI_TOKEN) não configurado no .env.")
    corpo = json.dumps(dados).encode() if dados is not None else b""
    ts = str(int(time.time()))
    assinatura = hmac.new(token, f"{metodo}\n{caminho}\n{ts}\n".encode() + corpo, hashlib.sha256).hexdigest()
    req = urllib.request.Request(settings.CONSOLE_VDI_AGENTE.rstrip("/") + caminho, data=corpo or None, method=metodo,
                                 headers={"Content-Type": "application/json", "X-Instante": ts, "X-Assinatura": assinatura})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read()).get("erro", str(e))
        except ValueError:
            msg = str(e)
        if e.code == 404:
            return None
        raise ErroAgente(f"agente respondeu {e.code}: {msg}", desconhecido=e.code == 504)
    except (socket.timeout, TimeoutError):
        raise ErroAgente("tempo esgotado falando com o agente; o resultado no host é desconhecido", desconhecido=True)
    except (urllib.error.URLError, OSError) as e:
        raise ErroAgente(f"agente indisponível em {settings.CONSOLE_VDI_AGENTE}: {getattr(e, 'reason', e)}")


def saude():
    return _pedir("GET", "/saude", timeout=5)


def inventario():
    return _pedir("GET", "/inventario", timeout=15)


def criar(nome, cpus, memoria_mb, dono, operacao):
    return _pedir("POST", "/instancias", {"nome": nome, "cpus": cpus, "memoria_mb": memoria_mb,
                                          "dono": dono, "op_id": operacao}, timeout=330)


def consultar(nome):
    return _pedir("GET", f"/instancias/{nome}", timeout=15)


def acao(nome, qual):
    return _pedir("POST", f"/instancias/{nome}/{qual}", {}, timeout=130)


def excluir(nome):
    return _pedir("DELETE", f"/instancias/{nome}", timeout=150)


def porta_aberta(ip, porta=3389, timeout=2):
    try:
        with socket.create_connection((ip, porta), timeout=timeout):
            return True
    except OSError:
        return False

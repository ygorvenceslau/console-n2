"""Servidor de tempo (chrony): estado, fontes, clientes e experimento de carga NTP.
Consultas ao chrony passam por um script somente leitura com sudo limitado.
O teste de carga envia pacotes NTP (modo cliente, RFC 5905) ao servidor e mede atraso e deslocamento."""
import concurrent.futures
import socket
import statistics
import struct
import subprocess
import time

from django.conf import settings

HELPER = "/usr/local/sbin/console-ntp"
EPOCA_NTP = 2208988800          # segundos entre 1900 e 1970
PORTA_NTP = 123
LIMITE_CONSULTAS = 2000
LIMITE_CONCORRENCIA = 50


class ErroNTP(Exception):
    pass


def _chronyc(qual):
    try:
        r = subprocess.run(["sudo", "-n", HELPER, qual], capture_output=True, text=True, timeout=10, check=False)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise ErroNTP(f"chronyc não respondeu: {e}")
    if r.returncode != 0:
        raise ErroNTP("chronyc falhou: " + (r.stderr or r.stdout).strip()[-200:])
    return [l.split(",") for l in r.stdout.strip().splitlines() if l]


def tracking():
    l = _chronyc("tracking")[0]
    # campos do formato CSV do chronyc tracking
    return {"ref_id": l[0], "referencia": l[1], "estrato": int(l[2]), "atualizado": l[3],
            "desvio_sistema_ms": round(float(l[4]) * 1000, 3), "ultimo_offset_ms": round(float(l[5]) * 1000, 3),
            "rms_offset_ms": round(float(l[6]) * 1000, 3), "frequencia_ppm": round(float(l[7]), 3),
            "atraso_raiz_ms": round(float(l[10]) * 1000, 3), "dispersao_raiz_ms": round(float(l[11]) * 1000, 3),
            "intervalo_s": float(l[12]), "salto": l[13] if len(l) > 13 else ""}


MODO = {"^": "servidor", "=": "par", "#": "relógio local"}
ESTADO = {"*": "selecionada", "+": "combinada", "-": "não combinada", "?": "inutilizável", "x": "falsa", "~": "instável"}


def fontes():
    res = []
    for l in _chronyc("sources"):
        res.append({"modo": MODO.get(l[0], l[0]), "estado": ESTADO.get(l[1], l[1]), "selecionada": l[1] == "*",
                    "nome": l[2], "estrato": l[3], "alcance": l[5], "ultima_s": l[6],
                    "offset_ms": round(float(l[7]) * 1000, 3) if l[7] else None,
                    "erro_ms": round(float(l[9]) * 1000, 3) if len(l) > 9 and l[9] else None})
    return res


def clientes():
    res = []
    for l in _chronyc("clients"):
        # colunas: host, pacotes NTP, descartados, intervalo, intervalo limite, última consulta, (comandos...)
        if len(l) < 6 or not l[1].isdigit() or int(l[1]) == 0:
            continue          # ignora quem só usou o canal de comandos (ex.: o próprio chronyc)
        res.append({"ip": l[0], "pacotes": int(l[1]), "descartados": int(l[2]), "intervalo": l[3], "ultimo_s": l[5]})
    return res


def _consulta(ip, timeout=1.0):
    pacote = b"\x23" + 47 * b"\0"          # LI=0, VN=4, modo=3 (cliente)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.settimeout(timeout)
        t1 = time.time()
        s.sendto(pacote, (ip, PORTA_NTP))
        dados, _ = s.recvfrom(256)
        t4 = time.time()
    if len(dados) < 48:
        raise ValueError("resposta curta")
    estrato = dados[1]
    seg2, fr2, seg3, fr3 = struct.unpack("!IIII", dados[32:48])
    t2 = seg2 - EPOCA_NTP + fr2 / 2 ** 32
    t3 = seg3 - EPOCA_NTP + fr3 / 2 ** 32
    return {"atraso_ms": ((t4 - t1) - (t3 - t2)) * 1000, "offset_ms": ((t2 - t1) + (t3 - t4)) / 2 * 1000,
            "estrato": estrato}


def teste_carga(consultas, concorrencia):
    if not (1 <= consultas <= LIMITE_CONSULTAS and 1 <= concorrencia <= LIMITE_CONCORRENCIA):
        raise ErroNTP(f"Use até {LIMITE_CONSULTAS} consultas e concorrência até {LIMITE_CONCORRENCIA}.")
    ip = settings.CONSOLE_SERVIDOR_IP
    inicio = time.perf_counter()
    ok, perdas = [], 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=concorrencia) as ex:
        for fut in concurrent.futures.as_completed([ex.submit(_consulta, ip) for _ in range(consultas)]):
            try:
                ok.append(fut.result())
            except (OSError, ValueError):
                perdas += 1
    dur = time.perf_counter() - inicio
    atrasos = sorted(r["atraso_ms"] for r in ok)

    def pct(p):
        return round(atrasos[min(len(atrasos) - 1, int(len(atrasos) * p))], 3) if atrasos else None

    return {"consultas": consultas, "concorrencia": concorrencia, "respondidas": len(ok), "perdidas": perdas,
            "p50_ms": pct(0.50), "p95_ms": pct(0.95), "max_ms": round(atrasos[-1], 3) if atrasos else None,
            "offset_medio_ms": round(statistics.mean(r["offset_ms"] for r in ok), 3) if ok else None,
            "duracao_s": round(dur, 3), "vazao_qps": round(len(ok) / dur, 1) if dur else 0,
            "estrato": ok[0]["estrato"] if ok else None}

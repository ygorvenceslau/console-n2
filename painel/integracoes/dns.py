"""Gerência do DNS interno (BIND 9) pelo console.

O banco (DnsRegistro) é a fonte da verdade. A cada alteração o console:
  1. gera os dois arquivos de zona (direta e reversa) com serial novo;
  2. valida cada um com named-checkzone ANTES de substituir os arquivos em uso;
  3. troca os arquivos de forma atômica e recarrega as zonas com rndc;
  4. confere, consultando o próprio servidor, se o serial publicado é o novo.
Se qualquer passo falhar, os arquivos anteriores voltam e a alteração é recusada.
Nenhuma entrada do usuário vai para o shell: comandos com lista fixa de argumentos."""
import ipaddress
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from django.conf import settings
from django.utils import timezone

ZONA = "empresa.test"
REDE = ipaddress.ip_network("192.168.100.0/24")
ZONA_REV = "100.168.192.in-addr.arpa"
NS_NOME = "ns1"
RESERVADOS = {NS_NOME}
TIPOS = ("A", "CNAME", "MX", "TXT")
CONSULTA_TIPOS = ("A", "MX", "CNAME", "NS", "SOA", "TXT", "PTR")

ROTULO = re.compile(r"^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$")
FQDN = re.compile(r"^([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}\.?$")
TXT_OK = re.compile(r'^[\x20-\x7e]{1,255}$')


class ErroDNS(Exception):
    """Mensagem segura para mostrar ao usuário."""


def _bin(nome):
    for d in ("/usr/bin", "/usr/sbin", "/sbin", "/bin"):
        p = Path(d) / nome
        if p.exists():
            return str(p)
    achado = shutil.which(nome)
    if not achado:
        raise ErroDNS(f"Ferramenta {nome} não encontrada no servidor.")
    return achado


def _dir():
    return Path(getattr(settings, "CONSOLE_DNS_DIR", "/var/lib/bind/console"))


def arquivo_direto():
    return _dir() / f"db.{ZONA}"


def arquivo_reverso():
    return _dir() / "db.192.168.100"


# ---------------------------------------------------------------- validação
def validar(reg, existentes):
    """reg: dict com nome, tipo, valor, prioridade, ttl, gerar_ptr. existentes: os OUTROS registros.
    Devolve o dict normalizado ou levanta ErroDNS."""
    nome = (reg.get("nome") or "").strip().lower()
    tipo = (reg.get("tipo") or "").strip().upper()
    valor = (reg.get("valor") or "").strip()
    if tipo not in TIPOS:
        raise ErroDNS("Tipo não permitido. Use A, CNAME, MX ou TXT.")
    if nome != "@" and not ROTULO.match(nome):
        raise ErroDNS("Nome inválido: use letras minúsculas, números e hífen (um rótulo, sem pontos), ou @ para a raiz da zona.")
    if nome in RESERVADOS:
        raise ErroDNS(f"O nome {nome} é reservado para o servidor de nomes e não pode ser alterado pelo painel.")
    if nome == "@" and tipo not in ("MX", "TXT"):
        raise ErroDNS("Na raiz da zona (@) o painel só permite MX e TXT.")
    try:
        ttl = int(reg.get("ttl") or 300)
    except (TypeError, ValueError):
        raise ErroDNS("TTL inválido.")
    if not 60 <= ttl <= 86400:
        raise ErroDNS("TTL deve ficar entre 60 e 86400 segundos.")
    prioridade = None
    gerar_ptr = bool(reg.get("gerar_ptr")) and tipo == "A"

    if tipo == "A":
        try:
            ip = ipaddress.IPv4Address(valor)
        except ValueError:
            raise ErroDNS("Valor de A deve ser um endereço IPv4.")
        if ip not in REDE:
            raise ErroDNS(f"O endereço deve pertencer à rede do laboratório ({REDE}).")
        valor = str(ip)
        if gerar_ptr and any(e["tipo"] == "A" and e["valor"] == valor and e["gerar_ptr"] for e in existentes):
            raise ErroDNS(f"Já existe um nome com PTR para {valor}. Cada endereço tem um único nome reverso.")
    elif tipo in ("CNAME", "MX"):
        valor = valor.lower()
        if not (ROTULO.match(valor) or FQDN.match(valor)):
            raise ErroDNS("Destino inválido: use um nome da zona (ex.: site) ou um nome completo terminado em ponto.")
        if tipo == "CNAME" and valor.rstrip(".") in (nome, f"{nome}.{ZONA}"):
            raise ErroDNS("Um CNAME não pode apontar para ele mesmo.")
        if tipo == "MX":
            try:
                prioridade = int(reg.get("prioridade") if reg.get("prioridade") not in (None, "") else 10)
            except (TypeError, ValueError):
                raise ErroDNS("Prioridade do MX inválida.")
            if not 0 <= prioridade <= 65535:
                raise ErroDNS("Prioridade do MX deve ficar entre 0 e 65535.")
    elif tipo == "TXT":
        if not TXT_OK.match(valor) or '"' in valor or "\\" in valor:
            raise ErroDNS("TXT aceita até 255 caracteres ASCII imprimíveis, sem aspas nem barra invertida.")

    mesmos = [e for e in existentes if e["nome"] == nome]
    if tipo == "CNAME" and mesmos:
        raise ErroDNS(f"O nome {nome} já tem outros registros; um CNAME precisa ser o único registro do nome.")
    if tipo != "CNAME" and any(e["tipo"] == "CNAME" for e in mesmos):
        raise ErroDNS(f"O nome {nome} já é um CNAME; ele não pode ter outros registros.")
    if any(e["tipo"] == tipo and e["valor"] == valor for e in mesmos):
        raise ErroDNS("Registro duplicado: já existe esse nome, tipo e valor.")
    return {"nome": nome, "tipo": tipo, "valor": valor, "prioridade": prioridade, "ttl": ttl, "gerar_ptr": gerar_ptr}


# ---------------------------------------------------------------- geração
def proximo_serial(ultimo):
    base = int(timezone.localtime().strftime("%Y%m%d")) * 100
    return max(base, (ultimo or 0) + 1)


def _cabecalho(serial, origem):
    return (f"; Gerado pelo Console N2 — não edite à mão (as alterações seriam sobrescritas).\n"
            f"$ORIGIN {origem}.\n$TTL 300\n"
            f"@ IN SOA {NS_NOME}.{ZONA}. hostmaster.{ZONA}. (\n"
            f"    {serial} ; serial\n    3600 ; refresh\n    600 ; retry\n    86400 ; expire\n    300 ; negative TTL\n)\n"
            f"@ IN NS {NS_NOME}.{ZONA}.\n")


def _destino(v):
    return v if v.endswith(".") else v  # rótulo relativo ($ORIGIN completa) ou FQDN com ponto


def gerar_direta(registros, serial):
    ip_ns = settings.CONSOLE_SERVIDOR_IP
    linhas = [_cabecalho(serial, ZONA), f"{NS_NOME} IN A {ip_ns}\n"]
    for r in sorted(registros, key=lambda x: (x["nome"] != "@", x["nome"], x["tipo"], x["valor"])):
        if r["tipo"] == "A":
            linhas.append(f"{r['nome']} {r['ttl']} IN A {r['valor']}\n")
        elif r["tipo"] == "CNAME":
            linhas.append(f"{r['nome']} {r['ttl']} IN CNAME {_destino(r['valor'])}\n")
        elif r["tipo"] == "MX":
            linhas.append(f"{r['nome']} {r['ttl']} IN MX {r['prioridade']} {_destino(r['valor'])}\n")
        elif r["tipo"] == "TXT":
            linhas.append(f"{r['nome']} {r['ttl']} IN TXT \"{r['valor']}\"\n")
    return "".join(linhas)


def gerar_reversa(registros, serial):
    linhas = [_cabecalho(serial, ZONA_REV)]
    for r in registros:
        if r["tipo"] == "A" and r["gerar_ptr"]:
            ultimo = r["valor"].rsplit(".", 1)[1]
            fqdn = f"{ZONA}." if r["nome"] == "@" else f"{r['nome']}.{ZONA}."
            linhas.append(f"{ultimo} {r['ttl']} IN PTR {fqdn}\n")
    return "".join(linhas)


# ---------------------------------------------------------------- aplicação
def _rodar(args, timeout=15):
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        raise ErroDNS(f"Tempo esgotado ao executar {Path(args[0]).name}.")
    except OSError as e:
        raise ErroDNS(f"Não foi possível executar {Path(args[0]).name}: {e.strerror}.")
    return r


def checar_zona(zona, caminho):
    r = _rodar([_bin("named-checkzone"), "-k", "fail", zona, str(caminho)])
    saida = (r.stdout + r.stderr).strip()
    return r.returncode == 0, saida


def _escrever_tmp(conteudo, destino):
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", dir=str(destino.parent))
    with os.fdopen(fd, "w") as f:
        f.write(conteudo)
    os.chmod(tmp, 0o644)
    return Path(tmp)


def rndc_reload(zona):
    r = _rodar([_bin("rndc"), "reload", zona])
    return r.returncode == 0, (r.stdout + r.stderr).strip()


def aplicar(registros, serial, recarregar=True):
    """Valida, publica e recarrega. Em falha restaura os arquivos anteriores. Devolve um relatório."""
    alvos = [(ZONA, arquivo_direto(), gerar_direta(registros, serial)),
             (ZONA_REV, arquivo_reverso(), gerar_reversa(registros, serial))]
    if not _dir().is_dir():
        raise ErroDNS(f"Diretório de zonas {_dir()} não existe (veja deploy/dns/instalar.sh).")
    tmps, relatorio = [], {"validacao": [], "recarga": [], "serial": serial}
    try:
        for zona, destino, conteudo in alvos:
            tmp = _escrever_tmp(conteudo, destino)
            tmps.append((zona, destino, tmp))
            ok, saida = checar_zona(zona, tmp)
            relatorio["validacao"].append(f"{zona}: {saida.splitlines()[-1] if saida else 'OK'}")
            if not ok:
                raise ErroDNS(f"named-checkzone recusou a zona {zona}: {saida[-300:]}")
        # troca atômica, guardando cópia dos arquivos atuais
        backups = []
        for zona, destino, tmp in tmps:
            bak = destino.with_suffix(destino.suffix + ".anterior")
            if destino.exists():
                shutil.copy2(destino, bak)
                backups.append((destino, bak))
            os.replace(tmp, destino)
        tmps = []
        if recarregar:
            for zona, _, _ in alvos:
                ok, saida = rndc_reload(zona)
                relatorio["recarga"].append(f"{zona}: {saida or 'ok'}")
                if not ok:
                    for destino, bak in backups:
                        shutil.copy2(bak, destino)
                    for z, _, _ in alvos:
                        rndc_reload(z)
                    raise ErroDNS(f"rndc reload falhou para {zona}; arquivos anteriores restaurados. {saida[-200:]}")
            publicado = serial_publicado()
            relatorio["serial_publicado"] = publicado
            if publicado != serial:
                raise ErroDNS(f"O servidor continua publicando o serial {publicado}, e não {serial}. Verifique os logs do named.")
        return relatorio
    finally:
        for _, _, tmp in tmps:
            try:
                tmp.unlink()
            except OSError:
                pass


# ---------------------------------------------------------------- consulta
def _dig(args):
    return _rodar([_bin("dig"), f"@{settings.CONSOLE_SERVIDOR_IP}", "+time=2", "+tries=1", *args], timeout=8)


def serial_publicado():
    r = _dig([ZONA, "SOA", "+short"])
    partes = r.stdout.split()
    return int(partes[2]) if len(partes) >= 3 and partes[2].isdigit() else None


def consultar(nome, tipo):
    nome = (nome or "").strip().lower()
    tipo = (tipo or "A").upper()
    if tipo not in CONSULTA_TIPOS:
        raise ErroDNS("Tipo de consulta não permitido.")
    if tipo == "PTR":
        try:
            ip = ipaddress.IPv4Address(nome)
        except ValueError:
            raise ErroDNS("Para PTR informe um endereço IPv4.")
        args = ["-x", str(ip)]
    else:
        if nome in ("", "@"):
            nome = ZONA
        elif ROTULO.match(nome):
            nome = f"{nome}.{ZONA}"
        if not FQDN.match(nome):
            raise ErroDNS("Nome inválido para consulta.")
        args = [nome, tipo]
    r = _dig([*args, "+noall", "+comments", "+answer"])
    m = re.search(r"status: (\w+)", r.stdout)
    respostas = [l for l in r.stdout.splitlines() if l and not l.startswith(";")]
    if r.returncode != 0 and not m:
        return {"consulta": " ".join(args), "status": "SEM RESPOSTA", "respostas": [], "bruto": (r.stdout + r.stderr)[-500:]}
    return {"consulta": " ".join(args), "status": m.group(1) if m else "?", "respostas": respostas}

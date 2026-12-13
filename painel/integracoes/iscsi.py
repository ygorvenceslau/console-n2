"""Alvo iSCSI (tgt) gerenciado pelo console: validação, geração da configuração, aplicação e estado.
Cada volume é um alvo próprio (IQN iqn.2026-12.test.empresa:<nome>) com um arquivo em /srv/iscsi e a
lista de iniciadores (IQN dos clientes) autorizados. Sem cliente autorizado, o alvo só aceita o próprio
servidor (127.0.0.1) — o tgt aceitaria qualquer um se a lista ficasse vazia."""
import os
import re
import subprocess
import tempfile

from django.conf import settings

HELPER = "/usr/local/sbin/console-iscsi"
PREFIXO = "iqn.2026-12.test.empresa:"
DIR_VOLUMES = "/srv/iscsi"
PORTA = 3260
REDE_CLIENTES = "192.168.100.0/24"
RE_NOME = re.compile(r"^[a-z][a-z0-9-]{1,30}$")
RE_IQN = re.compile(r"^iqn\.\d{4}-\d{2}\.[A-Za-z0-9.:_-]{1,200}$")
# Um iniciador por volume: o volume recebe um sistema de arquivos comum (ext4) e dois clientes montando
# ao mesmo tempo, sem coordenação de cluster, corromperiam os dados (item 18 do enunciado).
TAM_MIN, TAM_MAX, TOTAL_MAX, MAX_VOLUMES, MAX_CLIENTES = 64, 2048, 4096, 6, 1


class ErroISCSI(Exception):
    pass


def stage():
    return getattr(settings, "CONSOLE_ISCSI_STAGE", "/var/lib/console-iscsi/console-n2.conf")


def iqn_do_volume(nome):
    return PREFIXO + nome


def validar_volume(dados, outros, original=None):
    """dados: nome, tamanho_mb, clientes (texto, um IQN por linha), descricao. outros: demais volumes (dicts)."""
    nome = (dados.get("nome") or "").strip().lower()
    if not RE_NOME.match(nome):
        raise ErroISCSI("Nome: 2 a 31 caracteres, letras minúsculas, números e hífen, começando por letra.")
    if any(v["nome"] == nome for v in outros):
        raise ErroISCSI(f"Já existe um volume chamado {nome}.")
    if original and original["nome"] != nome:
        raise ErroISCSI("O nome do volume não pode ser trocado (é o IQN do alvo e o nome do arquivo).")
    try:
        tam = int(str(dados.get("tamanho_mb", "")).strip())
    except ValueError:
        raise ErroISCSI("Tamanho deve ser um número inteiro de MB.")
    if original and tam != original["tamanho_mb"]:
        raise ErroISCSI("O tamanho só é definido na criação (o arquivo do volume não é redimensionado).")
    if not TAM_MIN <= tam <= TAM_MAX:
        raise ErroISCSI(f"Tamanho entre {TAM_MIN} e {TAM_MAX} MB.")
    if not original:
        if len(outros) + 1 > MAX_VOLUMES:
            raise ErroISCSI(f"Limite de {MAX_VOLUMES} volumes atingido.")
        if sum(v["tamanho_mb"] for v in outros) + tam > TOTAL_MAX:
            raise ErroISCSI(f"O total dos volumes passaria de {TOTAL_MAX} MB (disco do Debian).")
    bruto = dados.get("clientes", "")
    linhas = bruto if isinstance(bruto, list) else str(bruto).replace(",", "\n").splitlines()
    clientes = []
    for l in (x.strip() for x in linhas):
        if not l:
            continue
        if not RE_IQN.match(l):
            raise ErroISCSI(f"IQN inválido: {l[:60]} (formato iqn.AAAA-MM.dominio:nome).")
        if l in clientes:
            raise ErroISCSI(f"IQN repetido: {l[:60]}.")
        clientes.append(l)
    if len(clientes) > MAX_CLIENTES:
        raise ErroISCSI("Só um cliente por volume: dois clientes montando o mesmo sistema de arquivos "
                        "sem coordenação corrompem os dados. Crie outro volume para o segundo cliente.")
    desc = (dados.get("descricao") or "").strip()[:100]
    if any(c in desc for c in "<>\n\r"):
        raise ErroISCSI("Descrição não pode ter < > nem quebra de linha.")
    return {"nome": nome, "tamanho_mb": tam, "clientes": clientes, "descricao": desc}


def gerar(volumes):
    linhas = ["# Gerado pelo Console N2 - não editar à mão; alterações vêm do painel (página iSCSI)"]
    for v in sorted(volumes, key=lambda x: x["nome"]):
        linhas += [f"# tamanho {v['nome']} {v['tamanho_mb']}",
                   f"<target {iqn_do_volume(v['nome'])}>",
                   f"    backing-store {DIR_VOLUMES}/{v['nome']}.img"]
        if v["clientes"]:
            # duas barreiras (o tgt exige as duas): vir da rede interna E ter um IQN autorizado.
            # Sem initiator-address o tgt-admin liberaria qualquer endereço (ALL).
            linhas += [f"    initiator-address {REDE_CLIENTES}"]
            linhas += [f"    initiator-name {c}" for c in v["clientes"]]
        else:
            linhas += ["    initiator-address 127.0.0.1"]
        linhas += ["</target>", ""]
    return "\n".join(linhas)


def _helper(acao, timeout=60):
    try:
        r = subprocess.run(["sudo", "-n", HELPER, acao], capture_output=True, text=True, timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        raise ErroISCSI("O servidor não respondeu a tempo; o resultado é desconhecido. Confira o estado antes de repetir.")
    except OSError as e:
        raise ErroISCSI(f"Não foi possível chamar o helper: {e}")
    return r.returncode, (r.stdout + r.stderr).strip()


def aplicar(volumes):
    conteudo = gerar(volumes)
    destino = stage()
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(destino))
    with os.fdopen(fd, "w") as f:
        f.write(conteudo)
    os.chmod(tmp, 0o644)
    os.replace(tmp, destino)
    rc, saida = _helper("aplicar")
    if rc != 0:
        raise ErroISCSI(saida[-300:] or "o helper recusou a configuração")
    return saida


def interpretar_estado(texto):
    """Lê a saída de 'tgt-admin -s' (formato do tgtadm) e devolve um dict por IQN."""
    alvos, atual, secao, sessao, lun = {}, None, None, None, None
    for bruta in texto.splitlines():
        l = bruta.strip()
        m = re.match(r"^Target (\d+): (\S+)$", l)
        if m:
            atual = {"tid": int(m.group(1)), "iqn": m.group(2), "estado": "", "sessoes": [], "luns": [], "acl": []}
            alvos[atual["iqn"]] = atual
            secao = None
            continue
        if atual is None:
            continue
        if l.endswith("information:"):
            secao = l
            continue
        if l.startswith("State:"):
            atual["estado"] = l.split(":", 1)[1].strip()
        elif secao == "I_T nexus information:":
            if l.startswith("Initiator:"):
                ini = l.split(":", 1)[1].strip().split(" alias:")[0].strip()
                sessao = {"iniciador": ini, "ip": ""}
                atual["sessoes"].append(sessao)
            elif l.startswith("IP Address:") and sessao is not None:
                sessao["ip"] = l.split(":", 1)[1].strip()
        elif secao in ("LU information:", "LUN information:"):
            if l.startswith("LUN:"):
                lun = {"lun": l.split(":", 1)[1].strip(), "tamanho": "", "caminho": ""}
            elif l.startswith("Size:") and lun is not None:
                lun["tamanho"] = l.split(",")[0].split(":", 1)[1].strip()
            elif l.startswith("Backing store path:") and lun is not None:
                lun["caminho"] = l.split(":", 1)[1].strip()
                if lun["caminho"] not in ("", "None"):
                    atual["luns"].append(lun)
        elif secao == "ACL information:" and l:
            atual["acl"].append(l)
    return alvos


def estado():
    rc, saida = _helper("estado", timeout=15)
    if rc != 0:
        raise ErroISCSI("tgt-admin não respondeu: " + saida[-200:])
    return interpretar_estado(saida), saida


def escutando():
    import socket
    try:
        with socket.create_connection((settings.CONSOLE_SERVIDOR_IP, PORTA), timeout=2):
            return True
    except OSError:
        return False

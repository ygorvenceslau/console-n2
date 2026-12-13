# 2. Infraestrutura e máquinas virtuais (seção 9.2)

## 2.1 Hipervisor e máquinas

| Máquina | Papel | SO | vCPU | RAM | Disco | Adaptadores |
|---|---|---|:-:|:-:|---|---|
| **Host** (notebook Lenovo LOQ, Intel i5-12450HX) | hipervisor + agente do laboratório | Fedora 44 | 12 | 15 GB | SSD local | — |
| **Debian1** | servidor (console + serviços) | Debian 13.6 | 1 | 2 GB | VDI dinâmico | nic1 NAT (`enp0s3`), nic2 rede interna `lab1` (`enp0s8`) |
| **UbuntuClient** | cliente da rede | Ubuntu 26.04 | 1 | 6 GB | VDI dinâmico | nic1 rede interna `lab1` (`enp0s3`), MAC `08:00:27:8a:d9:12`, perfil NetworkManager `lab1-fixo` em DHCP; nic2 NAT (`enp0s8`, `10.0.3.15`) só para internet |
| **BASE-LINUX-v1** | imagem-base do laboratório (sempre desligada) | Ubuntu 26.04 + XFCE + xrdp | 1 | 2 GB | VDI + snapshot `v2` (UUID `bede4045-e59b-4271-b507-1583a68a1507`), checksums na seção 2.9 | nic1 `lab1` (nas instâncias) |
| **LAB-*** | instâncias sob demanda | clone ligado da base | 1–2 | 2–3 GB | diferencial sobre o snapshot | nic1 `lab1`, MAC novo por instância, nic2 nenhuma |

VirtualBox 7.2.22. Os valores efetivos de cada VM estão na evidência 59 (`VBoxManage showvminfo <vm> --machinereadable` no host).

## 2.2 Endereçamento

| Rede | Faixa | Uso |
|---|---|---|
| `lab1` (rede interna do VirtualBox) | `192.168.100.0/24` | rede do laboratório, sem gateway (o Debian não roteia) |
| NAT do Debian | `10.0.2.0/24` (VirtualBox) | internet do Debian (pacotes, NTP.br) e caminho até o agente |

| Endereço | Quem | Como é atribuído |
|---|---|---|
| `192.168.100.10` | Debian `enp0s8` | fixo (ifupdown) |
| `192.168.100.20` | UbuntuClient | **reserva DHCP** pelo MAC `08:00:27:8a:d9:12` |
| `192.168.100.50–.99` | livres para fixos futuros | — |
| `192.168.100.100–.150` | instâncias do laboratório e clientes novos | faixa dinâmica do Kea |
| `10.0.2.15` | Debian `enp0s3` | DHCP da NAT do VirtualBox |
| `10.0.2.2` | host visto de dentro do Debian | NAT do VirtualBox |

## 2.3 Portas e regras de acesso

| Serviço | Porta | Escuta em | Quem acessa |
|---|---|---|---|
| Console N2 (Django) | 8000/tcp | `0.0.0.0` no Debian | Ubuntu (`192.168.100.10:8000`) e host (`127.0.0.1:8000` pela NAT) |
| Apache | 80/tcp | Debian | rede interna |
| vsftpd | 21/tcp + passivas | `192.168.100.10` | backend do console |
| Postfix / Dovecot | 25/tcp, 143/tcp | Debian | backend do console |
| OpenSSH | 22/tcp | Debian | `AllowUsers vboxuser administrador console-ssh@192.168.100.10`; host pela NAT `127.0.0.1:2222` |
| BIND | 53/udp+tcp | `127.0.0.1`, `192.168.100.10` | só `127.0.0.1` e `192.168.100.0/24` (sem recursão aberta) |
| Kea DHCPv4 | 67/udp | `enp0s8` | rede interna (nunca a NAT) |
| tgt (iSCSI, exclusivo) | 3260/tcp | todas as interfaces do Debian | por volume: rede `192.168.100.0/24` **e** IQN autorizado |
| chrony (apoio) | 123/udp | `192.168.100.10` | `allow 192.168.100.0/24` |
| xrdp (instâncias) | 3389/tcp | instância | rede interna |
| Agente do laboratório | 8765/tcp | `127.0.0.1` no host | só o Debian, via NAT `10.0.2.2:8765` (chega como origem `127.0.0.1`), com HMAC |

Encaminhamentos da NAT do Debian (VirtualBox → Rede → Avançado → Redirecionamento):
`ssh` 127.0.0.1:2222 → 22 e `console` 127.0.0.1:8000 → 8000.

## 2.4 Topologia e fluxos

```mermaid
flowchart TB
  subgraph HOST["Host Fedora 44"]
    BR["Navegador do host<br/>127.0.0.1:8000"]
    AG["agente-vdi.service (usuário)<br/>127.0.0.1:8765"]
    VBM["VBoxManage"]
    AG --> VBM
  end
  subgraph NAT["NAT do Debian 10.0.2.0/24"]
  end
  subgraph LAB["Rede interna lab1 192.168.100.0/24"]
    D["Debian1 .10<br/>console :8000 · HTTP :80 · FTP :21<br/>SMTP :25 · IMAP :143 · SSH :22<br/>DNS :53 · DHCP :67 · NTP :123<br/>iSCSI :3260"]
    U["UbuntuClient .20"]
    I1["LAB-… .1xx<br/>RDP :3389"]
  end
  INTERNET(("Internet<br/>deb.debian.org · NTP.br"))
  BR -- "8000 (port forward)" --> D
  D -- "10.0.2.2:8765 HMAC" --> AG
  D -- "NAT" --> INTERNET
  VBM -. "clona / liga / desliga / exclui" .-> I1
  U -- "DHCP 67/68 · DNS 53 · NTP 123 · HTTP 8000 · iSCSI 3260" --> D
  I1 -- "DHCP · DNS" --> D
  U -- "RDP 3389" --> I1
```

## 2.5 Dependências entre serviços

| Serviço | Depende de | Efeito se faltar |
|---|---|---|
| Instâncias do laboratório | Kea (IP), agente no host, imagem-base | sem IP a instância nunca fica "disponível" |
| Ubuntu | Kea (endereço), BIND (nomes), chrony (hora) | sem DHCP fica sem IP após a concessão vencer (1 h) |
| Console: páginas DNS/DHCP/NTP | BIND/`rndc`, Kea + helper, chrony + helper | página mostra o erro, sem travar o resto |
| Console: laboratório | agente acessível pela NAT | solicitações vão para "falha"; reconciliação resolve depois |
| Disco iSCSI no Ubuntu (`/dev/sdb`) | `tgt` ativo, IQN autorizado | escritas ficam presas até o serviço voltar; revogado não entra de novo |
| chrony (estrato 2) | internet pela NAT | cai para estrato 10 (relógio local), continua servindo |
| Site `site.empresa.test` no cliente | BIND | o IP continua acessível diretamente |

## 2.6 O que mudou desde a N1

| Item | N1 | Projeto final |
|---|---|---|
| IP do Ubuntu | fixo `192.168.100.20` | **reserva DHCP** com o mesmo endereço |
| DNS do Ubuntu | sem DNS interno | BIND do Debian, zona `empresa.test` |
| Hora do Ubuntu | servidores da Ubuntu na internet | só o Debian (`server 192.168.100.10 iburst`) |
| Rede interna | `lab` | `lab1` (mesma faixa) |
| Debian | serviços da N1 | + BIND, Kea, tgt (iSCSI), chrony, helpers em `/usr/local/sbin`, volumes em `/srv/iscsi` |
| Ubuntu | — | + `open-iscsi` (IQN `iqn.2004-10.com.ubuntu:01:b4cf392426e4`), volume `dados` em `/mnt/iscsi` quando conectado |
| Novas VMs | — | BASE-LINUX-v1 e instâncias `LAB-*` |
| Preservado | Apache, vsftpd, Postfix, Dovecot, OpenSSH e seus testes | sem mudança de configuração |

## 2.7 Migração do cliente para DHCP e reversão

**Migrar (Ubuntu, pela interface gráfica ou `nmcli`):**

```bash
nmcli -t -f NAME,DEVICE con show                       # descobrir o nome da conexão de enp0s3
sudo nmcli con mod "<conexão>" ipv4.method auto ipv4.addresses "" ipv4.gateway "" ipv4.dns ""
sudo nmcli con up "<conexão>"
ip -br addr show enp0s3                                # deve mostrar 192.168.100.20/24 (reserva)
resolvectl status enp0s3                               # DNS 192.168.100.10, domínio empresa.test
```

**Reverter para a configuração da N1:**

```bash
sudo nmcli con mod "<conexão>" ipv4.method manual ipv4.addresses 192.168.100.20/24 ipv4.dns 192.168.100.10
sudo nmcli con up "<conexão>"
```

Como o endereço é o mesmo, a reversão não afeta os serviços da N1. Para voltar a hora do
Ubuntu ao padrão: remover a linha `server 192.168.100.10 iburst` de `/etc/chrony/chrony.conf`,
tirar o `#` das linhas `pool` e `sudo systemctl restart chrony`.

## 2.8 Procedimento de recriação das VMs

1. **Debian1:** instalar Debian 13 (netinst, sem desktop), usuário `vboxuser`; nic1 NAT com os dois redirecionamentos; nic2 rede interna `lab1`; `enp0s8` fixo `192.168.100.10/24`. Reconfigurar os serviços da N1 (roteiro da N1) e seguir o README, passos 1 a 7.
2. **UbuntuClient:** instalar Ubuntu 26.04; nic1 rede interna `lab1`; anotar o MAC e cadastrar a reserva no painel DHCP (ou ajustar `dhcp_inicial`); conexão em DHCP (seção 2.7); `deploy/ntp/cliente-ubuntu.sh`.
3. **BASE-LINUX-v1:** clonar o Ubuntu (clone completo, MAC novo), adicionar NAT temporária, rodar `deploy/vdi/preparar-base.sh` dentro dela (desliga sozinha), remover a NAT, tirar o snapshot `v2` no host e **não ligar mais**.
4. **Agente:** no host, `deploy/vdi/agente/instalar-agente.sh` (cria o serviço de usuário e copia o token para o `.env` do Debian).
5. **Catálogo:** no Debian, `python manage.py lab_catalogo` e conferir no `/admin/` que a imagem aponta para o snapshot `v2`.

Os discos das VMs **não** vão para o Git; a receita acima e os scripts permitem reconstruí-los.

## 2.9 Versão e checksum da imagem-base

A base é uma cadeia de discos do VirtualBox (disco original + diferenciais dos snapshots). Ela fica
desligada e não é alterada depois do snapshot `v2` (todos os arquivos com data de 07/12/2026); as
instâncias são clones ligados desse snapshot. Registro de 13/12/2026 (evidência 70), no host:

| Arquivo (em `~/VirtualBox VMs/BASE-LINUX-v1/`) | Tamanho | SHA-256 |
|---|--:|---|
| `BASE-LINUX-v1.vdi` | 15 933 112 320 B | `a52dbdaa14220982d35ad4f392a38d70f8677ce4810c2f9f519606bc1ffb96c0` |
| `Snapshots/{41dbf649-d23d-409d-aa3f-170220ce5611}.vdi` (estado atual) | 2 097 152 B | `6bc01525fea8586b7135c392044496db525cbd9b9219c41ffd135cbae3501615` |
| `Snapshots/{56bb17ad-8304-4ecb-8ca6-246c1999371e}.vdi` | 305 135 616 B | `3df1b366de4199be3ca40d93edc8ee9996a7129ff2173edec26a2f11cbe9448f` |
| `Snapshots/{78cd73af-c0f9-4ec7-b38f-36b56b7a8eba}.vdi` | 2 097 152 B | `8570f53154ff3ecedc1b4f5b6d3cd9b864c6b55fc56adc26aca2cc0e11edaf4e` |

Conferência: `cd ~/"VirtualBox VMs/BASE-LINUX-v1" && sha256sum *.vdi Snapshots/*.vdi` deve repetir esses
valores. Uma nova versão da base (`v3`) exige novo snapshot, novo registro aqui e atualização do
catálogo no console; instâncias já criadas continuam na versão de origem.


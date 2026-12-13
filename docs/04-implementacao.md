# 4. Implementação e configuração (seção 9.4)

## 4.1 Organização do código

```
console-n2/
├── config/settings.py          parâmetros do console (lidos do .env com python-dotenv)
├── painel/
│   ├── views.py                visão geral, serviços (e controle), FTP, e-mail, SSH, logs, API de métricas
│   ├── views_dns.py · views_dhcp.py · views_lab.py · views_iscsi.py · views_ntp.py    telas dos incrementos finais
│   ├── permissoes.py           perfis (administrador, operador, leitor) e decorador perfil_requerido
│   ├── auditoria.py            registrar(), mascaramento, sinais de login/logout/falha
│   ├── seguranca.py            limite de tentativas de login, expiração absoluta da sessão, auditoria de consultas
│   ├── views_auditoria.py      página Auditoria (admin global, operador próprias ações)
│   ├── operacoes.py            operações recentes da sessão (painel lateral)
│   ├── dns_servico.py          regras e transações do DNS (salvar, remover, restaurar, publicar versão)
│   ├── dhcp_servico.py         regras e transações do DHCP
│   ├── lab_servico.py          admissão, provisionamento em segundo plano, ações, reconciliação
│   ├── integracoes/
│   │   ├── dns.py              validação, geração das zonas, named-checkzone, rndc, dig
│   │   ├── dhcp.py             validação, geração do kea-dhcp4.conf, leitura de concessões, helper
│   │   ├── vdi.py              cliente HTTP do agente com HMAC; teste da porta RDP
│   │   ├── controle.py         iniciar/parar/reiniciar com trava por serviço e conferência
│   │   ├── iscsi.py            validação, geração da configuração do tgt, aplicação e leitura do tgt-admin -s
│   │   ├── ntp.py              leitura do chronyc e experimento de carga NTP (RFC 5905)
│   │   ├── metricas.py         psutil, systemctl show, teste de porta e HTTP
│   │   ├── ftp.py · correio.py · ssh.py · logs.py     integrações da Parte 1
│   ├── management/commands/    criar_perfis, dns_inicial, dhcp_inicial, lab_catalogo
│   ├── migrations/             0001–0006
│   ├── templates/painel/       telas
│   └── tests.py                testes automatizados
├── deploy/                     tudo que é instalado fora do Django (ver 4.2)
└── docs/                       esta documentação, ADRs, evidências
```

**Bibliotecas** (versões fixas em `requirements.txt`): Django 6.1.3, paramiko 5.1.0 (SSH),
psutil 7.2.2 (métricas), python-dotenv 1.2.4. DNS, DHCP, NTP, agente e protocolos da N1 usam
apenas a biblioteca padrão do Python (`subprocess` com lista de argumentos, `socket`, `struct`,
`urllib`, `hmac`, `ftplib`, `smtplib`, `imaplib`). Interface: Bootstrap 5.3.3 e Chart.js 4.4.4
servidos localmente.

## 4.2 Arquivos de configuração, diretórios e permissões

| Arquivo no repositório | Instalado em | Dono / modo | Função |
|---|---|---|---|
| `deploy/console-hostname` | `/usr/local/sbin/console-hostname` | root 755 | trocar/restaurar hostname (valida o nome) |
| `deploy/sudoers-console-ssh` | `/etc/sudoers.d/console-ssh` | root 440 | `console-ssh` → só `console-hostname` |
| `deploy/50-console-n2.conf` | `/etc/ssh/sshd_config.d/` | root 644 | `AllowUsers` e restrição da conta técnica |
| `deploy/dns/named.conf.options` · `named.conf.local` | `/etc/bind/` | root 644 | escuta e recursão só na rede interna; zonas apontando para `/var/lib/bind/console/` |
| (gerado) `db.empresa.test`, `db.192.168.100` | `/var/lib/bind/console/` | `bind:bind` 2775 (setgid), `vboxuser` no grupo `bind` | zonas geradas pelo console |
| `deploy/dhcp/console-dhcp` | `/usr/local/sbin/console-dhcp` | root 755 | `validar`, `aplicar` (com retorno ao anterior), `concessoes` |
| `deploy/dhcp/sudoers-console-dhcp` | `/etc/sudoers.d/console-dhcp` | root 440 | `vboxuser` → só `console-dhcp` |
| (gerado) candidato | `/var/lib/console-dhcp/kea-dhcp4.conf` | `vboxuser` | configuração preparada antes da validação |
| (aplicado) | `/etc/kea/kea-dhcp4.conf` | `root:_kea` 640 | configuração em uso (o anterior fica como `.anterior`) |
| `deploy/servicos/console-servico` | `/usr/local/sbin/console-servico` | root 755 | `start|stop|restart` para 8 unidades fixas |
| `deploy/servicos/sudoers-console-servico` | `/etc/sudoers.d/console-servico` | root 440 | `vboxuser` → só `console-servico` |
| `deploy/iscsi/console-iscsi` | `/usr/local/sbin/console-iscsi` | root 755 | `estado` (tgt-admin -s) e `aplicar` (filtro de linhas, criação dos arquivos, troca com cópia `.anterior`, conferência no tgtd) |
| `deploy/iscsi/sudoers-console-iscsi` | `/etc/sudoers.d/console-iscsi` | root 440 | `vboxuser` → só `console-iscsi` |
| (gerado) candidato | `/var/lib/console-iscsi/console-n2.conf` | `vboxuser` | configuração preparada pelo console |
| (aplicado) | `/etc/tgt/conf.d/console-n2.conf` | root 644 | alvos em uso (incluído por `/etc/tgt/targets.conf`) |
| (dados) | `/srv/iscsi/<volume>.img` | root, diretório 750 | arquivo esparso de cada volume |
| `deploy/ntp/console-n2.conf` | `/etc/chrony/conf.d/console-n2.conf` | root 644 | `allow`, `bindaddress`, `local stratum 10 orphan` |
| `deploy/ntp/console-ntp` · `sudoers-console-ntp` | `/usr/local/sbin/` · `/etc/sudoers.d/` | root 755 / 440 | `chronyc tracking|sources|clients` somente leitura |
| `deploy/vdi/agente/agente_vdi.py` | executado do clone no host | usuário do host | agente do laboratório |
| (gerado) `agente-vdi.service` | `~/.config/systemd/user/` | usuário do host | unidade systemd de usuário, `Restart=on-failure` |
| `deploy/vdi/preparar-base.sh` | executado dentro da base | root na base | XFCE, xrdp, usuário `aluno`, `lab-primeiro-boot.service` |

## 4.3 Usuários técnicos

| Usuário | Máquina | Para quê |
|---|---|---|
| `vboxuser` | Debian | roda o console; grupos `adm`, `systemd-journal` (logs) e `bind` (zonas); sudo só para os 3 helpers |
| `console-ssh` | Debian | conta de sistema, só chave, usada pelo console para a operação SSH |
| `_kea` | Debian | dono do Kea; `console-dhcp` valida como `_kea` porque o AppArmor do Kea tira o `dac_override` do root |
| `bind` | Debian | dono do BIND e do diretório de zonas |
| usuário do host | Fedora | dono das VMs e do agente (sem sudo) |
| `aluno` | instâncias | login RDP do desktop |

## 4.4 Unidades de serviço

| Unidade | Máquina | Gerenciada pelo console? |
|---|---|---|
| `apache2`, `vsftpd`, `postfix`, `dovecot`, `tgt`, `chrony` | Debian | iniciar/parar (admin), reiniciar (admin e operador) |
| `ssh`, `named`, `kea-dhcp4-server` | Debian | iniciar/parar/reiniciar só admin (críticos) |
| `agente-vdi.service` (usuário) | Fedora | não; o console consulta a saúde |
| `xrdp`, `lab-primeiro-boot.service` | instâncias | não; prontidão conferida pela porta 3389 |

## 4.5 Parâmetros (`.env` e `settings.py`)

| Parâmetro | Exemplo / padrão | Como preencher |
|---|---|---|
| `DJANGO_SECRET_KEY` | `troque-isto` | `python -c "from django.core.management.utils import get_random_secret_key as g; print(g())"` |
| `DJANGO_DEBUG` | `0` | `1` só para depurar |
| `CONSOLE_SERVIDOR_IP` | `192.168.100.10` | IP do Debian na rede interna |
| `CONSOLE_FTP_USUARIO` / `CONSOLE_FTP_SENHA` | `ftpuser` / `troque-isto` | conta FTP da N1 |
| `CONSOLE_EMAIL_SENHA_ALUNO` / `_SUPORTE` | `troque-isto` | senhas IMAP das contas de teste |
| `CONSOLE_DHCP_INTERFACE` | `enp0s8` | interface da rede interna (`ip -br a`) |
| `CONSOLE_VDI_AGENTE` | `http://10.0.2.2:8765` | endereço do host visto pelo Debian |
| `CONSOLE_VDI_TOKEN` | `gerado-pelo-instalar-agente.sh` | escrito automaticamente pelo instalador do agente |
| `CONSOLE_VDI_LIMITE_MB` / `_CPUS` / `_INSTANCIAS` | `5120` / `3` / `2` | capacidade reservável no host (RAM livre com Debian e Ubuntu ligados) |
| `CONSOLE_VDI_COTA` / `_COTA_ADMIN` (settings) | `1` / `2` | instâncias simultâneas por usuário |
| `CONSOLE_LOGIN_MAX_FALHAS` / `_BLOQUEIO_S` (settings) | `5` / `300` | falhas de login seguidas e duração do bloqueio |
| `CONSOLE_SESSAO_ABSOLUTA_S` (settings) | `28800` | expiração absoluta da sessão (8 h) |
| Agente: `AGENTE_ENDERECO`, `AGENTE_PORTA`, `AGENTE_ORIGENS` | `127.0.0.1`, `8765`, `127.0.0.1` | em `~/.config/console-n2/agente.env` |
| Agente: `AGENTE_BASE`, `AGENTE_SNAPSHOT`, `AGENTE_REDE` | `BASE-LINUX-v1`, `v2`, `lab1` | nome da base, snapshot atual e rede interna |

Nenhum segredo real está no repositório; `.env.example` usa valores fictícios.

## 4.6 Laboratório virtual em detalhe

**Catálogo** (`lab_catalogo`, editável no `/admin/`): imagem `BASE-LINUX-v1` (snapshot `v2`,
"Ubuntu + XFCE + xrdp") e perfis **Leve** (1 vCPU, 2048 MB) e **Padrão** (2 vCPU, 3072 MB).

**Cotas e capacidade:** operador 1 instância, administrador 2; total do host 5120 MB, 3 vCPU e
2 instâncias. Contam como reservadas as instâncias em `solicitada`, `em criação`, `iniciando`,
`disponível` e `desligando`.

**Estados:**

```mermaid
stateDiagram-v2
  state "em criação" as em_criacao
  state "disponível" as disponivel
  state "em exclusão" as em_exclusao
  state "excluída" as excluida
  [*] --> solicitada: admissão (cota + capacidade)
  solicitada --> em_criacao: agente recebe o pedido
  em_criacao --> iniciando: clone + ajustes + startvm
  iniciando --> disponivel: concessão DHCP do MAC e porta 3389
  iniciando --> falha: 300 s sem desktop
  em_criacao --> falha: erro do agente
  disponivel --> desligando: Desligar (ACPI)
  desligando --> desligada: VM parada (ou Forçar)
  desligada --> iniciando: Iniciar (reserva refeita)
  falha --> iniciando: Iniciar
  disponivel --> em_exclusao: Excluir
  desligada --> em_exclusao: Excluir
  falha --> em_exclusao: Limpar
  em_exclusao --> excluida: VM e discos removidos
  excluida --> [*]
```

**Identidade dos clones:** o agente cria o clone com `--macaddress1 auto` (MAC novo, nunca o
da base) e grava `dono` e `operacao` em `extradata` e na descrição da VM. No primeiro boot,
`lab-primeiro-boot.service` (antes do xrdp) gera hostname `lab-<6 últimos dígitos do MAC>`,
novo `machine-id`, novas chaves SSH e do xrdp, e reinicia o NetworkManager para pedir DHCP já
com o nome novo. O nome no VirtualBox é `LAB-<usuário>-<6 primeiros do UUID da operação>`.

**Política de dados:** as instâncias são descartáveis. Nada do que o aluno salva sobrevive à
exclusão; a base nunca é alterada (clone ligado só escreve no disco diferencial da instância).
O registro da instância permanece no banco como histórico (`excluída`).

**Recuperação de tarefas:** provisionamento, desligamento e exclusão rodam em segundo plano. Se
o backend ou o agente cair no meio, a instância fica num estado intermediário; **Reconciliar**
(admin) lê o inventário do host e: marca como `excluída` o que já sumiu e estava em exclusão;
marca `falha` (liberando a reserva) o que deveria existir e não existe; volta para `iniciando`
o que está ligado no host; marca `desligada` o que está parado; e lista VMs `LAB-*` órfãs sem
alterá-las.

## 4.7 Procedimento reproduzível

O README (seção **Instalação e execução**) é o procedimento validado, indicando máquina e
usuário de cada passo. Resumo:

| Passo | Máquina / usuário | Comando |
|---|---|---|
| Aplicação | Debian / `vboxuser` | `git clone … && python3 -m venv .venv && pip install -r requirements.txt && cp .env.example .env && python manage.py migrate && python manage.py criar_perfis` |
| Serviços da Parte 1 | Debian / `vboxuser` (sudo) | README passo 3 |
| Controle de serviços | Debian / `vboxuser` | `bash deploy/servicos/instalar.sh` |
| DNS | Debian / `vboxuser` | `bash deploy/dns/instalar.sh` |
| DHCP | Debian / `vboxuser` | `bash deploy/dhcp/instalar.sh` |
| iSCSI (exclusivo) | Debian / `vboxuser` e Ubuntu / sudo | `bash deploy/iscsi/instalar.sh` · `sudo apt-get install -y open-iscsi` |
| Tempo (apoio) | Debian / `vboxuser` e Ubuntu / sudo | `bash deploy/ntp/instalar.sh` · `sudo bash deploy/ntp/cliente-ubuntu.sh` |
| Imagem-base | dentro da base / sudo | `deploy/vdi/preparar-base.sh` |
| Agente | Fedora / usuário, sem sudo | `bash deploy/vdi/agente/instalar-agente.sh` |
| Catálogo | Debian / `vboxuser` | `python manage.py lab_catalogo` |
| Teste | Debian / `vboxuser` | `python manage.py test painel` e `python manage.py check` |

A criação das VMs do laboratório é **automática** pelo console; só a preparação da base é manual
(uma vez por versão da imagem).

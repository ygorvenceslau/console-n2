# Console Integrado de Serviços — N2 (Projeto Final)

IFCE · Engenharia de Software · Redes de Computadores II · Prof. Matias

**Responsável:** Ygor Venceslau (ver [Contribuições](#contribuições)) · **Versão avaliada:** tag `entrega-final-n2-r2` (o hash do commit está na seção [Versão](#versão))

📄 **Documentação completa em PDF** (evolução, implementação etapa por etapa, 55 evidências e anexos técnicos): [`docs/Console-N2-documentacao-completa.pdf`](docs/Console-N2-documentacao-completa.pdf) · texto-fonte em [`docs/documentacao-completa.md`](docs/documentacao-completa.md)

Console web que centraliza a operação dos serviços de rede de uma pequena empresa fictícia
(`empresa.test`) — aplicável a um laboratório como o do Campus Acopiara: serviços da N1
(Apache, vsftpd, Postfix, Dovecot, OpenSSH), **DNS interno (BIND 9)**, **DHCP (Kea DHCPv4)**,
**laboratório virtual sob demanda (VMs VirtualBox com acesso RDP)** e o serviço exclusivo
**armazenamento em blocos via iSCSI (tgt)** — opção 18 —, com **auditoria persistente** e controle de
**iniciar / parar / reiniciar** serviços. Todas as operações usam os protocolos e ferramentas
reais (HTTP, FTP, SMTP, IMAP, SSH, `rndc`, `kea-dhcp4 -t`, `VBoxManage`, `tgt-admin`, iSCSI, NTP).
O servidor de tempo (chrony) continua como **serviço de apoio** do laboratório, sem contar como incremento.

---

## Situação da entrega

| Item do enunciado | Situação | Onde |
|---|:-:|---|
| Funcionalidades da Parte 1 (HTTP, FTP, e-mail, SSH, logs, métricas) | ✅ preservadas | Parte 1, abaixo |
| Iniciar / parar / reiniciar serviços com confirmação e permissão | ✅ | `painel/integracoes/controle.py`, `deploy/servicos/` |
| Auditoria persistente (login, logout, falhas, **consultas**, alterações, recusas); admin vê tudo, operador vê as próprias ações | ✅ | `painel/auditoria.py`, `painel/seguranca.py`, página **Auditoria** |
| Limite de tentativas de login; expiração por inatividade (30 min) e absoluta (8 h) | ✅ | `painel/seguranca.py` |
| Controle do próprio SSH (parar e iniciar sem perder o painel) | ✅ | o console roda no Debian e usa o helper local, não o SSH — ver [Segurança](#segurança) |
| Logs com filtros e paginação; resumo da fila do Postfix | ✅ | Logs técnicos; E-mail |
| DNS interno gerenciado (registros, versões, restauração) | ✅ | `painel/integracoes/dns.py`, `deploy/dns/` |
| DHCP gerenciado (concessões, reservas, parâmetros, restauração) | ✅ | `painel/integracoes/dhcp.py`, `deploy/dhcp/` |
| Laboratório virtual sob demanda (perfil, cota, capacidade, progresso, RDP) | ✅ | `painel/lab_servico.py`, `deploy/vdi/` |
| Serviço exclusivo (incremento 4): **blocos via iSCSI** + experimento | ✅ | [`docs/registro-servico-exclusivo.md`](docs/registro-servico-exclusivo.md), `painel/integracoes/iscsi.py`, `deploy/iscsi/` |
| Servidor de tempo (chrony) — serviço de apoio, não avaliado como exclusivo | ✅ | `painel/integracoes/ntp.py`, `deploy/ntp/` |
| Testes automatizados (autorização, validação, adaptadores) | ✅ | `painel/tests.py` (20 testes) |
| Decisões arquiteturais (ADR) | ✅ | [`docs/adr/`](docs/adr/) |
| Roteiro da apresentação (10 min) | ✅ | [`docs/roteiro-apresentacao.md`](docs/roteiro-apresentacao.md) |
| Evidências do projeto final (20 prints, 40–59 e 20–24) | ✅ | [`docs/ficha-projeto-final.md`](docs/ficha-projeto-final.md) |
| HTTPS no console | ✖ limitação | ver [Limitações](#limitações) |
| Formulários de configuração dos serviços da N1 | ✖ limitação | ver [Limitações](#limitações) |
| Documentação de engenharia (seção 9) | ✅ | [`docs/`](docs/) — ver índice abaixo |

---

## Ambiente

| Item | Valor |
|---|---|
| Host físico | Fedora 44 · 12 CPUs · 15 GB RAM · VirtualBox 7.2.22 |
| Servidor | VM **Debian1** — Debian 13.6 · 2 GB RAM · `enp0s8` = `192.168.100.10/24` (rede interna `lab1`) · `enp0s3` NAT (internet, `10.0.2.15`) |
| Cliente | VM **UbuntuClient** — Ubuntu 26.04 · `enp0s3` na rede `lab1`, **DHCP com reserva** `192.168.100.20` (MAC `08:00:27:8a:d9:12`) |
| Instâncias do laboratório | clones ligados de **BASE-LINUX-v1** (snapshot atual `v2`): Ubuntu + XFCE + xrdp, rede `lab1`, IP por DHCP (faixa dinâmica) |
| Acesso ao console a partir do host | encaminhamento NAT `127.0.0.1:8000 → Debian:8000` e `127.0.0.1:2222 → Debian:22` |
| Agente do laboratório | no Fedora, `127.0.0.1:8765` (o Debian o alcança por `10.0.2.2:8765` pela NAT) |
| Linguagem / framework | Python 3.13.5 · Django 6.1.3 · SQLite |
| Serviços novos | BIND 9.20 · Kea DHCPv4 · tgt (iSCSI) · chrony 4.6.1 (apoio) · xrdp |
| Interface | Templates Django + Bootstrap 5.3.3 + Chart.js 4.4.4 (servidos localmente) |

**O que mudou desde a N1:** o Ubuntu deixou o IP fixo e passou a receber `192.168.100.20` por
**reserva DHCP** (mesmo endereço, agora gerenciado); o DNS do cliente passou a ser o BIND do
Debian (`192.168.100.10`, zona `empresa.test`); o cliente passou a sincronizar a hora com o
Debian. Para **reverter**: no Ubuntu, voltar a conexão para IP manual `192.168.100.20/24`
com DNS `192.168.100.10` (o endereço é o mesmo, então os serviços da N1 não mudam).

### Topologia

```mermaid
flowchart LR
  subgraph H["Host Fedora 44 (VirtualBox)"]
    AG["Agente do laboratório<br/>HTTP 127.0.0.1:8765<br/>HMAC-SHA256"]
    VB["VBoxManage"]
    AG --> VB
  end
  subgraph L["Rede interna lab1 — 192.168.100.0/24"]
    subgraph D["Debian1 192.168.100.10"]
      C["Console N2 :8000"]
      SV["Apache :80 · vsftpd :21 · Postfix :25<br/>Dovecot :143 · SSH :22"]
      DNS["BIND :53 (empresa.test)"]
      DH["Kea DHCPv4 :67/udp"]
      IS["tgt iSCSI :3260/tcp<br/>(exclusivo)"]
      NT["chrony :123/udp (apoio)"]
    end
    U["UbuntuClient .20 (reserva)"]
    I["Instâncias LAB-* (faixa .100–.150)<br/>RDP :3389"]
  end
  NET(("Internet / NTP.br"))
  C -- "NAT 10.0.2.2:8765" --> AG
  VB -. "cria/liga/desliga" .-> I
  U -- "HTTP :8000 · DNS · DHCP · NTP · iSCSI" --> D
  I -- "DHCP · DNS" --> D
  U -- "RDP :3389" --> I
  NT -- "NTP (via NAT)" --> NET
```

---

## Arquitetura

```mermaid
flowchart LR
  B["Navegador"] -- "HTTP :8000<br/>sessão + CSRF" --> V
  subgraph C["Console N2 (Django) — roda como vboxuser, sem root"]
    V["Views + permissões<br/>(perfil verificado no backend)"]
    S["Serviços de domínio<br/>dns_servico · dhcp_servico · lab_servico"]
    A["Auditoria persistente"]
    DB[("SQLite<br/>usuários, registros DNS, reservas DHCP,<br/>versões, instâncias, auditoria, testes NTP")]
    I["Integrações<br/>painel/integracoes/"]
  end
  V --> S --> I
  V --> A --> DB
  S --> DB
  I -- "sudo -n script fixo" --> H["Scripts em /usr/local/sbin<br/>console-dhcp · console-iscsi · console-servico · console-ntp · console-hostname"]
  I -- "rndc / dig" --> BIND["BIND"]
  I -- "HTTP + HMAC" --> AG["Agente no host"]
  I -- "protocolos da N1" --> N1["HTTP · FTP · SMTP · IMAP · SSH"]
```

**Fronteiras de confiança:** o navegador nunca fala com os serviços; o backend não roda como
root e só eleva privilégio por **scripts fixos com lista fechada de argumentos**, cada um com
uma linha própria no `sudoers`. O agente do host aceita apenas requisições assinadas
(HMAC-SHA256 de método, caminho, instante e corpo, janela de 60 s) e só manipula VMs com
prefixo `LAB-` criadas a partir da imagem-base cadastrada.

| Camada | Onde fica | Responsabilidade |
|---|---|---|
| Frontend | `painel/templates/`, `painel/static/` | Telas, confirmações, atualização automática |
| Backend | `painel/views*.py`, `painel/permissoes.py` | Sessão, perfis, autorização no servidor |
| Domínio | `painel/dns_servico.py`, `dhcp_servico.py`, `lab_servico.py` | Regras, transações, versões, admissão |
| Persistência | `painel/models.py` + `painel/migrations/` (0001–0006) | Dados da aplicação |
| Integração | `painel/integracoes/` | `dns`, `dhcp`, `vdi`, `iscsi`, `controle`, `ntp`, `metricas`, `ftp`, `correio`, `ssh`, `logs` |
| Implantação | `deploy/` | Scripts de instalação, helpers privilegiados, sudoers, configs sanitizadas |

**Dados:** a aplicação guarda **a intenção** (registros DNS, reservas e parâmetros DHCP,
instâncias pedidas) e o **histórico** (versões, auditoria, testes). As **concessões DHCP**
são do Kea (lidas de `/var/lib/kea/kea-leases4.csv`, não copiadas), as **zonas** e o
`kea-dhcp4.conf` são **gerados** a partir do banco e validados antes de entrar em uso.

Decisões registradas em [`docs/adr/`](docs/adr/):
[0001 comunicação remota](docs/adr/0001-comunicacao-remota.md) ·
[0002 DNS/DHCP](docs/adr/0002-dns-dhcp.md) ·
[0003 provisionamento de VMs](docs/adr/0003-provisionamento-vms.md) ·
[0004 chrony (apoio)](docs/adr/0004-servico-exclusivo-chrony.md) ·
[0005 serviço exclusivo iSCSI](docs/adr/0005-servico-exclusivo-iscsi.md).

---

## Funcionalidades

### Projeto final (novas)

- **Serviços — iniciar / parar / reiniciar:** confirmação com servidor, serviço e consequência; trava por serviço (não executa duas operações ao mesmo tempo); o resultado só é "confirmado" depois de conferir o estado no systemd **e** a porta; serviços críticos (SSH, DNS, DHCP) só pelo administrador.
- **Auditoria persistente:** login, logout e falha de login; toda alteração e toda recusa (perfil sem permissão, validação) com usuário, IP, recurso, ação, resultado e correlação. Segredos mascarados. Somente leitura no `/admin/`.
- **DNS (BIND 9):** registros A, CNAME, MX e TXT na zona `empresa.test`, com PTR opcional na zona reversa para registros A; validação com `named-checkzone`, troca atômica, `rndc reload` e conferência do serial com `dig`; histórico de versões e restauração.
- **DHCP (Kea DHCPv4):** concessões reais lidas do Kea, reservas por MAC, faixa dinâmica e tempo de concessão; anuncia DNS, domínio e **servidor NTP** (opção 42); cada mudança é validada com `kea-dhcp4 -t` e, se o serviço não voltar, a configuração anterior é restaurada.
- **Laboratório virtual:** perfis **Leve** (1 vCPU, 2 GB) e **Padrão** (2 vCPU, 3 GB); admissão com **cota** (operador 1, admin 2) e **capacidade** (5 GB, 3 vCPU, 2 instâncias); clone ligado com MAC e hostname únicos; progresso `solicitada → em criação → iniciando → disponível`, pronta só quando há concessão DHCP **e** a porta RDP responde; desligar, ligar, excluir e reconciliar com o inventário real do VirtualBox; repetição da mesma solicitação não cria VM duplicada.
- **iSCSI — serviço exclusivo:** volumes exportados pelo `tgt` como discos de rede; autorizar e revogar clientes por IQN (só da rede interna), sessões ativas, versões com restauração, iniciar/parar/reiniciar o `tgt`, logs. O Ubuntu monta o volume como `/dev/sdb`.
- **Tempo (chrony, serviço de apoio):** estado, referência, estrato, desvio, fontes, clientes atendidos, logs e **experimento de carga** com consultas NTP reais (resultados guardados para comparação).

### Funcionalidades da Parte 1 (preservadas)

- **Login e sessão:** mensagens de credenciais inválidas e de sessão expirada; a sessão expira após 30 min sem uso e ao fechar o navegador.
- **Visão geral:** CPU, memória, disco e uptime; gráfico de CPU e memória e de latência HTTP com amostras reais; estado dos 5 serviços; operações recentes da sessão; notificações de sucesso, falha e perda de comunicação.
- **Serviços / HTTP:** estado no systemd, teste de porta e teste HTTP com código, duração e instante; acesso ao site e aos arquivos publicados.
- **Arquivos (FTP):** envio pelo formulário (o backend transfere ao vsftpd com `STOR`), progresso, listagem, download por `RETR`, link para a publicação HTTP e **comparação SHA-256** entre o arquivo enviado, o recuperado por FTP e o publicado por HTTP.
- **E-mail:** seleção da conta autorizada, envio por SMTP, cópia em `Sent` por IMAP `APPEND`, Recebidas, leitura e resposta. Falha de envio e falha da cópia são tratadas **separadamente**; se o SMTP já aceitou, a mensagem **não é reenviada** (há um botão para tentar só a cópia).
- **SSH:** conexão real com a conta técnica `console-ssh`, identificação do usuário e do servidor, impressão digital verificada e alteração **reversível** do hostname (o valor original fica guardado no banco).
- **Logs técnicos:** seleção do serviço, limite de linhas (20 a 200), período, filtro por texto, destaque de linhas de erro e mascaramento de termos como `password=`.

---


---

## Perfis e permissões

A verificação é feita **no backend**. Ocultar um botão não é o controle: acessar a rota diretamente retorna **403** (e a recusa é auditada).

| Ação | Administrador | Operador | Leitor |
|---|:-:|:-:|:-:|
| Consultar todas as páginas | ✔ | ✔ | ✔ |
| Enviar arquivo, enviar e-mail | ✔ | ✔ | ✖ |
| Alterar hostname, DNS e DHCP | ✔ | ✖ | ✖ |
| Iniciar / parar qualquer serviço | ✔ | ✖ | ✖ |
| Reiniciar serviço não crítico (Apache, vsftpd, Postfix, Dovecot, tgt, chrony) | ✔ | ✔ | ✖ |
| Criar/remover volumes iSCSI, autorizar/revogar clientes, restaurar versão | ✔ | ✖ | ✖ |
| Reiniciar serviço crítico (SSH, BIND, Kea) | ✔ | ✖ | ✖ |
| Solicitar e operar instâncias do laboratório | ✔ (cota 2) | ✔ (cota 1, só as próprias) | ✖ |
| Executar o experimento NTP | ✔ | ✔ | ✖ |
| Consultar auditoria | ✔ (global) | ✔ (próprias ações) | ✖ |
| Usuários e permissões (`/admin/`) | ✔ | ✖ | ✖ |

---

## Instalação e execução

Cada comando indica **em qual máquina** e **com qual usuário** roda. Passos 1 a 4 são a base da Parte 1; os passos 5 a 9 acrescentam os serviços do projeto final.

### Debian, usuário `vboxuser`

### 1. Projeto

```bash
sudo apt install -y python3-venv git
git clone git@github.com:ygorvenceslau/console-n2.git ~/console-n2
cd ~/console-n2
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env && chmod 600 .env      # preencher os valores
python manage.py migrate
python manage.py criar_perfis               # administrador, operador, leitor
python manage.py createsuperuser
```

### 2. Variáveis do `.env`

| Variável | Uso |
|---|---|
| `DJANGO_SECRET_KEY` | chave do Django (gerar com `get_random_secret_key`) |
| `DJANGO_DEBUG` | `1` em laboratório, `0` em produção |
| `CONSOLE_SERVIDOR_IP` | `192.168.100.10` |
| `CONSOLE_FTP_USUARIO` / `CONSOLE_FTP_SENHA` | conta FTP da N1 (`ftpuser`) |
| `CONSOLE_EMAIL_SENHA_ALUNO` / `CONSOLE_EMAIL_SENHA_SUPORTE` | senhas IMAP das contas de teste |
| `CONSOLE_SSH_CHAVE` / `CONSOLE_SSH_KNOWN_HOSTS` | opcionais; padrão em `~/.console-n2/` |

### 3. Preparação do servidor (uma vez)

```bash
# leitura de logs sem root
sudo usermod -aG adm,systemd-journal vboxuser

# conta técnica do SSH (somente chave)
sudo adduser --system --group --home /var/lib/console-ssh --shell /bin/bash console-ssh
sudo usermod -p '*' console-ssh
mkdir -p ~/.console-n2 && chmod 700 ~/.console-n2
ssh-keygen -t ed25519 -N "" -C "console-n2-backend" -f ~/.console-n2/id_ed25519
sudo install -d -m 700 -o console-ssh -g console-ssh /var/lib/console-ssh/.ssh
echo "restrict $(cat ~/.console-n2/id_ed25519.pub)" | sudo tee /var/lib/console-ssh/.ssh/authorized_keys
sudo chown console-ssh:console-ssh /var/lib/console-ssh/.ssh/authorized_keys
sudo chmod 600 /var/lib/console-ssh/.ssh/authorized_keys

# operação predefinida + sudo limitado + AllowUsers
sudo install -m 755 -o root -g root deploy/console-hostname /usr/local/sbin/console-hostname
sudo install -m 440 -o root -g root deploy/sudoers-console-ssh /etc/sudoers.d/console-ssh
sudo visudo -cf /etc/sudoers.d/console-ssh
sudo install -m 644 deploy/50-console-n2.conf /etc/ssh/sshd_config.d/50-console-n2.conf
sudo sshd -t && sudo systemctl reload ssh

# identidade do servidor (conferir se as duas impressões digitais são iguais)
ssh-keyscan -t ed25519 192.168.100.10 2>/dev/null > ~/.console-n2/known_hosts
ssh-keygen -lf ~/.console-n2/known_hosts
sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

As contas de correio permitidas a cada usuário são cadastradas em `/admin/` → **Contas de correio**.

### 4. Executar (Debian, `vboxuser`, `.venv` ativo)

```bash
python manage.py runserver 0.0.0.0:8000
```

Acesso pelo Ubuntu: `http://192.168.100.10:8000/`

---

### 5. Controle de serviços (Debian, `vboxuser`)

```bash
bash deploy/servicos/instalar.sh     # helper console-servico + sudoers limitado
```

### 6. DNS e DHCP (Debian, `vboxuser`)

```bash
sudo apt-get install -y bind9 && sudo usermod -aG bind vboxuser   # sair e entrar no SSH
bash deploy/dns/instalar.sh          # BIND, zona empresa.test, registros iniciais
bash deploy/dhcp/instalar.sh         # Kea na enp0s8, reserva do Ubuntu, helper console-dhcp
```

No Ubuntu: Configurações → Rede → a conexão da rede interna → IPv4 **Automático (DHCP)**.

### 7. Servidor de tempo (Debian, `vboxuser`; depois Ubuntu)

```bash
bash deploy/ntp/instalar.sh          # chrony servindo 192.168.100.0/24 + DHCP anunciando o NTP
# no Ubuntu (o arquivo pode ser copiado ou os 3 comandos digitados):
sudo bash deploy/ntp/cliente-ubuntu.sh
```

### 7b. Serviço exclusivo iSCSI (Debian, `vboxuser`; depois Ubuntu)

```bash
bash deploy/iscsi/instalar.sh        # tgt, /srv/iscsi, helper console-iscsi, volume inicial "dados" (sem clientes)
# no Ubuntu:
sudo apt-get install -y open-iscsi && sudo cat /etc/iscsi/initiatorname.iscsi   # IQN a autorizar no painel
```

Depois: painel → iSCSI → Editar `dados` → colar o IQN → aplicar; no Ubuntu,
`sudo iscsiadm -m discovery -t sendtargets -p 192.168.100.10` e `--login` (comandos na própria página).
Experimento: `sudo bash deploy/iscsi/medir-cliente.sh` no Ubuntu com o volume montado em `/mnt/iscsi`.

### 8. Laboratório virtual (Fedora, seu usuário, sem sudo)

```bash
git clone https://github.com/ygorvenceslau/console-n2.git ~/console-n2-agente
bash ~/console-n2-agente/deploy/vdi/agente/instalar-agente.sh   # serviço systemd do usuário + token no .env do Debian
```

Imagem-base: clonar o Ubuntu como **BASE-LINUX-v1**, ligar com placa NAT e, dentro dela,
rodar `deploy/vdi/preparar-base.sh` (instala XFCE + xrdp, cria o usuário `aluno`, prepara a
identidade no primeiro boot e desliga). Depois, no Fedora, tirar o snapshot `v2` e no Debian:
`python manage.py lab_catalogo`. A senha do usuário `aluno` das instâncias é definida no script
(valor de laboratório, fictício).

### 9. Testes automatizados (Debian, `vboxuser`, `.venv` ativo)

```bash
python manage.py test painel
```

Cobrem autorização do controle de serviços (admin/operador/leitor, serviço crítico, lista
fechada, GET recusado), admissão do laboratório (repetição sem duplicar, cota, capacidade, dono),
leitura do `chronyc`, limites e cálculo do experimento NTP contra um servidor NTP local de teste. Usam *mocks*: **não substituem** a demonstração real.

---

## Serviço exclusivo — blocos via iSCSI (opção 18)

Registro completo, hipótese, resultados e comparação: [`docs/registro-servico-exclusivo.md`](docs/registro-servico-exclusivo.md).

| Cenário (fio, E/S direta, 10 s) | MB/s | IOPS | Latência média |
|---|--:|--:|--:|
| 4 KiB, fila 1 (escrita / leitura) | 37,2 / 37,7 | 9 088 / 9 212 | 0,105 ms |
| 1 MiB, fila 1 (escrita / leitura) | 138,7 / 916,0 | 132 / 874 | 7,5 / 1,1 ms |
| 4 KiB, fila 16 (escrita / leitura) | 80,7 / 78,8 | 19 708 / 19 238 | 0,80 ms |

Blocos de 1 MiB: 3,7× (escrita) e 24× (leitura) a vazão de 4 KiB; fila 16 dobra a vazão em 4 KiB e
multiplica a latência por 8. Acesso negado sem autorização, concedido pelo painel e revogado/restaurado
por versão, com os dados preservados (evidências 60–65).

## Serviço de apoio — servidor de tempo (chrony)

> Implementado inicialmente como exclusivo; a opção 6 já tinha dono na turma, então passou a serviço de
> apoio. Mantido porque o agente do laboratório recusa pedidos com relógio mais de 60 s fora e as VMs
> atrasam minutos por hora ([ADR 0004](docs/adr/0004-servico-exclusivo-chrony.md)).

**Utilidade empresarial:** relógios sincronizados são pré-requisito para logs comparáveis entre
máquinas (investigação de incidentes, auditoria), validade de certificados e tickets, e
agendamentos. Uma fonte interna evita que cada máquina dependa da internet e mantém a rede
coerente mesmo se o link cair.

**Como funciona:** o Debian sincroniza com o NTP.br pela NAT e serve a hora **só** na interface
interna (`bindaddress 192.168.100.10`, `allow 192.168.100.0/24`). Sem fonte externa, continua
servindo como **estrato 10** (`local stratum 10 orphan`). O DHCP anuncia o servidor (opção 42)
e o Ubuntu usa apenas o Debian como fonte.

**Experimento (08/12/2026):** consultas NTP reais em paralelo do console para o servidor:

| Consultas × concorrência | Perdas | p50 | p95 | Vazão |
|---|:-:|:-:|:-:|:-:|
| 200 × 10 | 0 | 0,036 ms | 0,41 ms | 30 949 consultas/s |
| 2000 × 50 | 0 | 0,069 ms | 1,14 ms | 32 052 consultas/s |

Com 10× mais consultas e 5× mais concorrência não houve perdas; o p95 subiu de 0,4 para 1,1 ms
e a vazão ficou estável — o servidor não saturou. O cliente Ubuntu ficou com desvio de
**22 µs** em relação ao Debian (estrato 3). *Limitação:* o teste parte do próprio Debian, então
mede o servidor, não a rede.

---

## Acompanhamento: decisões documentadas

| Item | Decisão |
|---|---|
| Intervalo de atualização | **5 s** por *polling* (`/api/metricas/`); logs sob demanda |
| Dados desatualizados | aviso após **15 s** (3 intervalos) sem coleta bem-sucedida, mantendo o horário da última coleta |
| Falha de comunicação | serviços passam a **"Desconhecido"** (não "parado") |
| CPU | `psutil.cpu_percent(interval=0.5)`: % médio de uso de todos os núcleos numa janela de 0,5 s |
| Memória | usada = total − **disponível** (também exibe o disponível) |
| Disco | sistemas de arquivos de `/` e `/srv/portal/arquivos` |
| Latência HTTP | medida **no backend (Debian)**; a comparação com o cliente usa `curl` no Ubuntu |
| Histórico | gráficos e operações recentes ficam na sessão; alterações, recusas e logins ficam na **auditoria persistente** (banco) |

---

---

## Segurança

- A aplicação **não roda como root**, e o backend não tem sudo irrestrito.
- O SSH usa a conta técnica `console-ssh`: **só chave**, chave com `restrict`, aceita apenas a partir de `192.168.100.10` e com sudo liberado **somente** para `/usr/local/sbin/console-hostname`, que valida o nome.
- A **identidade do servidor** é verificada pelo `known_hosts` (`RejectPolicy`).
- `AllowUsers` restringe o SSH a `vboxuser`, `administrador` e `console-ssh@192.168.100.10`.
- A **chave privada** fica em `~/.console-n2/`, fora do repositório e do navegador.
- Senhas e segredos ficam no `.env` (permissão 600, ignorado pelo Git). As senhas de usuários do console usam o hash padrão do Django (PBKDF2).
- Nenhuma entrada do usuário vai para o shell: as integrações usam bibliotecas de protocolo, comandos com lista fixa de argumentos e `shlex.quote`.
- Validação de nomes de arquivo, extensões (`.pdf .txt .png .jpg .jpeg`), tamanho (10 MB), destinatários (`@empresa.test`), assunto e hostname.
- CSRF em todos os formulários, escape de HTML nos templates e no JavaScript, e timeouts em todas as conexões.
- O backend acessa o correio por SMTP/IMAP, sem leitura dos Maildirs; o Apache só lê os arquivos publicados.
- Logs lidos apenas pelos grupos de leitura `adm` e `systemd-journal`.
- Os protocolos legados da N1 continuam sem TLS e **restritos à rede interna isolada**.
- **Login:** 5 falhas seguidas (mesmo usuário e IP) bloqueiam novas tentativas por 5 min, com auditoria. **Sessão:** cookie HttpOnly/SameSite=Lax, expira com 30 min sem uso e, de forma absoluta, 8 h após o login; o logout invalida a sessão.
- **Controle do próprio SSH:** o console **não depende do SSH** para operar os serviços — ele roda no Debian e chama o helper local `console-servico` (sudo limitado). Por isso o administrador pode **parar e iniciar o SSH pelo painel** sem perder o controle; enquanto o SSH está parado, a página Acesso SSH mostra o serviço indisponível. Contingência documentada: console da VM no VirtualBox (`sudo systemctl start ssh`).
- **iSCSI:** um cliente por volume — dois iniciadores montando o mesmo sistema de arquivos sem coordenação corromperiam os dados (item 18).

---
- Elevação de privilégio só por scripts fixos em `/usr/local/sbin` (`console-hostname`, `console-dhcp`, `console-iscsi`, `console-servico`, `console-ntp`), cada um com lista fechada de ações e uma linha própria no `sudoers` (`NOPASSWD` apenas para aquele caminho).
- O agente do host só aceita requisições assinadas com o segredo do `.env` (nunca enviado ao navegador) e só opera VMs `LAB-*`.

---

## Versão

| Item | Valor |
|---|---|
| Repositório | https://github.com/ygorvenceslau/console-n2 |
| Tag de avaliação | `entrega-final-n2-r2` (as tags `entrega-final-n2` e `-r1` são entregas anteriores, mantidas sem alteração) |
| Commit | ver `git rev-list -n1 entrega-final-n2-r2` (informado também na entrega) |

**Atualizar no Debian:** `git pull` → `pip install -r requirements.txt` → `python manage.py migrate` → reiniciar o console.
**Backup:** copiar `db.sqlite3` e `.env` antes de atualizar.
**Voltar a uma versão anterior:** `git checkout <tag>` e restaurar a cópia do `db.sqlite3` daquela versão (as migrações 0003–0006 só **acrescentam** tabelas; a versão da Parte 1 funciona com o banco novo, mas o banco antigo não tem as tabelas novas).

---

## Limitações

- **HTTPS no console** não foi implementado: o console roda com `runserver` em HTTP, restrito à rede interna e à NAT local do host.
- **Formulários de configuração** dos serviços da N1 (Apache, vsftpd, Postfix, Dovecot) não foram feitos; o console os opera (estado, iniciar/parar/reiniciar, testes, logs), mas não edita seus arquivos.
- **Testes automatizados** (20) cobrem controle de serviços, admissão do laboratório, iSCSI, NTP, limite de login, expiração de sessão e auditoria; DNS, DHCP e o provisionamento real foram validados por testes de integração com evidências.
- O laboratório depende do host físico ligado com o agente; com 15 GB de RAM, a capacidade foi limitada a 2 instâncias.
- O experimento NTP mede o servidor a partir dele mesmo (sem carga de rede real).
- **iSCSI sem CHAP**: o acesso depende do IQN declarado pelo cliente e da rede de origem; o `tgt` escuta em todas as interfaces (a NAT não recebe conexões de fora). Mudança na lista de um volume com sessão aberta vale para o próximo login.
- O backend fala com o agente do laboratório pela **NAT do VirtualBox** (`10.0.2.2`), não por uma rede host-only dedicada como sugere o item 8.3.1.
- A auditoria de consultas registra as páginas abertas; a métrica automática de 5 em 5 s não é registrada, para não inundar a trilha. Exportações não existem no console.
- O limite de login fica em memória do processo (cache local do Django): reiniciar o console zera os contadores.
- **Cookie `Secure`** depende de HTTPS (ver primeira limitação).
- O laboratório foi medido com os perfis **Leve** e **Padrão** (ambos prontos em ~15 s), uma instância por vez; não foi medida carga simultânea de várias sessões.

---

## Documentação

| Documento | Conteúdo (seção do enunciado) |
|---|---|
| [`docs/01-visao-requisitos.md`](docs/01-visao-requisitos.md) | problema, atores, escopo, requisitos com prioridade e situação, casos de uso, rastreabilidade (9.1) |
| [`docs/02-infraestrutura.md`](docs/02-infraestrutura.md) | VMs, endereçamento, portas, topologia, dependências, mudanças desde a N1, migração para DHCP e reversão, recriação (9.2) |
| [`docs/03-arquitetura-dados.md`](docs/03-arquitetura-dados.md) | componentes, implantação, fronteiras de confiança, modelo de dados, retenção, contrato das rotas e do agente, permissões, auditoria, segredos, recuperação (9.3) |
| [`docs/adr/`](docs/adr/) | 5 decisões arquiteturais (9.3) |
| [`docs/registro-servico-exclusivo.md`](docs/registro-servico-exclusivo.md) | registro do incremento 4 (iSCSI), hipótese, experimento e comparação (8.4, 8.5, 14.3) |
| [`docs/04-implementacao.md`](docs/04-implementacao.md) | código, arquivos instalados, usuários técnicos, unidades, parâmetros, laboratório (catálogo, cotas, estados, identidade, recuperação) (9.4) |
| [`docs/05-testes-operacao.md`](docs/05-testes-operacao.md) | plano e resultados dos testes, implantação de clone limpo, versão/backup/retorno, manual operacional (9.5) |
| [`docs/roteiro-apresentacao.md`](docs/roteiro-apresentacao.md) | roteiro de 10 minutos (13) |

## Evidências

- Parte 1: [`docs/ficha-verificacao.md`](docs/ficha-verificacao.md) (prints 01–16).
- Projeto final: [`docs/ficha-projeto-final.md`](docs/ficha-projeto-final.md) (prints 20+).
- Roteiro da apresentação: [`docs/roteiro-apresentacao.md`](docs/roteiro-apresentacao.md).
- Mockup navegável da Parte 1: [`docs/mockup.html`](docs/mockup.html) (baixar e abrir no navegador).

---

## Contribuições

- **Ygor Venceslau** — responsável pelo projeto: escolhas e registro do serviço exclusivo, preparação e operação das VMs (Debian, Ubuntu, imagem-base, host Fedora), instalação e execução de todos os testes, evidências e apresentação.
- Desenvolvimento com apoio de assistente de IA (Claude, Anthropic), conforme orientação da disciplina: os commits com coautoria registram essa participação (`Co-Authored-By`).

# 3. Arquitetura, dados e decisões (seção 9.3)

## 3.1 Componentes

```mermaid
flowchart LR
  subgraph NAV["Navegador (Ubuntu ou host)"]
    T["Telas HTML + Bootstrap<br/>confirmações, atualização automática"]
  end
  subgraph CON["Console N2 — Django, processo do vboxuser"]
    direction TB
    MW["Sessão · CSRF · login_required"]
    VW["Views<br/>views.py · views_dns · views_dhcp · views_iscsi · views_lab · views_ntp"]
    PM["permissoes.py<br/>perfil_requerido"]
    DOM["Domínio<br/>dns_servico · dhcp_servico · lab_servico"]
    AUD["auditoria.py"]
    INT["Integrações<br/>dns · dhcp · iscsi · vdi · controle · ntp<br/>metricas · ftp · correio · ssh · logs"]
    ORM[("SQLite")]
  end
  subgraph DEB["Debian (fora do processo)"]
    HLP["/usr/local/sbin/*<br/>via sudo -n"]
    SRV["BIND · Kea · tgt · chrony · systemd<br/>Apache · vsftpd · Postfix · Dovecot · sshd"]
  end
  subgraph HST["Host Fedora"]
    AGT["agente_vdi.py"]
    VBX["VirtualBox"]
  end
  T -- "HTTP :8000" --> MW --> VW
  VW --> PM
  VW --> DOM --> INT
  VW --> AUD --> ORM
  DOM --> ORM
  INT --> HLP --> SRV
  INT -- "rndc · dig · protocolos" --> SRV
  INT -- "HTTP + HMAC" --> AGT --> VBX
```

**Fronteiras de confiança**

| Fronteira | Controle |
|---|---|
| Navegador → console | sessão Django (30 min sem uso, 8 h absolutas, expira ao fechar; HttpOnly, SameSite=Lax), CSRF em todo POST, perfil verificado no backend, 5 falhas de login bloqueiam por 5 min |
| Console → privilégio no Debian | só `sudo -n` para 4 scripts fixos; argumentos validados por `case`; sem shell |
| Console → agente do host | HMAC-SHA256 (método, caminho, instante, corpo), janela de 60 s, origem `127.0.0.1`, corpo ≤ 10 kB |
| Agente → VirtualBox | só nomes `^LAB-[a-z0-9-]+$`; base, Debian1 e UbuntuClient protegidas; uma escrita por vez |
| Rede interna ↔ NAT | BIND, Kea e chrony escutam só no `192.168.100.10`/`enp0s8` |

## 3.2 Implantação

```mermaid
flowchart TB
  subgraph F["Fedora 44 — usuário do Ygor"]
    S1["systemd --user: agente-vdi.service<br/>~/console-n2-agente/deploy/vdi/agente/agente_vdi.py<br/>~/.config/console-n2/agente.env (600)"]
  end
  subgraph D["Debian1 — vboxuser"]
    S2["~/console-n2 (git, tag entrega-final-n2-r2)<br/>.venv · .env (600) · db.sqlite3<br/>python manage.py runserver 0.0.0.0:8000"]
    S3["root: /usr/local/sbin/console-{hostname,dhcp,iscsi,servico,ntp}<br/>/etc/sudoers.d/console-*"]
    S4["bind9 · kea-dhcp4-server · tgt · chrony · apache2 · vsftpd · postfix · dovecot · ssh"]
  end
  subgraph B["BASE-LINUX-v1 @ v2 → LAB-*"]
    S5["xrdp · XFCE · lab-primeiro-boot.service"]
  end
  S2 --> S3 --> S4
  S2 -- "10.0.2.2:8765" --> S1
  S1 --> B
```

## 3.3 Modelo de dados

```mermaid
erDiagram
  USER ||--o{ AUDITORIA : "gera (SET_NULL)"
  USER ||--o{ LABINSTANCIA : "é dono (PROTECT)"
  USER ||--o{ CONTACORREIO : "autorizado a ler"
  LABIMAGEM ||--o{ LABINSTANCIA : "origem (PROTECT)"
  LABPERFIL ||--o{ LABINSTANCIA : "recursos (PROTECT)"
  AUDITORIA {
    datetime instante
    string username
    string perfil
    string recurso
    string acao
    string resultado
    string correlacao
    text detalhe
    ip origem_ip
  }
  DNSREGISTRO {
    string nome
    string tipo
    string valor
    int prioridade
    int ttl
    bool gerar_ptr
  }
  DNSVERSAO {
    bigint serial UK
    string autor
    string motivo
    json registros
  }
  DHCPCONFIG {
    ip pool_inicio
    ip pool_fim
    int lease_s
  }
  DHCPRESERVA {
    string mac UK
    ip ip UK
    string hostname
  }
  DHCPVERSAO {
    json config
    json reservas
    string motivo
  }
  LABINSTANCIA {
    string operacao UK
    string nome UK
    string estado
    string uuid
    string mac
    ip ip
    int cpus
    int memoria_mb
  }
  LABPERFIL {
    string nome UK
    int cpus
    int memoria_mb
  }
  LABIMAGEM {
    string nome UK
    string snapshot
  }
  ISCSIVOLUME {
    string nome UK
    int tamanho_mb
    json clientes
    string descricao
  }
  ISCSIVERSAO {
    json volumes
    string motivo
    string autor
  }
  NTPTESTE {
    int consultas
    int concorrencia
    int perdidas
    float p95_ms
    float vazao_qps
  }
```

`DnsVersao` e `DhcpVersao` guardam **instantâneos** (JSON) em vez de chaves para os registros,
para que uma versão continue restaurável mesmo depois que os registros mudarem.

**Três tipos de dado — não confundir:**

| Tipo | Onde vive | Quem é a fonte |
|---|---|---|
| Dados da aplicação (usuários, intenção de DNS/DHCP, instâncias, auditoria, testes NTP) | `db.sqlite3` | o console |
| Configuração dos servidores (`db.empresa.test`, `kea-dhcp4.conf`, `chrony` conf) | `/var/lib/bind/console/`, `/etc/kea/`, `/etc/chrony/conf.d/` | **gerada** pelo console a partir do banco (DNS/DHCP) ou instalada pelo `deploy/` (chrony) |
| Estado operacional (concessões DHCP, estado das VMs, fontes do chrony) | `/var/lib/kea/kea-leases4.csv`, VirtualBox, `chronyd` | o próprio serviço; o console **lê**, não copia |

**Migrações:** `0001` (contas de correio) · `0002` (hostname) · `0003` (DNS + auditoria) ·
`0004` (DHCP) · `0005` (laboratório) · `0006` (NTP) · `0007` (iSCSI). Todas só **criam** tabelas: não há
alteração destrutiva de colunas, o que permite voltar o código a uma versão anterior mantendo o banco.

**Retenção:**

| Dado | Retenção |
|---|---|
| Auditoria | permanente (sem tela de exclusão; o `/admin/` é somente leitura). Limpeza só manual pelo administrador do sistema |
| Versões DNS/DHCP | permanentes; a tela mostra as 10 últimas |
| Instâncias excluídas | registro mantido com estado `excluída` (histórico e auditoria) |
| Testes NTP | permanentes; a tela mostra os 10 últimos |
| Operações recentes / gráficos | só na sessão |

## 3.4 Contrato das interfaces

### Rotas do console (todas exigem sessão; POST exige CSRF)

| Método e rota | Perfis | Parâmetros | Resposta / erros |
|---|---|---|---|
| `GET /servicos/` | todos | — | 200 HTML |
| `POST /servicos/<unidade>/<acao>/` | admin; operador só `reiniciar` não crítico | `acao` ∈ iniciar, parar, reiniciar; `unidade` ∈ lista fechada | 302 + resultado; 403 sem permissão; 404 fora da lista; 405 em GET |
| `GET /dns/` · `POST /dns/salvar/` · `POST /dns/<id>/remover/` · `POST /dns/versao/<id>/restaurar/` | leitura todos; escrita admin | nome, tipo, valor, prioridade, ttl, gerar_ptr | 302 sucesso; 400 com mensagem em entrada inválida; 403 |
| `GET /dhcp/` · `POST /dhcp/reserva/salvar/` · `POST /dhcp/reserva/<id>/remover/` · `POST /dhcp/config/` · `POST /dhcp/versao/<id>/restaurar/` | leitura todos; escrita admin | mac, ip, hostname / pool_inicio, pool_fim, lease_s | idem |
| `GET /laboratorio/` · `POST /laboratorio/solicitar/` | leitura todos; solicitar admin e operador | imagem, perfil, `operacao` (UUID gerado na página) | 302; recusa com motivo (cota, capacidade, perfil) |
| `POST /laboratorio/<id>/<acao>/` | dono ou admin | `acao` ∈ desligar, iniciar, excluir, limpar, forcar | 302; recusa se o estado não permite; 403 a outro usuário |
| `POST /laboratorio/reconciliar/` | admin | — | 302 + relatório |
| `GET /auditoria/` | admin (global) e operador (só os próprios eventos); leitor 403 | recurso, resultado, tipo (alterações/consultas), usuário (admin), correlação, p (página) | 200 HTML, 50 eventos por página |
| `GET /iscsi/` · `POST /iscsi/salvar/` · `POST /iscsi/<id>/remover/` · `POST /iscsi/versao/<id>/restaurar/` | leitura todos; escrita admin | nome, tamanho_mb (64–2048, só na criação), clientes (IQN, um por linha, até 8), descricao | 302 sucesso; 400 com mensagem e configuração mantida; 403 |
| `GET /ntp/` · `POST /ntp/teste/` | leitura todos; teste admin e operador | consultas ≤ 2000, concorrência ≤ 50, observação | 302; recusa acima dos limites |
| `GET /api/metricas/` | todos | — | 200 JSON (CPU, memória, disco, serviços); usado a cada 5 s |

**Repetição de solicitações:** o pedido de instância carrega um UUID de operação; repetir o mesmo
POST devolve a instância já criada (`admitir` retorna `nova=False`) e o agente também não clona
se a VM com aquele nome já existir. Ações sobre serviços têm uma **trava por unidade**: um segundo
pedido enquanto o primeiro roda é recusado ("já existe uma operação em andamento").

**Timeout:** toda chamada externa tem limite (helpers 10–60 s, agente 5–330 s). Em timeout o
console **não** diz "falhou": diz que o resultado é desconhecido e manda conferir o estado
(serviços, DHCP) ou marca a instância para reconciliação.

### API do agente do host (`http://127.0.0.1:8765`, chamada pelo Debian em `10.0.2.2:8765`)

Cabeçalhos obrigatórios: `X-Instante` (epoch em segundos) e `X-Assinatura` =
`HMAC_SHA256(token, "MÉTODO\nCAMINHO\nINSTANTE\n" + corpo)` em hexadecimal.

| Método e caminho | Corpo | Resposta | Erros |
|---|---|---|---|
| `GET /saude` | — | `{ok, virtualbox}` | 401 assinatura/instante, 403 origem |
| `GET /inventario` | — | `{vms_ativas, instancias:[{nome, uuid, estado, mac, cpus, memoria_mb}]}` | idem |
| `POST /instancias` | `{nome, cpus, memoria_mb, dono, op_id}` | dados da VM criada; `repetido: true` se já existia | 400 perfil fora de 1–4 vCPU / 1–8 GB ou nome inválido; 409 base ausente; 500 falha do VBoxManage |
| `GET /instancias/<nome>` | — | dados da VM | 404 |
| `POST /instancias/<nome>/<acao>` | `{}` | dados da VM | `acao` ∈ iniciar, desligar (ACPI), forcar (poweroff); 404; 400 ação desconhecida |
| `DELETE /instancias/<nome>` | — | `{excluida: true}` (idempotente: `ja_ausente` se não existir) | 500 falha ao remover |

## 3.5 Matriz de permissões

| Recurso / ação | Administrador | Operador | Leitor |
|---|:-:|:-:|:-:|
| Consultar todas as páginas e logs | ✔ | ✔ | ✔ |
| FTP: enviar · E-mail: enviar/responder | ✔ | ✔ | ✖ |
| SSH: alterar/restaurar hostname | ✔ | ✖ | ✖ |
| Serviços: iniciar e parar | ✔ | ✖ | ✖ |
| Serviços: reiniciar não crítico (apache2, vsftpd, postfix, dovecot, tgt, chrony) | ✔ | ✔ | ✖ |
| iSCSI: volumes, clientes e restauração | ✔ | ✖ | ✖ |
| Serviços: reiniciar crítico (ssh, named, kea-dhcp4-server) | ✔ | ✖ | ✖ |
| DNS e DHCP: alterar e restaurar | ✔ | ✖ | ✖ |
| Laboratório: solicitar | ✔ (cota 2) | ✔ (cota 1) | ✖ |
| Laboratório: operar instância | todas | só as próprias | ✖ |
| Laboratório: reconciliar | ✔ | ✖ | ✖ |
| NTP: experimento | ✔ | ✔ | ✖ |
| Auditoria no painel | ✔ global | ✔ próprias ações | ✖ |
| `/admin/` (usuários e permissões) | ✔ | ✖ | ✖ |

## 3.6 Desenho da auditoria

- **O que registra:** login, logout, falha de login e bloqueio por excesso de tentativas; **consultas** (cada página aberta por GET, pelo `SegurancaMiddleware`, exceto a métrica automática de 5 s e arquivos estáticos); toda alteração (DNS, DHCP, serviços, laboratório, hostname, NTP) e **toda recusa** (sem permissão, validação, cota).
- **Campos:** instante, usuário e perfil no momento, IP de origem, recurso, ação, resultado (`sucesso`, `falha`, `recusado`, `desconhecido`, `parcial`), detalhe e **correlação** (UUID que liga os eventos de uma mesma operação, como solicitar → disponível de uma instância).
- **Sem segredos:** o detalhe passa por mascaramento: valores após `senha`, `pass`/`password`, `pwd`, `secret`, `token` ou `key` (com `=` ou `:`) viram `***`; corpo de e-mail e conteúdo de arquivo nunca são registrados.
- **Integridade:** o painel só cria registros; o `/admin/` da auditoria não permite adicionar, editar nem excluir. Quem administra o sistema operacional ainda pode alterar o banco — limitação aceita.
- **Consulta:** página **Auditoria** do painel (admin vê tudo, operador só as próprias ações, leitor 403; filtros e paginação) e `/admin/painel/auditoria/` com filtros por recurso, resultado e perfil e busca por usuário, ação, correlação e detalhe.

## 3.7 Armazenamento de segredos

| Segredo | Onde | Proteção |
|---|---|---|
| `DJANGO_SECRET_KEY`, senhas FTP/IMAP de teste, `CONSOLE_VDI_TOKEN` | `~/console-n2/.env` no Debian | permissão 600, no `.gitignore`; `.env.example` só com valores fictícios |
| Token do agente | `~/.config/console-n2/agente.env` no host | 600; copiado ao Debian por SSH sem aparecer na tela |
| Chave SSH da conta técnica | `~/.console-n2/id_ed25519` no Debian | 600, fora do repositório; chave com `restrict` no servidor |
| Senhas dos usuários do console | banco | hash PBKDF2 do Django |
| Senha do usuário `aluno` das instâncias | `deploy/vdi/preparar-base.sh` | valor de laboratório, só vale dentro da rede interna isolada |

## 3.8 Recuperação

| Falha | Recuperação |
|---|---|
| Zona DNS inválida | não é aplicada (`named-checkzone`); a anterior continua |
| Configuração DHCP inválida ou Kea não volta | `console-dhcp` restaura o `kea-dhcp4.conf` anterior e reinicia |
| Alteração indesejada de DNS/DHCP | restaurar uma versão do histórico |
| Agente/backend reiniciado no meio de uma tarefa | **Reconciliar**: compara banco e inventário, corrige estados e libera reservas |
| Instância presa desligando | ação **Forçar** (poweroff) |
| Hostname alterado | **Restaurar** (o original fica no banco) |
| SSH parado (por engano ou teste) | o painel **não depende do SSH**: Serviços → Iniciar SSH (helper local). Contingência: console da VM no VirtualBox |
| Banco perdido | restaurar a cópia de `db.sqlite3`; a configuração dos servidores continua válida e pode ser regenerada |

## 3.9 Decisões arquiteturais

| ADR | Assunto |
|---|---|
| [0001](adr/0001-comunicacao-remota.md) | Comunicação remota: scripts fixos com sudo limitado e agente HTTP autenticado no host |
| [0002](adr/0002-dns-dhcp.md) | DNS e DHCP: banco como fonte da verdade, geração completa e validação antes da troca |
| [0003](adr/0003-provisionamento-vms.md) | Provisionamento: clone ligado de snapshot, acesso RDP, admissão com cota e capacidade |
| [0004](adr/0004-servico-exclusivo-chrony.md) | chrony: de exclusivo a serviço de apoio |
| [0005](adr/0005-servico-exclusivo-iscsi.md) | Serviço exclusivo: blocos via iSCSI (tgt) |

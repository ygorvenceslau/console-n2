---
title: "Console N2 — Documentação completa do projeto"
lang: pt-BR
---

```{=html}
<section class="capa">
<p class="instituicao">Instituto Federal do Ceará · Redes de Computadores II · Prof. Matias Romário</p>
<h1 class="titulo">Console N2</h1>
<p class="subtitulo">Documentação completa do projeto: evolução, implementação, testes e evidências</p>
<table class="ficha">
<tr><th>Aluno</th><td>Ygor Venceslau</td></tr>
<tr><th>Avaliação</th><td>N2 — Projeto final (partes 1 e 2)</td></tr>
<tr><th>Repositório</th><td>github.com/ygorvenceslau/console-n2</td></tr>
<tr><th>Versão entregue</th><td>tag <code>entrega-final-n2-r2</code> · commit <code>2dba04f</code></td></tr>
<tr><th>Serviço exclusivo</th><td>Opção 18 — Blocos via iSCSI (tgt)</td></tr>
<tr><th>Data</th><td>16/12/2026</td></tr>
</table>
</section>
```

# 1. O projeto em uma página

O **Console N2** é um painel web que administra, de um só lugar, os serviços de rede de um servidor Debian. Pelo navegador, e de acordo com o perfil do usuário, ele consulta o estado e as métricas do servidor, opera os serviços (site, arquivos, e-mail, acesso remoto, nomes, endereços, discos de rede e hora), cria desktops virtuais sob demanda e registra tudo numa auditoria.

**Problema.** Numa pequena empresa, ou num laboratório como o do Campus Acopiara, cada serviço exige entrar por SSH, editar arquivos à mão e lembrar comandos diferentes. Isso gera três problemas: um erro de digitação derruba o serviço; ninguém sabe quem fez o quê; e entregar desktops de laboratório para cada aluno é trabalho manual que pode esgotar a memória do servidor.

**Solução.** Um console único que:

- não roda como root: o que é privilegiado passa por cinco scripts fixos, cada um com uma linha própria de `sudo`;
- **valida antes de aplicar** (`named-checkzone`, `kea-dhcp4 -t`, filtro de linhas no iSCSI) e, se a aplicação falhar, **volta a configuração anterior** sozinho;
- guarda **versões** de DNS, DHCP e iSCSI, restauráveis pelo painel;
- confere a permissão de cada perfil **no servidor**, em toda rota (HTTP 403 quando não pode);
- registra em **auditoria** quem fez, quando, de onde, o quê e com qual resultado.

**Aplicação proposta no Campus Acopiara.** Um servidor potente no campus fornece CPU, memória e disco sob demanda; estações leves acessam pela rede desktops padronizados, criados na hora e descartados ao fim da aula. O protótipo foi construído e validado num notebook com VirtualBox, que faz o papel desse servidor.

| Parte | O que entrou |
|---|---|
| N1 | Debian servidor e Ubuntu cliente; Apache, vsftpd, Postfix + Dovecot e OpenSSH configurados e testados no terminal |
| N2 — Parte 1 | Console web em Django: login com 3 perfis, métricas a cada 5 s, teste HTTP, FTP com SHA-256, e-mail SMTP/IMAP, SSH com hostname reversível, logs |
| N2 — Projeto final | Incremento 1: DNS (BIND 9) · Incremento 2: DHCP (Kea) · Incremento 3: laboratório virtual (VirtualBox + xrdp) · Incremento 4 (exclusivo): blocos via iSCSI (tgt) · Também: controle de serviços, auditoria persistente, segurança de login e chrony como serviço de apoio |

# 2. Evolução do projeto

O projeto foi construído em etapas pequenas, cada uma registrada como um commit no GitHub (45 commits). A tabela resume a linha do tempo real, tirada do histórico do repositório.

| Data | Etapa | O que foi feito |
|---|---|---|
| N1 | Base | Debian 13 (`192.168.100.10`) e Ubuntu (`192.168.100.20`) na rede interna `lab1`; Apache, vsftpd, Postfix, Dovecot e OpenSSH configurados à mão |
| 07/11 | Parte 1 · etapas 1–3 | Estrutura do projeto Django; login e perfis; coleta de métricas e API `/api/metricas/`; visão geral com cartões e gráficos |
| 07/11 | Parte 1 · etapas 4–6 | FTP (listar, enviar, baixar, integridade SHA-256); e-mail (SMTP e IMAP, Enviados); SSH com conta técnica, `known_hosts` e hostname reversível |
| 08/11 | Parte 1 · etapa 7 e entrega | Logs com filtros e mascaramento; página Serviços com teste HTTP; README, ficha de verificação e mockup |
| 06/12 | Projeto final · DNS | DNS interno gerenciado (BIND 9) e auditoria persistente |
| 07/12 | Projeto final · DHCP | DHCP gerenciado (Kea): concessões, reservas, parâmetros e restauração; ajuste para o AppArmor do Kea |
| 07/12 | Projeto final · laboratório | Imagem-base (xrdp, XFCE, identidade no primeiro boot); agente autenticado no host; admissão com cota e capacidade; reconciliação |
| 08/12 | Projeto final · serviços | Controle de serviços pelo painel (iniciar, parar, reiniciar); servidor de tempo (chrony) |
| 11/12 | Documentação | Documentação de engenharia (seção 9 do enunciado), ADRs, testes automatizados; evidências 40–46 e 48 |
| 12/12 | Testes e incremento 4 | Evidências 47–59; o incremento 4 passa a ser o **iSCSI** (opção 18) e o chrony vira serviço de apoio; experimento com `fio` |
| 13/12 | Fechamento | Evidências 60–70; limite de login, sessão absoluta, página de auditoria, paginação de logs, fila do Postfix; tag `entrega-final-n2-r2` |

**Por que o serviço exclusivo mudou.** O incremento 4 foi implementado primeiro como sincronização de tempo (opção 6, chrony). Ao conferir a lista da turma, a opção 6 já pertencia a outro aluno. Ela foi substituída pela opção 18 (blocos via iSCSI), que estava livre e usa só as duas VMs existentes. O chrony continuou instalado como **serviço de apoio**, porque o agente do laboratório recusa pedidos com relógio mais de 60 s fora e as VMs atrasam vários minutos por hora.

# 3. Ambiente e rede

## 3.1 Máquinas

| Máquina | Papel | Sistema | vCPU | RAM | Placas de rede |
|---|---|---|:-:|:-:|---|
| Host (notebook, i5-12450HX) | Hipervisor e agente do laboratório | Fedora 44 + VirtualBox 7.2.22 | 12 | 15 GB | — |
| Debian1 | Servidor: console e todos os serviços | Debian 13.6 | 1 | 2 GB | NAT (`enp0s3`, `10.0.2.15`) e `lab1` (`enp0s8`, `192.168.100.10`) |
| UbuntuClient | Cliente da rede | Ubuntu 26.04 | 1 | 6 GB | `lab1` (`enp0s3`, `.20` por reserva DHCP) e NAT só para internet |
| BASE-LINUX-v1 | Imagem-base do laboratório (sempre desligada) | Ubuntu 26.04 + XFCE + xrdp | 1 | 2 GB | `lab1` |
| LAB-* | Desktops criados sob demanda | Clone ligado da base | 1–2 | 2–3 GB | `lab1`, MAC novo |

![Figura 1 — Inventário do host: CPU, memória, versão do VirtualBox e recursos de cada VM (evidência 59)](evidencias/59-host-inventario.png){.media}

## 3.2 Topologia e endereçamento

```{=html}
<figure class="diagrama">
<svg viewBox="0 0 900 700" xmlns="http://www.w3.org/2000/svg" font-family="Inter, Arial, sans-serif">
<rect x="0" y="110" width="900" height="590" rx="18" fill="#FBFCFA" stroke="#9DB3A5" stroke-width="2" stroke-dasharray="10 8"/>
<text x="24" y="680" font-size="20" fill="#5A6B60">Host Fedora 44 · i5-12450HX · 15 GB · VirtualBox 7.2</text>
<rect x="300" y="10" width="300" height="70" rx="12" fill="#12261B"/>
<text x="450" y="54" font-size="22" fill="#F5F7F3" text-anchor="middle">Internet · NTP.br · apt</text>
<line x1="450" y1="80" x2="450" y2="170" stroke="#12261B" stroke-width="4"/>
<rect x="20" y="170" width="270" height="80" rx="12" fill="#FFFFFF" stroke="#2F7D4F" stroke-width="3"/>
<text x="155" y="203" font-size="22" font-weight="700" fill="#12261B" text-anchor="middle">Navegador</text>
<text x="155" y="233" font-size="20" fill="#3E4A43" text-anchor="middle" font-family="monospace">127.0.0.1:8000</text>
<rect x="315" y="170" width="270" height="80" rx="12" fill="#FFF4DC" stroke="#C98A1B" stroke-width="3"/>
<text x="450" y="203" font-size="22" font-weight="700" fill="#12261B" text-anchor="middle">NAT VirtualBox</text>
<text x="450" y="233" font-size="20" fill="#3E4A43" text-anchor="middle" font-family="monospace">10.0.2.0/24</text>
<rect x="610" y="170" width="270" height="80" rx="12" fill="#FFFFFF" stroke="#2F7D4F" stroke-width="3"/>
<text x="745" y="203" font-size="22" font-weight="700" fill="#12261B" text-anchor="middle">Agente do lab</text>
<text x="745" y="233" font-size="20" fill="#3E4A43" text-anchor="middle" font-family="monospace">:8765 · HMAC</text>
<line x1="290" y1="210" x2="315" y2="210" stroke="#12261B" stroke-width="4"/>
<line x1="585" y1="210" x2="610" y2="210" stroke="#12261B" stroke-width="4"/>
<line x1="450" y1="250" x2="450" y2="300" stroke="#12261B" stroke-width="4"/>
<text x="462" y="282" font-size="20" fill="#3E4A43" font-family="monospace">enp0s3 10.0.2.15</text>
<rect x="230" y="300" width="440" height="140" rx="14" fill="#E3F1E8" stroke="#2F7D4F" stroke-width="3"/>
<text x="450" y="336" font-size="24" font-weight="700" fill="#12261B" text-anchor="middle">Debian1 · servidor</text>
<text x="450" y="368" font-size="20" fill="#12261B" text-anchor="middle" font-family="monospace">enp0s8 192.168.100.10 (fixo)</text>
<text x="450" y="398" font-size="20" fill="#3E4A43" text-anchor="middle">console :8000 · DNS :53 · DHCP :67</text>
<text x="450" y="426" font-size="20" fill="#3E4A43" text-anchor="middle">iSCSI :3260 · NTP :123 · SSH :22</text>
<line x1="745" y1="250" x2="700" y2="555" stroke="#C98A1B" stroke-width="3" stroke-dasharray="8 6"/>
<text x="742" y="372" font-size="20" fill="#8A5A0B">VBoxManage</text>
<text x="742" y="398" font-size="20" fill="#8A5A0B">clona/liga</text>
<line x1="450" y1="440" x2="450" y2="500" stroke="#2F7D4F" stroke-width="4"/>
<line x1="30" y1="500" x2="870" y2="500" stroke="#2F7D4F" stroke-width="8" stroke-linecap="round"/>
<text x="470" y="488" font-size="20" font-weight="700" fill="#2F7D4F" font-family="monospace">lab1 · 192.168.100.0/24</text>
<line x1="230" y1="500" x2="230" y2="555" stroke="#2F7D4F" stroke-width="4"/>
<line x1="660" y1="500" x2="660" y2="555" stroke="#2F7D4F" stroke-width="4"/>
<rect x="40" y="555" width="380" height="95" rx="12" fill="#FFFFFF" stroke="#2F7D4F" stroke-width="3"/>
<text x="230" y="590" font-size="22" font-weight="700" fill="#12261B" text-anchor="middle">UbuntuClient · .20</text>
<text x="230" y="624" font-size="20" fill="#3E4A43" text-anchor="middle">reserva DHCP · disco iSCSI sdb</text>
<rect x="500" y="555" width="380" height="95" rx="12" fill="#FFFFFF" stroke="#2F7D4F" stroke-width="3"/>
<text x="690" y="590" font-size="22" font-weight="700" fill="#12261B" text-anchor="middle">VMs LAB-* · .100–.150</text>
<text x="690" y="624" font-size="20" fill="#3E4A43" text-anchor="middle">IP por DHCP · xrdp :3389</text>
<line x1="420" y1="602" x2="500" y2="602" stroke="#12261B" stroke-width="4"/>
<text x="460" y="590" font-size="18" font-weight="700" fill="#12261B" text-anchor="middle">RDP</text>
</svg>
<figcaption>Figura 2 — Topologia: a rede interna <code>lab1</code> liga servidor, cliente e desktops; a NAT dá internet ao Debian e é o caminho do navegador e do agente.</figcaption>
</figure>
```

São duas redes do VirtualBox:

- **`lab1` — `192.168.100.0/24`**, a rede interna do laboratório. Não tem gateway, porque o Debian não roteia; por isso o DHCP não entrega a opção de roteador.
- **NAT — `10.0.2.0/24`**, por onde o Debian baixa pacotes e sincroniza a hora com o NTP.br. Pelo redirecionamento de portas da NAT, o navegador do notebook chega ao console (`127.0.0.1:8000` → `8000`) e ao SSH (`127.0.0.1:2222` → `22`). De dentro do Debian, o notebook é visto como `10.0.2.2`; é assim que o console chega ao agente do laboratório.

| Endereço | Quem | Como é atribuído |
|---|---|---|
| `192.168.100.10` | Debian (`enp0s8`) | Fixo |
| `192.168.100.20` | UbuntuClient | Reserva DHCP pelo MAC `08:00:27:8a:d9:12` |
| `192.168.100.50–.99` | Livres para endereços fixos futuros | — |
| `192.168.100.100–.150` | Desktops do laboratório e clientes novos | Faixa dinâmica do Kea |
| `10.0.2.15` / `10.0.2.2` | Debian na NAT / o notebook visto do Debian | NAT do VirtualBox |

## 3.3 Portas e protocolos

| Serviço | Porta | Regra de acesso |
|---|---|---|
| Console (Django) | 8000/tcp | Ubuntu pela rede interna; notebook pelo redirecionamento da NAT |
| DNS (BIND 9) | 53/udp e tcp | Escuta só em `127.0.0.1` e `192.168.100.10`; consultas e recursão só para a rede interna |
| DHCP (Kea) | 67 e 68/udp | Só na placa da rede interna (`enp0s8`), nunca na NAT |
| iSCSI (tgt) | 3260/tcp | Por volume: origem em `192.168.100.0/24` **e** IQN autorizado |
| RDP (xrdp) | 3389/tcp | Nos desktops do laboratório, acessados pelo Ubuntu |
| NTP (chrony) | 123/udp | `allow 192.168.100.0/24` |
| HTTP (Apache) | 80/tcp | Rede interna |
| FTP (vsftpd) | 21/tcp + passivas | Backend do console |
| SMTP / IMAP | 25/tcp, 143/tcp | Backend do console |
| SSH | 22/tcp | `AllowUsers` restrito; conta técnica `console-ssh` só por chave |
| Agente do laboratório | 8765/tcp | Escuta só no `127.0.0.1` do notebook; o Debian chega por `10.0.2.2`, com assinatura HMAC |

# 4. Arquitetura e tecnologias

| Camada | Tecnologias | Papel |
|---|---|---|
| Console | Python 3.13, Django 6.1, SQLite, Bootstrap 5.3, Chart.js 4.4 | Telas, perfis, validação, versões, auditoria |
| Serviços (Debian) | BIND 9, Kea DHCPv4, tgt, Apache, vsftpd, Postfix, Dovecot, OpenSSH, chrony | Os serviços de rede administrados |
| Virtualização (notebook) | VirtualBox 7.2, clones ligados, xrdp + XFCE | Desktops do laboratório |
| Agente (notebook) | Python, biblioteca padrão, HMAC-SHA256 | Recebe pedidos assinados e executa `VBoxManage` só em VMs `LAB-*` |
| Privilégio (Debian) | `sudo` com 5 scripts fixos em `/usr/local/sbin` | `console-servico`, `console-dhcp`, `console-iscsi`, `console-ntp`, `console-hostname` |

**Caminho de um pedido.** Navegador → Django (sessão, perfil, CSRF, validação) → `sudo -n /usr/local/sbin/console-* <ação>` com lista de argumentos, sem shell → serviço. Para o laboratório: Django → agente no notebook (`10.0.2.2:8765`, assinatura HMAC do método, caminho, instante e corpo, janela de 60 s) → `VBoxManage`.

**Decisões principais** (registradas como ADRs no repositório):

1. **ADR 0001 — Sem root.** Scripts fixos com lista fechada de ações e uma linha de sudoers cada; agente HTTP autenticado no notebook, em vez de abrir SSH do Debian para o host.
2. **ADR 0002 — Banco como fonte da verdade.** O console guarda registros e reservas, gera a configuração inteira, valida, troca e recarrega; cada aplicação vira uma versão.
3. **ADR 0003 — Clones ligados.** Desktop pronto em cerca de 15 s, ocupando só as diferenças em disco; acesso por RDP.
4. **ADR 0004 — chrony** (substituída como incremento 4; mantido como apoio).
5. **ADR 0005 — iSCSI com tgt.** Configuração em texto, no mesmo modelo de DNS e DHCP.

**Perfis.**

| Ação | Administrador | Operador | Leitor |
|---|:-:|:-:|:-:|
| Consultar páginas | ✔ | ✔ | ✔ |
| Enviar arquivo e e-mail | ✔ | ✔ | ✖ |
| Alterar hostname, DNS, DHCP e iSCSI | ✔ | ✖ | ✖ |
| Iniciar e parar serviços | ✔ | ✖ | ✖ |
| Reiniciar serviço não crítico | ✔ | ✔ | ✖ |
| Reiniciar SSH, BIND ou Kea (críticos) | ✔ | ✖ | ✖ |
| Desktops do laboratório | ✔ (cota 2) | ✔ (cota 1, só os próprios) | ✖ |
| Auditoria | ✔ (tudo) | ✔ (próprias ações) | ✖ |

# 5. Implementação, etapa por etapa

Cada etapa abaixo diz o que foi feito, como foi implementado e mostra a evidência do teste real. Os números das evidências são os mesmos dos arquivos em `docs/evidencias/` no repositório.

## 5.1 Parte 1 — Sessão, métricas e estado dos serviços

O login usa a autenticação do Django com três grupos (administrador, operador, leitor). A visão geral lê CPU, memória, disco e uptime reais com `psutil` e o estado dos serviços com `systemctl show` e teste de porta, atualizando a cada 5 s pela API `/api/metricas/`. Se a comunicação cai, o painel avisa, mantém o horário da última coleta e mostra os serviços como **desconhecidos**, e não como parados.

![Figura 3 — Login com senha errada: mensagem de credencial inválida, sem entrar (evidência 01)](evidencias/01-login-erro.png)

![Figura 4 — Visão geral com métricas reais e gráfico atualizado a cada 5 s (evidência 02)](evidencias/02-visao-geral.png)

![Figura 5 — Perda de comunicação: aviso e horário da última coleta mantido (evidência 03)](evidencias/03-perda-de-comunicacao.png)

![Figura 6 — Durante a falha os serviços aparecem como "desconhecido" (evidência 03b)](evidencias/03b-servicos-desconhecidos.png)

![Figura 7 — Reconexão automática ao estado real (evidência 03c)](evidencias/03c-reconexao.png)

## 5.2 Parte 1 — HTTP

A página Serviços faz um teste HTTP a partir do Debian e mostra código, duração e instante. O mesmo site foi testado no Ubuntu com `curl`: mesmo código (200); a duração difere porque cada um mede do seu lado.

![Figura 8 — Teste HTTP pelo console: HTTP 200 em 6,5 ms (evidência 04)](evidencias/04-servicos-http.png)

![Figura 9 — O mesmo teste no cliente Ubuntu com curl (evidência 05)](evidencias/05-http-curl-ubuntu.png)

## 5.3 Parte 1 — FTP e publicação

O backend envia o arquivo ao vsftpd com `ftplib`, mostra o progresso e compara o SHA-256 do arquivo enviado, do recuperado por FTP e do publicado por HTTP. O arquivo aparece no site sem cópia manual.

![Figura 10 — Envio por FTP com as três somas SHA-256 iguais (evidência 06)](evidencias/06-ftp-envio-hashes.png)

![Figura 11 — Arquivo publicado no site (evidência 07)](evidencias/07-ftp-publicacao.png){.media}

## 5.4 Parte 1 — E-mail

O console envia por SMTP (Postfix), grava a cópia em Enviados e lê por IMAP (Dovecot) com `smtplib` e `imaplib`. A mensagem foi lida na conta do destinatário, respondida, e continuou visível após nova sessão. No servidor, `journalctl` do Postfix e `doveadm search` confirmam a entrega.

![Figura 12 — Mensagem na pasta Enviados (evidência 08)](evidencias/08-email-enviado.png)

![Figura 13 — Resposta recebida (evidência 09)](evidencias/09-email-resposta.png)

![Figura 14 — Mensagens mantidas após nova sessão (evidência 09b)](evidencias/09b-email-nova-sessao.png)

![Figura 15 — Conferência no servidor: Postfix e Dovecot (evidência 10)](evidencias/10-email-servidor.png){.media}

## 5.5 Parte 1 — SSH com hostname reversível

O console conecta por SSH (`paramiko`) com a conta técnica `console-ssh`, que só entra por chave, confere a identidade do servidor pelo `known_hosts` e só pode rodar, via sudo, o script `console-hostname`. O nome é validado, o valor anterior é guardado e a restauração volta ao original.

![Figura 16 — Hostname alterado pelo console (evidência 11)](evidencias/11-ssh-alterado.png)

![Figura 17 — Hostname restaurado: localhost → servidor-n2-teste → localhost (evidência 12)](evidencias/12-ssh-restaurado.png)

## 5.6 Parte 1 — Logs, permissões e operações recentes

Os logs vêm do `journalctl` de cada serviço, com limite de linhas, filtro de texto, destaque de erros e mascaramento de credenciais. As permissões são conferidas no backend: o leitor não vê o formulário e, se chamar a rota direto, recebe 403.

![Figura 18 — Logs do SSH filtrados, com erros destacados (evidência 13)](evidencias/13-logs.png)

![Figura 19 — Leitor sem formulário de envio (evidência 14)](evidencias/14-leitor-sem-envio.png)

![Figura 20 — Leitor bloqueado pelo backend: 403 (evidência 15)](evidencias/15-leitor-403.png)

![Figura 21 — Operações recentes da sessão (evidência 16)](evidencias/16-operacoes.png)

## 5.7 Controle de serviços

O administrador inicia, para e reinicia os 8 serviços do Debian pelo painel; o operador só reinicia os não críticos (Apache, vsftpd, Postfix, Dovecot, tgt, chrony). O backend chama `sudo -n /usr/local/sbin/console-servico <ação> <serviço>`; o script só aceita ações e unidades de uma lista fixa. Cada operação tem trava por serviço e, depois, confere o estado real e a porta. Parar o SSH pelo painel não derruba o console, que roda no próprio Debian, e o SSH volta pelo mesmo painel.

![Figura 22 — Reiniciar Apache: confirmado no servidor, porta aberta (evidência 20)](evidencias/20-servicos-reiniciar-apache.png)

![Figura 23 — SSH parado e iniciado pelo painel; o console continua respondendo (evidência 66)](evidencias/66-ssh-parar-iniciar-pelo-painel.png){.alta}

## 5.8 Auditoria e segurança de acesso

Toda ação gera um registro persistente: usuário, instante, IP, ação, recurso, resultado (sucesso, falha, recusado) e um código de correlação. Senhas nunca aparecem. A página Auditoria mostra tudo ao administrador e só as próprias ações ao operador; o leitor recebe 403. Cinco senhas erradas seguidas para o mesmo usuário e IP bloqueiam o login por 5 minutos. A sessão expira com 30 minutos sem uso ou 8 horas no total.

![Figura 24 — Auditoria filtrada pelo administrador (evidência 55)](evidencias/55-auditoria.png)

![Figura 25 — Auditoria do operador1: só as próprias ações (evidência 67)](evidencias/67-auditoria-operador.png)

![Figura 26 — Login bloqueado após 5 tentativas erradas (evidência 68)](evidencias/68-login-bloqueado.png){.pequena}

## 5.9 Incremento 1 — DNS (BIND 9)

**O que faz.** O administrador cria, edita e remove registros A, CNAME, MX e TXT da zona `empresa.test`; o PTR da zona reversa `100.168.192.in-addr.arpa` é gerado para registros A. Cada aplicação vira uma versão restaurável.

**Como foi implementado.** O registro é validado e guardado no banco. O console gera as duas zonas inteiras com serial novo (formato `AAAAMMDDnn`), valida cada uma com `named-checkzone`, troca os arquivos em `/var/lib/bind/console/` e recarrega com `rndc reload`. Se a validação falhar, nada muda e a versão em uso é mantida. O BIND escuta só em `127.0.0.1` e `192.168.100.10`, e aceita consultas e recursão apenas da rede interna.

![Figura 27 — Registro demo criado e nova versão com serial (evidência 42)](evidencias/42-dns-criar.png)

![Figura 28 — No Ubuntu: demo por UDP e TCP, MX e PTR (evidência 43)](evidencias/43-dns-dig-ubuntu.png){.media}

![Figura 29 — Nome inexistente (NXDOMAIN) e valor inválido recusado (evidência 44)](evidencias/44-dns-negativo-invalido.png)

![Figura 30 — Versão anterior restaurada: serial novo e demo deixa de existir (evidência 45)](evidencias/45-dns-restaurar.png)

![Figura 31 — O site acessado por nome a partir do Ubuntu: HTTP 200 (evidência 41)](evidencias/41-base-http-ubuntu.png){.media}

## 5.10 Incremento 2 — DHCP (Kea DHCPv4)

**O que faz.** Mostra as concessões ativas, gerencia reservas (MAC → IP) e os parâmetros da faixa e da duração da concessão, com versões e restauração.

**Como foi implementado.** O console gera o `kea-dhcp4.conf` inteiro: faixa `192.168.100.100–.150`, concessão de 3600 s (renovação em 900 s e rebind em 1800 s), opções DNS `192.168.100.10`, domínio `empresa.test` e servidor de hora (opção 42). O script `console-dhcp` valida com `kea-dhcp4 -t` executado como `_kea` (o AppArmor do Kea tira o `dac_override` do root), troca o arquivo guardando o anterior e reinicia o Kea; se o Kea não voltar, restaura o anterior. A validação recusa faixa que inclua o servidor, MAC de grupo e IP já reservado. O Ubuntu passou de IP fixo para a **reserva** do mesmo `.20`, sem afetar a N1.

![Figura 32 — No Ubuntu: endereço .20, DNS, domínio e NTP vindos do DHCP (evidência 46)](evidencias/46-dhcp-cliente.png){.alta}

![Figura 33 — Painel DHCP: concessão do Ubuntu com selo de reserva (evidência 47)](evidencias/47-dhcp-painel.png)

![Figura 34 — tcpdump: renovação e NAK → Discover → Offer (evidência 48)](evidencias/48-dhcp-tcpdump.png){.media}

![Figura 35 — Reserva conflitante recusada e Kea ativo (evidência 49)](evidencias/49-dhcp-conflito.png)

## 5.11 Incremento 3 — Laboratório virtual

**O que faz.** O usuário escolhe imagem e perfil (Leve: 1 vCPU e 2 GB; Padrão: 2 vCPU e 3 GB) e recebe um desktop acessível por RDP. Pode desligar, ligar e excluir as próprias instâncias.

**Como foi implementado.**

1. **Admissão:** numa transação com trava, o console confere a cota do usuário (operador 1, administrador 2) e a capacidade do notebook (5120 MB, 3 vCPU, 2 instâncias). Cada pedido tem um UUID de operação; repetir o pedido não cria outra VM.
2. **Pedido ao agente:** o Debian chama o agente no notebook (`10.0.2.2:8765`) com assinatura HMAC-SHA256 do método, caminho, instante e corpo; pedidos com mais de 60 s são recusados.
3. **Clone ligado:** o agente cria a VM a partir do snapshot `v2` da `BASE-LINUX-v1`, com MAC novo, na rede `lab1`, e liga sem tela.
4. **Primeiro boot:** um serviço gera hostname `lab-<fim do MAC>`, novo `machine-id` e chaves novas de SSH e do xrdp, e pede DHCP com o nome novo.
5. **Pronta:** só fica "disponível" quando há concessão DHCP para aquele MAC **e** a porta 3389 responde.
6. **Reconciliação:** se o agente ou o console cair no meio, o botão Reconciliar compara o banco com o inventário real do VirtualBox e corrige os estados.

![Figura 36 — Imagem-base com snapshot v2 e checksums da cadeia de discos (evidência 70)](evidencias/70-base-checksum.png){.media}

![Figura 37 — Instância Leve disponível com IP, hostname e tempo (evidência 52)](evidencias/52-vdi-disponivel.png)

![Figura 38 — Sessão RDP: hostname lab-…, 1 vCPU, ~2 GB, xrdp ativo (evidência 53)](evidencias/53-vdi-rdp.png){.alta}

![Figura 39 — Perfil Padrão: 2 vCPU e 2,6 GiB; memória do host liberada ao excluir (evidência 69)](evidencias/69-vdi-perfil-padrao.png){.alta}

![Figura 40 — Cota atingida: pedido recusado e nenhuma VM nova no host (evidência 54)](evidencias/54-vdi-cota.png)

![Figura 41 — Agente parado: erro explícito; após religar, Reconciliar corrige o estado (evidência 56)](evidencias/56-vdi-reconciliar.png)

![Figura 42 — Operador vê só as próprias instâncias e não tem ações críticas (evidência 57)](evidencias/57-vdi-outro-usuario.png)

![Figura 43 — Após excluir, só a LAB-* sumiu; base e VMs intactas (evidência 58)](evidencias/58-vdi-exclusao.png)

## 5.12 Incremento 4 (exclusivo) — Blocos via iSCSI

**O que faz.** O Debian exporta volumes como discos de rede. O Ubuntu conecta e vê um disco local (`sdb`), onde cria o próprio sistema de arquivos. Pelo console, o administrador cria volumes, autoriza e revoga o cliente de cada volume, vê as sessões ativas e restaura versões.

**Para que serve.** Centraliza o armazenamento: o espaço é administrado no servidor e entregue só a quem foi autorizado; se a estação for trocada, os dados continuam no servidor. Serve para estações sem disco, VMs com disco separado e backups centralizados. No laboratório de Acopiara, um volume por aluno seria a forma de guardar os dados entre desktops descartáveis (evolução possível, não implementada).

**Conceitos.**

| Termo | Significado | No projeto |
|---|---|---|
| Alvo (target) | Lado servidor, que exporta discos | `tgtd` no Debian, um alvo por volume |
| Iniciador | Lado cliente | `open-iscsi` (`iscsiadm`) no Ubuntu |
| IQN | Nome único: `iqn.AAAA-MM.domínio-invertido:nome` | Alvo `iqn.2026-12.test.empresa:dados` |
| LUN | Disco dentro do alvo | LUN 1 = `/srv/iscsi/dados.img` (arquivo esparso) |
| Portal | IP e porta | `192.168.100.10:3260` |

**Como foi implementado — o caminho de uma alteração.**

1. A tela iSCSI aceita só o administrador; os outros perfis recebem 403, e a recusa é auditada.
2. Numa transação com trava, o console valida: nome de 2 a 31 caracteres, tamanho de 64 a 2048 MB, total até 4096 MB, até 6 volumes, IQN no formato certo e **no máximo 1 cliente por volume**.
3. O console gera a configuração inteira do tgt e grava um candidato em `/var/lib/console-iscsi/console-n2.conf`.
4. Chama `sudo -n /usr/local/sbin/console-iscsi aplicar`. O script confere **cada linha** contra um formato fixo (qualquer outra linha: recusa, nada muda); cria os arquivos de volume com `truncate`; guarda a configuração atual como `.anterior`; instala a nova em `/etc/tgt/conf.d/`; aplica com `tgt-admin --update ALL`; remove alvos que saíram e não têm sessão; e confere no `tgt-admin -s` que cada disco foi exportado. Qualquer falha devolve a configuração anterior.
5. Só se o servidor aceitou, o console grava a versão e atualiza o banco; senão a transação é desfeita. A ação vai para a auditoria.
6. A tela lê o `tgt-admin -s` para mostrar as sessões e listas reais, e avisa se diferem do que está salvo.

Configuração gerada para um volume com cliente:

```
# tamanho dados 512
<target iqn.2026-12.test.empresa:dados>
    backing-store /srv/iscsi/dados.img
    initiator-address 192.168.100.0/24
    initiator-name iqn.2004-10.com.ubuntu:01:b4cf392426e4
</target>
```

**Regras de segurança.** O acesso exige **duas condições**: origem na rede `192.168.100.0/24` e IQN na lista (sem a linha de endereço, o `tgt-admin` liberaria qualquer IP). Volume sem cliente aceita só `127.0.0.1`. Um cliente por volume, porque o ext4 não é um sistema de arquivos de cluster e dois clientes montando juntos corrompem os dados. Remover um volume não apaga o arquivo.

**Teste de ponta a ponta (T-EXT-01 e T-EXT-03).**

![Figura 44 — Antes de autorizar: o Ubuntu não encontra o alvo (evidência 60)](evidencias/60-iscsi-negado.png){.media}

![Figura 45 — IQN do Ubuntu autorizado no volume dados e sessão ativa do .20 (evidência 61)](evidencias/61-iscsi-autorizado-sessao.png)

![Figura 46 — No Ubuntu: disco sdb de 512 MB por iSCSI, formatado, montado e com prova.txt gravado (evidência 62)](evidencias/62-iscsi-disco-no-ubuntu.png){.media}

![Figura 47 — IQN revogado: o login passa a falhar (evidência 64)](evidencias/64-iscsi-revogado.png)

![Figura 48 — Versão restaurada: login volta e prova.txt está intacto (evidência 65)](evidencias/65-iscsi-restaurado.png)

**Experimento (T-EXT-02).** *Hipótese:* com um pedido por vez, blocos de 4 KiB rendem muito menos MB/s que blocos de 1 MiB, porque cada bloco paga a ida e volta pela rede; com 16 pedidos na fila, o 4 KiB recupera vazão, mas a latência sobe. *Método:* `fio` no Ubuntu, E/S direta (sem cache do cliente), arquivo de 128 MiB no volume montado, 10 s por cenário, em 12/12/2026.

| Cenário | MB/s | IOPS | Latência média | p95 |
|---|--:|--:|--:|--:|
| 4 KiB escrita, fila 1 | 37,2 | 9 088 | 0,105 ms | 0,126 ms |
| 4 KiB leitura, fila 1 | 37,7 | 9 212 | 0,105 ms | 0,117 ms |
| 1 MiB escrita, fila 1 | 138,7 | 132 | 7,507 ms | 9,765 ms |
| 1 MiB leitura, fila 1 | 916,0 | 874 | 1,110 ms | 1,810 ms |
| 4 KiB escrita, fila 16 | 80,7 | 19 708 | 0,802 ms | 1,286 ms |
| 4 KiB leitura, fila 16 | 78,8 | 19 238 | 0,804 ms | 1,745 ms |

![Figura 49 — Saída do experimento com fio (evidência 63)](evidencias/63-iscsi-experimento-fio.png){.media}

*Resultado:* hipótese confirmada. Com fila 1, blocos de 1 MiB deram 3,7× a vazão de escrita e 24× a de leitura. A fila 16 dobrou a vazão em 4 KiB (37 → 80 MB/s), mas a latência média subiu de 0,1 para 0,8 ms. O teto de cerca de 20 mil IOPS coincide com o Debian ter 1 vCPU. A leitura de 1 MiB foi muito mais rápida que a escrita porque saiu do cache de memória do Debian, enquanto a escrita direta espera a gravação no arquivo. *Limitações:* uma execução por cenário, rede virtual, e o arquivo do volume no mesmo disco do notebook que as VMs.

## 5.13 Serviço de apoio — Servidor de tempo (chrony)

O Debian sincroniza com o NTP.br (estrato 2) e serve a hora à rede interna; o Ubuntu e os desktops recebem o servidor de hora pelo DHCP. A página Tempo mostra estado, fontes e clientes, e tem um experimento de carga NTP. O ajuste `makestep 1 -1` corrige saltos grandes de relógio, que faziam o agente recusar pedidos.

![Figura 50 — chrony no Debian: referência NTP.br, estrato 2 (evidência 21)](evidencias/21-ntp-servidor.png)

![Figura 51 — Ubuntu sincronizado com o Debian (evidência 22)](evidencias/22-ntp-ubuntu-sincronizado.png){.media}

![Figura 52 — Cliente .20 atendido pelo servidor (evidência 23)](evidencias/23-ntp-clientes.png){.media}

![Figura 53 — Experimento NTP sem perdas (evidência 24)](evidencias/24-ntp-experimento.png){.media}

![Figura 54 — Reiniciar chrony pelo painel (evidência 50)](evidencias/50-ntp-reiniciar.png)

![Figura 55 — Falha controlada: chrony parado (50 perdas) e recuperação (0 perdas) (evidência 51)](evidencias/51-ntp-falha-recuperacao.png){.alta}

## 5.14 Implantação reproduzível

O projeto foi instalado a partir de um clone limpo do repositório no Debian: dependências, migrações, verificação do Django, testes automáticos e a página de login respondendo 200.

![Figura 56 — Implantação a partir de clone limpo (evidência 40)](evidencias/40-dep-clone-limpo.png){.media}

# 6. Testes

**Automáticos.** `python manage.py test painel` executa 20 testes, todos passando: controle de serviços por perfil, admissão do laboratório (repetição, cota, capacidade, dono), iSCSI (validação, filtro de linhas, leitura do `tgt-admin -s`, fluxo pelo painel), segurança (limite de login, sessão de 8 h, auditoria por perfil) e NTP.

**De aceitação, com os serviços reais.**

| Teste | O que verifica | Resultado | Evidências |
|---|---|---|---|
| T-BASE | Serviços da N1 ativos; site por nome no Ubuntu | 8 serviços ativos; HTTP 200 | 20, 41 |
| T-SRV | Reiniciar serviço pelo painel | Confirmado no servidor, porta aberta | 20 |
| T-DNS-01 | Criar registro e consultar no Ubuntu | `demo` → `.50` por UDP e TCP; MX e PTR corretos | 42, 43 |
| T-DNS-02 | Nome inexistente, valor inválido, restauração | NXDOMAIN; inválido recusado; versão restaurada | 44, 45 |
| T-DHCP-01 | Cliente recebe IP, DNS, domínio e NTP | `.20/24`, DNS `.10`, `empresa.test` | 46, 47 |
| T-DHCP-02 | Troca de mensagens e reserva conflitante | Renovação; NAK → Discover → Offer; conflito recusado | 48, 49 |
| T-EXT-01 | iSCSI negado → autorizado → disco em uso | "No portals found"; depois `sdb` 512M e `prova.txt` | 60, 61, 62 |
| T-EXT-02 | Experimento de desempenho | Hipótese confirmada | 63 |
| T-EXT-03 | Revogação e restauração | Login recusado; depois login ok e dados intactos | 64, 65 |
| T-APO-01/02 | chrony, falha controlada e recuperação | Estrato 2; 50 perdas parado, 0 depois | 21–24, 50, 51 |
| T-VDI-01 | Desktop Leve e Padrão por RDP | Pronto em 15 s; 1 e 2 vCPU | 52, 53, 69 |
| T-VDI-02 | Cota | "Cota atingida", nenhuma VM nova | 54 |
| T-VDI-03 | Agente parado e reconciliação | Erro explícito; estado corrigido | 56 |
| T-VDI-04 | Isolamento entre usuários e exclusão | Operador vê só as próprias; base intacta | 57, 58 |
| T-SEG | Permissões e limite de login | 403 no backend; bloqueio após 5 falhas | 15, 57, 68 |
| T-SSH | Parar e iniciar SSH pelo painel | Console continua; SSH volta | 66 |
| T-AUD | Trilha de auditoria | Eventos com correlação; operador vê só os seus | 55, 67 |
| T-DEP | Instalação em clone limpo | Testes OK, login HTTP 200 | 40 |

# 7. Problemas encontrados e como foram resolvidos

| Problema | Causa | Solução |
|---|---|---|
| Kea recusava validar a configuração candidata | O AppArmor do Kea retira o `dac_override` do root | Validar com `kea-dhcp4 -t` executado como `_kea`, no caminho permitido |
| `rndc` não encontrado pelo instalador | `/usr/sbin` fora do `PATH` | Chamar pelo caminho completo |
| Desktops com hostname `lab-000000` | O primeiro boot lia o MAC antes de a placa subir | Esperar a `enp0s3` antes de ler o MAC |
| Senha do usuário `aluno` recusada e difícil de digitar no RDP | Política de senha do Ubuntu 26.04 e layout de teclado | Senha de 9 caracteres sem caractere especial |
| Agente respondendo 401 "instante inválido" | Relógio do Debian 832 s atrasado; o agente aceita só 60 s | `makestep 1 -1` no chrony e consulta da fonte a cada minuto |
| `dd` com `iflag=direct` falhava no Ubuntu 26.04 | O `dd` do Ubuntu 26.04 (uutils) não aceita a opção | Experimento refeito com `fio` |
| `tgt-admin` liberava o alvo para qualquer endereço | Sem `initiator-address`, ele assume `ALL` | Gerar sempre a rede interna (ou `127.0.0.1` sem cliente) |
| Serviço exclusivo já escolhido por outro aluno | A opção 6 tinha dono na turma | Troca para a opção 18 (iSCSI); chrony mantido como apoio |

# 8. Limitações e próximos passos

- **Sem HTTPS** no console: o tráfego do navegador não é cifrado (aceitável na rede isolada do laboratório; seria o primeiro passo numa implantação real).
- **iSCSI sem CHAP:** o IQN é declarado pelo cliente; a restrição à rede interna reduz o risco.
- **Revogação do iSCSI vale no próximo login:** o tgt não derruba uma sessão já aberta.
- **Limite de login em cache local:** reiniciar o console zera os contadores.
- **Sem formulários para editar a configuração dos serviços da N1** (Apache, vsftpd, Postfix, Dovecot); o console opera e monitora esses serviços.
- **Desktops descartáveis e acesso só por cliente RDP** (sem acesso pelo navegador).
- **Capacidade limitada a 2 desktops** pelo notebook; num servidor do campus, os limites sobem pela configuração.

# 9. Conclusão

O Console N2 evoluiu de serviços configurados à mão na N1 para um console único, que opera, valida, versiona e audita os serviços de rede do servidor, entrega desktops sob demanda e, como serviço exclusivo, discos de rede por iSCSI controlados por cliente. Todos os testes do plano foram executados nos serviços reais, com 55 evidências, e a documentação técnica completa está no repositório, na versão `entrega-final-n2-r2`.

Os anexos a seguir reproduzem a documentação técnica do repositório: requisitos, infraestrutura, arquitetura, implementação, testes e operação, o registro do serviço exclusivo e as decisões arquiteturais.

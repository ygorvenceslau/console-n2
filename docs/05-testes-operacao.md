# 5. Testes, implantação e operação (seção 9.5)

## 5.1 Plano e resultados dos testes

Ambiente de todos os testes: host Fedora 44 + VirtualBox 7.2.22, Debian1 `192.168.100.10`,
UbuntuClient `192.168.100.20`, versão `entrega-final-n2-r2`. As evidências estão em
`docs/evidencias/` e descritas em [`ficha-projeto-final.md`](ficha-projeto-final.md).

### Testes automatizados

`python manage.py test painel` (Debian, `vboxuser`, `.venv` ativo) — **20 testes, todos passam**:

| Classe | O que verifica |
|---|---|
| `ControleServicosTest` | admin executa qualquer ação e gera auditoria; operador só reinicia não crítico (SSH e Parar → 403, auditados); leitor → 403 sem executar; serviço/ação fora da lista → 404; GET → 405 |
| `AdmissaoLabTest` | repetição do mesmo identificador de operação devolve a mesma instância e provisiona uma vez; cota do operador; capacidade do host; outro usuário não opera a instância |
| `IscsiTest` | validação de nome, tamanho, IQN, duplicados e limite total; a configuração gerada passa no mesmo filtro de linhas do helper (e uma linha maliciosa não); leitura da saída real do `tgt-admin -s`; fluxo pelo painel: operador 403, admin cria, valor inválido recusado (400), revoga, restaura, auditoria |
| `SegurancaTest` | 5 falhas bloqueiam o login mesmo com a senha certa (e auditam); sessão com mais de 8 h é encerrada; consultas auditadas; operador vê só as próprias ações; leitor 403 na auditoria |
| `NtpTest` (apoio) | leitura do CSV do `chronyc` (tracking, sources, clients); limites do experimento; cálculo de atraso/deslocamento contra um servidor NTP de teste local; leitor não executa o experimento, operador executa e gera `NtpTeste` + auditoria |

Usam *mocks* para isolar systemd, chrony e o agente; **não substituem** os testes de integração abaixo.

### Testes de aceitação (integração com os serviços reais)

| ID | Requisito | Preparação | Passos | Esperado | Obtido | Evid. |
|---|---|---|---|---|---|---|
| T-BASE | RF-BASE-01 | serviços da N1 ativos | Serviços: todos ativos; Ubuntu: `curl -s -o /dev/null -w '%{http_code}\n' http://site.empresa.test/`; FTP, e-mail e SSH pela ficha da Parte 1 | HTTP 200, portas abertas, fluxos da Parte 1 funcionando | 8 serviços ativos; `site.empresa.test` → `192.168.100.10`, HTTP 200 (11/12) | 20, 41 |
| T-SRV | RF-SRV-01/02 | admin logado | Serviços → Reiniciar Apache → confirmar | "Confirmado no servidor", estado e porta conferidos | `active (running) → active (running) em 0,1 s; porta aberta` (08/12) | 20 |
| T-DNS-01 | RF-DNS-01 | BIND ativo | DNS → criar `demo` A `192.168.100.50`; no Ubuntu `dig @192.168.100.10 demo.empresa.test A +noall +answer`, `dig +tcp …`, `dig … empresa.test MX`, `dig -x 192.168.100.10`; Auditoria | resposta com o valor novo por UDP e TCP; MX e PTR corretos; evento `dns` sucesso | `demo` → `.50` por UDP e TCP; MX `mail`; PTR `servidor`; serial 2026121100 (11/12) | 42, 43 |
| T-DNS-02 | RF-DNS-02 | registro `demo` criado | `dig @192.168.100.10 inexistente.empresa.test A` (sem `+short`); DNS → criar A com valor `999.1.1.1`; restaurar a versão anterior à criação do `demo`; `dig` de novo | `status: NXDOMAIN`; valor recusado com mensagem; após restaurar, `demo` some (NXDOMAIN) e o serial é novo | NXDOMAIN; `999.1.1.1` recusado ("versão em uso foi mantida"); restaurada a 2026120700 como serial 2026121101, `demo` → NXDOMAIN (11/12) | 44, 45 |
| T-DHCP-01 | RF-DHCP-01/03 | Kea ativo; Ubuntu em DHCP | Ubuntu: `ip -br addr`, `ip route`, `nmcli device show enp0s3`, `resolvectl status enp0s3`; painel DHCP | `192.168.100.20/24`, DNS `192.168.100.10`, domínio `empresa.test`; concessão do MAC `08:00:27:8a:d9:12` no painel | `.20/24`, DNS `.10`, `empresa.test`, `ntp_servers = 192.168.100.10`, servidor `192.168.100.10`; concessão com selo reserva (11–12/12) | 46, 47 |
| T-DHCP-02 | RF-DHCP-02 | — | Debian: `sudo tcpdump -ni enp0s8 -c 12 'udp port 67 or udp port 68'`; Ubuntu: `sudo nmcli con down <conexão>; sudo nmcli con up <conexão>`; painel: criar reserva com IP `192.168.100.20` para outro MAC | captura com Discover/Offer/Request/ACK; Ubuntu de volta em `.20`; reserva conflitante recusada; Kea segue ativo | renovação Request/Reply; Request → NACK → Discover → Offer; reserva conflitante recusada, Kea ativo (11–12/12) | 48, 49 |
| T-EXT-01 | RF-EXT-01/02/03 | `tgt` instalado, volume `dados` sem clientes; Ubuntu com `open-iscsi` | Ubuntu: `iscsiadm -m discovery …`; painel: autorizar o IQN; Ubuntu: discovery, `--login`, `lsblk`, `mkfs.ext4`, `mount`, gravar `prova.txt`; painel: sessões | antes: nada descoberto; depois: disco `sdb` 512M `iscsi`, arquivo gravado, sessão `192.168.100.20` no painel | "No portals found" antes; `sdb 512M iscsi VIRTUAL-DISK`; `prova.txt` gravado; sessão listada (12/12) | 60, 61, 62 |
| T-EXT-02 | RF-EXT-04 | volume montado em `/mnt/iscsi` | `sudo bash medir-cliente.sh` (fio, E/S direta, 6 cenários de 10 s) | hipótese: 1 MiB ≫ 4 KiB com fila 1; fila 16 aumenta a vazão em 4 KiB e a latência | 4K f1 37 MB/s · 1M f1 139/916 MB/s · 4K f16 80 MB/s, 0,8 ms (12/12) | 63 |
| T-EXT-03 | RF-EXT-02 | cliente conectado | Ubuntu: `umount` e `--logout`; painel: remover o IQN; Ubuntu: `--login`; painel: restaurar a versão com o IQN; Ubuntu: `--login`, `mount`, `cat prova.txt` | login negado após a revogação; após restaurar, login ok e dados intactos | "non-retryable iSCSI login failure"; depois "Login … successful" e `prova.txt` de 12/12 intacto (13/12) | 64, 65 |
| T-APO-01 | RF-APO-01 | chrony ativo nos dois | Tempo (NTP): estado, fontes, clientes; Ubuntu `chronyc -n sources` e `chronyc tracking`; Serviços → Reiniciar chrony; Auditoria | Debian estrato 2 com NTP.br; Ubuntu `^* 192.168.100.10`; cliente `.20` listado; reinício confirmado e auditado | reiniciar chrony confirmado em 0,1 s (12/12); estrato 2, Ubuntu `^*`, −22 µs (08/12) | 21, 22, 23, 50 |
| T-APO-02 | RF-APO-01 | chrony ativo | **falha controlada:** Serviços → Parar chrony; Tempo → teste 50×5 (diagnóstico: todas perdidas, resultado parcial); Serviços → Iniciar chrony; reteste 50×5; Ubuntu `chronyc -n sources` | com o serviço parado 50 perdas e evento "parcial"; após iniciar, 0 perdas e Ubuntu volta a `^*` | parado: 50 perdidas e "Cannot talk to daemon"; iniciado: 0 perdas, p95 0,149 ms; carga 2000×50 sem perdas (08 e 12/12) | 24, 51 |
| T-VDI-01 | RF-VDI-01/04 | agente ativo; capacidade livre | Laboratório → perfil Leve → Solicitar; acompanhar; `xfreerdp3 /v:IP /u:aluno /cert:ignore`; na sessão: `hostnamectl`, `nproc`, `free -h`, `ip -br address`, `systemctl is-active xrdp`, `ss -lnt` Repetir com o perfil **Padrão** e comparar. | instância própria (UUID, dono), 1 vCPU / ~2 GB, hostname `lab-…` diferente do cliente, xrdp ativo em 3389 | Leve: disponível em 15 s, `.100`, `lab-2dd1d6`, 1 vCPU, 1,6 GiB (12/12) · **Padrão**: disponível em 15 s, `lab-7b6f0e`, 2 vCPU, 2,6 GiB; memória livre do host 4005 → 5090 MB ao excluir (≈1,1 GB consumidos de 3 GB atribuídos) (13/12) | 52, 53, 69 |
| T-VDI-02 | RF-VDI-02/03 | admin com 2 instâncias (cota 2) | admin pede mais uma; Fedora `VBoxManage list vms` antes e depois | recusas "Cota atingida" / "Sem capacidade" sem VM nova no host (a repetição do mesmo pedido é coberta por `AdmissaoLabTest`) | "Cota atingida: seu perfil permite 2 instância(s)"; nenhuma VM nova no host (12/12) | 54 |
| T-VDI-03 | RF-VDI-06 | 1 instância disponível | Fedora: `systemctl --user stop agente-vdi`; no painel excluir a instância (falha com motivo, VM intacta); `systemctl --user start agente-vdi`; Reconciliar | erro explícito com o agente parado; após reconciliar, estado igual ao do VirtualBox, auditoria preservada | agente parado → "Connection refused", instância em falha sem tocar a VM; religado + Reconciliar → disponível (12/12) | 56 |
| T-VDI-04 | RF-VDI-05 | instância do admin | operador1 abre o Laboratório (só vê as próprias; a recusa direta é coberta por `AdmissaoLabTest`); admin exclui; Fedora `VBoxManage list vms` | recusa "Apenas o dono…" auditada; exclusão remove só a `LAB-*`; base, Debian1 e UbuntuClient continuam | operador vê só as próprias instâncias; exclusão removeu só a `LAB-*`, base e VMs intactas (12/12) | 57, 58 |
| T-SEG | RNF-SEG-02 | operador1 (leitor1 na Parte 1) | operador1 abre Serviços, DNS, SSH e Laboratório; testes automatizados de 403; Auditoria com `recusado` | backend recusa e registra sem expor segredos | operador sem Parar e sem Reiniciar nos críticos; DNS e hostname só consulta (12/12); leitor1 bloqueado após 5 falhas mesmo com a senha certa, com auditoria (13/12) | 15, 57, 68 |
| T-SSH | RF-SRV-03 | admin; sessões SSH já abertas (abas do Konsole) | Serviços → Parar SSH → Acesso SSH (indisponível) → Serviços → Iniciar SSH → Acesso SSH | painel continua respondendo com o SSH parado; SSH volta pelo próprio painel | "Parar ssh: active → inactive; porta fechada"; Acesso SSH "Não foi possível conectar"; "Iniciar ssh: inactive → active em 0,1 s; porta aberta"; Acesso SSH volta com identidade verificada; abas SSH abertas não caíram (13/12) | 66 |
| T-AUD | RF-AUD-01 | operações acima feitas | Sair, entrar de novo, abrir Auditoria, filtrar por `recusado` e buscar uma correlação | trilha consultável após nova sessão, com login/logout e resultados | 71 eventos; login/logout, sequência da instância com a mesma correlação; 3 recusas (12/12); página Auditoria do operador1 mostra só os próprios logins e consultas (13/12) | 55, 67 |
| T-DEP | RNF-OPE-01 | Debian com internet pela NAT | clone limpo em `/tmp` (5.2) até o teste de saúde | dependências, migrações e testes reproduzidos | clone limpo: `check` sem problemas, 13 testes OK, login HTTP 200 (11/12) | 40 |

Todos os testes foram executados em 08, 11 e 12/12/2026; cada resultado está no print indicado.

## 5.2 Implantação a partir de clone limpo (T-DEP)

No Debian, como `vboxuser`, **sem tocar na instalação em uso**:

```bash
cd /tmp && rm -rf limpo && git clone --branch entrega-final-n2-r2 https://github.com/ygorvenceslau/console-n2.git limpo
# (antes de a tag existir, usar --branch main)
cd limpo
python3 --version                                  # 3.13.x
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt                    # versões fixas
cp .env.example .env && chmod 600 .env             # valores fictícios bastam para o teste
python manage.py migrate                           # 0001–0006 num banco novo
python manage.py check
python manage.py test painel                       # 20 testes
python manage.py runserver 127.0.0.1:8001 &        # saúde: página de login responde
sleep 3; curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8001/login/    # 200
kill %1; cd /tmp && rm -rf limpo
```

**O que este teste valida:** dependências, migrações, configuração por `.env` e a aplicação
subindo. **O que continua manual:** instalação dos pacotes do sistema e dos helpers
(`deploy/*/instalar.sh`, com sudo), preparação da imagem-base e instalação do agente no host.

## 5.3 Versão, atualização, backup e retorno

- **Versão implantada:** `git describe --tags` e `git rev-parse HEAD` no Debian devem mostrar `entrega-final-n2-r2` e o hash informado na entrega.
- **Backup (antes de atualizar):** `cp db.sqlite3 ~/backup/db-$(date +%F).sqlite3 && cp .env ~/backup/` — e, para os servidores, as versões ficam no próprio banco (DNS/DHCP) e o Kea guarda `kea-dhcp4.conf.anterior`.
- **Atualizar:** `git fetch --tags && git checkout <nova-tag>` → `pip install -r requirements.txt` → `python manage.py migrate` → rodar os `instalar.sh` que mudaram → reiniciar o console → `python manage.py test painel`.
- **Retornar à versão anterior:** `git checkout <tag-anterior>`; como as migrações 0003–0006 só criam tabelas, o código anterior funciona com o banco atual. Para voltar também os dados, parar o console e restaurar o `db.sqlite3` do backup daquela versão. Depois do retorno, regenerar DNS e DHCP a partir do banco restaurado (`python manage.py dhcp_inicial`; DNS: restaurar a versão desejada no painel).

## 5.4 Manual operacional

### Iniciar e parar o ambiente

1. Host: ligar **Debian1** e **UbuntuClient** (o agente sobe com a sessão do usuário; conferir `systemctl --user is-active agente-vdi`).
2. Host: `ssh -p 2222 vboxuser@127.0.0.1` → `cd ~/console-n2 && . .venv/bin/activate && python manage.py runserver 0.0.0.0:8000`.
3. Navegador: `http://127.0.0.1:8000/` (host) ou `http://192.168.100.10:8000/` (Ubuntu).
4. Para desligar: excluir ou desligar as instâncias pelo painel, `Ctrl+C` no runserver, desligar Ubuntu e Debian por ACPI (sem salvar estado).

### Consultar logs

| Onde | Como |
|---|---|
| Console | Logs técnicos → serviço (Apache, vsftpd, Postfix, Dovecot, SSH, BIND, Kea, tgt, chrony), linhas, período, filtro |
| Debian | `sudo journalctl -u named|kea-dhcp4-server|chrony -n 50 --no-pager` |
| Agente | `journalctl --user -u agente-vdi -n 50` no host |
| Console (processo) | saída do `runserver` na aba 1 |

### Diagnosticar falhas

| Sintoma | Verificação | Correção |
|---|---|---|
| Página DNS com erro de `rndc` | `sudo named-checkconf`; `systemctl status named` | corrigir e restaurar a última versão no painel |
| Ubuntu sem IP | painel DHCP (concessões); `sudo kea-dhcp4 -t /etc/kea/kea-dhcp4.conf`; `ss -lunp | grep :67` | restaurar versão do DHCP; `nmcli con up` no Ubuntu |
| Instância parada em "iniciando" | painel DHCP mostra a concessão do MAC? `VBoxManage showvminfo LAB-…` | aguardar 300 s; depois Limpar e pedir de novo |
| Laboratório: "agente não respondeu" | host: `systemctl --user status agente-vdi`; Debian: `curl -s -o /dev/null -w '%{http_code}' http://10.0.2.2:8765/saude` (401 = vivo, sem assinatura) | `systemctl --user restart agente-vdi`; Reconciliar |
| Laboratório: "agente respondeu 401: instante inválido ou expirado" | Debian: `chronyc tracking` (linha *System time*) e `date` comparado com o host | relógio da VM atrasado mais de 60 s: `sudo chronyc makestep` (o `console-n2.conf` já tem `makestep 1 -1`); depois Reconciliar ou repetir a ação |
| iSCSI: cliente não descobre/entra | painel iSCSI (IQN na lista? volume exportado?); Ubuntu `sudo cat /etc/iscsi/initiatorname.iscsi`; Debian `sudo /usr/local/sbin/console-iscsi estado` | corrigir o IQN no painel; se o volume tiver sessão aberta, a lista muda só no próximo login |
| iSCSI: aviso "o tgt ainda usa outra lista" | sessão aberta no volume | cliente faz `umount` e `--logout`; depois reaplicar |
| Tempo: estrato 10 | Tempo (NTP) → fontes inutilizáveis | Debian sem internet; serviço continua; verificar a NAT |
| Ação de serviço "resultado desconhecido" | Serviços → Testar novamente | só repetir depois de conferir o estado |

### Restaurar configurações

- **DNS / DHCP:** página do serviço → Histórico de versões → Restaurar.
- **Kea à mão:** `sudo cp -a /etc/kea/kea-dhcp4.conf.anterior /etc/kea/kea-dhcp4.conf && sudo systemctl restart kea-dhcp4-server`.
- **Hostname:** Acesso SSH → Restaurar.
- **iSCSI:** página iSCSI → Versões → Restaurar; à mão: `sudo cp -a /etc/tgt/conf.d/console-n2.conf.anterior /etc/tgt/conf.d/console-n2.conf && sudo tgt-admin --update ALL`.
- **chrony:** `sudo install -m 644 deploy/ntp/console-n2.conf /etc/chrony/conf.d/ && sudo systemctl restart chrony`.

### Recuperar acesso

- **Console sem login:** `python manage.py changepassword admin` no Debian.
- **SSH parado:** Serviços → Iniciar SSH (o painel não usa o SSH para isso).
- **SSH perdido de vez (configuração quebrada):** abrir a janela do Debian1 no VirtualBox, entrar no console local, corrigir `/etc/ssh/sshd_config.d/50-console-n2.conf` e `sudo systemctl restart ssh` .
- **Token do agente vazado:** apagar `~/.config/console-n2/agente.env` e rodar `instalar-agente.sh` de novo (gera e copia um novo).

### Repetir os testes

`python manage.py test painel` e a tabela 5.1, na ordem: T-BASE, T-DNS, T-DHCP, T-EXT (iSCSI), T-APO (chrony), T-VDI, T-SEG, T-AUD.
Depois: remover o registro `demo` do DNS e excluir as instâncias de teste.

## 5.5 Evidência de reprodução

Procedimento 5.2 executado no Debian (evidência 40): clone limpo, instalação das dependências,
migrações num banco novo, `check`, os 13 testes e a página de login respondendo 200.
Continua manual: instalação dos pacotes e helpers com sudo, imagem-base e agente do host.

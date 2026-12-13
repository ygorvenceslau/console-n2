# Ficha de verificação — Projeto Final N2

IFCE · Redes de Computadores II · Prof. Matias · Aluno: Ygor Venceslau

- **Versão:** tag `entrega-final-n2-r2`
- **Ambiente:** host Fedora 44 + VirtualBox 7.2.22; Debian 13.6 `192.168.100.10`; Ubuntu 26.04 `192.168.100.20` (reserva DHCP); instâncias `LAB-*` na rede `lab1`
- **Funcionalidades anteriores:** ver [`ficha-verificacao.md`](ficha-verificacao.md) (Parte 1)

## Rastreabilidade

A tabela completa requisito → componente → teste → evidência → versão está em
[`01-visao-requisitos.md`](01-visao-requisitos.md#19-rastreabilidade) e o plano de testes com
preparação, passos e resultado esperado/obtido em [`05-testes-operacao.md`](05-testes-operacao.md#51-plano-e-resultados-dos-testes).

## Evidências

Todas: versão `entrega-final-n2-r2` (commit informado no README), host Fedora 44 + VirtualBox 7.2.22,
Debian1 `192.168.100.10`, UbuntuClient `192.168.100.20`. Nenhum print mostra senha.

| # | Teste | Ambiente | Ação | Resultado esperado | Arquivo |
|:-:|---|---|---|---|---|
| 20 | T-SRV / T-BASE | navegador do host, admin | Serviços → Reiniciar Apache | "Confirmado no servidor … porta aberta"; 8 serviços ativos | `20-servicos-reiniciar-apache.png` ✅ |
| 21 | T-APO-01 (chrony, apoio) | navegador, admin | Tempo (NTP) | chrony ativo, referência NTP.br, estrato 2 | `21-ntp-servidor.png` ✅ |
| 22 | T-APO-01 (chrony, apoio) | Ubuntu, terminal | `chronyc -n sources` | única fonte `^* 192.168.100.10` | `22-ntp-ubuntu-sincronizado.png` ✅ |
| 23 | T-APO-01 (chrony, apoio) | navegador | Tempo → Clientes | `192.168.100.20` listado, 0 descartadas | `23-ntp-clientes.png` ✅ |
| 24 | T-APO-02 (chrony, apoio) | navegador, admin | experimento 200×10 e 2000×50 | 0 perdas; p95 0,41 e 1,14 ms | `24-ntp-experimento.png` ✅ |
| 40 | T-DEP | Debian, `vboxuser` | clone limpo, `pip install`, `migrate`, `check`, `test`, `curl` login | 13 testes OK; HTTP 200 | `40-dep-clone-limpo.png` ✅ |
| 41 | T-BASE | Ubuntu | `curl` no site por nome | `200` | `41-base-http-ubuntu.png` ✅ |
| 42 | T-DNS-01 | navegador, admin | DNS → criar `demo` A `192.168.100.50` | registro na tabela, versão nova com serial | `42-dns-criar.png` ✅ |
| 43 | T-DNS-01 | Ubuntu | `dig` UDP, `+tcp`, MX e `-x` | `192.168.100.50`; MX `mail`; PTR `servidor` | `43-dns-dig-ubuntu.png` ✅ |
| 44 | T-DNS-02 | Ubuntu + navegador | `dig inexistente…`; criar A com `999.1.1.1` | `status: NXDOMAIN`; valor recusado com mensagem | `44-dns-negativo-invalido.png` ✅ |
| 45 | T-DNS-02 | navegador + Ubuntu | restaurar versão anterior; `dig demo…` | serial novo; `demo` responde NXDOMAIN | `45-dns-restaurar.png` ✅ |
| 46 | T-DHCP-01 | Ubuntu | `ip -br addr`, `ip route`, `nmcli device show enp0s3`, `resolvectl status enp0s3` | `.20/24`, DNS `.10`, domínio `empresa.test` | `46-dhcp-cliente.png` ✅ |
| 47 | T-DHCP-01 | navegador | DHCP → Concessões e Reservas | concessão ativa do MAC `08:00:27:8a:d9:12` com selo "reserva" | `47-dhcp-painel.png` ✅ |
| 48 | T-DHCP-02 | Debian + Ubuntu | `tcpdump` na `enp0s8` enquanto o Ubuntu reconecta | renovação (Request → resposta); depois de apagar a concessão no cliente: Request do endereço antigo → **NACK** do Kea → Discover → Offer do `.20` | `48-dhcp-tcpdump.png` ✅ |
| 49 | T-DHCP-02 | navegador | reserva de `192.168.100.20` para outro MAC | "já está reservado" e Kea ativo | `49-dhcp-conflito.png` ✅ |
| 50 | T-APO-01 (chrony, apoio) | navegador | Serviços → Reiniciar chrony | confirmado; evento na auditoria | `50-ntp-reiniciar.png` ✅ |
| 51 | T-APO-02 (chrony, apoio) | navegador + Ubuntu | Parar chrony → teste 50×5 → Iniciar → reteste | 50 perdas (parcial) e depois 0 perdas | `51-ntp-falha-recuperacao.png` ✅ |
| 52 | T-VDI-01 | navegador, admin | Laboratório → Leve → Solicitar | instância disponível com IP, hostname e tempo | `52-vdi-disponivel.png` ✅ |
| 53 | T-VDI-01 | sessão RDP | `hostnamectl`, `nproc`, `free -h`, `ip -br address`, `systemctl is-active xrdp`, `ss -lnt` | hostname `lab-…`, 1 vCPU, ~2 GB, xrdp ativo | `53-vdi-rdp.png` ✅ |
| 54 | T-VDI-02 | navegador (admin, cota 2/2) + host | pedir mais uma instância; `VBoxManage list vms` | "Cota atingida: seu perfil permite 2 instância(s)"; nenhuma VM nova no host | `54-vdi-cota.png` ✅ |
| 55 | T-AUD | navegador, admin | sair, entrar, Auditoria filtrada | eventos de login, sucesso e recusado | `55-auditoria.png` ✅ |
| 56 | T-VDI-03 | host + navegador | parar o agente → Excluir → religar → Reconciliar | aviso "Agente do host indisponível … Connection refused", instância em falha sem tocar a VM; após reconciliar volta a disponível | `56-vdi-reconciliar.png` ✅ |
| 57 | T-VDI-04 / T-SEG | navegador (operador1) | Serviços e Laboratório como operador | Reiniciar só nos não críticos, nenhum Parar; só "Minhas instâncias" (as do admin não aparecem). A recusa ao operar instância alheia é coberta por `AdmissaoLabTest` | `57-vdi-outro-usuario.png` ✅ |
| 58 | T-VDI-04 | host | `VBoxManage list vms` após excluir | base, Debian1, UbuntuClient intactos | `58-vdi-exclusao.png` ✅ |
| 59 | infraestrutura | host | `lscpu`, `free -h`, `VBoxManage --version`, `showvminfo` (CPU/RAM) | i5-12450HX, 12 CPUs, 15 GiB; VirtualBox 7.2.22; Debian1 1 vCPU/2048 MB; UbuntuClient 1 vCPU/6000 MB | `59-host-inventario.png` ✅ |
| 60 | T-EXT-01 | Ubuntu | `iscsiadm -m discovery` e `--login` antes de autorizar | "No portals found" / "No records found": acesso negado | `60-iscsi-negado.png` ✅ |
| 61 | T-EXT-01 | navegador, admin | iSCSI: volume `dados` com o IQN do Ubuntu; sessões | IQN autorizado, 1 sessão de `192.168.100.20`, versões | `61-iscsi-autorizado-sessao.png` ✅ |
| 62 | T-EXT-01 | Ubuntu | `lsblk`; `mkfs.ext4`, `mount`, gravar `prova.txt`, `df` | `sdb 512M iscsi VIRTUAL-DISK`; 488M montado em `/mnt/iscsi` | `62-iscsi-disco-no-ubuntu.png` ✅ |
| 63 | T-EXT-02 | Ubuntu | `sudo bash medir-cliente.sh` (fio) | 6 cenários: 4K f1 37 MB/s; 1M f1 139/916 MB/s; 4K f16 80 MB/s | `63-iscsi-experimento-fio.png` ✅ |
| 64 | T-EXT-03 | Ubuntu + navegador | `umount`/`--logout`; remover o IQN no painel; `--login` | versão "-iqn…" em uso; login "non-retryable iSCSI login failure" | `64-iscsi-revogado.png` ✅ |
| 65 | T-EXT-03 | navegador + Ubuntu | restaurar a versão "+iqn…"; `--login`, `mount`, `cat prova.txt` | versão restaurada em uso, IQN de volta; login ok; `prova.txt` de 12/12 intacto | `65-iscsi-restaurado.png` ✅ |
| 66 | T-SSH | navegador, admin | Serviços → Parar SSH → Acesso SSH → Serviços → Iniciar SSH → Acesso SSH | painel opera com o SSH parado, mostra a indisponibilidade e religa o SSH | `66-ssh-parar-iniciar-pelo-painel.png` ✅ |
| 67 | T-AUD | navegador, operador1 | Auditoria (minhas ações) | só eventos do operador1 (logins, logout, consultas) | `67-auditoria-operador.png` ✅ |
| 68 | T-SEG | navegador | 5 senhas erradas do leitor1 e a 6ª certa | "Muitas tentativas sem sucesso" | `68-login-bloqueado.png` ✅ |
| 69 | T-VDI-01 (perfil Padrão) | navegador + sessão RDP | solicitar Padrão; `hostnamectl`, `nproc`, `free -h`; excluir | pronta em 15 s, `lab-7b6f0e`, 2 vCPU, 2,6 GiB; host 4005 → 5090 MB livres após excluir | `69-vdi-perfil-padrao.png` ✅ |
| 70 | infraestrutura (base) | host | `showvminfo` (snapshot `v2`) e `sha256sum` da cadeia de discos | checksums registrados em 02-infraestrutura §2.9 | `70-base-checksum.png` ✅ |

Todas as evidências foram capturadas entre 08 e 13/12/2026. As evidências 21–24, 50 e 51 são do chrony, mantido como **serviço de apoio**; o serviço exclusivo (incremento 4) é o iSCSI (60–65, [registro](registro-servico-exclusivo.md)).

**Observações da sessão de 11/12:** o perfil de rede do Ubuntu mantém o nome antigo `lab1-fixo`, mas está em `ipv4.method auto` sem endereço nem DNS gravados — o `.20`, o DNS e o NTP vêm do DHCP (evidência 46). O Ubuntu tem uma segunda placa NAT (`enp0s8`, `10.0.3.15`) usada só para internet.

**Ocorrência durante os testes (12/12):** a primeira exclusão com o agente já religado foi recusada pelo
agente com `401: instante inválido ou expirado`. Diagnóstico: o relógio do Debian estava 832 s atrasado
(`chronyc tracking`: *831.8 seconds slow*), e o agente só aceita pedidos com até 60 s de diferença (proteção
contra reenvio). O chrony corrigia devagar (*slew*); foi incluído `makestep 1 -1` em `deploy/ntp/console-n2.conf`
para corrigir com salto. Depois de `chronyc makestep`, a exclusão funcionou (evidência 58) e nenhuma VM foi
afetada pela recusa (a instância ficou em `falha` até a nova tentativa).

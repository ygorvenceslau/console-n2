# Ficha de verificação — Projeto Final N2

IFCE · Redes de Computadores II · Prof. Matias · Aluno: Ygor Venceslau

- **Versão:** tag `entrega-final-n2`
- **Ambiente:** host Fedora 44 + VirtualBox 7.2.22; Debian 13.6 `192.168.100.10`; Ubuntu 26.04 `192.168.100.20` (reserva DHCP); instâncias `LAB-*` na rede `lab1`
- **Funcionalidades anteriores:** ver [`ficha-verificacao.md`](ficha-verificacao.md) (Parte 1)

## Rastreabilidade

A tabela completa requisito → componente → teste → evidência → versão está em
[`01-visao-requisitos.md`](01-visao-requisitos.md#19-rastreabilidade) e o plano de testes com
preparação, passos e resultado esperado/obtido em [`05-testes-operacao.md`](05-testes-operacao.md#51-plano-e-resultados-dos-testes).

## Evidências

Todas: versão `entrega-final-n2` (commit informado no README), host Fedora 44 + VirtualBox 7.2.22,
Debian1 `192.168.100.10`, UbuntuClient `192.168.100.20`. Nenhum print mostra senha.

| # | Teste | Ambiente | Ação | Resultado esperado | Arquivo |
|:-:|---|---|---|---|---|
| 20 | T-SRV / T-BASE | navegador do host, admin | Serviços → Reiniciar Apache | "Confirmado no servidor … porta aberta"; 8 serviços ativos | `20-servicos-reiniciar-apache.png` ✅ |
| 21 | T-EXT-01 | navegador, admin | Tempo (NTP) | chrony ativo, referência NTP.br, estrato 2 | `21-ntp-servidor.png` ✅ |
| 22 | T-EXT-01 | Ubuntu, terminal | `chronyc -n sources` | única fonte `^* 192.168.100.10` | `22-ntp-ubuntu-sincronizado.png` ✅ |
| 23 | T-EXT-01 | navegador | Tempo → Clientes | `192.168.100.20` listado, 0 descartadas | `23-ntp-clientes.png` ✅ |
| 24 | T-EXT-02 | navegador, admin | experimento 200×10 e 2000×50 | 0 perdas; p95 0,41 e 1,14 ms | `24-ntp-experimento.png` ✅ |
| 40 | T-DEP | Debian, `vboxuser` | clone limpo, `pip install`, `migrate`, `check`, `test`, `curl` login | 13 testes OK; HTTP 200 | `40-dep-clone-limpo.png` ✅ |
| 41 | T-BASE | Ubuntu | `curl` no site por nome | `200` | `41-base-http-ubuntu.png` ✅ |
| 42 | T-DNS-01 | navegador, admin | DNS → criar `demo` A `192.168.100.50` | registro na tabela, versão nova com serial | `42-dns-criar.png` ✅ |
| 43 | T-DNS-01 | Ubuntu | `dig` UDP, `+tcp`, MX e `-x` | `192.168.100.50`; MX `mail`; PTR `servidor` | `43-dns-dig-ubuntu.png` ✅ |
| 44 | T-DNS-02 | Ubuntu + navegador | `dig inexistente…`; criar A com `999.1.1.1` | `status: NXDOMAIN`; valor recusado com mensagem | `44-dns-negativo-invalido.png` ✅ |
| 45 | T-DNS-02 | navegador + Ubuntu | restaurar versão anterior; `dig demo…` | serial novo; `demo` responde NXDOMAIN | `45-dns-restaurar.png` ✅ |
| 46 | T-DHCP-01 | Ubuntu | `ip -br addr`, `ip route`, `nmcli device show enp0s3`, `resolvectl status enp0s3` | `.20/24`, DNS `.10`, domínio `empresa.test` | `46-dhcp-cliente.png` ✅ |
| 47 | T-DHCP-01 | navegador | DHCP → Concessões e Reservas | concessão ativa do MAC `08:00:27:8a:d9:12` com selo "reserva" | `47-dhcp-painel.png` |
| 48 | T-DHCP-02 | Debian + Ubuntu | `tcpdump` na `enp0s8` enquanto o Ubuntu reconecta | renovação (Request → resposta); depois de apagar a concessão no cliente: Request do endereço antigo → **NACK** do Kea → Discover → Offer do `.20` | `48-dhcp-tcpdump.png` ✅ |
| 49 | T-DHCP-02 | navegador | reserva de `192.168.100.20` para outro MAC | "já está reservado" e Kea ativo | `49-dhcp-conflito.png` |
| 50 | T-EXT-01 | navegador | Serviços → Reiniciar chrony | confirmado; evento na auditoria | `50-ntp-reiniciar.png` |
| 51 | T-EXT-02 | navegador + Ubuntu | Parar chrony → teste 50×5 → Iniciar → reteste | 50 perdas (parcial) e depois 0 perdas | `51-ntp-falha-recuperacao.png` |
| 52 | T-VDI-01 | navegador, admin | Laboratório → Leve → Solicitar | instância disponível com IP, hostname e tempo | `52-vdi-disponivel.png` |
| 53 | T-VDI-01 | sessão RDP | `hostnamectl`, `nproc`, `free -h`, `ip -br address`, `systemctl is-active xrdp`, `ss -lnt` | hostname `lab-…`, 1 vCPU, ~2 GB, xrdp ativo | `53-vdi-rdp.png` |
| 54 | T-VDI-02 | navegador (operador1) + host | pedir 2ª instância; `VBoxManage list vms` | "Cota atingida"; nenhuma VM nova | `54-vdi-cota.png` |
| 55 | T-AUD | navegador, admin | sair, entrar, Auditoria filtrada | eventos de login, sucesso e recusado | `55-auditoria.png` |
| 56 | T-VDI-03 | host + navegador | parar agente → ação falha → iniciar → Reconciliar | erro explícito; estados corrigidos | `56-vdi-reconciliar.png` |
| 57 | T-VDI-04 / T-SEG | navegador (operador1) | operar instância do admin | "Apenas o dono…" e auditoria `recusado` | `57-vdi-outro-usuario.png` |
| 58 | T-VDI-04 | host | `VBoxManage list vms` após excluir | base, Debian1, UbuntuClient intactos | `58-vdi-exclusao.png` |
| 59 | infraestrutura | host | `lscpu`, `free -h`, `VBoxManage --version`, `list vms`, `showvminfo` (CPU/RAM) | valores da seção 2.1 | `59-host-inventario.png` |

Arquivos sem ✅ ainda serão capturados na sessão de evidências.

**Observações da sessão de 11/12:** o perfil de rede do Ubuntu mantém o nome antigo `lab1-fixo`, mas está em `ipv4.method auto` sem endereço nem DNS gravados — o `.20`, o DNS e o NTP vêm do DHCP (evidência 46). O Ubuntu tem uma segunda placa NAT (`enp0s8`, `10.0.3.15`) usada só para internet.

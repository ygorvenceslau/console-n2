# Ficha de verificação — Projeto Final N2

IFCE · Redes de Computadores II · Prof. Matias · Aluno: Ygor Venceslau

- **Versão:** tag `entrega-final-n2`
- **Ambiente:** host Fedora 44 + VirtualBox 7.2.22; Debian 13.6 `192.168.100.10`; Ubuntu 26.04 `192.168.100.20` (reserva DHCP); instâncias `LAB-*` na rede `lab1`
- **Funcionalidades anteriores:** ver [`ficha-verificacao.md`](ficha-verificacao.md) (Parte 1)

## Rastreabilidade

| Requisito | Componente | Teste | Resultado | Evidência |
|---|---|---|:-:|---|
| RF-SRV-01 Iniciar/parar/reiniciar com confirmação | `integracoes/controle.py`, `deploy/servicos/` | T-SRV-01 Reiniciar Apache como admin: estado e porta conferidos | ✅ 08/12 | 20 |
| RF-SRV-02 Permissão por perfil e criticidade | `views.servicos_acao` | T-SRV-02 operador só reinicia não crítico; leitor 403; serviço fora da lista 404 | ✅ automatizado | `painel/tests.py` |
| RF-AUD-01 Auditoria persistente | `auditoria.py` | T-AUD-01 alterações, recusas e logins gravados com usuário e IP | ✅ | 30 (a capturar) |
| RF-DNS-01 Criar registro pelo painel | `integracoes/dns.py` | T-DNS-01 criar A, consultar do Ubuntu com `dig` | ✅ 06–07/12 | 31 (a capturar) |
| RF-DNS-02 Restaurar versão | `dns_servico.py` | T-DNS-02 restaurar versão anterior, serial novo | ◐ repetir no ensaio | — |
| RF-DHCP-01 Cliente por DHCP com reserva | `integracoes/dhcp.py`, `deploy/dhcp/` | T-DHCP-01 Ubuntu recebe `.20`; concessão aparece no painel | ✅ 07/12 | 32 (a capturar) |
| RF-DHCP-02 Validação e retorno | `deploy/dhcp/console-dhcp` | T-DHCP-02 configuração inválida não entra em uso | ✅ 07/12 (validação recusou, a anterior seguiu em uso) | — |
| RF-LAB-01 Solicitar instância com perfil | `lab_servico.py`, `integracoes/vdi.py`, agente | T-LAB-01 instância disponível em 15 s, IP `.102`, hostname `lab-f8c073` | ✅ 07/12 | 33 (a capturar) |
| RF-LAB-02 Acesso remoto | imagem-base (xrdp) | T-LAB-02 RDP com `xfreerdp3`; `nproc`=1, 1,6 GiB | ✅ 07/12 | 34 (a capturar) |
| RF-LAB-03 Cota, capacidade e desligar | `lab_servico.py` | T-LAB-03 desligar libera a reserva de capacidade | ✅ 07/12 | — |
| RF-NTP-01 Servir hora à rede | `deploy/ntp/` | T-NTP-01 Debian estrato 2 com NTP.br; escuta só em `192.168.100.10:123` | ✅ 08/12 | 21 |
| RF-NTP-02 Cliente sincronizado | `cliente-ubuntu.sh` | T-NTP-02 Ubuntu `^* 192.168.100.10`, desvio 22 µs | ✅ 08/12 | 22, 23 |
| RF-NTP-03 Experimento | `integracoes/ntp.py` | T-NTP-03 200×10 e 2000×50: 0 perdas, p95 0,41 e 1,14 ms | ✅ 08/12 | 24 |

## Evidências

| # | Arquivo | Ação | Resultado |
|:-:|---|---|---|
| 20 | `evidencias/20-servicos-reiniciar-apache.png` | admin → Serviços → Reiniciar Apache | "Confirmado no servidor: active (running) → active (running) em 0,1 s; porta aberta" |
| 21 | `evidencias/21-ntp-servidor.png` | Tempo (NTP) | chrony ativo, referência `200.25.72.82`, estrato 2, 4 fontes |
| 22 | `evidencias/22-ntp-ubuntu-sincronizado.png` | Ubuntu: `chronyc -n sources` | única fonte `^* 192.168.100.10`, -22 µs |
| 23 | `evidencias/23-ntp-clientes.png` | Tempo (NTP) → Clientes | `192.168.100.20` (6 consultas) e o experimento (2200), 0 descartadas |
| 24 | `evidencias/24-ntp-experimento.png` | Experimento de carga | tabela dos dois testes |

Prints 30–34 serão capturados no ensaio da apresentação (sem senhas na tela).

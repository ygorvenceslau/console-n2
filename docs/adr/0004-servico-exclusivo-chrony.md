# ADR 0004 — Servidor de tempo (chrony): de serviço exclusivo a serviço de apoio

**Situação:** substituída como incremento 4 pela [ADR 0005](0005-servico-exclusivo-iscsi.md) em 12/12/2026; mantida como serviço de apoio

> **Atualização (12/12):** a opção 6 da lista já pertencia a outro aluno, então o incremento 4 passou a ser o iSCSI. O chrony continua instalado como **serviço de apoio**, não avaliado como exclusivo: o relógio das VMs atrasou 14 e depois 33 minutos, e o agente do laboratório recusou pedidos (janela de 60 s). Foram acrescentados `makestep 1 -1` e consulta a cada 16–64 s.

## Contexto
O enunciado pede um serviço exclusivo com utilidade empresarial, operação pelo console e um
experimento. A rede já tem DNS e DHCP; falta uma referência de hora comum, da qual dependem a
correlação de logs e a auditoria entre máquinas.

## Alternativas
1. `ntpd` (NTP clássico) — em manutenção reduzida, não é mais o padrão do Debian/Ubuntu.
2. `systemd-timesyncd` — só cliente, não serve a hora para a rede.
3. **chrony** — cliente e servidor, padrão atual do Debian e do Ubuntu, consulta em CSV pelo `chronyc`.

## Escolha
chrony no Debian sincronizando com o NTP.br pela NAT e servindo apenas `192.168.100.0/24` na
interface interna, com `local stratum 10 orphan` para continuar servindo sem internet. O DHCP
anuncia o servidor (opção 42) e o Ubuntu usa só o Debian. O console lê `tracking`, `sources` e
`clients` por um script somente leitura com sudo limitado e executa um experimento de carga
enviando pacotes NTP reais (RFC 5905, modo cliente), medindo atraso, deslocamento, perdas e vazão.

## Consequências
- O chrony do Ubuntu 26.04 do laboratório não lê `sources.d`; a fonte foi colocada no `chrony.conf` (script `deploy/ntp/cliente-ubuntu.sh`).
- O experimento parte do próprio Debian: mede o servidor, não a rede.
- O serviço entrou na lista fechada de iniciar/parar/reiniciar (não crítico: o operador pode reiniciar).

# Registro do serviço exclusivo — incremento 4

| Campo | Registro |
|---|---|
| **Responsável** | Ygor Venceslau |
| **Categoria** | Opção **18 — Blocos via iSCSI** (lista do item 8.4) |
| **Registro na turma** | opção registrada no mural da disciplina em 12/12/2026, conferida a lista de opções já escolhidas (1, 3, 5, 6, 7, 8, 9, 10, 11, 12, 14, 16, 19, 20, 23, 24, 25) |
| **Validação do professor** | _a confirmar pelo professor_ |
| **Software** | servidor: `tgt` (tgtd + tgt-admin) no Debian 13; cliente: `open-iscsi` (iscsiadm) no Ubuntu 26.04; medição: `fio` |
| **Utilidade empresarial** | numa empresa ou no laboratório do campus, um servidor central guarda e entrega discos de rede para estações e VMs: o espaço é administrado num só lugar (criar, autorizar, revogar), os dados ficam no servidor (não somem se a estação for trocada) e o acesso é controlado por cliente — base para estações sem disco, VMs com armazenamento separado e backups centralizados |
| **Problema que resolve** | dar a máquinas da rede um **disco de rede** gerenciado: espaço centralizado no servidor, entregue só a quem foi autorizado, sem copiar arquivos (o cliente vê um disco local `sdb`) |
| **Operações no console** | criar volume (nome e tamanho), autorizar e revogar clientes por IQN, remover volume (o arquivo é mantido), consultar sessões ativas e o estado do alvo, versões com restauração, iniciar/parar/reiniciar o `tgt`, logs |
| **Recursos** | 1 alvo por volume `iqn.2026-12.test.empresa:<nome>`; arquivo esparso em `/srv/iscsi/<nome>.img`; limite 6 volumes / 4096 MB; porta 3260/TCP |
| **Regra de uso** | **um cliente por volume**: o volume recebe um sistema de arquivos comum (ext4); dois iniciadores montando ao mesmo tempo sem coordenação corrompem os dados (item 18) — o painel recusa um segundo IQN |
| **Segurança** | acesso exige **as duas** condições: origem na rede `192.168.100.0/24` **e** IQN na lista; volume sem cliente aceita só `127.0.0.1`; configuração gerada pelo console e filtrada linha a linha pelo helper root; sem CHAP (limitação) |
| **Testes** | T-EXT-01 acesso negado → autorizado → disco formatado, montado e gravado; T-EXT-02 experimento de desempenho; T-EXT-03 revogação e recuperação por restauração de versão |
| **Evidências** | 60 a 65 em [`ficha-projeto-final.md`](ficha-projeto-final.md) |

## Por que esta opção

A opção 6 (sincronização de tempo), implementada primeiro, já pertencia a outro aluno da turma. Ela foi
substituída pelo iSCSI, que estava livre e usa só as duas VMs existentes. O chrony foi **mantido como
serviço de apoio**, sem contar como incremento: o agente do laboratório recusa pedidos com relógio mais
de 60 s fora e as VMs atrasam minutos por hora (ver [ADR 0004](adr/0004-servico-exclusivo-chrony.md)).

## Experimento (item 8.5)

**Hipótese.** Com um pedido por vez (fila 1), blocos de 4 KiB rendem muito menos MB/s que blocos de
1 MiB, porque cada bloco paga a ida e volta pela rede virtual até o Debian; aumentar a fila para 16
pedidos simultâneos recupera parte da vazão em 4 KiB, ao custo de latência maior por pedido.

**Carga controlada.** `deploy/iscsi/medir-cliente.sh` no Ubuntu, volume `dados` (512 MB, ext4) montado
em `/mnt/iscsi`; `fio` com E/S direta (sem cache do cliente), arquivo de 128 MiB, 10 s por cenário.

**Resultados (12/12/2026, evidência 63):**

| Bloco | Operação | Fila | MB/s | IOPS | Latência média | p95 |
|---|---|:-:|--:|--:|--:|--:|
| 4 KiB | escrita | 1 | 37,2 | 9 088 | 0,105 ms | 0,126 ms |
| 4 KiB | leitura | 1 | 37,7 | 9 212 | 0,105 ms | 0,117 ms |
| 1 MiB | escrita | 1 | 138,7 | 132 | 7,507 ms | 9,765 ms |
| 1 MiB | leitura | 1 | 916,0 | 874 | 1,110 ms | 1,810 ms |
| 4 KiB | escrita | 16 | 80,7 | 19 708 | 0,802 ms | 1,286 ms |
| 4 KiB | leitura | 16 | 78,8 | 19 238 | 0,804 ms | 1,745 ms |

**Comparação com a hipótese.**
- Confirmada: com fila 1, blocos de 1 MiB deram **3,7×** a vazão de escrita e **24×** a de leitura de 4 KiB.
- Confirmada: fila 16 **dobrou** a vazão em 4 KiB (37 → 80 MB/s; 9 mil → 19,7 mil IOPS), e a latência
  média subiu de 0,1 para 0,8 ms — os pedidos passam a esperar na fila do servidor.
- O teto de ~20 mil IOPS coincide com o Debian ter 1 vCPU: o `tgtd` passa a ser o gargalo.
- A escrita em 1 MiB (139 MB/s) é bem menor que a leitura (916 MB/s): o `tgt` grava no arquivo do
  Debian e a escrita direta espera a confirmação; a leitura é servida do cache de páginas do Debian.

**Falha e recuperação (T-EXT-03, evidências 64 e 65).** Com o cliente desconectado, o administrador
retirou o IQN da lista: o login passou a falhar (*non-retryable iSCSI login failure*). Ao restaurar
a versão anterior pelo painel, o login voltou e o arquivo `prova.txt`, gravado no dia anterior,
estava intacto — revogar impede o acesso, não apaga dados.

**Limitações do experimento.** Uma execução de 10 s por cenário (sem repetição estatística); rede
virtual interna do VirtualBox, não uma rede física; o arquivo do volume fica no mesmo disco do host
que as VMs.

## Comandos de conferência (item 12.3)

| Onde | Comando | Resultado esperado |
|---|---|---|
| Debian | `systemctl is-active tgt` · `ss -ltn 'sport = :3260'` | `active`; escuta em `:3260` |
| Debian | `sudo /usr/local/sbin/console-iscsi estado` (= `tgt-admin -s`) | alvo `iqn.2026-12.test.empresa:dados`, LUN 1 com `Backing store path: /srv/iscsi/dados.img`, ACL `192.168.100.0/24` + IQN do Ubuntu, e `I_T nexus` com o IP do cliente quando conectado |
| Debian | `cat /etc/tgt/conf.d/console-n2.conf` | configuração gerada pelo console (igual à versão "em uso" no painel) |
| Debian | `sudo journalctl -u tgt -n 30 --no-pager` | início do serviço e eventos do alvo |
| Ubuntu | `sudo cat /etc/iscsi/initiatorname.iscsi` | IQN do cliente (o mesmo autorizado no painel) |
| Ubuntu | `sudo iscsiadm -m discovery -t sendtargets -p 192.168.100.10` | autorizado: lista o alvo; não autorizado: *No portals found* |
| Ubuntu | `sudo iscsiadm -m node -T iqn.2026-12.test.empresa:dados -p 192.168.100.10 --login` | autorizado: *successful*; revogado: *iSCSI login failure* |
| Ubuntu | `sudo iscsiadm -m session` · `lsblk -o NAME,SIZE,TRAN,MODEL` | sessão ativa; disco `sdb` com `TRAN iscsi`, `VIRTUAL-DISK` |
| Ubuntu | `sudo umount /mnt/iscsi; sudo iscsiadm -m node -T … --logout` | desmonta e encerra a sessão (fazer antes de desligar a VM) |

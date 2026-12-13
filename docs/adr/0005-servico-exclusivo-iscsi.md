# ADR 0005 — Serviço exclusivo: blocos via iSCSI (tgt)

**Situação:** aceita · **Data:** 12/12/2026 · **Substitui** a ADR 0004 como incremento 4

## Contexto
A opção 6 (sincronização de tempo) já tinha dono na turma. Entre as opções livres (2, 4, 13, 15, 17,
18, 21, 22), era preciso uma que coubesse no host (≈4,5 GB livres com Debian e Ubuntu ligados), usasse
as VMs existentes e pudesse ser demonstrada com acesso permitido, negado e medição.

## Alternativas
1. **LIO / targetcli** (alvo iSCSI do kernel) — padrão atual, mas configuração por árvore de objetos e
   arquivo JSON próprio; mais difícil de gerar, conferir e restaurar como texto.
2. **tgt** (tgtd em espaço de usuário, configuração em texto `/etc/tgt/conf.d/*.conf`) — mesmo modelo
   de DNS e DHCP deste projeto: o console gera o arquivo, um helper root confere e aplica com `tgt-admin`.
3. Outras opções livres: OpenLDAP (integração de login no cliente), Suricata (memória do Debian),
   roteamento/PXE/telefonia (mais VMs).

## Escolha
Opção 18 com **tgt**. Um alvo por volume (`iqn.2026-12.test.empresa:<nome>`) com arquivo esparso em
`/srv/iscsi`. Acesso exige origem em `192.168.100.0/24` **e** IQN autorizado (sem `initiator-address`
o `tgt-admin` liberaria qualquer endereço — `ALL`); volume sem clientes aceita só `127.0.0.1`. O helper
`console-iscsi` recusa qualquer linha fora do formato, cria os arquivos, guarda a configuração anterior,
aplica com `tgt-admin --update ALL`, remove alvos órfãos sem sessão e **confere no tgtd** que cada disco
foi exportado — se não, volta à anterior.

## Consequências
- Alvo **em uso** não é recriado pelo `tgt-admin`: mudar a lista de um volume com sessão aberta vale para
  os próximos logins (o painel avisa quando a lista do tgt difere da salva).
- Sem CHAP: o IQN é declarado pelo cliente; a restrição de rede reduz o risco no laboratório isolado.
- O tamanho do volume é fixado na criação; remover um volume não apaga o arquivo.
- O `tgt` escuta em todas as interfaces (`0.0.0.0:3260`); a placa NAT não recebe conexões de fora.

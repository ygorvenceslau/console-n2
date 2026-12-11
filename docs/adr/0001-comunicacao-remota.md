# ADR 0001 — Como o console executa operações privilegiadas e remotas

**Situação:** aceita · **Data:** 12/2026

## Contexto
O console (Django) roda como `vboxuser`, sem root. Várias operações exigem privilégio
(trocar a configuração do Kea, iniciar/parar serviços, consultar o socket do chrony, alterar
o hostname) e o laboratório virtual exige comandos no **host físico** (VBoxManage), fora das VMs.

## Alternativas
1. Rodar o console como root — simples, mas qualquer falha na aplicação vira controle total do servidor.
2. `sudo` amplo (ex.: `systemctl *`) — permite injeção de argumentos e ações fora do escopo.
3. **Scripts fixos com lista fechada + uma linha de sudoers por script** para o Debian; **agente HTTP autenticado** no host para o VirtualBox.
4. SSH do Debian para o host para rodar VBoxManage — exigiria abrir SSH do host e dar shell a uma chave.

## Escolha
Alternativa 3. Scripts em `/usr/local/sbin` (`console-servico`, `console-dhcp`, `console-ntp`,
`console-hostname`) validam ação e alvo com `case` e não recebem texto livre. O backend chama
`sudo -n <script> <ação> <alvo>` com lista de argumentos (sem shell). No host, um agente em
Python (biblioteca padrão) escuta em `127.0.0.1:8765` e só aceita requisições com HMAC-SHA256
de método, caminho, instante e corpo (janela de 60 s), operando apenas VMs `LAB-*`.

## Consequências
- Cada nova operação privilegiada exige um script e uma linha de sudoers revisada (mais trabalho, superfície mínima).
- Tempo esgotado é tratado como **resultado desconhecido**: o painel confere o estado real antes de repetir.
- O segredo do agente fica no `.env` (600) do Debian e em `~/.config/console-n2/agente.env` (600) no host; nunca vai ao navegador.

# ADR 0002 — DNS e DHCP gerenciados: banco como fonte da verdade

**Situação:** aceita · **Data:** 12/2026

## Contexto
O console precisa criar registros DNS e reservas DHCP sem deixar o serviço quebrado se uma
alteração for inválida, e permitir voltar a uma versão anterior.

## Alternativas
1. Editar os arquivos de zona e o `kea-dhcp4.conf` diretamente (texto) — difícil validar e versionar; uma edição ruim derruba o serviço.
2. APIs dinâmicas (DNS UPDATE/nsupdate, Kea Control Agent) — mais peças (chaves TSIG, agente de controle) para pouco ganho no laboratório.
3. **Banco como fonte da verdade + geração completa da configuração + validação antes de trocar.**

## Escolha
Alternativa 3. A aplicação guarda registros e reservas; a cada alteração gera a zona inteira
(serial novo, reversa automática) ou o `kea-dhcp4.conf` inteiro, valida (`named-checkzone`;
`kea-dhcp4 -t` executado como `_kea` por causa do AppArmor), troca de forma atômica e recarrega
(`rndc reload`; reinício do Kea). Se o Kea não voltar, o script restaura a configuração anterior.
Cada aplicação vira uma **versão** restaurável. BIND 9 e Kea foram escolhidos por serem os
padrões atuais do Debian 13 (o ISC DHCP foi descontinuado).

## Consequências
- Edições manuais nos arquivos gerados são sobrescritas na próxima aplicação (documentado).
- Concessões DHCP não são copiadas para o banco: são lidas do arquivo de leases do Kea.
- O cliente passou de IP fixo para reserva DHCP com o mesmo endereço (`.20`), então a N1 não foi afetada.

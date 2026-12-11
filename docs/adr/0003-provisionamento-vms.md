# ADR 0003 — Provisionamento das VMs do laboratório virtual

**Situação:** aceita · **Data:** 12/2026

## Contexto
O laboratório precisa criar desktops sob demanda, com acesso remoto, sem estourar a memória
do host (15 GB, já com Debian e Ubuntu ligados) e sem criar duplicatas quando o usuário clica
duas vezes ou a rede falha.

## Alternativas
1. Clonagem completa da imagem — minutos por VM e vários GB de disco cada.
2. Contêineres/LXD dentro do Debian — não é uma VM e o Debian tem só 2 GB.
3. **Clone ligado (linked clone) a partir de snapshot da imagem-base, via VBoxManage no host, com acesso por RDP (xrdp).**
4. Apache Guacamole para acesso pelo navegador — mais um serviço pesado; ficou fora do escopo.

## Escolha
Alternativa 3. Imagem `BASE-LINUX-v1` (Ubuntu + XFCE + xrdp) com snapshot versionado; cada
instância recebe MAC novo, NIC na rede `lab1`, inicia `headless` e gera o hostname a partir do
MAC no primeiro boot. A admissão (cota por perfil de usuário e capacidade total de RAM, vCPU e
quantidade) roda em transação com trava; cada solicitação tem um UUID de operação, então repetir
não cria outra VM. A instância só é "disponível" quando há concessão DHCP para o MAC **e** a
porta 3389 responde. Uma reconciliação compara o banco com o inventário real do VirtualBox.

## Consequências
- Instância criada em ~15 s; disco cresce só com as diferenças.
- A imagem-base não pode ser ligada de novo (é o modelo); mudanças geram novo snapshot.
- Acesso por cliente RDP (`xfreerdp3`), não pelo navegador. Capacidade limitada a 2 instâncias.

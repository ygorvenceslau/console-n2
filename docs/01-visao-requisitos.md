# 1. Visão, requisitos e rastreabilidade (seção 9.1)

Versão: tag `entrega-final-n2-r2` · Aluno: Ygor Venceslau

## 1.1 Problema

Uma pequena empresa — ou um laboratório como o do **Campus Acopiara** — mantém vários serviços
de rede em um servidor Linux (site, arquivos, e-mail, acesso remoto, nomes, endereços e hora) e
precisa oferecer desktops temporários para aulas. Hoje cada tarefa exige entrar por SSH, editar
arquivos à mão e lembrar comandos diferentes para cada serviço. Isso causa três problemas:

1. **Erro humano derruba serviço:** uma vírgula errada no DHCP ou um serial esquecido no DNS deixa a rede sem endereço ou sem nomes.
2. **Ninguém sabe quem fez o quê:** não há trilha de quem alterou, reiniciou ou tentou algo sem permissão.
3. **Desktops de laboratório dão trabalho:** criar, entregar e limpar VMs para cada aluno é manual e pode esgotar a memória do host.

## 1.2 Público-alvo e atores

| Ator | Quem é | O que faz no console |
|---|---|---|
| **Administrador** | técnico responsável pelo servidor | tudo: altera DNS/DHCP, inicia e para serviços, consulta auditoria |
| **Operador** | monitor/técnico auxiliar | opera serviços do dia a dia: envia arquivos e e-mail, reinicia serviços não críticos, solicita desktop |
| **Leitor** | professor, coordenação, aluno curioso | só consulta estado, métricas e logs |
| **Agente do host** | processo no Fedora | cria, liga, desliga e exclui as VMs `LAB-*` a pedido do backend |
| **Cliente da rede** | Ubuntu e instâncias do laboratório | recebe endereço, nome e hora dos serviços do Debian |

## 1.3 Objetivos

- Centralizar a operação de todos os serviços em uma interface web com perfis.
- Aplicar mudanças de DNS e DHCP **só depois de validadas**, com versão e retorno.
- Entregar desktops sob demanda dentro de **cota** e **capacidade**, sem duplicar VMs.
- Registrar **auditoria persistente** de alterações, recusas e logins.
- Oferecer **discos de rede** gerenciados a clientes autorizados (serviço exclusivo, iSCSI).
- Manter uma **referência de hora** comum (serviço de apoio, chrony).

## 1.4 Escopo e restrições

**Dentro do escopo:** funcionalidades da Parte 1 (HTTP, FTP, e-mail, SSH, logs, métricas);
iniciar/parar/reiniciar serviços; DNS (BIND 9); DHCP (Kea DHCPv4); laboratório virtual
(VirtualBox + xrdp); serviço exclusivo **blocos via iSCSI** (tgt, opção 18); servidor de tempo (chrony) como serviço de apoio; auditoria.

**Fora do escopo (limitações):** HTTPS no console; formulários para editar a configuração dos
serviços da N1; agente de recuperação de acesso SSH; acesso ao desktop pelo navegador
(Guacamole).

**Restrições:** host com 15 GB de RAM e 12 CPUs (Debian 2 GB + Ubuntu 6 GB já ligados; ~4,5 GB livres);
console sem root; rede interna isolada (`lab1`); prazo do semestre.

## 1.5 Funcionalidades existentes e incrementos finais

| Origem | Funcionalidades |
|---|---|
| Parte 1 (N2) | login com perfis, visão geral com métricas, testes HTTP, FTP com SHA-256, e-mail SMTP/IMAP, SSH com hostname reversível, logs |
| Projeto final | controle de serviços, auditoria persistente, DNS, DHCP, laboratório virtual, servidor de tempo |

## 1.6 Requisitos funcionais

Prioridade: **A** = obrigatório no enunciado, **M** = importante, **B** = desejável.

| ID | Requisito | Prior. | Critério de aceitação | Situação |
|---|---|:-:|---|:-:|
| RF-BASE-01 | Manter as funcionalidades da Parte 1 | A | HTTP, FTP, SMTP/IMAP e SSH funcionam após a evolução (T-BASE) | ✅ |
| RF-SRV-01 | Iniciar, parar e reiniciar serviços pelo painel | A | confirmação com servidor, serviço e consequência; resultado conferido no systemd e na porta | ✅ |
| RF-SRV-02 | Restringir controle por perfil e criticidade | A | operador só reinicia não crítico; leitor nada; lista fechada | ✅ |
| RF-SRV-03 | Parar e iniciar o próprio SSH sem perder o controle | A | painel continua operando com o SSH parado e o religa | ✅ |
| RF-AUD-02 | Consultar auditoria no painel: admin global, operador só as próprias ações, leitor sem acesso | A | página Auditoria com filtros e paginação; leitor 403 | ✅ |
| RF-AUD-01 | Auditoria persistente | A | alterações, recusas, login/logout/falha gravados com usuário, IP, recurso, resultado | ✅ |
| RF-DNS-01 | Criar, alterar e remover registros A, CNAME, MX, TXT | A | registro aplicado responde no `dig` do Ubuntu; há auditoria | ✅ |
| RF-DNS-02 | Recusar entrada inválida e restaurar versão | A | valor inválido não entra na zona; versão anterior volta com serial novo | ✅ |
| RF-DHCP-01 | Entregar endereço, máscara, DNS e NTP aos clientes | A | Ubuntu recebe `.20/24`, DNS `.10` e domínio `empresa.test` | ✅ |
| RF-DHCP-02 | Gerenciar reservas, faixa e concessão; recusar conflito | A | reserva observada no cliente; MAC/IP duplicado recusado; serviço continua | ✅ |
| RF-DHCP-03 | Mostrar concessões reais | M | tabela lida do arquivo de leases do Kea | ✅ |
| RF-VDI-01 | Solicitar desktop escolhendo perfil | A | instância própria (UUID, dono), recursos do perfil, desktop RDP funcional | ✅ |
| RF-VDI-02 | Cota por usuário e capacidade do host | A | pedido acima do limite é recusado sem criar VM | ✅ |
| RF-VDI-03 | Repetição do pedido não duplica VM | A | mesmo identificador de operação devolve a mesma instância | ✅ |
| RF-VDI-04 | Progresso e prontidão real | A | "disponível" só com concessão DHCP e porta 3389 respondendo | ✅ |
| RF-VDI-05 | Desligar, ligar, excluir; só o dono ou admin | A | outro usuário recebe recusa; exclusão preserva base e VMs existentes | ✅ |
| RF-VDI-06 | Reconciliar banco com o host | A | após falha do agente, estados voltam a corresponder ao VirtualBox | ✅ |
| RF-EXT-01 | Exportar volumes iSCSI e gerenciá-los pelo console (criar, remover, versões, restaurar) | A | volume aparece como disco no cliente autorizado; configuração inválida é recusada e a anterior continua | ✅ |
| RF-EXT-02 | Autorizar e revogar clientes por IQN, só da rede interna | A | cliente fora da lista não descobre nem entra; revogado deixa de entrar; restaurar devolve o acesso | ✅ |
| RF-EXT-03 | Mostrar sessões ativas, estado do alvo e logs; controlar o `tgt` | A | página iSCSI e Serviços | ✅ |
| RF-EXT-04 | Experimento com hipótese, carga controlada e comparação | A | [registro](registro-servico-exclusivo.md): 6 cenários de fio, hipótese confirmada | ✅ |
| RF-APO-01 | (apoio) Servir hora à rede (chrony) e mostrar estado, fontes, clientes e teste de carga | M | Ubuntu sincroniza só com o Debian | ✅ |

## 1.7 Requisitos não funcionais

| ID | Requisito | Prior. | Critério | Situação |
|---|---|:-:|---|:-:|
| RNF-SEG-01 | Console sem root; privilégio só por scripts fixos | A | `sudoers` com uma linha por script, `NOPASSWD` só para aquele caminho | ✅ |
| RNF-SEG-02 | Autorização no backend | A | rota acessada diretamente devolve 403 e gera auditoria | ✅ |
| RNF-SEG-03 | Segredos fora do Git e do navegador | A | `.env` (600) ignorado; tokens nunca enviados à página | ✅ |
| RNF-SEG-04 | Agente do host autenticado | A | HMAC-SHA256 com janela de 60 s; só VMs `LAB-*` | ✅ |
| RNF-SEG-05 | HTTPS no console | M | — | ✖ limitação |
| RNF-SEG-06 | Limite de tentativas de login | A | 5 falhas (usuário+IP) bloqueiam por 5 min, com auditoria | ✅ |
| RNF-SEG-07 | Expiração da sessão por inatividade e absoluta; logout invalida | A | 30 min sem uso; 8 h desde o login | ✅ |
| RNF-SEG-08 | Um iniciador por volume iSCSI (sem filesystem comum sem coordenação) | A | segundo IQN no mesmo volume é recusado | ✅ |
| RNF-CONF-01 | Mudança inválida não interrompe serviço | A | validação antes da troca; retorno automático no DHCP | ✅ |
| RNF-CONF-02 | Timeout distinguido de falha | A | "resultado desconhecido: confira o estado antes de repetir" | ✅ |
| RNF-DES-01 | Desktop pronto rapidamente | M | clone ligado; ~15 s no teste | ✅ |
| RNF-DES-02 | iSCSI com desempenho medido e explicado | M | 4 KiB fila 1: ~9 mil IOPS, 0,1 ms; fila 16: ~19,7 mil IOPS | ✅ |
| RNF-DES-03 | (apoio) NTP sem perdas sob carga | B | 2000 consultas × 50 sem perdas, p95 ≈ 1 ms | ✅ |
| RNF-OPE-01 | Instalação reproduzível | A | scripts `deploy/*/instalar.sh` e README por máquina/usuário | ✅ |
| RNF-OPE-02 | Limites de entrada | A | upload 10 MB, logs até 200 linhas, NTP até 2000×50, corpo do agente 10 kB | ✅ |

## 1.8 Casos de uso

### UC-01 Alterar registro DNS
- **Ator:** administrador · **Pré-condição:** BIND ativo, sessão de admin.
- **Fluxo principal:** abre DNS → preenche nome, tipo, valor → salva → o backend valida, gera a zona com serial novo, roda `named-checkzone`, troca o arquivo, `rndc reload`, confere o serial com `dig` → grava versão e auditoria → mostra o resultado.
- **Falha:** valor inválido ou `named-checkzone` reprova → nada é trocado, a zona em uso continua, mensagem explica o erro, auditoria "recusado".
- **Resultado:** `dig @192.168.100.10 nome.empresa.test` no Ubuntu responde o valor novo.

### UC-02 Restaurar versão do DNS
- **Ator:** administrador · **Pré-condição:** existe versão anterior.
- **Fluxo:** escolhe a versão no histórico → confirma → registros da versão são reaplicados com **serial novo** (o serial nunca volta).
- **Falha:** recarga falha → versão em uso é mantida; auditoria "falha".
- **Resultado:** consultas voltam a responder como na versão escolhida.

### UC-03 Criar reserva DHCP
- **Ator:** administrador · **Pré-condição:** Kea ativo.
- **Fluxo:** informa MAC, IP e nome → validação (rede, fora do servidor, sem MAC/IP repetido) → gera `kea-dhcp4.conf` → `kea-dhcp4 -t` como `_kea` → troca e reinicia → confere o serviço → versão e auditoria.
- **Falha:** conflito ou configuração reprovada → recusa sem trocar; se o Kea não voltar, o script restaura a configuração anterior.
- **Resultado:** ao renovar, o cliente recebe o IP reservado.

### UC-04 Solicitar desktop do laboratório
- **Ator:** operador ou administrador · **Pré-condição:** agente ativo no host, imagem-base cadastrada.
- **Fluxo:** escolhe perfil → admissão em transação (cota, capacidade) → registro "solicitada" → agente clona, ajusta CPU/memória/rede/MAC, liga → "iniciando" → espera concessão DHCP e porta 3389 → "disponível" com IP e hostname → usuário conecta por RDP.
- **Falha:** cota/capacidade → recusa sem VM; agente fora → "falha" com motivo; desktop não responde em 300 s → "falha"; timeout → resultado desconhecido, resolvido pela reconciliação.
- **Resultado:** desktop exclusivo do solicitante com os recursos do perfil.

### UC-05 Encerrar e excluir desktop
- **Ator:** dono da instância ou administrador.
- **Fluxo:** Desligar (ACPI, conferido) ou Excluir (desliga, remove a VM e os discos dela) → estado e auditoria.
- **Falha:** outro usuário → recusa e auditoria; desligamento preso → "Forçar".
- **Resultado:** capacidade liberada; base e VMs Debian1/UbuntuClient intactas.

### UC-06 Reiniciar serviço
- **Ator:** administrador (qualquer serviço) ou operador (não crítico).
- **Fluxo:** clica Reiniciar → confirma (servidor, serviço e impacto) → helper `console-servico` → painel espera o estado esperado por até 10 s e testa a porta → "confirmado".
- **Falha:** sem permissão → 403 + auditoria; operação já em andamento no serviço → recusa; serviço não volta → resultado "falha" com a saída do systemd.
- **Resultado:** serviço ativo e porta aberta.

### UC-07 Autorizar um cliente iSCSI e revogar o acesso
- **Ator:** administrador · **Pré-condição:** `tgt` ativo, volume criado, IQN do cliente conhecido (`/etc/iscsi/initiatorname.iscsi`).
- **Fluxo principal:** iSCSI → Editar volume → informa o IQN → aplicar → o console gera a configuração, o helper confere linha a linha, aplica com `tgt-admin` e confirma que o disco está exportado → versão e auditoria → no cliente, `iscsiadm --login` mostra um disco novo.
- **Revogação:** remover o IQN da lista → novos logins falham; sessão já aberta continua até o cliente sair (o painel avisa).
- **Falha:** IQN mal formado, nome/tamanho inválidos ou limite de volumes → recusa sem tocar o servidor; `tgt` não exporta o disco → o helper volta à configuração anterior.
- **Resultado:** só clientes autorizados da rede interna usam o volume; restaurar uma versão devolve o acesso com os dados intactos.

### UC-07b (apoio) Experimento do servidor de tempo
- **Ator:** operador ou administrador.
- **Fluxo:** escolhe consultas e concorrência → backend envia pacotes NTP ao servidor → mede atraso, deslocamento, perdas e vazão → grava o resultado.
- **Falha:** limites excedidos → recusa; chrony parado → todas as consultas perdidas, resultado "parcial" (serve de diagnóstico).
- **Resultado:** tabela comparando execuções.

### UC-08 Auditoria e recuperação
- **Ator:** administrador.
- **Fluxo:** abre Auditoria → filtra por usuário, recurso ou resultado; segue a correlação de uma operação.
- **Recuperação:** DNS e DHCP restauram versões; laboratório reconcilia com o host; hostname do SSH restaura o original guardado; perda de acesso SSH → console da VM no VirtualBox (procedimento em [05-testes-operacao.md](05-testes-operacao.md)).

## 1.9 Rastreabilidade

| Requisito | Componente | Teste | Evidência | Versão |
|---|---|---|---|---|
| RF-BASE-01 | `integracoes/{metricas,ftp,correio,ssh}.py` | T-BASE | 41 + ficha da Parte 1 | `entrega-final-n2-r2` |
| RF-SRV-01/02 | `integracoes/controle.py`, `deploy/servicos/` | T-SRV, `tests.ControleServicosTest` | 20 | idem |
| RF-AUD-01/02 | `auditoria.py`, `seguranca.py`, `views_auditoria.py` | T-AUD, `tests.SegurancaTest` | 55, 67 | idem |
| RF-SRV-03 | `integracoes/controle.py` (helper local) | T-SSH | 66 | idem |
| RNF-SEG-06/07 | `seguranca.py` | `tests.SegurancaTest`, T-SEG | 68 | idem |
| RF-DNS-01 | `integracoes/dns.py`, `dns_servico.py` | T-DNS-01 | 42, 43 | idem |
| RF-DNS-02 | `dns_servico.restaurar` | T-DNS-02 | 44, 45 | idem |
| RF-DHCP-01/03 | `integracoes/dhcp.py` | T-DHCP-01 | 46, 47 | idem |
| RF-DHCP-02 | `dhcp_servico.py`, `deploy/dhcp/console-dhcp` | T-DHCP-02 | 48, 49 | idem |
| RF-EXT-01/02/03 | `integracoes/iscsi.py`, `iscsi_servico.py`, `deploy/iscsi/` | T-EXT-01, T-EXT-03, `tests.IscsiTest` | 60, 61, 62, 64, 65 | idem |
| RF-EXT-04 | `deploy/iscsi/medir-cliente.sh` | T-EXT-02 | 63 | idem |
| RF-APO-01 | `deploy/ntp/`, `integracoes/ntp.py` | T-APO-01/02, `tests.NtpTest` | 21–24, 50, 51 | idem |
| RF-VDI-01/04 | `lab_servico.py`, `integracoes/vdi.py`, agente | T-VDI-01 | 52, 53 | idem |
| RF-VDI-02/03 | `lab_servico.admitir` | T-VDI-02 | 54 | idem |
| RF-VDI-06 | `lab_servico.reconciliar` | T-VDI-03 | 56 | idem |
| RF-VDI-05 | `lab_servico.executar` | T-VDI-04 | 57, 58 | idem |
| RNF-SEG-02 | `permissoes.py`, views | T-SEG | 15 (Parte 1), 57 | idem |
| RNF-OPE-01 | `deploy/`, README | T-DEP | 40 | idem |

Os números das evidências correspondem aos arquivos em `docs/evidencias/` descritos em
[`ficha-projeto-final.md`](ficha-projeto-final.md).

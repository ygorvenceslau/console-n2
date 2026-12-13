# Roteiro da apresentação — até 10 minutos

Versão demonstrada: tag `entrega-final-n2-r2`. Usuário da demonstração: `admin` (e `operador1` / `leitor1` para autorização).

## Antes de começar (fora dos 10 minutos)

1. Fedora: ligar **Debian1** e **UbuntuClient** (o agente do laboratório já sobe com a sessão do usuário).
2. Konsole, aba 1: `ssh -p 2222 vboxuser@127.0.0.1` → `cd ~/console-n2 && source .venv/bin/activate && python manage.py runserver 0.0.0.0:8000`.
3. Konsole, aba 2: mesma conexão, para comandos de conferência.
4. Navegador do Fedora: `127.0.0.1:8000`, entrar como `admin`.
5. **Laboratório:** deixar uma instância já **disponível** (reserva para o caso de a nova demorar).
6. Ubuntu: terminal aberto (sem Firefox, para não travar a VM); `sudo chronyc makestep` nas duas VMs; volume iSCSI **desconectado** (`umount` + `--logout`) para a demonstração.
7. Conferir em **Serviços** que os 8 serviços estão ativos.

## Durante (10 minutos)

| Tempo | O que mostrar | Onde | O que falar |
|---|---|---|---|
| 0:00–1:00 | Problema e arquitetura | README (diagramas) | Pequena empresa/laboratório do campus com vários serviços; um console único, sem root, com scripts fixos e auditoria. |
| 1:00–1:30 | **Iniciar o provisionamento** | Laboratório virtual → perfil Leve → Solicitar | "Já deixo uma VM sendo criada; volto nela daqui a pouco." |
| 1:30–3:00 | **DNS** | DNS → criar `demo` tipo A `192.168.100.50` | Validação com `named-checkzone`, serial novo, versão guardada. No Ubuntu: `dig +short demo.empresa.test` → `192.168.100.50`. |
| 3:00–3:30 | **DHCP** | DHCP | Concessões reais do Kea; reserva do Ubuntu (`.20`) e as concessões das VMs do laboratório; opção NTP anunciada. No Ubuntu: `ip -br a` mostra `.20`. |
| 3:30–6:00 | **Laboratório virtual** | Laboratório virtual | Progresso da nova instância (estado, IP, hostname); cota e capacidade. Abrir RDP na instância disponível: `xfreerdp3 /v:IP /u:aluno /cert:ignore`. Mostrar `hostname` e `nproc` dentro dela. |
| 6:00–8:00 | **Serviço exclusivo (iSCSI, opção 18)** | iSCSI | Volume `dados` e cliente autorizado; no Ubuntu: `lsblk` mostra `sdb` (iscsi) e `cat /mnt/iscsi/prova.txt`. Revogar o IQN (com o cliente desconectado) → `--login` falha; restaurar a versão → login volta e o arquivo continua. Resultado do experimento (fio): 1 MiB ≫ 4 KiB; fila 16 dobra a vazão em 4 KiB. Mencionar: chrony ficou como serviço de apoio (relógio das VMs). |
| 8:00–9:00 | **Autorização e auditoria** | Serviços + Auditoria | Reiniciar Apache como admin (confirmação). Entrar como `operador1`: não tem Parar; SSH/DNS/DHCP sem Reiniciar. Mostrar na Auditoria os eventos e uma recusa. Recuperação: DHCP volta a configuração anterior se o Kea não reiniciar; DNS e DHCP restauram versões. |
| 9:00–10:00 | Repositório e limites | GitHub | Tag `entrega-final-n2-r2` e hash; ADRs; testes (`python manage.py test painel`); limitações: HTTPS, formulários de configuração da N1, agente de recuperação SSH. |

## Se algo der errado

- **Nova VM demorando:** mostrar o estado real dela e usar a instância já disponível.
- **Painel não abre:** conferir a aba 1 (runserver) e `systemctl is-active` na aba 2.
- **Ubuntu sem rede:** no Ubuntu, `nmcli con up` da conexão interna; o IP volta pela reserva.
- **Remover o registro de demonstração** depois: DNS → remover `demo`.

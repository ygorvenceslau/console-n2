#!/bin/bash
# Instala o agente do laboratório virtual no HOST físico (Fedora), como serviço do usuário
# que administra as VMs do VirtualBox. Executar NO FEDORA, sem sudo:
#   bash ~/console-n2/deploy/vdi/agente/instalar-agente.sh
# O segredo compartilhado é gerado aqui, guardado em ~/.config/console-n2/agente.env (600)
# e copiado para o .env do Debian por SSH, sem aparecer na tela.
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
CFG="$HOME/.config/console-n2"
ENV="$CFG/agente.env"
mkdir -p "$CFG" "$HOME/.config/systemd/user"
chmod 700 "$CFG"

if [ ! -f "$ENV" ]; then
  TOKEN=$(python3 -c "import secrets; print(secrets.token_hex(32))")
  umask 077
  cat > "$ENV" << EOF
AGENTE_TOKEN=$TOKEN
AGENTE_ENDERECO=127.0.0.1
AGENTE_PORTA=8765
AGENTE_ORIGENS=127.0.0.1
AGENTE_BASE=BASE-LINUX-v1
AGENTE_SNAPSHOT=v1
AGENTE_REDE=lab1
EOF
  echo "Segredo novo gerado em $ENV"
fi

cat > "$HOME/.config/systemd/user/agente-vdi.service" << EOF
[Unit]
Description=Agente do laboratório virtual (Console N2)

[Service]
EnvironmentFile=$ENV
ExecStart=/usr/bin/python3 $DIR/agente_vdi.py
Restart=on-failure
RestartSec=3

[Install]
WantedBy=default.target
EOF
systemctl --user daemon-reload
systemctl --user enable --now agente-vdi.service
sleep 1
systemctl --user is-active agente-vdi.service

echo "== Copiando o segredo para o .env do Debian (pede a senha do vboxuser)"
TOKEN=$(grep '^AGENTE_TOKEN=' "$ENV" | cut -d= -f2)
printf '%s\n' "$TOKEN" | ssh -p 2222 vboxuser@127.0.0.1 \
  'read -r T; cd ~/console-n2 && sed -i "/^CONSOLE_VDI_TOKEN=/d" .env && printf "CONSOLE_VDI_TOKEN=%s\n" "$T" >> .env && grep -c "^CONSOLE_VDI_TOKEN=" .env'
echo "Agente instalado. Logs: journalctl --user -u agente-vdi -f"

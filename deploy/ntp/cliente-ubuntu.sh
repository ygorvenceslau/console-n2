#!/bin/bash
# Configura o Ubuntu (cliente) para pegar a hora só do servidor da empresa (Debian). Rodar no Ubuntu:
#   sudo bash cliente-ubuntu.sh
# O chrony.conf do Ubuntu do laboratório não tem "sourcedir", então a fonte vai no próprio arquivo.
# Para desfazer: remover a linha "server 192.168.100.10" e tirar o "#" das linhas "pool".
set -euo pipefail
SERVIDOR=192.168.100.10
CONF=/etc/chrony/chrony.conf
sed -i 's/^pool /#pool /' "$CONF"
grep -q "^server $SERVIDOR" "$CONF" || echo "server $SERVIDOR iburst" >> "$CONF"
systemctl restart chrony
sleep 15
chronyc -n sources

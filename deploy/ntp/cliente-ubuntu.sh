#!/bin/bash
# Configura o Ubuntu (cliente) para usar o servidor de tempo do Debian. Rodar no Ubuntu:
#   sudo bash cliente-ubuntu.sh
set -euo pipefail
SERVIDOR=192.168.100.10
if command -v chronyd >/dev/null; then
  install -d /etc/chrony/sources.d
  echo "server $SERVIDOR iburst" > /etc/chrony/sources.d/console-n2.sources
  chronyc reload sources >/dev/null
  sleep 8
  chronyc -n sources
  chronyc tracking | grep -E "Reference|Stratum|System time"
else
  install -d /etc/systemd/timesyncd.conf.d
  printf '[Time]\nNTP=%s\n' "$SERVIDOR" > /etc/systemd/timesyncd.conf.d/console-n2.conf
  systemctl restart systemd-timesyncd
  sleep 5
  timedatectl timesync-status
fi

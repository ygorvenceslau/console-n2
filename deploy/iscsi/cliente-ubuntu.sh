#!/bin/bash
# Prepara o Ubuntu como iniciador iSCSI e mostra o IQN que deve ser autorizado no painel.
#   sudo bash cliente-ubuntu.sh
set -euo pipefail
apt-get install -y open-iscsi >/dev/null
systemctl enable --now iscsid >/dev/null 2>&1 || true
grep '^InitiatorName=' /etc/iscsi/initiatorname.iscsi

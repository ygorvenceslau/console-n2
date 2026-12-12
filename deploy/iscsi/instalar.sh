#!/bin/bash
# Instala o alvo iSCSI (tgt) do Console N2. No Debian, como vboxuser, com o .venv ativo:
#   bash deploy/iscsi/instalar.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
echo "== 1. Pacote tgt"
sudo apt-get install -y tgt >/dev/null
grep -q "include /etc/tgt/conf.d/\*.conf" /etc/tgt/targets.conf || echo "AVISO: /etc/tgt/targets.conf não inclui conf.d"
sudo systemctl enable --now tgt
systemctl is-active tgt
echo "== 2. Diretórios e helper com sudo limitado"
sudo install -d -m 750 -o root -g root /srv/iscsi
sudo install -d -m 755 -o vboxuser -g vboxuser /var/lib/console-iscsi
sudo install -m 755 -o root -g root deploy/iscsi/console-iscsi /usr/local/sbin/console-iscsi
sudo install -m 440 -o root -g root deploy/iscsi/sudoers-console-iscsi /etc/sudoers.d/console-iscsi
sudo visudo -cf /etc/sudoers.d/console-iscsi
echo "== 3. Controle de serviços (inclui tgt na lista permitida)"
sudo install -m 755 -o root -g root deploy/servicos/console-servico /usr/local/sbin/console-servico
echo "== 4. Banco e volume inicial"
python manage.py migrate --noinput
python manage.py iscsi_inicial
echo "== 5. Conferência"
sudo -n /usr/local/sbin/console-iscsi estado | head -20
ss -ltnH 'sport = :3260'
echo "Alvo iSCSI instalado."

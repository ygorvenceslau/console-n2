#!/bin/bash
# Instala o servidor de tempo (chrony) do Console N2. No Debian, como vboxuser, com o .venv ativo:
#   bash deploy/ntp/instalar.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
echo "== 1. chrony e configuração da rede do laboratório"
sudo apt-get install -y chrony >/dev/null
sudo install -d /etc/chrony/conf.d
sudo install -m 644 deploy/ntp/console-n2.conf /etc/chrony/conf.d/console-n2.conf
sudo systemctl restart chrony
sleep 2; systemctl is-active chrony
echo "== 2. Consultas somente leitura com sudo limitado"
sudo install -m 755 -o root -g root deploy/ntp/console-ntp /usr/local/sbin/console-ntp
sudo install -m 440 -o root -g root deploy/ntp/sudoers-console-ntp /etc/sudoers.d/console-ntp
sudo visudo -cf /etc/sudoers.d/console-ntp
echo "== 3. Banco e DHCP (passa a anunciar o servidor NTP 192.168.100.10)"
python manage.py migrate --noinput
python manage.py dhcp_inicial | tail -1
echo "== 4. Conferência"
sudo -n /usr/local/sbin/console-ntp tracking | cut -d, -f2,3,5
ss -lunH | grep ':123 ' || true
echo "Servidor de tempo instalado."

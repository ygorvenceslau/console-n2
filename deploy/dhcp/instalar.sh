#!/bin/bash
# Instala o Kea DHCPv4 gerenciado pelo Console N2.
# Executar NO DEBIAN, como vboxuser, dentro de ~/console-n2 com o .venv ativo:
#   bash deploy/dhcp/instalar.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
IFACE=$(grep -E '^CONSOLE_DHCP_INTERFACE=' .env 2>/dev/null | cut -d= -f2 | tr -d "'\"" || true)
IFACE=${IFACE:-enp0s8}

echo "== 1. Conferindo a interface interna ($IFACE)"
ip -br addr show "$IFACE" | grep -q "192.168.100.10/" || { echo "ERRO: $IFACE não tem 192.168.100.10. Ajuste CONSOLE_DHCP_INTERFACE no .env."; exit 1; }

echo "== 2. Pacote e script com sudo limitado"
sudo apt-get install -y kea-dhcp4-server >/dev/null
sudo install -m 755 -o root -g root deploy/dhcp/console-dhcp /usr/local/sbin/console-dhcp
sudo install -m 440 -o root -g root deploy/dhcp/sudoers-console-dhcp /etc/sudoers.d/console-dhcp
sudo visudo -cf /etc/sudoers.d/console-dhcp
sudo install -d -o "$USER" -g "$USER" -m 755 /var/lib/console-dhcp
[ -f /etc/kea/kea-dhcp4.conf.antes-console ] || sudo cp /etc/kea/kea-dhcp4.conf /etc/kea/kea-dhcp4.conf.antes-console

echo "== 3. Banco e configuração inicial (validada com kea-dhcp4 -t)"
python manage.py migrate --noinput
python manage.py dhcp_inicial
sudo systemctl enable kea-dhcp4-server >/dev/null 2>&1 || true

echo "== 4. Conferência"
systemctl is-active kea-dhcp4-server
ss -lunp 2>/dev/null | grep ':67 ' || ss -lun | grep ':67 '
echo "DHCP instalado. Ele escuta somente em $IFACE."

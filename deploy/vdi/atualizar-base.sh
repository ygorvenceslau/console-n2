#!/bin/bash
# Corrige a base já preparada e a deixa pronta para um novo snapshot.
# Executar DENTRO da BASE-LINUX-v1, na tela de login em modo texto, com sudo:
#   curl -fsSL https://raw.githubusercontent.com/ygorvenceslau/console-n2/main/deploy/vdi/atualizar-base.sh | sudo bash
set -euo pipefail
sed -i 's/^systemctl restart NetworkManager xrdp.*/systemctl --no-block restart NetworkManager 2>\/dev\/null || true/' /usr/local/sbin/lab-primeiro-boot
grep -q 'seq 1 30' /usr/local/sbin/lab-primeiro-boot || sed -i 's#^MAC=\$(cat#for i in $(seq 1 30); do [ -e /sys/class/net/enp0s3/address ] \&\& break; sleep 1; done\nMAC=$(cat#' /usr/local/sbin/lab-primeiro-boot
grep -q -- '--no-block' /usr/local/sbin/lab-primeiro-boot && echo "primeiro boot corrigido"
systemctl kill lab-primeiro-boot.service 2>/dev/null || true
rm -f /var/lib/lab-identidade
truncate -s 0 /etc/machine-id
echo 'aluno:Ifce2026Vdi' | chpasswd
apt-get install -y -q xorgxrdp >/dev/null 2>&1 || true
rm -f /home/*/.bash_history /root/.bash_history
echo "BASE-LINUX v2 preparada em $(date -Is)" > /etc/lab-versao
echo "Desligando em 5 s..."; sleep 5
systemctl poweroff -i

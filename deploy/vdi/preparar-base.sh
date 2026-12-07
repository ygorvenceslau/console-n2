#!/bin/bash
# Prepara a imagem-base BASE-LINUX-v1 do laboratório virtual.
# Executar DENTRO da VM BASE-LINUX-v1 (cópia do Ubuntu), com internet pela placa NAT:
#   curl -fsSL https://raw.githubusercontent.com/ygorvenceslau/console-n2/main/deploy/vdi/preparar-base.sh -o /tmp/p.sh
#   sudo bash /tmp/p.sh
# Ao final a VM desliga sozinha. Depois disso ela não deve ser ligada de novo (é o modelo).
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Rode com sudo."; exit 1; }
VERSAO=BASE-LINUX-v2

echo "== 1. Desktop leve (XFCE) e servidor RDP (xrdp)"
export DEBIAN_FRONTEND=noninteractive
apt-get update -q
apt-get install -y -q xrdp xorgxrdp xfce4 xfce4-terminal dbus-x11 >/dev/null
adduser xrdp ssl-cert >/dev/null 2>&1 || true
systemctl enable xrdp >/dev/null

echo "== 2. Usuário do laboratório (aluno) com sessão XFCE"
id aluno >/dev/null 2>&1 || useradd -m -s /bin/bash aluno
echo 'aluno:Ifce2026Vdi' | chpasswd
echo xfce4-session > /etc/skel/.xsession
install -m 644 -o aluno -g aluno /etc/skel/.xsession /home/aluno/.xsession

echo "== 3. Personalização no primeiro boot de cada instância"
cat > /usr/local/sbin/lab-primeiro-boot << 'EOS'
#!/bin/bash
# Gera identidade própria da instância: hostname, machine-id, chaves SSH e do xrdp.
set -u
MARCA=/var/lib/lab-identidade
[ -f "$MARCA" ] && exit 0
# espera a placa da rede interna aparecer (o boot pode chegar aqui antes do udev)
for i in $(seq 1 30); do [ -e /sys/class/net/enp0s3/address ] && break; sleep 1; done
MAC=$(cat /sys/class/net/enp0s3/address 2>/dev/null || echo 00:00:00:00:00:00)
SUF=${MAC//:/}; SUF=${SUF: -6}
NOME="lab-$SUF"
hostnamectl set-hostname "$NOME"
if grep -q '^127.0.1.1' /etc/hosts; then sed -i "s/^127.0.1.1.*/127.0.1.1 $NOME/" /etc/hosts; else echo "127.0.1.1 $NOME" >> /etc/hosts; fi
rm -f /etc/machine-id /var/lib/dbus/machine-id
systemd-machine-id-setup >/dev/null; ln -sf /etc/machine-id /var/lib/dbus/machine-id
if [ -d /etc/ssh ]; then rm -f /etc/ssh/ssh_host_*; ssh-keygen -A >/dev/null 2>&1 || true; fi
make-ssl-cert generate-default-snakeoil --force-overwrite >/dev/null 2>&1 || true
rm -f /etc/xrdp/rsakeys.ini; xrdp-keygen xrdp auto >/dev/null 2>&1 || true
echo "$NOME $MAC $(date -Is)" > "$MARCA"
# --no-block: este serviço roda ANTES do xrdp; esperar por ele aqui travaria os dois.
systemctl --no-block restart NetworkManager 2>/dev/null || true
EOS
chmod 755 /usr/local/sbin/lab-primeiro-boot
cat > /etc/systemd/system/lab-primeiro-boot.service << 'EOS'
[Unit]
Description=Identidade propria da instancia do laboratorio virtual
After=local-fs.target systemd-udev-settle.service
Before=network-online.target xrdp.service

[Service]
Type=oneshot
ExecStart=/usr/local/sbin/lab-primeiro-boot

[Install]
WantedBy=multi-user.target
EOS
systemctl enable lab-primeiro-boot.service >/dev/null

echo "== 4. Rede: DHCP na placa interna, sem vínculo ao MAC da base"
for c in $(nmcli -t -f NAME con show); do nmcli con mod "$c" 802-3-ethernet.mac-address "" 2>/dev/null || true; done
CON=$(nmcli -t -f NAME,DEVICE con show --active | grep ':enp0s3$' | cut -d: -f1 || true)
[ -n "$CON" ] && nmcli con mod "$CON" ipv4.method auto ipv4.addresses "" ipv4.gateway "" ipv4.dns ""

echo "== 5. Sem interface gráfica local (economiza RAM; o acesso é por RDP)"
systemctl set-default multi-user.target >/dev/null

echo "== 6. Limpeza de dados pessoais e segredos"
for h in /home/*; do
  rm -rf "$h"/.mozilla "$h"/snap/firefox "$h"/.cache "$h"/.ssh/known_hosts "$h"/.bash_history "$h"/ipv4-antes-do-dhcp.txt "$h"/*.txt 2>/dev/null || true
done
rm -f /root/.bash_history /etc/hosts.antes-dns
rm -f /var/lib/lab-identidade
truncate -s 0 /etc/machine-id
apt-get clean
journalctl --rotate >/dev/null 2>&1; journalctl --vacuum-time=1s >/dev/null 2>&1 || true
echo "$VERSAO preparada em $(date -Is)" > /etc/lab-versao

echo "== Pronto. A VM vai desligar em 10 s."
sleep 10
systemctl poweroff -i

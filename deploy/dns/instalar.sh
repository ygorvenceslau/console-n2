#!/bin/bash
# Instala o DNS interno do Console N2.
# Executar NO DEBIAN, como vboxuser, dentro de ~/console-n2 com o .venv ativo:
#   bash deploy/dns/instalar.sh
set -euo pipefail
cd "$(dirname "$0")/../.."

echo "== 1. Pacotes e permissões"
sudo apt-get install -y bind9 bind9-utils bind9-dnsutils >/dev/null
sudo install -d -o bind -g bind -m 2775 /var/lib/bind/console
id -nG | grep -qw bind || { echo "ERRO: vboxuser ainda não está no grupo bind. Rode 'sudo usermod -aG bind vboxuser', saia do SSH, entre de novo e repita."; exit 1; }

echo "== 2. Banco e zona inicial (arquivos validados com named-checkzone)"
python manage.py migrate --noinput
python manage.py dns_inicial --sem-reload

echo "== 3. Configuração do BIND (cópia da anterior em /etc/bind/*.antes-console)"
for f in named.conf.options named.conf.local; do
  [ -f /etc/bind/$f.antes-console ] || sudo cp /etc/bind/$f /etc/bind/$f.antes-console
  sudo install -m 644 -o root -g bind deploy/dns/$f /etc/bind/$f
done
sudo named-checkconf /etc/bind/named.conf
sudo systemctl restart named
sleep 2
systemctl is-active named

echo "== 4. Conferência"
dig @192.168.100.10 site.empresa.test A +noall +answer
dig @192.168.100.10 empresa.test MX +noall +answer
dig @192.168.100.10 -x 192.168.100.10 +noall +answer
/usr/sbin/rndc status | head -3
echo "DNS instalado."

#!/bin/bash
# Instala o controle de serviços (iniciar/parar/reiniciar) do Console N2. No Debian, como vboxuser:
#   bash deploy/servicos/instalar.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
sudo install -m 755 -o root -g root deploy/servicos/console-servico /usr/local/sbin/console-servico
sudo install -m 440 -o root -g root deploy/servicos/sudoers-console-servico /etc/sudoers.d/console-servico
sudo visudo -cf /etc/sudoers.d/console-servico
sudo -n /usr/local/sbin/console-servico restart nada 2>&1 | grep -q "fora da lista" && echo "lista fechada: OK"
echo "Controle de serviços instalado."

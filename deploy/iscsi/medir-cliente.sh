#!/bin/bash
# Experimento do incremento 4, no Ubuntu, com o volume iSCSI montado em /mnt/iscsi:
#   sudo bash medir-cliente.sh
# Usa o fio com E/S direta (sem o cache do cliente) e 10 s por cenário. Mede vazão, IOPS e latência
# de cada operação em blocos de 4 KiB e 1 MiB, com 1 pedido por vez (fila 1) e, para 4 KiB, também
# com 16 pedidos em paralelo (fila 16).
# Hipótese: com fila 1, blocos de 4 KiB rendem muito menos MB/s que 1 MiB, porque cada bloco paga a
# ida e volta pela rede virtual até o Debian; aumentar a fila para 16 recupera parte da vazão.
# (O dd do Ubuntu 26.04 é o uutils e não aceita leitura com iflag=direct; por isso o fio.)
set -euo pipefail
mountpoint -q /mnt/iscsi || { echo "monte o volume em /mnt/iscsi antes"; exit 1; }
command -v fio >/dev/null || apt-get install -y fio >/dev/null
ARQ=/mnt/iscsi/fio-teste.bin
printf "%-6s %-8s %-5s %9s %9s %11s %9s\n" bloco operacao fila "MB/s" IOPS "lat.med ms" "p95 ms"
for cenario in "4k write 1" "4k read 1" "1m write 1" "1m read 1" "4k write 16" "4k read 16"; do
  set -- $cenario
  fio --name=t --filename="$ARQ" --size=128M --bs="$1" --rw="$2" --iodepth="$3" --direct=1 \
      --ioengine=libaio --time_based --runtime=10 --group_reporting --output-format=json 2>/dev/null |
  python3 -c '
import json, sys
bs, op, fila = sys.argv[1:4]
j = json.load(sys.stdin)["jobs"][0][op]
lat = j["clat_ns"]
p95 = lat.get("percentile", {}).get("95.000000", 0) / 1e6
nome = "escrita" if op == "write" else "leitura"
mbs, iops, med = j["bw_bytes"] / 1e6, j["iops"], lat["mean"] / 1e6
print("%-6s %-8s %-5s %9.1f %9.0f %11.3f %9.3f" % (bs, nome, fila, mbs, iops, med, p95))
' "$1" "$2" "$3"
done
rm -f "$ARQ"

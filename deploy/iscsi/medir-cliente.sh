#!/bin/bash
# Experimento do incremento 4, no Ubuntu, com o volume iSCSI montado em /mnt/iscsi:
#   sudo bash medir-cliente.sh [repeticoes]
# Escreve e lê 128 MiB com E/S direta (sem cache do cliente) em blocos de 4 KiB e de 1 MiB e
# imprime a vazão de cada execução e a média. Hipótese: blocos de 1 MiB rendem várias vezes mais
# que 4 KiB, porque cada bloco é um comando SCSI que atravessa a rede virtual (latência por operação).
set -uo pipefail
ALVO=/mnt/iscsi/teste-vazao.bin
REP=${1:-3}
mountpoint -q /mnt/iscsi || { echo "monte o volume em /mnt/iscsi antes"; exit 1; }
vazao() { grep -oE '[0-9.,]+ [kMG]B/s' | tail -1 | awk '{gsub(",",".",$1); v=$1; if($2=="kB/s")v/=1000; if($2=="GB/s")v*=1000; printf "%.1f", v}'; }
printf "%-8s %-8s %-4s %10s\n" bloco operacao exec "MB/s"
for bs in 4K 1M; do
  if [ "$bs" = 4K ]; then n=32768; else n=128; fi
  for op in escrita leitura; do
    soma=0
    for i in $(seq 1 "$REP"); do
      if [ "$op" = escrita ]; then
        r=$(LC_ALL=C dd if=/dev/zero of="$ALVO" bs=$bs count=$n oflag=direct conv=fsync 2>&1 | vazao)
      else
        r=$(LC_ALL=C dd if="$ALVO" of=/dev/null bs=$bs count=$n iflag=direct 2>&1 | vazao)
      fi
      printf "%-8s %-8s %-4s %10s\n" "$bs" "$op" "$i" "$r"
      soma=$(awk -v a="$soma" -v b="$r" 'BEGIN{print a+b}')
    done
    printf "%-8s %-8s %-4s %10s\n" "$bs" "$op" "média" "$(awk -v a="$soma" -v n="$REP" 'BEGIN{printf "%.1f", a/n}')"
  done
done
rm -f "$ALVO"

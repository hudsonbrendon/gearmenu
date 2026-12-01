#!/bin/sh
# Monta uma imagem de cartão com a geometria do cartão real (MBR, partição no setor 8192, FAT32, clusters de 32 KB).
# uso: mkimg.sh PASTA_DE_CONTEUDO SAIDA.img
set -e
SRC="$1"; IMG="$2"; rm -f "$IMG"
${PY:-python3 -I} - "$IMG" <<'PY'
import struct, sys
total, start, size = 7577600, 8192, 7569408
with open(sys.argv[1], 'wb') as f:
    f.truncate(total * 512)
    mbr = bytearray(512)
    mbr[446:462] = struct.pack('<B3sB3sII', 0, b'\xfe\xff\xff', 0x0C, b'\xfe\xff\xff', start, size)
    mbr[510:512] = b'\x55\xaa'
    f.write(mbr)
PY
DEV=$(hdiutil attach -nomount -imagekey diskimage-class=CRawDiskImage "$IMG" 2>/dev/null | head -1 | awk '{print $1}')
newfs_msdos -F 32 -c 64 -v GGSIM /dev/r${DEV#/dev/}s1 >/dev/null 2>&1
diskutil mount ${DEV}s1 >/dev/null
rsync -a "$SRC"/ /Volumes/GGSIM/
dot_clean -m /Volumes/GGSIM
diskutil eject $DEV >/dev/null

"""ihx do SDCC -> gearmenu.mso: imagem de sistema de exatamente 32 KB, como o "Update OS" exige.
uso: mkmso.py entrada.ihx saida.mso"""
import sys
from pathlib import Path
mem = bytearray(b'\xff' * 0x8000); top = 0
for line in Path(sys.argv[1]).read_text().splitlines():
    if not line.startswith(':'): continue
    n, addr, typ = int(line[1:3], 16), int(line[3:7], 16), int(line[7:9], 16)
    if typ: continue
    assert addr + n <= 0x8000, 'código fora dos 32 KB: %04X' % addr
    mem[addr:addr + n] = bytes.fromhex(line[9:9 + n * 2]); top = max(top, addr + n)
assert top <= 0x7F00, 'código passou de 0x7F00 (ali ficam registradores da fita): %04X' % top
assert mem[0] == 0xC3 and mem[0x80:0x84] == b'EDOS', 'cabeçalho de sistema inválido'
assert len(mem) == 0x8000
Path(sys.argv[2]).write_bytes(mem)
print('gearmenu.mso: 32 KB, código até %04X (%d bytes livres)' % (top, 0x7F00 - top))

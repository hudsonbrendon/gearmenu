"""ihx do SDCC -> gearmenu.gg: imagem de 32 KB + bytes de sonda + cabeçalho SEGA + soma.
uso: mkrom.py entrada.ihx saida.gg [pagina_extra.bin ...]"""
import struct, sys
from pathlib import Path

def ihx(path):
    mem = bytearray(b'\xff' * 0x8000); top = 0
    for line in Path(path).read_text().splitlines():
        if not line.startswith(':'): continue
        n, addr, typ = int(line[1:3], 16), int(line[3:7], 16), int(line[7:9], 16)
        if typ: continue
        assert addr + n <= 0x8000, 'código fora dos 32 KB: %04X' % addr
        mem[addr:addr + n] = bytes.fromhex(line[9:9 + n * 2]); top = max(top, addr + n)
    return mem, top

rom, top = ihx(sys.argv[1])
assert top <= 0x7F00, 'código passou de 0x7F00 (%04X)' % top
rom[0x7F00], rom[0x7F01] = 0x47, 0x4D               # sonda: num emulador comum lê-se isto em 0x7F00/0x7F01
extra = b''.join((lambda d: d.ljust(-(-len(d) // 0x4000) * 0x4000, b'\xff'))(Path(p).read_bytes()) for p in sys.argv[3:])
rom = bytearray(bytes(rom) + extra)
size = len(rom)
code = {0x8000: 0xC, 0x10000: 0xE, 0x20000: 0xF, 0x40000: 0x0, 0x80000: 0x1, 0x100000: 0x2}
while size not in code: rom += b'\xff' * 0x4000; size = len(rom)
rom[0x7FF0:0x7FF8] = b'TMR SEGA'
rom[0x7FF8:0x7FFA] = b'\x00\x00'
rom[0x7FFC:0x7FFF] = b'\x00\x00\x00'
rom[0x7FFF] = 0x70 | code[size]                      # Game Gear internacional
rom[0x7FFA:0x7FFC] = struct.pack('<H', (sum(rom[:0x7FF0]) + sum(rom[0x8000:])) & 0xFFFF)
Path(sys.argv[2]).write_bytes(rom)
print('gearmenu.gg: %d KB, código até %04X (%d bytes livres)' % (size // 1024, top, 0x7F00 - top))

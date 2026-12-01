"""Gera build/assets.c: fonte e ícones como tiles do VDP (4 planos) e o logotipo (2 planos, tools/logo.py).
Cores dos tiles (índices na paleta): 0 fundo, 1 texto, 2 apagado, 3 destaque, 4-7 ícones."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import logo as biglogo

ROOT = Path(__file__).resolve().parent.parent
ICONS = {
    'full':   ["........", "3333333.", "3333333.", "3333333.", "3333333.", "3333333.", "3333333.", "........"],
    'empty':  ["........", "2222222.", "2.....2.", "2.....2.", "2.....2.", "2.....2.", "2222222.", "........"],
    'folder': ["........", ".444....", "4444444.", "4555554.", "4444444.", "4444444.", "4444444.", "........"],
    'gg':     ["........", "5555555.", "5666655.", "5666655.", "5666655.", "5757555.", "5555555.", "........"],
    'sms':    ["........", ".77777..", ".71117..", ".71117..", ".77777..", ".77777..", ".7.7.7..", "........"],
    'sg':     ["........", ".66666..", ".61116..", ".61116..", ".66666..", ".66666..", ".6.6.6..", "........"],
    'up':     ["........", "...2....", "..222...", ".22222..", "2222222.", "........", "........", "........"],
    'down':   ["........", "........", "2222222.", ".22222..", "..222...", "...2....", "........", "........"],
}

def tile_bytes(rows):
    out = bytearray()
    for r in rows:
        px = [int(c, 16) if c != '.' else 0 for c in r]
        for plane in range(4):
            out.append(sum(((px[x] >> plane) & 1) << (7 - x) for x in range(8)))
    return bytes(out)

def carr(name, data):
    body = ','.join(str(b) for b in data)
    return 'const unsigned char %s[] = {%s};\n' % (name, body)

font = (ROOT / 'assets/font.bin').read_bytes()
gfx = b''.join(tile_bytes(ICONS[k]) for k in ('full', 'empty', 'folder', 'gg', 'sms', 'sg', 'up', 'down'))
bt, bm = biglogo.tiles()
assert len(bt) // 16 <= 128, 'logotipo grande não cabe nos tiles 320-447'
out = '/* gerado por tools/gfx.py */\n' + carr('font_bin', font) + carr('gfx_tiles', gfx) + 'const unsigned int gfx_len = %d;\n' % len(gfx)
out += carr('logo_tiles', bt) + carr('logo_map', bm) + 'const unsigned int logo_len = %d;\nconst unsigned char logo_w = %d, logo_h = %d;\n' % (len(bt), biglogo.BW // 8, biglogo.BH // 8)
Path(sys.argv[1]).write_text(out)

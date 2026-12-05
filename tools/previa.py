"""Prévia dos temas do cartão: o firmware de verdade, no simulador, com cada tema do themes.gmc numa lista com capa e
na tela do jogo. Sai uma imagem só (GEARMENU/temas.png), para ver os temas no computador antes de levar o cartão.
uso como módulo: previa.render(bytes_do_themes_gmc, caminho_do_gearmenu_gg, saida_png)"""
import re, struct, sys, tempfile
from pathlib import Path
from PIL import Image, ImageDraw
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sim, fatimg, mkfixture

ROOT = Path(__file__).resolve().parent.parent
N_THEMES = int(re.search(r'#define N_THEMES (\d+)', (ROOT / 'src/ui.h').read_text()).group(1))   # os do cartão vêm depois

def cfg(theme):                                  # ajustes do Gear Menu na FRAM: tema, abertura e música desligadas
    b = bytearray([0x47, 0x4D, 1, theme, 0, 0, 2, 0]); x = 0xA5
    for v in b[:7]: x ^= v
    b[7] = x
    return bytes(b)

def screens(fw, img, theme):
    s = sim.Sim(fw, img); s.sram[1][0x3800:0x3808] = cfg(theme); s.sram[1][0x201:0x203] = b'\x55\xaa'
    def fr(n):
        for _ in range(n): s.frame()
    def tap(k, n=1):
        for _ in range(n): s.buttons(k); fr(4); s.buttons(''); fr(10)
    fr(200); tap('1'); fr(90); tap('D', 2); fr(40); a = s.shot(scale=2)
    tap('1'); fr(60); b = s.shot(scale=2)
    return a, b

def render(pack, fw, out):
    names = [pack[512 + i * 44:512 + i * 44 + 12].split(b'\0')[0].decode() for i in range(struct.unpack_from('<H', pack, 8)[0])]
    fw = Path(fw).read_bytes()
    with tempfile.TemporaryDirectory() as tmp:
        card = mkfixture.build(Path(tmp) / 'card', packs=True)
        (card / 'GEARMENU' / 'themes.gmc').write_bytes(pack)
        img = str(Path(tmp) / 'card.img'); fatimg.build(str(card), img)
        shots = [screens(fw, img, N_THEMES + i) for i in range(len(names))]
    sheet = Image.new('RGB', (2 * 330 + 10, len(names) * 330 + 10), (32, 32, 32)); d = ImageDraw.Draw(sheet)
    for i, (name, (a, b)) in enumerate(zip(names, shots)):
        y = 10 + i * 330
        d.text((10, y), name, (230, 230, 230))
        sheet.paste(a, (10, y + 18)); sheet.paste(b, (340, y + 18))
    sheet.save(out)
    return out

def builtin(fw, out, cols=4):
    """Folha com os temas do firmware (docs/temas.png): a lista de uma pasta com capas em cada um."""
    names = re.search(r'theme_names\[N_THEMES\] = \{(.*?)\};', (ROOT / 'src/themes.c').read_text(), re.S).group(1)
    names = re.findall(r'"([^"]+)"', names)
    fw = Path(fw).read_bytes()
    with tempfile.TemporaryDirectory() as tmp:
        card = mkfixture.build(Path(tmp) / 'card', packs=True)
        img = str(Path(tmp) / 'card.img'); fatimg.build(str(card), img)
        shots = [screens(fw, img, i)[0] for i in range(len(names))]
    rows = -(-len(names) // cols)
    sheet = Image.new('RGB', (cols * 330 + 10, rows * 318 + 10), (32, 32, 32)); d = ImageDraw.Draw(sheet)
    for i, (name, a) in enumerate(zip(names, shots)):
        x, y = 10 + (i % cols) * 330, 10 + (i // cols) * 318
        d.text((x, y), '%d. %s' % (i + 1, name), (230, 230, 230)); sheet.paste(a, (x, y + 18))
    sheet.save(out)
    return out

if __name__ == '__main__':
    if sys.argv[1] == '--firmware': print(builtin(sys.argv[2], sys.argv[3]))
    else: print(render(Path(sys.argv[1]).read_bytes(), sys.argv[2], sys.argv[3]))

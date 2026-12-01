"""Conteúdo de cartão para os testes, sem nenhuma ROM comercial: os "jogos" são bytes pseudoaleatórios fixos
(só os nomes e os tamanhos lembram um cartão comum), as capas são desenhadas aqui e os cheats saem dos próprios bytes.
uso: mkfixture.py PASTA [--packs] [arquivo para a raiz ...]"""
import io, random, shutil, sys
from pathlib import Path
from PIL import Image, ImageDraw
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cartao

GAMES = [('Game Gear/Aladdin (USA, Europe).gg', 512), ('Game Gear/Columns (USA, Europe).gg', 32), ('Game Gear/Hook (USA).gg', 256),
         ('Game Gear/Shinobi (USA, Europe).gg', 256), ('Game Gear/Sonic The Hedgehog (World) (Rev 1).gg', 256),
         ('Master System/Alex Kidd in Miracle World (UE) (V1.1) [!].sms', 128),
         ('SG 1000/Choplifter (SG-1000) [!].sg', 32), ('SG 1000/Sega Galaga (SG-1000) [!].sg', 16)]

THEME = '[Teste]\n' + '\n'.join('%s = #%s' % kv for kv in zip(cartao.THEME_KEYS, ('201040', 'FFEEDD', '8070A0', 'FF8800', 'FF8800', '201040', '904020', 'FFFFFF')))

def rom(name, kb): return b'\xf3\x18\xfe' + random.Random(name).randbytes(kb * 1024 - 3)     # di / jr $: "jogo" que só fica parado

def cover(name):
    r = random.Random('capa' + name); a, b = [tuple(r.randrange(40, 256) for _ in range(3)) for _ in range(2)]
    im = Image.new('RGB', (cartao.W, cartao.H)); d = ImageDraw.Draw(im)
    for y in range(cartao.H): d.line([(0, y), (cartao.W, y)], tuple((a[i] * (cartao.H - y) + b[i] * y) // cartao.H for i in range(3)))
    d.rectangle([6, 10, cartao.W - 7, 34], outline=(255, 255, 255)); d.text((10, 16), Path(name).stem[:6], (255, 255, 255))
    f = io.BytesIO(); im.save(f, 'PNG'); f.seek(0)
    return cartao.record(f)

def cheats(data):                    # com comparação na página 0, com comparação acima (vale em toda página) e sem comparação
    return [('Vidas infinitas', [(0x1234, data[0x1234] ^ 0xFF, data[0x1234], 1), (0x5678, data[0x5678] ^ 0x5A, data[0x5678], 1)]),
            ('Energia cheia', [(0x0321, data[0x0321] ^ 0x0F, 0, 0)])]

if __name__ == '__main__':
    out = Path(sys.argv[1]); packs = '--packs' in sys.argv
    shutil.rmtree(out, ignore_errors=True); (out / 'SAVE').mkdir(parents=True)
    recs, chts, infos = {}, {}, {}
    for n, (rel, kb) in enumerate(GAMES):
        p = out / rel; p.parent.mkdir(exist_ok=True); data = rom(rel, kb); p.write_bytes(data)
        (out / 'SAVE' / (p.stem + '.srm')).write_bytes(bytes(16384))
        h = cartao.name_hash(p.name); recs[h] = cover(p.name)
        infos[h] = cartao.info_record({'releaseyear': str(1990 + n), 'genre': 'Platform', 'developer': 'Fixture Dev',
                                       'publisher': 'Fixture Soft', 'maxusers': str(1 + n % 2)}, p.stem)
        if n in (1, 2): chts[h] = cartao.cheat_record(cheats(data))
    if packs:
        cartao.write_packs(out / 'GEARMENU', recs, chts, infos)
        (out / 'GEARMENU' / 'themes.gmc').write_bytes(cartao.themes_pack(THEME))
    for extra in sys.argv[2:]:
        if extra != '--packs': shutil.copy(extra, out / Path(extra).name)
    print('%s: %d jogos de teste%s' % (out, len(GAMES), ', com pacotes' if packs else ''))

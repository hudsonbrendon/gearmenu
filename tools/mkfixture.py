"""Conteúdo de cartão para os testes, sem nenhuma ROM comercial: os "jogos" são bytes pseudoaleatórios fixos
(só os nomes e os tamanhos lembram um cartão comum), as capas e fotos são desenhadas aqui e os cheats saem dos próprios bytes.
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
GENRES = ['Platform', 'Puzzle', 'Platform', 'Action', 'Platform', 'Platform', 'Shooter', 'Shooter']

THEME = '[Teste]\n' + '\n'.join('%s = #%s' % kv for kv in zip(cartao.THEME_KEYS, ('201040', 'FFEEDD', '8070A0', 'FF8800', 'FF8800', '201040', '904020', 'FFFFFF')))

def rom(name, kb): return b'\xf3\x18\xfe' + random.Random(name).randbytes(kb * 1024 - 3)     # di / jr $: "jogo" que só fica parado

def picture(name, w, h, label):
    r = random.Random(label + name); a, b = [tuple(r.randrange(40, 256) for _ in range(3)) for _ in range(2)]
    im = Image.new('RGB', (w, h)); d = ImageDraw.Draw(im)
    for y in range(h): d.line([(0, y), (w, y)], tuple((a[i] * (h - y) + b[i] * y) // h for i in range(3)))
    d.rectangle([6, 10, w - 7, 34], outline=(255, 255, 255)); d.text((10, 16), label + Path(name).stem[:5], (255, 255, 255))
    f = io.BytesIO(); im.save(f, 'PNG'); f.seek(0)
    return f

def cheats(data):                    # com comparação na página 0, com comparação acima (vale em toda página) e sem comparação
    return [('Vidas infinitas', [(0x1234, data[0x1234] ^ 0xFF, data[0x1234], 1), (0x5678, data[0x5678] ^ 0x5A, data[0x5678], 1)]),
            ('Energia cheia', [(0x0321, data[0x0321] ^ 0x0F, 0, 0)])]

def build(out, packs=False, extra=()):
    out = Path(out); shutil.rmtree(out, ignore_errors=True); (out / 'SAVE').mkdir(parents=True)
    recs, chts, infos, shots, games, descs = {}, {}, {}, {}, [], {}
    for n, (rel, kb) in enumerate(GAMES):
        p = out / rel; p.parent.mkdir(exist_ok=True); data = rom(rel, kb); p.write_bytes(data)
        (out / 'SAVE' / (p.stem + '.srm')).write_bytes(bytes(16384))
        h = cartao.name_hash(p.name); recs[h] = cartao.record(picture(p.name, cartao.W, cartao.H, 'C'))
        m = {'releaseyear': str(1990 + n % 3), 'genre': GENRES[n], 'developer': 'Fixture Dev', 'publisher': 'Fixture Soft',
             'maxusers': str(1 + n % 2)}
        infos[h] = cartao.info_record(m, p.stem); games.append((rel, m))
        if n in (1, 2):
            ch = cheats(data)
            if n == 1:                   # Columns: 10 cheats, para a lista de dois setores e a rolagem
                ch += [('Extra %d' % k, [(0x0400 + k, data[0x0400 + k] ^ 0x11, 0, 0)]) for k in range(8)]
            chts[h] = cartao.cheat_record(ch)
        if n == 2: descs[h] = cartao.desc_record(' '.join('Linha %d do texto de teste.' % k for k in range(60)))
        if n == 0: descs[h] = cartao.desc_record('Texto curto.\n\nSegundo paragrafo.')
        if n in (0, 2):                  # fotos: Aladdin só a tela de título, Hook as duas
            shots[h] = cartao.shot_record(picture(p.name, 160, 144, 'T')) + \
                (cartao.shot_record(picture(p.name, 160, 144, 'J')) if n == 2 else cartao.shot_record(None))
    if packs:
        cartao.write_packs(out / 'GEARMENU', recs, chts, infos, shots, cartao.colls_pack(games), descs)
        (out / 'GEARMENU' / 'themes.gmc').write_bytes(cartao.themes_pack(THEME))
        (out / 'GEARMENU' / 'saves.gmc').write_bytes(cartao.saves_container())
    for e in extra: shutil.copy(e, out / Path(e).name)
    return out

if __name__ == '__main__':
    packs = '--packs' in sys.argv
    out = build(sys.argv[1], packs, [a for a in sys.argv[2:] if a != '--packs'])
    print('%s: %d jogos de teste%s' % (out, len(GAMES), ', com pacotes' if packs else ''))

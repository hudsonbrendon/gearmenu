"""tools/cartao.py sem console: versões repetidas (qual fica, save em uso, manter.txt, nada se perde), descrição, cheats
do usuário e painel.
uso: test_cartao.py PASTA_DE_TRABALHO"""
import sys, os, shutil, struct
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cartao

if __name__ == '__main__':
    work = Path(sys.argv[1]); shutil.rmtree(work, ignore_errors=True); ok = True
    root, dest = work / 'card', work / 'versoes'
    def check(n, what, t, extra=''):
        global ok
        print('%s. %s: %s %s' % (n, what, 'OK' if t else 'FALHOU', extra)); ok &= bool(t)

    names = ['Columns (Japan) (En) (Rev 1).gg', 'Columns (Japan) (En).gg', 'Columns (USA, Europe).gg',
             'Madou Monogatari III (Japan).gg', 'Madou Monogatari III (Japan) (Rev 1).gg',
             'Sonic & Tails (Japan) (En) (Sample).gg', 'Sonic & Tails (Japan) (En).gg',
             'Ax Battler (USA, Europe) (v2.0) (Beta).gg', 'Ax Battler (USA, Europe).gg', 'Hook (USA).gg']
    (root / 'Game Gear').mkdir(parents=True); (root / 'SAVE').mkdir()
    for i, n in enumerate(names):
        (root / 'Game Gear' / n).write_bytes(bytes([i]) * 1024)
        (root / 'SAVE' / (n[:-3] + '.srm')).write_bytes(bytes(16384))
    (root / 'SAVE' / 'Sonic & Tails (Japan) (En) (Sample).srm').write_bytes(b'\x01' + bytes(16383))     # save em uso
    before = {p.name: p.read_bytes() for p in (root / 'Game Gear').iterdir()}
    files = sorted((root / 'Game Gear').iterdir())
    moved, by_save, by_list = cartao.prune_versions(root, files, dest, {'ax battler (usa, europe) (v2.0) (beta).gg'})
    left = sorted(p.name for p in (root / 'Game Gear').iterdir())
    want = ['Ax Battler (USA, Europe) (v2.0) (Beta).gg', 'Ax Battler (USA, Europe).gg', 'Columns (USA, Europe).gg', 'Hook (USA).gg',
            'Madou Monogatari III (Japan) (Rev 1).gg', 'Sonic & Tails (Japan) (En) (Sample).gg', 'Sonic & Tails (Japan) (En).gg']
    check(1, 'fica a versão principal; save em uso e manter.txt seguram a sua', left == want and by_save == ['Sonic & Tails (Japan) (En) (Sample).gg']
          and by_list == ['Ax Battler (USA, Europe) (v2.0) (Beta).gg'], left)
    out = {p.name: p.read_bytes() for p in (dest / 'Game Gear').iterdir()}
    check(2, 'as que saíram estão inteiras no Mac, com o .srm', len(moved) == 3 and all(out[n] == before[n] for n in out)
          and len(out) + len(left) == len(names) and (dest / 'SAVE' / 'Columns (Japan) (En).srm').exists()
          and not (root / 'SAVE' / 'Columns (Japan) (En).srm').exists(), sorted(out))
    m2 = cartao.prune_versions(root, sorted((root / 'Game Gear').iterdir()), dest, {'ax battler (usa, europe) (v2.0) (beta).gg'})[0]
    check(3, 'rodar de novo não tira mais nada', m2 == [])

    r = cartao.desc_record('Primeiro paragrafo com um texto que precisa quebrar em varias linhas.\n\nSegundo “com aspas”.')
    lines = [r[s * 512 + i * 20:s * 512 + i * 20 + 20].decode() for s in range(4) for i in range(25)][:struct.unpack_from('<H', r, 500)[0]]
    check(4, 'descrição quebrada em linhas de 20, só ASCII', len(r) == 2048 and all(len(l) == 20 for l in lines)
          and lines[0].rstrip() == 'Primeiro paragrafo' and '' in [l.strip() for l in lines] and '"com aspas".' in ''.join(lines), lines[:4])
    long = cartao.desc_record('palavra ' * 1000); n = struct.unpack_from('<H', long, 500)[0]
    check(5, 'descrição longa cortada em 100 linhas', n == 100 and long[3 * 512 + 24 * 20:3 * 512 + 25 * 20].startswith(b'(...)'), n)

    mine, warn = cartao.user_cheats('[Hook (USA)]\nVidas = 00A-1BC-2DE\nDois = 00A-1BC + 01B-2CD-3EF\nRuim = XYZ\n')
    check(6, 'cheats.txt: códigos válidos entram, inválidos viram aviso', len(mine['hook (usa)']) == 2 and len(mine['hook (usa)'][1][1]) == 2
          and len(warn) == 1, warn)

    gm = root / 'GEARMENU'; gm.mkdir()
    cartao.painel(gm, root, {'nums': [('jogos', 7)], 'moved': moved, 'by_save': by_save, 'by_list': by_list,
                             'no_cover': ['Hook (USA).gg'], 'no_desc': [], 'warn': warn}, str(work / 'bk'))
    page = (gm / 'painel.html').read_text()
    check(7, 'painel', 'Cartão do Gear Menu' in page and 'Columns (Japan) (En).gg' in page and 'tem save em uso' in page
          and (work / 'bk' / 'painel.html').exists() and '{' not in page.split('</style>')[1])
    shutil.rmtree(work)
    print('RESULTADO:', 'OK' if ok else 'FALHOU'); sys.exit(0 if ok else 1)

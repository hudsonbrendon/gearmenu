"""Pasta grande, embaralhada e em ordem:
 1. embaralhada, o console ordena só pelas 3 primeiras letras: a lista sai agrupada, mas não em ordem de verdade;
 2. gravada em ordem (o que tools/cartao.py faz no cartão), a lista sai na ordem alfabética completa e abre mais depressa;
 3. só no macOS (precisa montar a imagem): cartao.sort_dirs numa imagem embaralhada deixa as entradas da FAT em ordem.
uso: test_sort.py GEARMENU.gg PASTA_DE_TRABALHO"""
import sys, os, random, shutil, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim, fatimg, cartao
from test_save import Fat, NOINTRO
from pathlib import Path

WORDS = ['Aladdin', 'Alex Kidd', 'Alien', 'Batman', 'Battle', 'Columns', 'Cool Spot', 'Sonic', 'Sonic Chaos', 'Sonia', 'Super Golf',
         'Super Kick', 'Supra', 'Shinobi', 'Shining', 'Tails', 'Tale Spin', 'Wonder Boy', 'World Cup', 'Zool']
N = 400

def content(d):
    shutil.rmtree(d, ignore_errors=True); (d / 'Game Gear').mkdir(parents=True); (d / 'SAVE').mkdir()
    names = ['%s %03d.gg' % (WORDS[i % len(WORDS)], i) for i in range(N)]
    for n in names: (d / 'Game Gear' / n).write_bytes(b'\xf3\x18\xfe' + bytes(1021))
    return sorted(n[:-3] for n in names)

def listing(rom, img):
    """(nomes na ordem em que o console mostra, quadros para abrir a pasta)"""
    s = sim.Sim(rom, img); s.sram[1][0x3800:0x3808] = NOINTRO; s.sram[1][0x201:0x203] = b'\x55\xaa'
    def fr(n):
        for _ in range(n): s.frame()
    def tap(k): s.buttons(k); fr(4); s.buttons(''); fr(10)
    fr(200); f0 = s.frames; s.buttons('1'); fr(4); s.buttons('')
    while s.frames < f0 + 3000 and ('/%d' % N) not in ' '.join(s.text(base=0)): fr(1)
    took = s.frames - f0; shown = {}
    while True:                                   # desce de página em página; o cursor fica na última linha da janela
        fr(12); scr = s.text(base=0); cur = int(scr[16].split('/')[0].split()[-1]) - 1; top = max(0, cur - 13)
        for i, r in enumerate(scr[1:15]):
            if r[1:20].strip(): shown[top + i] = r[1:20].rstrip()
        if cur == N - 1: break
        tap('R')
    return [shown.get(i) for i in range(N)], took

if __name__ == '__main__':
    rom = open(sys.argv[1], 'rb').read(); work = Path(sys.argv[2]); ok = True
    want = content(work / 'src')
    fatimg.build(str(work / 'src'), str(work / 'mix.img'), shuffle=7)
    fatimg.build(str(work / 'src'), str(work / 'ord.img'))
    a, ta = listing(rom, str(work / 'mix.img')); b, tb = listing(rom, str(work / 'ord.img'))
    t = sorted(a) == want and a != want and [x[:3].upper() for x in a] == sorted(x[:3].upper() for x in want)
    print('1. embaralhada: %d itens, agrupados por 3 letras mas fora de ordem (%s); abre em %d quadros' % (len(a), 'como esperado' if t else 'INESPERADO', ta)); ok &= t
    t = b == want and tb < ta
    print('2. em ordem no cartão: lista %s a ordem alfabética completa; abre em %d quadros (%.1fx mais rápido)' % ('segue' if b == want else 'NÃO segue', tb, ta / max(1, tb))); ok &= t
    if sys.platform == 'darwin':
        dev = subprocess.run(['hdiutil', 'attach', '-nomount', '-imagekey', 'diskimage-class=CRawDiskImage', str(work / 'mix.img')],
                             capture_output=True, text=True, check=True).stdout.split()[0]
        try:
            subprocess.run(['diskutil', 'mount', dev + 's1'], check=True, capture_output=True)
            vol = Path('/Volumes/GGSIM'); before = os.listdir(vol / 'Game Gear')
            n1 = cartao.sort_dirs(vol); n2 = cartao.sort_dirs(vol)
        finally: subprocess.run(['diskutil', 'eject', dev], capture_output=True)
        fat = Fat(str(work / 'mix.img')); c, _ = fat.find('Game Gear'); disk = [n[:-3] for n, cl, sz in fat.entries(c) if n.endswith('.gg')]
        t = before != sorted(before) and n1 == 1 and n2 == 0 and disk == want
        print('3. cartao.sort_dirs no cartão montado: FAT em ordem %s | pastas mexidas: %d, depois %d' % ('SIM' if disk == want else 'NÃO', n1, n2)); ok &= t
        c, _ = listing(rom, str(work / 'mix.img')); t = c == want
        print('   e o console passa a listar em ordem:', 'SIM' if t else 'NÃO'); ok &= t
    else: print('3. cartao.sort_dirs no cartão montado: pulado (só no macOS)')
    shutil.rmtree(work)
    print('RESULTADO:', 'OK' if ok else 'FALHOU'); sys.exit(0 if ok else 1)

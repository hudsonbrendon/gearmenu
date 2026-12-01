"""Teste com o acervo completo: pasta de ~490 jogos (tempo de leitura e ordem conferida por oráculo)
e carga de um jogo de 1 MB (flash == arquivo). uso: test_full.py GEARMENU.gg IMAGEM_COMPLETA"""
import sys, os, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim
from test_save import Fat, NOINTRO

GAME = 'Virtua Fighter Animation (USA, Europe).gg'

def rows(s): return [r[1:].rstrip() for r in s.text(base=0)[1:15]]

if __name__ == '__main__':
    rom = open(sys.argv[1], 'rb').read(); img = sys.argv[2]; work = img + '.run'
    subprocess.run(['cp', '-c', img, work], check=True)
    fat = Fat(work); c, _ = fat.find('Game Gear')
    names = [n for n, cl, sz in fat.entries(c) if n.lower().endswith(('.gg', '.sms', '.sg')) and not n.startswith('.')]
    order = sorted(range(len(names)), key=lambda i: (names[i][:3].upper(), i))       # a regra do firmware: 3 letras, depois a ordem do cartão
    want = [os.path.splitext(names[i])[0][:19].rstrip() for i in order]
    s = sim.Sim(rom, work); s.sram[1][0x3800:0x3808] = NOINTRO; s.sram[1][0x201:0x203] = b'\x55\xaa'
    def frames(n):
        for _ in range(n): s.frame()
    def tap(k, n=1):
        for _ in range(n): s.buttons(k); frames(4); s.buttons(''); frames(8)
    frames(200); tap('1')
    t0 = s.frames
    while s.frames - t0 < 900 and not rows(s)[0].strip(): frames(5)
    while s.frames - t0 < 900 and 'LENDO' in ' '.join(s.text(base=0)): frames(5)
    frames(30)
    print('pasta com %d jogos listada em %.1f s' % (len(names), (s.frames - t0) / 59.92))
    first = rows(s); ok = first == want[:14]
    print('primeiras 14 em ordem:', 'OK' if first == want[:14] else 'DIFERENTE\n  tela: %s\n  esperado: %s' % (first[:4], want[:4]))
    tap('U'); frames(60); last = rows(s); ok &= last == want[-14:]
    print('últimas 14 em ordem:', 'OK' if last == want[-14:] else 'DIFERENTE\n  tela: %s\n  esperado: %s' % (last[-4:], want[-4:]))
    pos = [names[i] for i in order].index(GAME); back = len(names) - 1 - pos
    tap('U', back); frames(40)
    sel = ' '.join(s.text(base=0)[15].split())
    print('selecionado:', sel)
    tap('1'); frames(40); tap('1')
    data = open(os.path.join(os.path.dirname(img), '..', 'ref', 'x'), 'rb').read() if False else None
    while s.frames < 9000 and not (s.programmed and not s.regs_on and s.cfg & 0x20 and s.m.pc < 0x4000): frames(20)
    c2, size = fat.find('Game Gear/' + GAME); blob = b''.join(fat.sec(l) for l in fat.lbas(c2, (size + 511) // 512))[:size]
    same = bytes(s.flash[:size]) == blob
    rec = bytes(s.sram[1][:0x80]).split(b'\0')[0]
    print('jogo de %d KB: flash %s o arquivo; %d setores de 8 KB apagados; registro %s; alertas %s; carga em %.0f s simulados'
          % (size // 1024, '==' if same else '!=', len(set(s.erased)), rec, s.fatal[:1], (s.frames) / 59.92))
    ok &= same and not s.fatal and rec == GAME.encode()
    os.remove(work)
    print('RESULTADO:', 'OK' if ok else 'FALHOU'); sys.exit(0 if ok else 1)

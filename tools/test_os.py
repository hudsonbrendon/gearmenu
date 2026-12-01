"""Gear Menu como SISTEMA da fita (gearmenu.mso nas páginas 04-05 da área de sistema), no simulador:
 1. parte direto no menu e lista o cartão;
 2. carrega um jogo: flash de jogo == arquivo, registro certo, disparo certo, área de sistema intacta;
 3. "desliga e liga": o menu volta sozinho (o jogo não o apagou) e "Jogo na flash" dispara sem regravar nada.
uso: test_os.py GEARMENU.mso IMAGEM_SD"""
import sys, subprocess, os, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim
from test_save import Fat, NOINTRO

LAUNCH = [(0xFFFD, 0), (0xFFFE, 1), (0xFFFF, 2), (0xFFFA, 2), (0xFFFB, 2), (0xFFFC, 2), (0xFFF8, 0x20), (0xFFF9, 0)]

def launched(s): return not s.regs_on and s.cfg & 0x20 and s.area[0] == 2 and s.m.pc < 0x4000
def last_launch(s):
    i = max((k for k, (a, v) in enumerate(s.regwrites) if a == 0xFFFA), default=None)
    return None if i is None else s.regwrites[i - 3:i + 5]

if __name__ == '__main__':
    mso = open(sys.argv[1], 'rb').read(); img = sys.argv[2]; work = img + '.run'; ok = True
    subprocess.run(['cp', '-c', img, work], check=True)
    fat = Fat(work); c, size = fat.find('Game Gear/Hook (USA).gg'); game = b''.join(fat.sec(l) for l in fat.lbas(c, size // 512))
    s = sim.Sim(None, work, os_image=mso); s.sram[1][0x3800:0x3808] = NOINTRO; s.sram[1][0x201:0x203] = b'\x55\xaa'
    sys0 = hashlib.sha1(s.sysflash).hexdigest()
    def fr(n):
        for _ in range(n): s.frame()
    def tap(k, n=1):
        for _ in range(n): s.buttons(k); fr(4); s.buttons(''); fr(10)
    def scr(): return ' / '.join(r.strip() for r in s.text(base=0) if r.strip(' .'))
    fr(220); root = scr()
    t = 'GEAR MENU' in root and 'Game Gear' in root and s.area[:2] == [0, 0] and s.bank[:2] == [4, 5]
    print('1. parte no menu como sistema:', 'OK' if t else 'FALHOU', '|', root[:60]); ok &= t
    tap('1'); fr(90); tap('D', 2); tap('1'); fr(60); tap('1'); fr(20)
    while s.frames < 4000 and not launched(s): fr(20)
    rec = bytes(s.sram[1][:0x80]).split(b'\0')[0]
    t = bytes(s.flash[:size]) == game and rec == b'Hook (USA).gg' and last_launch(s) == LAUNCH and not s.fatal \
        and hashlib.sha1(s.sysflash).hexdigest() == sys0 and not s.syserased
    print('2. carga: flash == arquivo %s | registro %s | disparo %s | sistema intacto %s | alertas %s' %
          (bytes(s.flash[:size]) == game, rec, last_launch(s) == LAUNCH, hashlib.sha1(s.sysflash).hexdigest() == sys0, s.fatal[:1])); ok &= t
    s2 = sim.Sim(bytes(s.flash), work, os_image=mso); s2.sram = s.sram; s = s2          # desliga e liga: flash e FRAM ficam
    fr(220); root = scr(); t = 'GEAR MENU' in root
    tap('S'); fr(30); tap('D', 2); tap('1'); fr(40)
    while s.frames < 600 and not launched(s): fr(10)
    t &= launched(s) and s.programmed == 0 and not s.erased and last_launch(s) == LAUNCH and not s.fatal and bytes(s.flash[:size]) == game
    print('3. religado: menu de volta %s | "Jogo na flash" disparou %s | nada regravado %s' % ('GEAR MENU' in root, launched(s), s.programmed == 0 and not s.erased)); ok &= t
    os.remove(work)
    print('RESULTADO:', 'OK' if ok else 'FALHOU'); sys.exit(0 if ok else 1)

"""Interface no simulador, sobre o cartão de teste preparado:
 som do menu, pulo por letra (2 + lado), favoritos além de 8 (com rolagem e migração da versão antiga),
 cheats lembrados por jogo, tema vindo do cartão e a tela Sobre com o logotipo.
uso: test_ui.py GEARMENU.gg IMAGEM_PREPARADA"""
import sys, os, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim, mkfixture
from test_save import Fat, NOINTRO
from cartao import name_hash, themes_pack

if __name__ == '__main__':
    rom = open(sys.argv[1], 'rb').read(); img = sys.argv[2]; work = img + '.ui'; ok = True
    sim.clone(img, work)
    fat = Fat(work); ggdir, _ = fat.find('Game Gear')
    def boot(sram=None, pre=None):
        s = sim.Sim(rom, work)
        if sram: s.sram = sram
        else: s.sram[1][0x3800:0x3808] = NOINTRO; s.sram[1][0x201:0x203] = b'\x55\xaa'
        if pre: pre(s)
        return s
    def fr(n):
        for _ in range(n): s.frame()
    def tap(k, n=1):
        for _ in range(n): s.buttons(k); fr(4); s.buttons(''); fr(10)
    def scr(): return ' / '.join(r.strip() for r in s.text(base=0) if r.strip(' .'))
    def sel(): return s.text(base=0)[15].strip()                      # nome do item sob o cursor
    def combo(k): s.buttons('2'); fr(4); s.buttons('2' + k); fr(4); s.buttons('2'); fr(6); s.buttons(''); fr(10)
    def check(n, what, t, extra=''):
        global ok
        print('%s. %s: %s %s' % (n, what, 'OK' if t else 'FALHOU', extra)); ok &= bool(t)

    # ---- favoritos da versão antiga ("GML1") + lixo onde ficam os atalhos novos: migração
    def old(s):
        s.sram[1][0x3000:0x3004] = b'GML1'
        for i in range(16): s.sram[1][0x3008 + i * 126:0x3008 + (i + 1) * 126] = bytes(126)
        rec = struct.pack('<I', ggdir) + b'Shinobi (USA, Europe).gg\0'
        s.sram[1][0x3008 + 8 * 126:0x3008 + 8 * 126 + len(rec)] = rec
        s.sram[1][0x3900:0x4000] = b'\xa5' * 0x700
    s = boot(pre=old); fr(200)
    p1 = s.sram[1]
    check(1, 'migração dos favoritos antigos', bytes(p1[0x3000:0x3004]) == b'GML2' and not any(p1[0x3900:0x3900 + 14 * 126])
          and bytes(p1[0x3008 + 8 * 126 + 4:0x3008 + 8 * 126 + 11]) == b'Shinobi' and bytes(p1[0x3808:0x380C]) == b'GMK2' and not any(p1[0x3810:0x3900])
          and bytes(p1[0x0FFC:0x1000]) == b'GMP1' and not any(p1[0x1000:0x1C00]))

    # ---- som: bipe ao mover, cala sozinho
    n0 = len(s.psg); tap('1'); fr(90); n1 = len(s.psg); tap('D'); fr(20)
    ch0 = [v for _, v in s.psg[n1:] if v & 0x80 and not v & 0x60]   # só o canal 0 (bipe); a música usa o 1 e o 2
    music = [v for _, v in s.psg if v & 0xF0 in (0xA0, 0xC0)]
    check(2, 'som do menu (bipe no canal 0, música nos canais 1 e 2)', n1 > n0 and 0x94 in ch0 and ch0[-1] == 0x9F and music,
          [hex(v) for v in ch0])

    # ---- pulo por letra: Aladdin, Columns, Hook, Shinobi, Sonic
    seq = []
    tap('U'); fr(20)
    for k in 'RRRRLL': combo(k); seq.append(sel()[:3])
    check(3, 'pulo por letra (2 + lado)', seq == ['Col', 'Hoo', 'Shi', 'Ala', 'Shi', 'Hoo'], seq)
    tap('2'); fr(120)
    check(4, 'botão 2 sozinho ainda volta uma pasta', 'GEAR MENU' in scr() and 'Master Syst' in scr(), scr()[:60])

    # ---- favoritos: 22, com rolagem
    def favs(s):
        s.sram[1][0x3000:0x3004] = b'GML2'
        names = ['Aladdin (USA, Europe).gg', 'Columns (USA, Europe).gg', 'Shinobi (USA, Europe).gg', 'Sonic The Hedgehog (World) (Rev 1).gg']
        for i in range(8, 30):
            a = 0x3008 + i * 126 if i < 16 else 0x3900 + (i - 16) * 126
            rec = struct.pack('<I', ggdir) + (b'Hook (USA).gg' if i == 29 else names[i % 4].encode()) + b'\0'
            s.sram[1][a:a + 126] = rec.ljust(126, b'\0')
    s = boot(pre=favs); fr(200); tap('S'); fr(30); tap('D', 4); tap('1'); fr(60)
    first = scr(); tap('U'); fr(60); last = s.text(base=0)[15].strip(); tap('1'); fr(80)
    check(5, '22 favoritos com rolagem', 'Favoritos' in first and 'Hook' not in first and last == 'Hook' and '/ (USA)' in scr() and '* Favorito' in scr(), last)
    tap('S'); fr(40); tap('2'); fr(60)                              # desmarca o 22º e volta à lista
    check(6, 'desmarcar tira da lista', s.sram[1][0x3900 + 13 * 126 + 4] == 0)

    # ---- cheats lembrados (Columns é o 2º jogo da pasta e tem cheats)
    s = boot(); fr(200); tap('1'); fr(90); tap('D'); fr(30); tap('1'); fr(60); tap('D'); fr(40); tap('1'); fr(20); tap('2'); fr(60)
    h = name_hash('Columns (USA, Europe).gg'); tab = bytes(s.sram[1][0x3810:0x3900])
    recs = [struct.unpack_from('<IH', tab, i * 6) for i in range(40)]
    t = (h, 1) in recs
    keep = s.sram; s = boot(sram=keep); fr(200); tap('1'); fr(90); tap('D'); fr(30); tap('1'); fr(60); tap('D'); fr(40)
    star = s.text(base=0)[2].rstrip().endswith('*')
    tap('1'); fr(20); tap('2'); fr(60)
    gone = not any(m for hh, m in (struct.unpack_from('<IH', bytes(s.sram[1][0x3810:0x3900]), i * 6) for i in range(40)))
    check(7, 'cheats lembrados por jogo, inclusive depois de desligar', t and star and gone, (t, star, gone))

    # ---- tema do cartão
    want = themes_pack(mkfixture.THEME)[512 + 12:512 + 44]
    def cram(s): return bytes(s.vdp.cram[0:8]) + bytes(s.vdp.cram[32:40])          # as 4 cores de texto e as 4 das barras
    tap('2'); fr(60); tap('S'); fr(30); tap('L'); fr(20)
    named = 'Teste' in scr(); got = cram(s); tap('2'); fr(40)
    keep = s.sram; s = boot(sram=keep); fr(330)
    check(8, 'tema do cartão (themes.gmc)', named and got == want[0:8] + want[16:24] and keep[1][0x3803] == 12 and cram(s) == got, (named, keep[1][0x3803]))

    # ---- Sobre com o logotipo, e som desligado pelo menu
    tap('S'); fr(30); tap('U'); tap('1'); fr(30)          # Sobre é o último item do menu
    nt = (s.vdp.reg[2] & 0xE) << 10
    big = sum(1 for ty in range(3, 21) for tx in range(6, 26) if (s.vdp.vram[nt + ty * 64 + tx * 2] | (s.vdp.vram[nt + ty * 64 + tx * 2 + 1] & 1) << 8) >= 320)
    check(9, 'Sobre com o logotipo', big > 60 and 'v0.' in scr(), big)
    tap('2'); fr(30); tap('U', 2); tap('1'); fr(10); off = 'Som' in scr() and s.sram is keep     # Som: dois acima de Sobre
    tap('2'); fr(40); n = len(s.psg); tap('D'); tap('U'); fr(20)
    beeps = [v for _, v in s.psg[n:] if v & 0x80 and not v & 0x60]
    check(10, 'som desligado pelo menu', off and not beeps and keep[1][0x3806] == 1, (beeps, keep[1][0x3806]))
    check(11, 'nenhuma escrita rápida demais para o vídeo real', not s.vdp_fast, s.vdp_fast[:3])
    import re                                                       # as cores dos temas no ROM são as do fonte
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src', 'themes.c')).read()
    body = src[src.index('const u16 themes'):src.index('};', src.index('const u16 themes'))]
    body = body.replace('ICONS', re.search(r'#define ICONS (.*)', src).group(1))
    cols = [(int(b) << 8) | (int(g) << 4) | int(r) for r, g, b in re.findall(r'C\((\d+), (\d+), (\d+)\)', body)]
    check(12, 'cores dos temas no ROM iguais às do fonte (SDCC com cores sem azul)', b''.join(v.to_bytes(2, 'little') for v in cols) in rom,
          '%d cores' % len(cols))
    os.remove(work)
    print('RESULTADO:', 'OK' if ok else 'FALHOU'); sys.exit(0 if ok else 1)

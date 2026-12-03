"""Recursos da versão 0.4 no simulador, sobre o cartão de teste preparado (tools/mkfixture.py):
 música de fundo (notas certas, desliga pelo menu e cala antes do jogo), espanhol, coleções, mais jogados, jogo aleatório,
 fotos, cheats além de 8 (o 10º, no 2º setor do registro, corrige a ROM na carga), cópias de save (guardar, restaurar,
 apagar) e a pilha em todos esses caminhos.
uso: test_features.py GEARMENU.gg IMAGEM_PREPARADA"""
import sys, os, re, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim, mkfixture
from test_save import Fat
from cartao import name_hash, apply_cheats

PAT_A = bytes((i * 7 + 3 + (i >> 8)) & 0xFF for i in range(0x4000))
PAT_B = bytes((i * 13 + 1) & 0xFF for i in range(0x4000))

def cfg(theme=0, lang=0, flags=0):                     # ajustes na FRAM: abertura desligada
    b = bytearray([0x47, 0x4D, 1, theme, lang, 0, flags, 0]); x = 0xA5
    for v in b[:7]: x ^= v
    b[7] = x
    return bytes(b)

if __name__ == '__main__':
    rom = open(sys.argv[1], 'rb').read(); img = sys.argv[2]; work = img + '.feat'; ok = True
    data_end = sim.data_end(sys.argv[1])
    sim.clone(img, work)
    lows = []
    def boot(sram=None, pre=None, c=cfg()):
        global s
        if s is not None: lows.append(s.stack_min)
        s = sim.Sim(rom, work)
        if sram: s.sram = sram
        else: s.sram[1][0x3800:0x3808] = c; s.sram[1][0x201:0x203] = b'\x55\xaa'
        if pre: pre(s)
        s.watch_stack(data_end)
        return s
    s = None
    def fr(n):
        for _ in range(n): s.frame()
    def tap(k, n=1):
        for _ in range(n): s.buttons(k); fr(4); s.buttons(''); fr(12)
    def scr(): return ' / '.join(r.strip() for r in s.text(base=0) if r.strip(' .'))
    def check(n, what, t, extra=''):
        global ok
        print('%s. %s: %s %s' % (n, what, 'OK' if t else 'FALHOU', extra)); ok &= bool(t)
    def launched(): return s.programmed and not s.regs_on and s.cfg & 0x20 and s.m.pc < 0x4000
    def until_launch():
        while s.frames < 9000 and not launched(): fr(20)
    fat = lambda: Fat(work)

    # ---- 1. música: a 1ª nota da partitura no canal 1, logo depois da partida
    boot(); fr(200)
    first = next(((a, b) for (_, a), (_, b) in zip(s.psg, s.psg[1:]) if a & 0xF0 == 0xA0), None)
    per = round(3579545 / (32 * 440 * 2 ** ((76 - 69) / 12)))
    check(1, 'música: 1ª nota (Mi 5) no canal 1', first == (0xA0 | per & 15, per >> 4), first)

    # ---- 2. espanhol
    tap('S'); fr(30); tap('D'); tap('R', 2); fr(10); es = 'Espanol' in scr() and 'Colecciones' in scr()
    tap('2'); fr(30); keep = s.sram
    boot(sram=keep); fr(200); tap('S'); fr(30)
    check(2, 'espanhol, e fica guardado', es and keep[1][0x3804] == 2 and 'Colecciones' in scr() and 'Al azar' in scr(), scr()[:70])
    tap('U'); tap('R'); fr(10); tap('2'); fr(30)                  # volta ao português (Idioma: Espanol -> Portugues)

    # ---- 3. coleções e 4. fotos, 5. cópias de save (Hook está "na flash" com o save PAT_A na FRAM)
    def in_flash(s):
        s.sram[0][:] = PAT_A; name = b'Hook (USA).gg\0'; s.sram[1][:len(name)] = name
    boot(sram=None, pre=in_flash); fr(200)
    tap('S'); fr(30); tap('D', 6); tap('1'); fr(60); colls = scr()
    tap('D'); tap('1'); fr(60); plat = scr()
    t = 'Mais jogados' in colls and 'Platform' in colls and 'Shooter' in colls and '1991' in colls and 'Fixture Soft' in colls \
        and 'Aladdin' in plat and 'Alex Kidd in Mirac' in plat and 'Columns' not in plat and '(USA' not in plat
    check(3, 'coleções (gênero, ano, empresa) e a lista de uma delas', t, plat[:80])
    tap('D', 2); tap('1'); fr(90); game = scr()
    check('3b', 'jogo aberto pela coleção', 'Hook ' in game and 'Direita: fotos' in game and 'Esquerda: copias' in game, game[:60])

    nt = lambda: (s.vdp.reg[2] & 0xE) << 10
    def pic_ok():
        cells = [s.vdp.vram[nt() + (3 + 2 + y) * 64 + (6 + 4 + x) * 2] | (s.vdp.vram[nt() + (5 + y) * 64 + (10 + x) * 2 + 1] & 1) << 8
                 for y in range(10) for x in range(12)]
        return cells == [320 + i for i in range(120)] and sum(1 for b in s.vdp.vram[320 * 32:440 * 32] if b) > 1000
    tap('R'); fr(60); t1 = 'Tela de titulo' in scr() and pic_ok(); tap('R'); fr(60); t2 = 'Em jogo' in scr() and pic_ok()
    tap('2'); fr(60)
    check(4, 'fotos: tela de título e em jogo (12x10 tiles)', t1 and t2 and 'Hook ' in scr(), (t1, t2))

    tap('L'); fr(120); empty = scr(); tap('1'); fr(200); msg = scr(); tap('1'); fr(150); one = scr()
    f = fat(); c, size = f.find('GEARMENU/saves.gmc'); lbas = f.lbas(c, size // 512)
    head = f.sec(lbas[1]); body = b''.join(f.sec(l) for l in lbas[2:34])
    t = 'Nova copia' in empty and 'Copia guardada' in msg and 'Copia 1' in one and head[0] == 1 \
        and struct.unpack_from('<IH', head, 1) == (name_hash('Hook (USA).gg'), 1) and body == PAT_A and head[8:21] == b'Hook (USA).gg'
    check(5, 'cópia de save guardada (FRAM -> .srm -> vaga 1)', t, (msg[-40:], head[:8].hex()))
    s.sram[0][:] = PAT_B                                           # "jogou mais": a FRAM mudou
    tap('D'); tap('1'); fr(40); ask = scr(); tap('1'); fr(250); done = scr(); tap('1'); fr(150)
    f = fat(); c, _ = f.find('SAVE/Hook (USA).srm'); srm = b''.join(f.sec(l) for l in f.lbas(c, 32))
    check(6, 'restaurar a cópia: .srm e FRAM voltam a ela', 'Restaurar?' in ask and 'Save restaurado' in done and srm == PAT_A
          and bytes(s.sram[0]) == PAT_A, done[-30:])
    tap('S'); fr(40); tap('1'); fr(200); dele = scr(); tap('1'); fr(150); after = scr()     # o cursor já está na Copia 1
    f = fat(); head = f.sec(lbas[1])
    check(7, 'apagar a cópia', 'Copia apagada' in dele and 'Copia 1' not in after and not any(head), dele[-30:])
    tap('2'); fr(60)

    # ---- 8. cheats além de 8: Columns tem 10; o 10º fica no 2º setor do registro
    tap('2'); fr(60); tap('2'); fr(60); tap('2'); fr(60); tap('2'); fr(60)   # volta ao navegador
    boot(); fr(200); tap('1'); fr(90); tap('D'); fr(30); tap('1'); fr(60); tap('D'); fr(60)
    lst = scr(); tap('D', 9); tap('1'); fr(60); tap('2'); fr(60); tap('1'); fr(20)
    until_launch()
    f = fat(); c, size = f.find('Game Gear/Columns (USA, Europe).gg'); plain = b''.join(f.sec(l) for l in f.lbas(c, size // 512))
    want = apply_cheats(plain, [(0x0400 + 7, plain[0x0400 + 7] ^ 0x11, 0, 0)])
    check(8, 'cheat nº 10 (2º setor) corrige a ROM na carga', 'Extra 7' in lst and launched() and bytes(s.flash[:size]) == want
          and not s.fatal, s.fatal[:1])
    stopped = [v for _, v in s.psg if v & 0xF0 in (0xB0, 0xD0)][-2:]
    check(9, 'música cala antes de entregar o console ao jogo', stopped == [0xBF, 0xDF], [hex(v) for v in stopped])

    # ---- 10. mais jogados (Columns foi jogado acima) e 11. aleatório
    keep = s.sram; boot(sram=keep); fr(200); tap('S'); fr(30); tap('D', 6); tap('1'); fr(60); tap('1'); fr(60); top = scr()
    check(10, 'mais jogados', 'Mais jogados' in top and 'Columns' in top and top.rstrip().split(' / ')[1].endswith('1'), top[:60])
    tap('2'); fr(40); tap('2'); fr(40)
    picks = set()
    for _ in range(4):
        tap('D'); tap('1'); fr(120)                                 # Aleatorio: um abaixo de Colecoes
        g = s.text(base=0)[2].strip(' .')
        if g: picks.add(g.split()[0])
        tap('2'); fr(60); tap('U')
    names = {label.split('/')[1].split()[0] for label, _ in mkfixture.GAMES}
    check(11, 'jogo aleatório abre jogos do cartão', picks and picks <= names, sorted(picks))

    # ---- 12. música desligada pelo menu
    tap('D', 5); tap('1'); fr(20); tap('2'); fr(30); n = len(s.psg); fr(120)
    tones = [v for _, v in s.psg[n:] if v & 0xF0 in (0xA0, 0xC0)]
    check(12, 'música desligada pelo menu (e guardada)', not tones and s.sram[1][0x3806] & 2, len(tones))

    # ---- 15. busca: teclado na tela, "HOO" acha o Hook; 16. descrição com rolagem; 17. contador de partidas
    KB = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 -&."
    kb_at = [0]                                                     # o teclado lembra onde o cursor ficou
    def typ(word):
        at = kb_at[0]
        for ch in word:
            i = KB.index(ch); r0, c0, r1, c1 = at // 10, at % 10, i // 10, i % 10
            for _ in range(abs(r1 - r0)): tap('D' if r1 > r0 else 'U')
            for _ in range(abs(c1 - c0)): tap('R' if c1 > c0 else 'L')
            tap('1'); at = i
        kb_at[0] = at
    tap('S'); fr(30); tap('D', 5); tap('1'); fr(60); kbd = scr()
    typ('HOO'); typed = scr(); tap('S'); fr(400); found = scr()
    tap('1'); fr(120); hook = scr()
    check(15, 'busca por nome (teclado na tela)', 'Buscar' in kbd and '> HOO' in typed and 'Hook' in found and 'Hook ' in hook
          and 'Cima: descricao' in hook, found[:50])
    tap('U'); fr(60); d0 = scr(); tap('D', 20); fr(20); d1 = scr()
    check(16, 'descrição: aparece e rola', 'DESCRICAO' in d0 and 'Linha 0 do' in d0 and 'Linha 0 do' not in d1 and 'Linha' in d1, d1[:60])
    tap('2'); fr(60); tap('2'); fr(60); tap('2'); fr(60)                # volta à lista de resultados e ao teclado
    tap('2', 3); fr(30); typ('COLU'); tap('S'); fr(400); tap('1'); fr(120); col = scr()
    check(17, 'contador de partidas na tela do jogo', 'Columns' in col and 'Jogado 1x' in col, col[-80:])

    # ---- 18. transições: a tela escurece ao trocar e volta às cores do tema
    tap('2'); fr(60); base = bytes(s.vdp.cram[0:8]); seen = set()
    s.buttons('1'); fr(4); s.buttons('')
    for _ in range(30): fr(1); seen.add(bytes(s.vdp.cram[0:8]))
    fr(60)
    check(18, 'transição suave entre telas', len(seen) >= 3 and bytes(s.vdp.cram[0:8]) == base, len(seen))

    lows.append(s.stack_min)
    check(13, 'pilha: folga mínima acima dos dados', min(lows) - data_end >= 48, 'SP mínimo %04X, dados até %04X' % (min(lows), data_end))
    check(14, 'nenhuma escrita rápida demais para o vídeo real', not s.vdp_fast, s.vdp_fast[:3])
    os.remove(work)
    print('RESULTADO:', 'OK' if ok else 'FALHOU'); sys.exit(0 if ok else 1)

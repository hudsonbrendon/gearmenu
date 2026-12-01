"""Cheats no simulador: liga o 1º cheat de um jogo, carrega e confere a flash contra a ROM corrigida por um
oráculo em Python (tools/cartao.py: apply_cheats). Também confere que o resto da carga segue normal.
uso: test_cheats.py GEARMENU.gg IMAGEM_PREPARADA"""
import sys, subprocess, os, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim
from test_save import Fat, NOINTRO
from cartao import name_hash, apply_cheats

def data_end():                                  # fim dos dados do firmware, do mapa do ligador
    import re
    m = re.search(r'([0-9A-F]{8})\s+s__INITIALIZED', open(os.path.join(os.path.dirname(sys.argv[1]), 'gearmenu.map')).read())
    return int(m.group(1), 16) + 2

if __name__ == '__main__':
    DATA_END = data_end()
    rom = open(sys.argv[1], 'rb').read(); img = sys.argv[2]; work = img + '.run'
    sim.clone(img, work)
    fat = Fat(work)
    c, size = fat.find('GEARMENU/cheats.gmc'); pack = b''.join(fat.sec(l) for l in fat.lbas(c, size // 512))
    count = struct.unpack_from('<H', pack, 8)[0]; nidx = (count + 127) // 128
    hashes = list(struct.unpack_from('<%dI' % count, pack, 512))
    c, _ = fat.find('Game Gear'); names = [n for n, cl, sz in fat.entries(c) if n.lower().endswith('.gg')]
    order = sorted(range(len(names)), key=lambda i: (names[i][:3].upper(), i)); names = [names[i] for i in order]
    pos, game = next((i, n) for i, n in enumerate(names) if name_hash(n) in hashes)
    rec = pack[512 * (1 + nidx + hashes.index(name_hash(game))):][:512]
    ncodes = rec[1 + 21]; codes = [struct.unpack_from('<HBBB', rec, 1 + 22 + k * 5) for k in range(ncodes)]
    cheat = rec[1:22].split(b'\0')[0].decode()
    c2, gsize = fat.find('Game Gear/' + game); plain = b''.join(fat.sec(l) for l in fat.lbas(c2, (gsize + 511) // 512))[:gsize]
    want = apply_cheats(plain, codes)
    s = sim.Sim(rom, work); s.sram[1][0x3800:0x3808] = NOINTRO; s.sram[1][0x201:0x203] = b'\x55\xaa'; low = [0xFFFF]
    def fr(n):
        for _ in range(n):
            s.frame()
            if not s.programmed and not s.erased: low[0] = min(low[0], s.m.sp)      # só enquanto o menu roda
    def tap(k, n=1):
        for _ in range(n): s.buttons(k); fr(4); s.buttons(''); fr(10)
    def scr(): return ' / '.join(r.strip() for r in s.text(base=0) if r.strip(' .'))
    fr(200); tap('1'); fr(90); tap('D', pos); tap('1'); fr(60)
    hint = 'Baixo:cheats' in scr()
    tap('D'); fr(40); listed = cheat[:19] in scr() and 'CHEATS' in scr()
    tap('1'); fr(20); on = '*' in s.text(base=0)[2][:2]
    tap('2'); fr(60); tap('1'); fr(20)
    while s.frames < 5000 and not (s.programmed and not s.regs_on and s.cfg & 0x20 and s.m.pc < 0x4000): fr(20)
    flash = bytes(s.flash[:gsize]); diff = [i for i in range(gsize) if plain[i] != want[i]]
    ok = hint and listed and on and flash == want and flash != plain and not s.fatal and low[0] > DATA_END + 64 and not s.vdp_fast
    print('jogo: %s | cheat: "%s" (%d códigos) | bytes que mudam: %s' % (game, cheat, ncodes, ['%05X' % d for d in diff[:6]]))
    print('dica na tela: %s | lista: %s | marcado: %s | flash == ROM corrigida: %s | flash != ROM original: %s | alertas: %s'
          % (hint, listed, on, flash == want, flash != plain, s.fatal[:1]))
    print('pilha: mínimo SP = %04X (dados terminam em %04X)' % (low[0], DATA_END))
    os.remove(work)
    print('RESULTADO:', 'OK' if ok else 'FALHOU'); sys.exit(0 if ok else 1)

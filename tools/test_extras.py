"""Capas, favoritos e recentes no simulador, sobre um cartão preparado por tools/cartao.py.
uso: test_extras.py GEARMENU.gg IMAGEM_PREPARADA"""
import sys, subprocess, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim
from test_save import NOINTRO

if __name__ == '__main__':
    rom = open(sys.argv[1], 'rb').read(); img = sys.argv[2]; work = img + '.run'
    sim.clone(img, work)
    s = sim.Sim(rom, work); s.sram[1][0x3800:0x3808] = NOINTRO; s.sram[1][0x201:0x203] = b'\x55\xaa'
    def fr(n):
        for _ in range(n): s.frame()
    def tap(k, n=1):
        for _ in range(n): s.buttons(k); fr(4); s.buttons(''); fr(10)
    def scr(): return ' / '.join(r.strip() for r in s.text(base=0) if r.strip(' .'))
    ok = True
    fr(60); nt = (s.vdp.reg[2] & 0xE) << 10                          # partida: logotipo grande (tiles 320+) no meio da tela
    big = sum(1 for ty in range(6, 15) for tx in range(8, 24) if (s.vdp.vram[nt + ty * 64 + tx * 2] | (s.vdp.vram[nt + ty * 64 + tx * 2 + 1] & 1) << 8) >= 320)
    fr(140); root = scr(); tap('1'); fr(90); tap('D', 2); fr(40)
    cell = s.vdp.vram[((s.vdp.reg[2] & 0xE) << 10) + (2 + 3) * 64 + (13 + 6) * 2] | (s.vdp.vram[((s.vdp.reg[2] & 0xE) << 10) + (2 + 3) * 64 + (13 + 6) * 2 + 1] & 1) << 8
    print('0. capa já ao lado da lista (sem abrir o jogo):', 'OK' if cell == 320 else 'FALHOU'); ok &= cell == 320
    tap('1'); fr(60)
    cover = sum(1 for i in range(63 * 32) if s.vdp.vram[320 * 32 + i]) > 200          # tiles da capa preenchidos
    v = s.vdp; nt = (v.reg[2] & 0xE) << 10
    t = 'GEARMENU' not in root.upper().replace('GEAR MENU', '') and 'Hook ' in scr() and '/ (USA)' in scr() and cover     # nome e região em linhas separadas
    print('1. pasta GEARMENU escondida, tela do jogo com capa:', 'OK' if t else 'FALHOU'); ok &= t
    tap('S'); fr(40); t = '* Favorito' in scr(); print('2. marcar favorito:', 'OK' if t else 'FALHOU'); ok &= t
    tap('2'); fr(60); back = scr()                                  # de volta à lista: os itens ainda são os da pasta aberta
    t = 'Aladdin' in back and 'Hook' in back and 'GMC' not in back.upper() and 'COVERS' not in back.upper()
    print('2b. de volta à lista depois da tela do jogo, a pasta é a mesma:', 'OK' if t else 'FALHOU', back[:50]); ok &= t
    tap('1'); fr(60)                                                 # volta à tela do Hook para o passo seguinte
    tap('2'); fr(40); tap('S'); fr(30); tap('D', 4); tap('1'); fr(40)
    t = 'Favoritos' in scr() and 'Hook' in scr() and '(USA)' not in scr(); print('3. lista de favoritos (nome limpo):', 'OK' if t else 'FALHOU'); ok &= t
    tap('1'); fr(60); tap('1'); seen = set()
    while s.frames < 4000 and not (s.programmed and not s.regs_on and s.cfg & 0x20 and s.m.pc < 0x4000): fr(2); seen.add(scr())
    rec = bytes(s.sram[1][:0x80]).split(b'\0')[0]
    r0 = bytes(s.sram[1][0x300C:0x3080]).split(b'\0')[0]
    t = rec == b'Hook (USA).gg' and r0 == rec and not s.fatal and not s.sd.writes
    print('4. carga pelo atalho, entra nos recentes, cartão intocado:', 'OK' if t else 'FALHOU', rec, r0, s.fatal[:1]); ok &= t
    t = not s.vdp_fast; print('5. nenhuma escrita rápida demais para o vídeo real:', 'OK' if t else 'FALHOU %s' % s.vdp_fast[:3]); ok &= t
    t = big > 60; print('6. logotipo grande na partida (%d tiles):' % big, 'OK' if t else 'FALHOU'); ok &= t
    t = all('Carregando o jogo' in x and 'Nao desligue' in x for x in seen) and not any('Guardando' in x for x in seen)
    print('7. a carga diz "Carregando o jogo" do começo ao fim, com "Nao desligue":', 'OK' if t else 'FALHOU'); ok &= t
    os.remove(work)
    print('RESULTADO:', 'OK' if ok else 'FALHOU'); sys.exit(0 if ok else 1)

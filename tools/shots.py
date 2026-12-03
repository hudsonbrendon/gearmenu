"""Imagens da documentação, tiradas do simulador: a folha de telas (partida, lista com capa, tela do jogo, foto,
coleções, carga)
e, se pedido, um GIF de demonstração com essas telas em movimento, os cheats, o menu rápido e a troca de tema.
uso: shots.py GEARMENU.gg IMAGEM_PREPARADA SAIDA.png [SAIDA.gif]   (a imagem não é alterada)"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim
from test_save import NOINTRO
from PIL import Image

if __name__ == '__main__':
    rom = open(sys.argv[1], 'rb').read(); work = sys.argv[2] + '.shots'; gif = sys.argv[4] if len(sys.argv) > 4 else None
    sim.clone(sys.argv[2], work)
    s = sim.Sim(rom, work); s.sram[1][0x3800:0x3808] = NOINTRO; s.sram[1][0x201:0x203] = b'\x55\xaa'
    film = []; every = [4]
    def fr(n):
        for _ in range(n):
            s.frame()
            if gif and s.frames >= 40 and s.frames % every[0] == 0: film.append(s.shot(scale=2))     # a partir do logotipo
    def tap(k, n=1, hold=4, rest=10):
        for _ in range(n): s.buttons(k); fr(hold); s.buttons(''); fr(rest)
    shots = []
    fr(60); shots.append(s.shot(scale=2))                         # partida
    fr(160); tap('1'); fr(90); tap('D', 2, rest=26); fr(40); shots.append(s.shot(scale=2))      # lista com capa
    if gif:                                                       # pulo por letra: 2 + direita, 2 + esquerda
        for k in 'RL': s.buttons('2'); fr(4); s.buttons('2' + k); fr(4); s.buttons('2'); fr(6); s.buttons(''); fr(50)
    tap('1'); fr(60); shots.append(s.shot(scale=2))               # tela do jogo
    tap('R'); fr(70); shots.append(s.shot(scale=2))               # fotos: tela de título
    if gif: tap('R'); fr(70)                                      # e em jogo
    tap('2'); fr(50)
    if gif: fr(30); tap('D'); fr(50); tap('1'); fr(40); tap('2'); fr(50)      # cheats: liga o 1º e volta
    tap('2'); fr(60); tap('S'); fr(30); tap('D', 6, rest=16); tap('1'); fr(70)
    shots.append(s.shot(scale=2))                                 # coleções
    if gif: tap('D'); tap('1'); fr(70)                            # abre a 1ª
    tap('2'); fr(40)
    if gif: tap('2'); fr(40)
    tap('2'); fr(60); tap('1'); fr(60); tap('1'); every[0] = 16   # volta ao jogo e joga
    while s.frames < 9000 and s.programmed < 0x14000: fr(2)       # carga pelo meio
    shots.append(s.shot(scale=2))
    cols = 3; rows = -(-len(shots) // cols)
    sheet = Image.new('RGB', (cols * 330 + 10, rows * 298 + 10), (32, 32, 32))
    for i, im in enumerate(shots): sheet.paste(im, (10 + (i % cols) * 330, 10 + (i // cols) * 298))
    sheet.save(sys.argv[3]); print('%s: %d telas' % (sys.argv[3], len(shots)))
    if gif:
        while s.frames < 9000 and not (s.programmed and not s.regs_on and s.cfg & 0x20): fr(2)
        film += [film[-1]] * 6
        t = sim.Sim(rom, work); t.sram = s.sram; s = t; every[0] = 4   # religa: menu rápido, temas e Sobre
        fr(200); tap('S'); fr(40)
        for _ in range(4): tap('R'); fr(30)
        tap('U', 1, rest=16); tap('1'); fr(90)
        film[0].save(gif, save_all=True, append_images=film[1:], duration=[66 if i else 600 for i in range(len(film))], loop=0, optimize=True)
        print('%s: %d quadros, %d KB' % (gif, len(film), os.path.getsize(gif) // 1024))
    os.remove(work)

"""Capturas de tela para a documentação, tiradas do simulador: partida, lista com capa, tela do jogo e carga.
uso: shots.py GEARMENU.gg IMAGEM_PREPARADA SAIDA.png   (a imagem não é alterada)"""
import sys, subprocess, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim
from test_save import NOINTRO
from PIL import Image

if __name__ == '__main__':
    rom = open(sys.argv[1], 'rb').read(); work = sys.argv[2] + '.shots'
    subprocess.run(['cp', '-c', sys.argv[2], work], check=True)
    s = sim.Sim(rom, work); s.sram[1][0x3800:0x3808] = NOINTRO; s.sram[1][0x201:0x203] = b'\x55\xaa'
    def fr(n):
        for _ in range(n): s.frame()
    def tap(k, n=1):
        for _ in range(n): s.buttons(k); fr(4); s.buttons(''); fr(10)
    shots = []
    fr(60); shots.append(s.shot(scale=2))                         # partida
    fr(160); tap('1'); fr(90); tap('D', 2); fr(40); shots.append(s.shot(scale=2))      # lista com capa
    tap('1'); fr(60); shots.append(s.shot(scale=2))               # tela do jogo
    tap('1')
    while s.frames < 4000 and s.programmed < 0x14000: fr(2)       # carga pelo meio
    shots.append(s.shot(scale=2))
    sheet = Image.new('RGB', (len(shots) * 330 + 10, 308), (32, 32, 32))
    for i, im in enumerate(shots): sheet.paste(im, (10 + i * 330, 10))
    sheet.save(sys.argv[3]); os.remove(work)
    print('%s: %d telas' % (sys.argv[3], len(shots)))

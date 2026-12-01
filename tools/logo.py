"""Logotipo "GEAR MENU": letras de traço grosso com duas linhas internas, no espírito do logotipo da SEGA.
Uma só descrição (caminhos em pixels) serve ao firmware (tools/gfx.py) e ao PNG do repositório.
uso: logo.py SAIDA.png [escala]"""
import sys
import numpy as np
from PIL import Image, ImageDraw

W = 8                                    # traço: 2 azul, 1 claro, 2 azul, 1 claro, 2 azul
T, B, M = 4, 28, 16                      # centro dos traços de cima, de baixo e do meio (letras de 32 px de altura)
L, R = 4, 20                             # centro dos traços da esquerda e da direita numa letra de 24 px
LETTERS = {                              # (largura, caminhos); o que passa da linha de base (y=32) é cortado
    'G': (24, [[(24, T), (L, T), (L, B), (R, B), (R, M), (11, M)]]),
    'E': (24, [[(24, T), (L, T), (L, B), (24, B)], [(L, M), (21, M)]]),
    'A': (24, [[(L, 36), (L, T), (R, T), (R, 36)], [(L, M + 2), (R, M + 2)]]),
    'R': (24, [[(L, 36), (L, T), (16, T), (16, M), (L, M)], [(12, M), (R, M), (R, 36)]]),
    'M': (32, [[(L, 36), (L, T), (28, T), (28, 36)], [(16, T), (16, 36)]]),
    'N': (24, [[(L, 36), (L, T), (R, T), (R, 36)]]),
    'U': (24, [[(L, 0), (L, B), (R, B), (R, 0)]]),
}
GAP, LINE = 3, 40                        # entre letras; distância entre as duas linhas
WORDS = ('GEAR', 'MENU')

def width(word): return sum(LETTERS[c][0] for c in word) + GAP * (len(word) - 1)
BW = -(-max(width(w) for w in WORDS) // 16) * 16        # bloco com número par de tiles: centra na janela de 20
BH = LINE + 32

def roles():
    """Matriz BH x BW: 0 fundo (e linhas internas), 1 azul, 2 borda suavizada."""
    S = 4; img = Image.new('L', (BW * S, BH * S), 0)
    for row, word in enumerate(WORDS):
        ox = (BW - width(word)) // 2; oy = row * LINE
        for ch in word:
            w, paths = LETTERS[ch]
            cell = Image.new('L', (w * S, 32 * S), 0); d = ImageDraw.Draw(cell)
            for wd, fill in ((W, 255), (W // 2, 0), (W // 4, 255)):
                for p in paths: d.line([(x * S, y * S) for x, y in p], fill=fill, width=wd * S, joint='curve')
            img.paste(cell, (ox * S, oy * S)); ox += w + GAP
    cov = np.asarray(img, float).reshape(BH, S, BW, S).mean((1, 3)) / 255
    return np.where(cov > 0.62, 1, np.where(cov > 0.30, 2, 0)).astype(np.uint8)

def tiles():
    """(tiles de 2 planos: plano 0 = azul, plano 1 = borda; mapa BH/8 x BW/8 com 0 = vazio, senão índice + 1)."""
    r = roles(); uniq = []; cells = []
    for ty in range(BH // 8):
        for tx in range(BW // 8):
            blk = r[ty * 8:ty * 8 + 8, tx * 8:tx * 8 + 8]
            t = bytes(sum(int(blk[y, x] == role) << (7 - x) for x in range(8)) for y in range(8) for role in (1, 2))
            if not any(t): cells.append(0); continue
            if t not in uniq: uniq.append(t)
            cells.append(uniq.index(t) + 1)
    return b''.join(uniq), bytes(cells)

def png(path, scale=6, pad=12, bg=(255, 255, 255), blue=(0, 96, 168), edge=(128, 176, 208)):
    r = roles(); out = np.full((BH + 2 * pad, BW + 2 * pad, 3), bg, np.uint8); box = out[pad:pad + BH, pad:pad + BW]
    box[r == 1] = blue; box[r == 2] = edge
    Image.fromarray(out, 'RGB').resize((out.shape[1] * scale, out.shape[0] * scale), Image.NEAREST).save(path)

if __name__ == '__main__':
    png(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 6)
    print('%s: %dx%d px (bloco de %dx%d tiles)' % (sys.argv[1], BW, BH, BW // 8, BH // 8))

"""Abertura SEGA do Gear Menu: logo animado por paleta + trilha em PCM (2 canais do PSG como DAC).
Gera duas coisas para o tools/mkrom.py: a página do player (código Z80 + tiles + roteiro) e 4 páginas de PCM.
O player roda em 0x8000 (slot 2) com interrupções desligadas; as páginas de PCM entram pelo slot 1.

uso: intro.py SAIDA_PLAYER.bin SAIDA_PCM.bin [--sem-voz]   (PRIMEIRA_PCM = página do ROM onde o PCM começa)
"""
import math, struct, subprocess, sys, wave
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'build'
Z80ASM = Path(sys.executable).with_name('z80')     # vem com o pacote z80 (pip)
CLOCK = 3579545
PSG_VOL = [10 ** (-a / 10) for a in range(15)] + [0.0]
PCM_PAGE = 3                       # 1ª página de PCM no ROM (o player fica na 2)
PERIOD = 291                       # ciclos por amostra (calibrado no simulador)
SR = CLOCK / PERIOD                # 12301 Hz
NSAMP = 4 * 0x4000                 # 4 páginas
FPS = CLOCK / (228 * 262)          # 59,92
DUR = NSAMP / SR                   # 5,33 s
PAD_IDLE, PAD_CHUNK, PAD_FRAME, PAD_ADDR = 132, 14, 7, 26      # enchimentos que igualam os caminhos do laço

BLUE = (0.0, 0.40, 0.67)           # azul SEGA (#0060A8 no LCD de 12 bits)
WHITE = (1.0, 1.0, 1.0)
NB = 9                             # faixas verticais de 16 px ao longo do logo
T_REVEAL, T_SHINE, T_HIT1, T_HIT2, T_FADE, T_END = 0.30, 1.55, 2.55, 3.42, 4.45, 5.10


# ---------------------------------------------------------------- arte
def logo_roles():
    """Imagem 160x144 de papéis: 0 fundo, 1 azul, 2 listra branca, 3 borda; e 4/5/6 = risco de luz."""
    S = 4
    blue = Image.new('L', (160 * S, 144 * S), 0); white = Image.new('L', (160 * S, 144 * S), 0)
    W = 11.0; xl, xr, yt, yb = 5.5, 27.5, 5.5, 38.5; ym = (yt + yb) / 2
    letters = {
        'S': [[(33, yt), (xl, yt), (xl, ym), (xr, ym), (xr, yb), (0, yb)]],
        'E': [[(33, yt), (xl, yt), (xl, yb), (33, yb)], [(xl, ym), (29, ym)]],
        'G': [[(33, yt), (xl, yt), (xl, yb), (xr, yb), (xr, ym), (14, ym)]],
        'A': [[(xl, yb + 5.5), (16.5, yt), (xr, yb + 5.5)], [(xl + 5, yb - 9), (xr - 5, yb - 9)]],
    }
    for i, ch in enumerate('SEGA'):
        ox, oy = 8 + i * 37, 50
        for layer, img, w in ((0, blue, W), (1, white, W * 0.6), (2, blue, W * 0.2)):
            d = ImageDraw.Draw(img); e = ImageDraw.Draw(white if img is blue else blue)
            for path in letters[ch]:
                pts = [((ox + x) * S, (oy + y) * S) for x, y in path]
                d.line(pts, fill=255, width=round(w * S), joint='curve')
                if layer: e.line(pts, fill=0, width=round(w * S), joint='curve')
    crop = (0, 0, 160 * S, (50 + 44) * S)                # corta as pernas do A na linha de base
    for img in (blue, white):
        ImageDraw.Draw(img).rectangle((0, crop[3], 160 * S, 144 * S), fill=0)
    b = np.asarray(blue, float).reshape(144, S, 160, S).mean((1, 3)) / 255
    w = np.asarray(white, float).reshape(144, S, 160, S).mean((1, 3)) / 255
    empty = 1 - b - w
    roles = np.where(empty > 0.62, 0, np.where(empty > 0.30, 3, np.where(w >= b, 2, 1))).astype(np.uint8)
    for x in range(8, 152):                               # risco de luz sob o logo
        d = abs(x - 79.5)
        if d < 58: roles[107, x] = 4
        elif d < 72: roles[107, x] = 6
        if d < 46: roles[106, x] = roles[108, x] = 5
        elif d < 60: roles[106, x] = roles[108, x] = 6
    return roles


def color_index(role, x):
    """(paleta, índice) do papel na coluna x. Faixas 0-4 na paleta 0, 5-8 na 1; risco na paleta 1."""
    if role == 0: return None
    if role >= 4: return 1, 9 + role                      # 13, 14, 15
    band = min(NB - 1, max(0, (x - 8) // 16))
    return (0, 1 + 3 * band + role - 1) if band < 5 else (1, 1 + 3 * (band - 5) + role - 1)


def tiles_and_map(roles):
    tiles = [bytes(32)]; index = {tiles[0]: 0}; rows = []
    for ty in range(18):
        row = []; used = False
        for tx in range(20):
            pal = 0; px = [[0] * 8 for _ in range(8)]
            for y in range(8):
                for x in range(8):
                    ci = color_index(int(roles[ty * 8 + y, tx * 8 + x]), tx * 8 + x)
                    if ci: pal, px[y][x] = ci
            t = bytearray()
            for y in range(8):
                for plane in range(4):
                    t.append(sum(((px[y][x] >> plane) & 1) << (7 - x) for x in range(8)))
            t = bytes(t)
            if t not in index: index[t] = len(tiles); tiles.append(t)
            n = index[t]; used |= n != 0
            row += [n & 0xFF, (n >> 8) | (0x08 if pal else 0)]
        if used:
            addr = 0x3800 + (3 + ty) * 64 + 6 * 2
            rows.append(bytes([addr & 0xFF, (addr >> 8) | 0x40]) + bytes(row))
    assert len(tiles) <= 448, len(tiles)
    return b''.join(tiles), rows


# ---------------------------------------------------------------- animação de paleta
def mix(a, b, k):
    k = min(1.0, max(0.0, k)); return tuple(a[i] + (b[i] - a[i]) * k for i in range(3))
def smooth(x):
    x = min(1.0, max(0.0, x)); return x * x * (3 - 2 * x)
def scale(c, k): return tuple(v * k for v in c)

def palette_at(t):
    """32 cores (float RGB) no instante t."""
    pal = [(0.0, 0.0, 0.0)] * 32
    pulse = 0.0
    if t >= T_HIT1: pulse = math.exp(-(t - T_HIT1) / 0.22)
    if t >= T_HIT2: pulse = max(pulse, 0.75 * math.exp(-(t - T_HIT2) / 0.30))
    fade = 1 - smooth((t - T_FADE) / (T_END - T_FADE))
    bg = scale((0.0, 0.05, 0.30), pulse * fade)
    pal[0] = pal[16] = bg
    front = -1.5 + 12.0 * smooth((t - T_REVEAL) / 1.15)
    for b in range(NB):
        u = front - b
        if t < T_REVEAL or u < 0: fill = stripe = (0, 0, 0)
        else:
            flash = min(1.0, u / 0.6)
            fill = mix(scale(WHITE, flash), BLUE, smooth((u - 0.6) / 2.2))
            stripe = scale(WHITE, flash)
        if T_SHINE <= t < T_HIT1:                                        # brilho varrendo
            c = -1.2 + 11.4 * (t - T_SHINE) / (T_HIT1 - T_SHINE - 0.05)
            fill = mix(fill, (0.65, 0.92, 1.0), math.exp(-((b - c) / 0.85) ** 2))
        if t >= T_HIT1:                                                  # pulsos + respiração
            breath = 0.22 * (0.5 + 0.5 * math.sin(2 * math.pi * (0.9 * t - b / NB)))
            fill = mix(mix(fill, (0.45, 0.80, 1.0), breath), WHITE, 0.9 * pulse)
        fill, stripe = scale(fill, fade), scale(stripe, fade)
        base = (0, 1 + 3 * b) if b < 5 else (1, 1 + 3 * (b - 5))
        i = base[0] * 16 + base[1]
        pal[i], pal[i + 1], pal[i + 2] = fill, stripe, mix(bg, fill, 0.5)
    s = 0.0
    if t >= T_HIT1: s = min(1.0, (t - T_HIT1) / 0.07) * math.exp(-max(0, t - T_HIT1 - 0.07) / 1.1)
    if t >= T_HIT2: s = max(s, 0.8 * math.exp(-(t - T_HIT2) / 0.9))
    s *= fade
    pal[29], pal[30], pal[31] = scale(WHITE, s), scale((0.45, 0.80, 1.0), s * 0.8), scale(BLUE, s * 0.7)
    return pal

def cram_bytes(c):
    r, g, b = (min(15, max(0, round(v * 15))) for v in c)
    return bytes([(g << 4) | r, b])

def frame_script():
    """Um registro por quadro: [n fatias][endereço na CRAM][6n bytes]; 0xFF encerra."""
    nframes = int(T_END * FPS) + 4
    prev = [cram_bytes((0, 0, 0))] * 32; out = bytearray(); sizes = []
    for f in range(nframes):
        cur = [cram_bytes(c) for c in palette_at(f / FPS)]
        if f % 2: cur = prev                # paleta a 30 qps; os quadros ímpares ficam para ler os botões
        diff = [i for i in range(32) if cur[i] != prev[i]]
        if not diff: out.append(0); sizes.append(0); continue
        lo, n = diff[0], diff[-1] - diff[0] + 1
        n = -(-n // 3) * 3
        if lo + n > 32: lo = max(0, 32 - n)
        n = min(n, 30) if lo + n > 32 else n
        if lo + n > 32: lo, n = 0, 30                                   # nunca passa do fim da CRAM
        if any(i < lo or i >= lo + n for i in diff):                    # resto fica para o próximo quadro
            cur = [cur[i] if lo <= i < lo + n else prev[i] for i in range(32)]
        out += bytes([n // 3, lo * 2]) + b''.join(cur[lo:lo + n])
        sizes.append(n // 3); prev = cur
    out.append(0xFF)
    return bytes(out), nframes, max(sizes)


# ---------------------------------------------------------------- trilha
def tts(text, voice, rate):
    wav = OUT / ('tts-%s.wav' % ''.join(c for c in text.lower() if c.isascii() and c.isalnum()))
    subprocess.run(['say', '-v', voice, '-r', str(rate), '-o', str(wav), '--data-format=LEI16@22050', text], check=True)
    with wave.open(str(wav)) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), '<i2').astype(float) / 32768
    return resample(a, 22050, SR)

def resample(a, src, dst):
    n = int(len(a) * dst / src)
    return np.interp(np.arange(n) * src / dst, np.arange(len(a)), a)

def spectral(a, gain):
    """Filtra `a` multiplicando o espectro por gain(freqs)."""
    sp = np.fft.rfft(a); f = np.fft.rfftfreq(len(a), 1 / SR)
    return np.fft.irfft(sp * gain(f), len(a))

def place(mixbuf, sig, t, g=1.0):
    i = int(t * SR); n = min(len(sig), len(mixbuf) - i)
    if n > 0: mixbuf[i:i + n] += sig[:n] * g

def soundtrack(voice=True):
    rng = np.random.default_rng(1989)
    m = np.zeros(NSAMP)
    # subida: ruído em faixa que sobe + glissando
    n = int(1.25 * SR); tt = np.arange(n) / SR; k = tt / tt[-1]
    noise = rng.standard_normal(n)
    sweep = np.zeros(n)
    for j in range(8):                                   # 8 janelas com centro crescente
        seg = slice(j * n // 8, (j + 1) * n // 8)
        fc = 350 * (10 ** (j / 7))
        sweep[seg] = spectral(noise, lambda f: 1 / (1 + ((f - fc) / (0.35 * fc)) ** 2))[seg]
    gl = np.sin(2 * np.pi * np.cumsum(180 + 900 * k ** 2) / SR)
    place(m, (sweep * 0.55 + gl * 0.25) * k ** 1.6 * np.minimum(1, (1 - k) / 0.04), T_REVEAL - 0.05, 0.55)
    # sinos: uma nota por letra, na passagem do brilho
    for i, (fq, b) in enumerate(zip((659.3, 830.6, 987.8, 1318.5), (0.6, 2.9, 5.2, 7.5))):
        t0 = T_SHINE + (b + 1.2) / 11.4 * (T_HIT1 - T_SHINE - 0.05)
        n = int(0.9 * SR); tt = np.arange(n) / SR
        bell = sum(a * np.sin(2 * np.pi * fq * r * tt) * np.exp(-tt / d)
                   for r, a, d in ((1, 1.0, 0.35), (2.0, 0.45, 0.22), (2.76, 0.30, 0.15), (4.07, 0.18, 0.09)) if fq * r < SR * 0.47)
        place(m, bell * np.minimum(1, tt / 0.003), t0, 0.22)
    # impactos
    for t0, g in ((T_HIT1, 0.9), (T_HIT2, 0.6)):
        n = int(0.6 * SR); tt = np.arange(n) / SR
        boom = np.sin(2 * np.pi * np.cumsum(55 + 90 * np.exp(-tt / 0.05)) / SR) * np.exp(-tt / 0.18)
        crack = spectral(rng.standard_normal(n), lambda f: 1 / (1 + (f / 1800) ** 4)) * np.exp(-tt / 0.03)
        place(m, boom * 0.8 + crack * 0.25, t0 - 0.004, g * 0.5)
    # coro sintético: acorde "SE" e, um tom abaixo, "GA" (serras afinadas com vibrato, moldadas por formantes)
    for t0, t1, root, formants in ((T_HIT1, T_HIT2 + 0.03, 185.0, (530, 1840, 2480)), (T_HIT2, T_FADE + 0.35, 164.8, (730, 1090, 2440))):
        n = int((t1 - t0) * SR); tt = np.arange(n) / SR; pad = np.zeros(n)
        for ratio in (1, 1.5, 2, 2.52):
            for det in (-0.006, 0.0, 0.007):
                f0 = root * ratio * (1 + det) * (1 + 0.004 * np.sin(2 * np.pi * (5.1 + det * 40) * tt))
                ph = 2 * np.pi * np.cumsum(f0) / SR
                for h in range(1, int(SR * 0.47 / (root * ratio)) + 1):
                    pad += np.sin(h * ph + h) / h
        pad = spectral(pad, lambda f: sum(1 / (1 + ((f - fc) / (55 + fc * 0.045)) ** 2) for fc in formants) + 0.02)
        env = np.minimum(1, tt / 0.05) * np.minimum(1, (tt[-1] - tt) / 0.30)
        place(m, pad / np.abs(pad).max() * env, t0, 0.30)
    # voz
    if voice:                                            # "SÉ" no 1º impacto, "GÁ" no 2º; o coro sustenta a vogal
        for text, t0, lead in (('Sé', T_HIT1, 0.09), ('Gá', T_HIT2, 0.03)):
            try: v = tts(text, 'Eddy (Portuguese (Brazil))', 100)
            except (OSError, subprocess.CalledProcessError):         # sem o `say` do macOS ou sem essa voz: fica só o coro
                print('aviso: voz indisponível, abertura só com o coro sintético'); break
            on = np.argmax(np.abs(v) > 0.04 * np.abs(v).max())
            v = v[max(0, on - int(0.01 * SR)):]
            deep = resample(v, 0.86, 1.0)                # cópia mais grave e lenta por baixo
            place(m, v / np.abs(v).max(), t0 - lead, 0.85); place(m, deep / np.abs(deep).max(), t0 - lead, 0.45)
    # reverberação por convolução com ruído em decaimento
    n = int(0.8 * SR); tt = np.arange(n) / SR
    ir = spectral(rng.standard_normal(n), lambda f: 1 / (1 + (f / 2500) ** 2)) * np.exp(-tt / 0.22)
    wet = np.fft.irfft(np.fft.rfft(m, NSAMP * 2) * np.fft.rfft(ir, NSAMP * 2))[:NSAMP]
    m = m + 0.22 * wet / max(1e-9, np.abs(wet).max()) * np.abs(m).max()
    tt = np.arange(NSAMP) / SR
    m *= np.minimum(1, np.maximum(0, (T_END + 0.1 - tt) / 0.5))          # some junto com a imagem
    m = np.tanh(1.6 * m / np.abs(m).max()) / math.tanh(1.6)
    return m

def encode_pcm(x):
    """float [-1,1] -> bytes (nibble baixo = atenuação do canal 0, alto = canal 1), com difusão de erro."""
    vol = PSG_VOL
    pairs = sorted((vol[a] + vol[b], (b << 4) | a) for a in range(16) for b in range(a, 16))
    sums = np.array([p[0] for p in pairs]); codes = [p[1] for p in pairs]
    tt = np.arange(NSAMP) / SR
    ramp = np.minimum(1, tt / 0.12) * np.minimum(1, (DUR - tt) / 0.12)   # nível de repouso sobe/desce sem estalo
    target = (0.75 + 0.70 * x) * ramp
    out = bytearray(NSAMP); err = 0.0; got = np.zeros(NSAMP)
    for i in range(NSAMP):
        want = target[i] + err
        j = int(np.searchsorted(sums, want))
        if j >= len(sums) or (j > 0 and want - sums[j - 1] < sums[j] - want): j -= 1
        out[i] = codes[j]; got[i] = sums[j]; err = 0.85 * (want - sums[j])
    return bytes(out), target, got


# ---------------------------------------------------------------- código Z80
def pad_asm(t):
    """Instruções inofensivas que gastam exatamente t ciclos (nop = 4, or 0 = 7)."""
    assert t == 0 or t in (4, 7, 8, 11, 12, 14, 15, 16) or t >= 18, t
    b = next(b for b in range(4) if (t - 7 * b) % 4 == 0 and t >= 7 * b)
    return ['        or 0'] * b + ['        nop'] * ((t - 7 * b) // 4)

def player_asm(A):
    L = lambda s: [l for l in s.strip('\n').split('\n')]
    src = L(f'''
        org 0x8000
        di
        ld hl, {A['regs']}
        ld b, 22
vr:     ld a, (hl)
        out (0xbf), a
        inc hl
        djnz vr
        xor a
        out (0xbf), a
        ld a, 0x78
        out (0xbf), a
        ld bc, 0x0800
cl:     xor a
        out (0xbe), a
        dec bc
        ld a, b
        or c
        jr nz, cl
        xor a
        out (0xbf), a
        ld a, 0x7f
        out (0xbf), a
        ld a, 0xd0
        out (0xbe), a
        xor a
        out (0xbf), a
        ld a, 0xc0
        out (0xbf), a
        ld b, 64
cb:     xor a
        out (0xbe), a
        djnz cb
        xor a
        out (0xbf), a
        ld a, 0x40
        out (0xbf), a
        ld hl, {A['tiles']}
        ld bc, {A['tiles_len']}
vc:     ld a, (hl)
        out (0xbe), a
        inc hl
        dec bc
        ld a, b
        or c
        jr nz, vc
        ld hl, {A['tmap']}
        ld d, {A['nrows']}
tr:     ld a, (hl)
        out (0xbf), a
        inc hl
        ld a, (hl)
        out (0xbf), a
        inc hl
        ld b, 40
tb:     ld a, (hl)
        out (0xbe), a
        inc hl
        djnz tb
        dec d
        jr nz, tr
        ld hl, {A['psg']}
        ld b, 8
pi:     ld a, (hl)
        out (0x7f), a
        inc hl
        djnz pi
        ld a, 0xff
        out (0x06), a
        ld a, 0xc0
        out (0xbf), a
        ld a, 0x81
        out (0xbf), a
        ld a, {PCM_PAGE}
        ld (0xc800), a
        ld (0xfffe), a
        ld hl, {A['script']}
        ld de, 0x0000
        exx
        ld hl, 0x4000
        in a, (0xbf)
sloop:  ld a, (hl)
        and 0x0f
        or 0x90
        out (0x7f), a
        ld a, (hl)
        rrca
        rrca
        rrca
        rrca
        and 0x0f
        or 0xb0
        out (0x7f), a
        inc hl
        bit 7, h
        jp nz, npage
back:   exx
        ld a, d
        or a
        jr nz, chunk
        in a, (0xbf)
        rlca
        jr c, frame
''') + pad_asm(PAD_IDLE) + L('''
        exx
        jp sloop
chunk:  ld bc, 0x06be
        db 0xed, 0xb3
        dec d
''') + pad_asm(PAD_CHUNK) + L('''
        exx
        jp sloop
frame:  ld a, (hl)
        inc hl
        cp 0xff
        jr z, exit
        ld d, a
        or a
        jr z, btn
        ld a, (hl)
        inc hl
        out (0xbf), a
        ld a, 0xc0
        out (0xbf), a
''') + pad_asm(PAD_ADDR) + L('''
        jp fend
btn:    in a, (0xdc)
        and 0x30
        cp 0x30
        jr nz, held
        in a, (0x00)
        rlca
        jr nc, held
        ld e, 1
        jr fend
held:   ld a, e
        or a
        jr nz, exit
fend:
''') + pad_asm(PAD_FRAME) + L(f'''
        exx
        jp sloop
npage:  ld h, 0x40
        ld a, (0xc800)
        inc a
        ld (0xc800), a
        cp {PCM_PAGE + 4}
        jr z, exit
        ld (0xfffe), a
        jp back
exit:   ld hl, {A['psg'] + 4}
        ld b, 4
pe:     ld a, (hl)
        out (0x7f), a
        inc hl
        djnz pe
        ld a, 0x80
        out (0xbf), a
        ld a, 0x81
        out (0xbf), a
        ld a, 1
        ld (0xfffe), a
        xor a
        ld (0xc800), a
        ret
''')
    return '\n'.join(src) + '\n'

def assemble(text):
    OUT.mkdir(exist_ok=True)
    (OUT / 'player.asm').write_text(text)
    subprocess.run([str(Z80ASM), 'asm', str(OUT / 'player.asm'), str(OUT / 'player.code')], check=True)
    return (OUT / 'player.code').read_bytes()


# ---------------------------------------------------------------- saída
def build(voice=True):
    OUT.mkdir(exist_ok=True)
    tiles, rows = tiles_and_map(logo_roles())
    script, nframes, maxchunks = frame_script()
    regs = bytes(v for r, val in enumerate((0x06, 0x80, 0xFF, 0xFF, 0xFF, 0xFF, 0xFB, 0x00, 0x00, 0x00, 0xFF)) for v in (val, 0x80 | r))
    psg = bytes([0x81, 0x00, 0xA1, 0x00, 0x9F, 0xBF, 0xDF, 0xFF])        # períodos = 1 (DAC), tudo mudo
    data = bytearray(); A = {}
    for name, blob in (('regs', regs), ('psg', psg), ('tiles', tiles), ('tmap', b''.join(rows)), ('script', script)):
        A[name] = 0x8200 + len(data); data += blob
    A['tiles_len'] = len(tiles); A['nrows'] = len(rows)
    code = assemble(player_asm(A))
    assert len(code) <= 0x200, len(code)
    page = code.ljust(0x200, b'\xff') + data
    assert len(page) <= 0x4000, 'página do player estourou: %d' % len(page)
    pcm, target, got = encode_pcm(soundtrack(voice))
    return bytes(page), pcm

if __name__ == '__main__':
    page, pcm = build('--sem-voz' not in sys.argv)
    Path(sys.argv[1]).write_bytes(page.ljust(0x4000, b'\xff'))
    Path(sys.argv[2]).write_bytes(pcm)
    print('abertura: player %d bytes, PCM %d bytes (%.2f s a %.0f Hz)' % (len(page), len(pcm), DUR, SR))

"""Abertura gravada do "Sonic The Hedgehog" de Game Gear: roda a ROM (a do próprio usuário) no simulador,
grava a tela SEGA quadro a quadro (o que muda na memória de vídeo) e o áudio digitalizado ("SE-GA"),
e gera a página do player + as páginas de PCM que o tools/mkrom.py põe no gearmenu.gg.

Nada da ROM entra no repositório: isto só roda na máquina de quem tem o jogo, para uso pessoal.

uso: intro_sonic.py ROM_DO_SONIC.gg SAIDA_PLAYER.bin SAIDA_PCM.bin
"""
import subprocess, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sim

OUT = HERE.parent / 'build'
Z80ASM = Path(sys.executable).with_name('z80')     # vem com o pacote z80 (pip)
PERIOD = 291                       # ciclos por amostra do player (os 3 caminhos do laço têm este tamanho)
SR = sim.CLOCK / PERIOD
PCM_PAGE, PCM_PAGES = 3, 2         # páginas do ROM com o PCM (o player fica na 2)
PAD_IDLE, PAD_CHUNK, PAD_FRAME, PAD_ADDR = 132, 14, 7, 26


# ---------------------------------------------------------------- gravação
def capture(rom, frames=440):
    s = sim.Sim(rom, None, cart=False)
    snaps = []; marks = []
    for f in range(frames):
        s.frame()
        snaps.append((bytes(s.vdp.vram), bytes(s.vdp.cram), bytes(s.vdp.reg[:11])))
        marks.append((len(s.psg), s.now()))
    return snaps, marks, s.psg

def runs(old, new, kind):
    """Trechos que mudaram entre dois estados, como registros [end_lo, end_hi|cmd, tamanho, bytes]."""
    out = []; n = len(new); i = 0; cmd = 0x40 if kind == 'vram' else 0xC0
    while i < n:
        if old[i] == new[i]: i += 1; continue
        j = i; last = i
        while j < n and j - i < 255 and (j - last) <= 3:          # emenda mudanças separadas por até 3 bytes iguais
            if old[j] != new[j]: last = j
            j += 1
        j = last + 1
        if kind == 'cram':                                          # a paleta do Game Gear é gravada em pares de bytes
            i &= ~1; j += j & 1
        out.append(bytes([i & 0xFF, (i >> 8) | cmd, j - i]) + new[i:j]); i = j
    return out

def reg_runs(old, new):
    return [bytes([new[r], 0x80 | r, 0]) for r in range(11) if old[r] != new[r]]

def record(rs):
    assert len(rs) < 0xFE, len(rs)
    return bytes([len(rs)]) + b''.join(rs)

def build_video(snaps):
    on = next(i for i, (_, _, r) in enumerate(snaps) if r[1] & 0x40)                  # tela ligada: começa o logo
    off = next(i for i in range(on + 1, len(snaps)) if not snaps[i][2][1] & 0x40)    # tela desligada: acabou
    zero_v, zero_c = bytes(0x4000), bytes(64)
    v, c, r = snaps[on]
    regs_off = bytes(r[:1]) + bytes([r[1] & ~0x60]) + bytes(r[2:])                    # tela e interrupção desligadas
    first = [bytes([regs_off[i], 0x80 | i, 0]) for i in range(11)] + runs(zero_v, v, 'vram') + [bytes([0, 0xC0, 64]) + c]     # a VRAM foi zerada antes; a paleta vai inteira
    snap = [record(first[i:i + 200]) for i in range(0, len(first), 200)]
    frames = []
    for i in range(on + 1, off):
        pv, pc, pr = snaps[i - 1]; v, c, r = snaps[i]
        rr = [x for x in reg_runs(pr, r) if x[1] != 0x81]
        frames.append(record(runs(pv, v, 'vram') + runs(pc, c, 'cram') + rr))
    display_on = bytes([r[1] & ~0x20 | 0x40, 0x81, 0])                                # liga a tela (sem interrupção)
    return on, off, snap, frames, display_on


# ---------------------------------------------------------------- áudio
def build_audio(psg, marks, on, off):
    per = [len([1 for t, x in psg[(marks[i - 1][0] if i else 0):marks[i][0]] if x & 0x90 == 0x90]) for i in range(len(marks))]
    voiced = [i for i in range(on, off) if per[i] > 100]
    a, b = voiced[0], voiced[-1] + 1                                                   # quadros em que o "SE-GA" toca
    lv = sim.psg_levels(psg)
    ticks = np.array([t for t, _ in lv]); vals = np.array([l for _, l in lv])
    t0 = marks[a - 1][1]; t1 = marks[b - 1][1]
    n = int((t1 - t0) / PERIOD)
    assert n <= PCM_PAGES * 0x4000, 'áudio maior que as páginas reservadas: %d amostras' % n
    fine = t0 + np.arange(n * 8) * (PERIOD / 8)                                        # 8 pontos por amostra, depois média
    level = vals[np.clip(np.searchsorted(ticks, fine, side='right') - 1, 0, len(vals) - 1)].reshape(n, 8).mean(1)
    lo, hi = np.percentile(level, 0.5), np.percentile(level, 99.5)
    x = np.clip((level - (lo + hi) / 2) / max(1e-9, (hi - lo) / 2), -1, 1)
    return a, b, x

def encode_pcm(x):
    """float [-1,1] -> 1 byte por amostra (nibble baixo = volume do canal 0, alto = canal 1), com difusão de erro."""
    vol = sim.PSG_VOL
    pairs = sorted((vol[p] + vol[q], (q << 4) | p) for p in range(16) for q in range(p, 16))
    sums = np.array([p[0] for p in pairs]); codes = [p[1] for p in pairs]
    n = len(x); tt = np.arange(n) / SR; dur = n / SR
    ramp = np.minimum(1, tt / 0.05) * np.minimum(1, (dur - tt) / 0.05)                 # sobe e desce o repouso sem estalo
    target = (0.75 + 0.70 * x) * ramp
    out = bytearray(n); err = 0.0
    for i in range(n):
        want = target[i] + err
        j = int(np.searchsorted(sums, want))
        if j >= len(sums) or (j > 0 and want - sums[j - 1] < sums[j] - want): j -= 1
        out[i] = codes[j]; err = 0.85 * (want - sums[j])
    return bytes(out).ljust(PCM_PAGES * 0x4000, b'\xff'), target


# ---------------------------------------------------------------- player Z80
def pad_asm(t):
    assert t == 0 or t in (4, 7, 8, 11, 12, 14, 15, 16) or t >= 18, t
    b = next(b for b in range(4) if (t - 7 * b) % 4 == 0 and t >= 7 * b)
    return ['        or 0'] * b + ['        nop'] * ((t - 7 * b) // 4)

def player_asm(A):
    L = lambda s: s.strip('\n').split('\n')
    src = L(f'''
        org 0x8000
        di
        ld a, 0x80
        out (0xbf), a
        ld a, 0x81
        out (0xbf), a
        xor a
        out (0xbf), a
        ld a, 0x40
        out (0xbf), a
        ld bc, 0x4000
cl:     xor a
        out (0xbe), a
        dec bc
        ld a, b
        or c
        jr nz, cl
        xor a
        ld (0xc801), a
        ld (0xc802), a
        ld hl, {A['psg']}
        ld b, 8
pi:     ld a, (hl)
        out (0x7f), a
        inc hl
        djnz pi
        ld a, 0xff
        out (0x06), a
        in a, (0xbf)
        ld hl, {A['snap']}
        ld c, {A['nsnap']}
sn:     ld a, (hl)
        inc hl
        push bc
        call runs
        pop bc
        dec c
        jr nz, sn
        ld hl, {A['a']}
        call frames
        jp nz, exit
        call pcm
        ld a, (0xc802)
        or a
        jp nz, exit
        ld hl, {A['c']}
        call frames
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

frames: in a, (0xbf)
        rlca
        jr nc, frames
        ld a, (hl)
        inc hl
        cp 0xff
        ret z
        call runs
        in a, (0xdc)
        and 0x30
        cp 0x30
        jr nz, fheld
        in a, (0x00)
        rlca
        jr nc, fheld
        ld a, 1
        ld (0xc801), a
        jr frames
fheld:  ld a, (0xc801)
        or a
        jr z, frames
        or 1
        ret

runs:   or a
        ret z
        ld b, a
r1:     ld a, (hl)
        inc hl
        out (0xbf), a
        ld a, (hl)
        inc hl
        out (0xbf), a
        ld a, (hl)
        inc hl
        or a
        jr z, r3
        push bc
        ld b, a
r2:     ld a, (hl)
        out (0xbe), a
        inc hl
        djnz r2
        pop bc
r3:     djnz r1
        ret

pcm:    ld a, {PCM_PAGE}
        ld (0xc800), a
        ld (0xfffe), a
        ld hl, {A['script']}
        ld d, 0
        ld a, (0xc801)
        ld e, a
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
        jr z, pend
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
        jr nz, pskip
fend:
''') + pad_asm(PAD_FRAME) + L(f'''
        exx
        jp sloop
npage:  ld h, 0x40
        ld a, (0xc800)
        inc a
        ld (0xc800), a
        cp {PCM_PAGE + PCM_PAGES}
        jr z, pend
        ld (0xfffe), a
        jp back
pskip:  ld a, 1
        ld (0xc802), a
pend:   ld a, 0x9f
        out (0x7f), a
        ld a, 0xbf
        out (0x7f), a
        ld a, 1
        ld (0xc801), a
        ld (0xfffe), a
        ret
''')
    return '\n'.join(src) + '\n'

def assemble(text):
    OUT.mkdir(exist_ok=True)
    (OUT / 'player.asm').write_text(text)
    subprocess.run([str(Z80ASM), 'asm', str(OUT / 'player.asm'), str(OUT / 'player.code')], check=True)
    return (OUT / 'player.code').read_bytes()


def build(rom):
    snaps, marks, psg = capture(rom)
    on, off, snap, frames, display_on = build_video(snaps)
    a, b, x = build_audio(psg, marks, on, off)
    assert all(len(f) == 1 for f in frames[a - on - 1:b - on - 1]), 'a tela muda durante o áudio: o player não cobre isso'
    pcm, target = encode_pcm(x)
    first = bytes([frames[0][0] + 1]) + frames[0][1:] + display_on if frames else b''   # liga a tela junto com o 1º quadro
    stream_a = first + b''.join(frames[1:a - on - 1]) + b'\xff'
    script = bytes(b - a) + b'\xff'                                                     # durante o áudio: só conta quadros
    stream_c = b''.join(frames[b - on - 1:]) + b'\xff'
    psgi = bytes([0x81, 0x00, 0xA1, 0x00, 0x9F, 0xBF, 0xDF, 0xFF])
    data = bytearray(); A = {}
    for name, blob in (('psg', psgi), ('snap', b''.join(snap)), ('a', stream_a), ('script', script), ('c', stream_c)):
        A[name] = 0x8200 + len(data); data += blob
    A['nsnap'] = len(snap)
    code = assemble(player_asm(A))
    assert len(code) <= 0x200, len(code)
    page = code.ljust(0x200, b'\xff') + data
    assert len(page) <= 0x4000, 'página do player estourou: %d' % len(page)
    np.save(OUT / 'alvo.npy', target)
    info = dict(on=on, off=off, a=a, b=b, samples=len(x), page=len(page))
    return bytes(page).ljust(0x4000, b'\xff'), pcm, info


if __name__ == '__main__':
    page, pcm, info = build(Path(sys.argv[1]).read_bytes())
    Path(sys.argv[2]).write_bytes(page); Path(sys.argv[3]).write_bytes(pcm)
    print('abertura gravada: logo dos quadros %d a %d; "SE-GA" dos quadros %d a %d (%.2f s, %d amostras a %.0f Hz); página do player %d bytes'
          % (info['on'], info['off'], info['a'], info['b'], info['samples'] / SR, info['samples'], SR, info['page']))

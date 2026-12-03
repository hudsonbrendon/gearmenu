"""Abertura gravada: o que o Gear Menu mostra tem que ser, quadro a quadro, o que o jogo original mostra,
o áudio tocado tem que ser o capturado, e o menu segue normal depois. Gera build/previa.mp4.
uso: test_intro.py GEARMENU.gg ROM_ORIGINAL.gg"""
import sys, os, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import sim, intro_sonic as I

MOVING = (24, 26, 30, 35, 50, 55, 60, 62, 90, 120)      # quadros únicos (Sonic correndo e animações)
FADE = (345, 360, 372, 380, 392)                       # passos do fade

if __name__ == '__main__':
    rom = open(sys.argv[1], 'rb').read(); orig = open(sys.argv[2], 'rb').read()
    o = sim.Sim(orig, None, cart=False); ref = {}
    for f in range(410):
        o.frame()
        if f in MOVING + FADE: ref[f] = o.shot(scale=1).tobytes()
    s = sim.Sim(rom, None, cart=False); seen = {}; shots = []
    for f in range(520):
        s.frame()
        img = s.shot(scale=1); b = img.tobytes()
        for k, v in ref.items():
            if b == v: seen.setdefault(k, []).append(f)
        if f % 2 == 0 and f < 470: shots.append(img.resize((320, 288), 0))
    offs = sorted(set(seen[k][0] - k for k in MOVING if k in seen))
    fade = [k for k in FADE if any(abs(f - k - offs[0]) <= 4 for f in seen.get(k, []))] if offs else []
    print('quadros idênticos ao jogo original: %d de %d em movimento (deslocamento %s), %d de %d do fade'
          % (sum(k in seen for k in MOVING), len(MOVING), offs, len(fade), len(FADE)))
    ch0 = [t for t, v in s.psg if v & 0xF0 == 0x90][1:]
    lv = sim.psg_levels(s.psg); ticks = np.array([t for t, _ in lv]); vals = np.array([l for _, l in lv])
    got = vals[np.clip(np.searchsorted(ticks, np.array(ch0[1:]) - 1, side='right') - 1, 0, len(vals) - 1)]
    target = np.load(I.OUT / 'alvo.npy'); n = min(len(got), len(target)) - 50
    a, b = got[:n] - got[:n].mean(), target[:n] - target[:n].mean()
    corr = float(a @ b) / (np.linalg.norm(a) * np.linalg.norm(b))
    import collections
    per = collections.Counter(y - x for x, y in zip(ch0, ch0[1:])).most_common(2)
    for _ in range(150): s.frame()                  # o logo do Gear Menu, com as transições, e então a lista
    txt = ' / '.join(r.strip() for r in s.text(base=0) if r.strip(' .'))
    print('amostras tocadas: %d | período %s | correlação com o áudio capturado: %.4f' % (len(ch0), per, corr))
    print('escritas rápidas demais no VDP: %d | depois da abertura: %s' % (len(s.vdp_fast), txt[:50]))
    sim.psg_wav(s.psg, I.OUT / 'previa.wav')
    shots[0].save(I.OUT / 'previa.gif', save_all=True, append_images=shots[1:], duration=33, loop=0)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', str(I.OUT / 'previa.gif'), '-i', str(I.OUT / 'previa.wav'), '-vf',
                    'scale=640:576:flags=neighbor,fps=30', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', str(I.OUT / 'previa.mp4')])
    ok = all(k in seen for k in MOVING) and len(offs) == 1 and len(fade) == len(FADE) and corr > 0.98 and not s.vdp_fast and 'GEAR MENU' in txt
    print('RESULTADO:', 'OK' if ok else 'FALHOU'); sys.exit(0 if ok else 1)

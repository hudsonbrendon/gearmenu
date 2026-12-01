"""Saves e segurança no simulador:
 1. devolução: a FRAM (com um padrão) volta para SAVE/<jogo do registro>.srm, e SÓ esses setores do cartão mudam;
 2. restauração: ao carregar esse jogo, a FRAM recebe o conteúdo do .srm e o registro passa a apontar para ele;
 3. falha de gravação: um bit que não grava na flash é pego pela conferência por soma (ERRO 37, sem disparo).
uso: test_save.py GEARMENU.gg IMAGEM_SD"""
import sys, subprocess, os, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim

class Fat:                                   # leitor FAT32 independente do firmware (oráculo)
    def __init__(self, path):
        self.f = open(path, 'rb'); b = self.sec(0)
        self.part = 0 if b[0] in (0xEB, 0xE9) else struct.unpack_from('<I', b, 0x1C6)[0]
        b = self.sec(self.part)
        self.spc = b[13]; self.fat = self.part + struct.unpack_from('<H', b, 14)[0]
        self.data = self.fat + b[16] * struct.unpack_from('<I', b, 36)[0]; self.root = struct.unpack_from('<I', b, 44)[0]
    def sec(self, lba): self.f.seek(lba * 512); return self.f.read(512)
    def chain(self, c):
        while 2 <= c < 0x0FFFFFF0:
            yield c
            c = struct.unpack_from('<I', self.sec(self.fat + c // 128), (c % 128) * 4)[0] & 0x0FFFFFFF
    def lbas(self, c, nsect):
        out = [self.data + (k - 2) * self.spc + i for k in self.chain(c) for i in range(self.spc)]
        return out[:nsect]
    def entries(self, c):
        raw = b''.join(self.sec(l) for l in self.lbas(c, 1 << 20)); name = ''
        for i in range(0, len(raw), 32):
            e = raw[i:i + 32]
            if e[0] == 0: break
            if e[0] == 0xE5: name = ''; continue
            if e[11] == 0x0F:
                part = (e[1:11] + e[14:26] + e[28:32]).decode('utf-16-le').split('\0')[0].rstrip('￿')
                name = part + name if not e[0] & 0x40 else part; continue
            sfn = e[:8].decode('latin1').rstrip() + ('.' + e[8:11].decode('latin1').rstrip() if e[8:11].strip() else '')
            yield name or sfn, (struct.unpack_from('<H', e, 20)[0] << 16) | struct.unpack_from('<H', e, 26)[0], struct.unpack_from('<I', e, 28)[0]
            name = ''
    def find(self, path):
        c = self.root; size = 0
        for part in path.split('/'):
            c, size = next((cl, sz) for n, cl, sz in self.entries(c) if n.lower() == part.lower())
        return c, size

PATTERN = bytes((i * 7 + 3 + (i >> 8)) & 0xFF for i in range(0x4000))
LOAD_HOOK = {230: '1', 234: '', 330: 'D', 334: '', 345: 'D', 349: '', 400: '1', 404: '', 460: '1', 464: ''}
LOAD_ALADDIN = {230: '1', 234: '', 400: '1', 404: '', 460: '1', 464: ''}

NOINTRO = bytes([0x47, 0x4D, 1, 0, 0, 0, 0, 0xA5 ^ 0x47 ^ 0x4D ^ 1])      # ajustes do Gear Menu: abertura desligada

def run(rom, img, keys, prefill=None, frames=1900):
    s = sim.Sim(rom, img)
    s.sram[1][0x3800:0x3808] = NOINTRO
    if prefill: prefill(s)
    keys = dict(keys)
    for f in range(frames):
        if f in keys: s.buttons(keys[f])
        s.frame()
        if s.programmed and not s.regs_on and s.cfg & 0x20 and s.m.pc < 0x4000: s.launched = True; break
    return s

if __name__ == '__main__':
    rom = open(sys.argv[1], 'rb').read(); img = sys.argv[2]; work = img + '.save'; ok = True
    sim.clone(img, work)                  # clone APFS: não ocupa espaço
    fat = Fat(work); c, size = fat.find('SAVE/Aladdin (USA, Europe).srm'); want = fat.lbas(c, 32)
    def pre(s):
        s.sram[0][:] = PATTERN; s.sram[1][0x201:0x203] = b'\x55\xaa'
        name = b'Aladdin (USA, Europe).gg\0'; s.sram[1][:len(name)] = name
    s = run(rom, work, LOAD_HOOK, pre)
    wrote = sorted(s.sd.writes); data = b''.join(fat.sec(l) for l in want)
    t1 = wrote == sorted(want) and data == PATTERN and not s.fatal and getattr(s, 'launched', False)
    print('1. devolução do save: %d setores gravados, %s os do .srm do Aladdin; conteúdo %s; jogo novo disparou: %s'
          % (len(wrote), 'exatamente' if wrote == sorted(want) else 'NÃO SÃO', 'confere' if data == PATTERN else 'ERRADO', getattr(s, 'launched', False)))
    ok &= t1
    s = run(rom, work, LOAD_ALADDIN, lambda s: s.sram[1].__setitem__(slice(0x201, 0x203), b'\x55\xaa'), frames=4000)
    rec = bytes(s.sram[1][:0x80]).split(b'\0')[0]
    t2 = bytes(s.sram[0]) == PATTERN and rec == b'Aladdin (USA, Europe).gg' and not s.sd.writes
    print('2. restauração: FRAM %s o .srm; registro = %s; escritas no cartão: %d' % ('recebeu' if bytes(s.sram[0]) == PATTERN else 'NÃO recebeu', rec, len(s.sd.writes)))
    ok &= t2
    def stuck(s):                                # um bit da flash que não aceita gravação
        orig = s.fset
        def fset(off, v, orig=orig): orig(off, v ^ 0x10 if off == 0x1234 else v)
        s.fset = fset
    s = run(rom, work, LOAD_HOOK, stuck, frames=2200)
    txt = ' '.join(r.strip() for r in s.text(base=0))
    t3 = 'ERRO 37' in txt and not getattr(s, 'launched', False)
    print('3. bit defeituoso na flash: tela "%s"; disparou: %s' % ('ERRO 37' if 'ERRO 37' in txt else txt[:60], getattr(s, 'launched', False)))
    ok &= t3
    # 4-5: o save só é regravado onde mudou
    fat = Fat(work); c, size = fat.find('SAVE/Aladdin (USA, Europe).srm'); srm = b''.join(fat.sec(l) for l in fat.lbas(c, 32))
    def same(s, flip=None):
        s.sram[0][:] = srm; s.sram[1][0x201:0x203] = b'\x55\xaa'
        if flip is not None: s.sram[0][flip] ^= 0xFF
        name = b'Aladdin (USA, Europe).gg\0'; s.sram[1][:len(name)] = name
    s = run(rom, work, LOAD_HOOK, same)
    t4 = not s.sd.writes and getattr(s, 'launched', False)
    print('4. save igual ao do cartão: %d setores gravados; jogo disparou: %s' % (len(s.sd.writes), getattr(s, 'launched', False)))
    s = run(rom, work, LOAD_HOOK, lambda s: same(s, 5 * 512 + 9))
    t5 = sorted(s.sd.writes) == [want[5]] and Fat(work).sec(want[5])[9] == srm[5 * 512 + 9] ^ 0xFF     # leitor novo: sem buffer velho and getattr(s, 'launched', False)
    print('5. um byte diferente: %d setor gravado, %s o que mudou' % (len(s.sd.writes), 'exatamente' if sorted(s.sd.writes) == [want[5]] else 'NÃO'))
    ok &= t4 and t5
    print('RESULTADO:', 'OK' if ok else 'FALHOU'); os.remove(work)
    sys.exit(0 if ok else 1)

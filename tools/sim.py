"""Simulador mínimo do Game Gear com a fita (Flash Gear / EverDrive GG), para o Gear Menu rodando "como jogo"
ou como sistema.

Modela só o que o firmware usa (levantado por engenharia reversa da fita):
  - Z80 + mapper Sega: 0xFFFE/0xFFFF paginam ROM nos slots 1/2; 0xFFFC bit3 = RAM do cartucho
    em 0x8000 (bit2 = página)
  - registradores do cartucho: chave 00 'R' 'E' 'N' em 0xFFF9, config em 0xFFF8,
    SPI do SD em 0x7F00 (dado) / 0x7F01 (bit7 = ocupado)
  - cartão SD em modo SPI sobre uma imagem crua (MBR + FAT)
  - VDP modo 4 com paleta de Game Gear; quadro salvo em PNG (recorte 160x144)
  - PSG SN76489: cada escrita em 0x7F fica registrada com o ciclo exato (render para WAV)

uso: sim.py ROM IMAGEM_SD PASTA_SAIDA "roteiro"
roteiro: itens "quadro:botoes" separados por espaço; botoes em UDLR12S, "-" solta, "!" tira foto.
  ex.: "120:! 130:1 134:- 200:!"
"""
import os, sys, collections, wave
from pathlib import Path
import z80
from PIL import Image

CLOCK = 3579545
LINE = 228                       # ciclos por linha; 262 linhas por quadro (59,92 Hz)
LOG = []
def log(*a):
    LOG.append(' '.join(str(x) for x in a))


class SD:
    """Cartão SDHC em SPI. Ignora o CS (o ROM solta o CS entre o R1 e o resto da resposta)."""
    def __init__(self, path):
        self.f = open(path, 'r+b') if path else None
        self.out = collections.deque()
        self.cmd = None          # bytes do comando em montagem
        self.acmd = False
        self.write_lba = None    # esperando token/dados de CMD24
        self.wbuf = None
        self.reads = 0
        self.writes = []
        self.multi = None

    def exchange(self, v):
        if not self.out and self.multi is not None and v == 0xFF:
            self.multi += 1; self.reads += 1; self.block(self.multi)
        r = self.out.popleft() if self.out else 0xFF
        if self.f is None: return 0xFF
        if self.wbuf is not None:
            self.wbuf.append(v)
            if len(self.wbuf) == 514:
                self.f.seek(self.write_lba * 512); self.f.write(bytes(self.wbuf[:512])); self.f.flush()
                self.writes.append(self.write_lba)
                self.wbuf = None; self.write_lba = None
                self.out.extend([0x05, 0x00, 0x00, 0xFF])
            return r
        if self.write_lba is not None:
            if v == 0xFE: self.wbuf = bytearray()
            return r
        if self.cmd is None:
            if v & 0xC0 == 0x40: self.cmd = bytearray([v])
            return r
        self.cmd.append(v)
        if len(self.cmd) == 6:
            c, arg = self.cmd[0] & 0x3F, int.from_bytes(self.cmd[1:5], 'big')
            self.cmd = None
            self.run(c, arg)
        return r

    def block(self, lba):
        self.f.seek(lba * 512); data = self.f.read(512).ljust(512, b'\0')
        self.out.append(0xFE); self.out.extend(data); self.out.extend([0xAA, 0xAA])

    def run(self, c, arg):
        acmd, self.acmd = self.acmd, False
        if c != 18: self.multi = None
        o = self.out; o.clear(); o.append(0xFF)
        if c == 0: o.append(0x01)
        elif c == 8: o.extend([0x01, 0x00, 0x00, 0x01, 0xAA])
        elif c == 55: o.append(0x01); self.acmd = True
        elif c == 41 and acmd: o.append(0x00)
        elif c == 58: o.extend([0x00, 0xC0, 0xFF, 0x80, 0x00])       # CCS=1 (SDHC)
        elif c == 12: o.extend([0x00, 0x00])
        elif c in (17, 18):
            self.reads += 1; self.multi = arg if c == 18 else None
            o.extend([0x00, 0xFF]); self.block(arg)
        elif c == 24: o.append(0x00); self.write_lba = arg
        else: o.append(0x04); log('SD comando não modelado', c, hex(arg))


class VDP:
    def __init__(self):
        self.vram = bytearray(0x4000); self.cram = bytearray(64); self.reg = bytearray(16)
        self.addr = 0; self.code = 0; self.first = None; self.status = 0; self.buf = 0; self.clatch = 0

    def ctrl(self, v):
        if self.first is None: self.first = v; return
        self.addr = self.first | ((v & 0x3F) << 8); self.code = v >> 6; self.first = None
        if self.code == 0: self.buf = self.vram[self.addr]; self.addr = (self.addr + 1) & 0x3FFF
        elif self.code == 2: self.reg[v & 0x0F] = self.addr & 0xFF

    def data_w(self, v):
        self.first = None
        if self.code == 3:
            a = self.addr & 0x3F
            if a & 1: self.cram[a - 1] = self.clatch; self.cram[a] = v
            else: self.clatch = v
        else: self.vram[self.addr & 0x3FFF] = v
        self.addr = (self.addr + 1) & 0x3FFF

    def stat(self):
        s = self.status; self.status = 0; self.first = None; return s | 0x1F

    def color(self, i):
        lo, hi = self.cram[i * 2], self.cram[i * 2 + 1]
        return ((lo & 15) * 17, (lo >> 4) * 17, (hi & 15) * 17)

    def render(self, gg=False):
        """Quadro inteiro 256x192, ou só a janela do Game Gear (160x144) com gg=True."""
        pal = [self.color(i) for i in range(32)]
        x0, y0, w, h = (48, 24, 160, 144) if gg else (0, 0, 256, 192)
        img = Image.new('RGB', (w, h), pal[16 + (self.reg[7] & 15)]); px = img.load()
        if not self.reg[1] & 0x40: return img
        nt = (self.reg[2] & 0x0E) << 10; sx = self.reg[8]; sy = self.reg[9]; v = self.vram
        prio = [[False] * w for _ in range(h)]
        for yy in range(h):
            ty = (yy + y0 + sy) % 224
            for xx in range(w):
                tx = (xx + x0 - sx) & 0xFF
                e = nt + (ty >> 3) * 64 + (tx >> 3) * 2
                t = v[e] | (v[e + 1] << 8)
                r = ty & 7; c = tx & 7
                if t & 0x400: r = 7 - r
                if not t & 0x200: c = 7 - c
                p = (t & 0x1FF) * 32 + r * 4
                ci = ((v[p] >> c) & 1) | (((v[p + 1] >> c) & 1) << 1) | (((v[p + 2] >> c) & 1) << 2) | (((v[p + 3] >> c) & 1) << 3)
                px[xx, yy] = pal[ci + (16 if t & 0x800 else 0)]
                prio[yy][xx] = bool(t & 0x1000) and ci != 0
        sat = (self.reg[5] & 0x7E) << 7; base = 0x2000 if self.reg[6] & 4 else 0; tall = 16 if self.reg[1] & 2 else 8
        spr = []
        for i in range(64):
            y = v[sat + i]
            if y == 0xD0: break
            spr.append((y + 1, v[sat + 0x80 + i * 2], v[sat + 0x81 + i * 2]))
        for sy0, sx0, t in reversed(spr):
            if tall == 16: t &= 0xFE
            for r in range(tall):
                y = ((sy0 + r) & 0xFF) - y0
                if not 0 <= y < h: continue
                p = base + t * 32 + r * 4
                for c in range(8):
                    x = sx0 + c - (8 if self.reg[0] & 8 else 0) - x0
                    if not 0 <= x < w: continue
                    b = 7 - c
                    ci = ((v[p] >> b) & 1) | (((v[p + 1] >> b) & 1) << 1) | (((v[p + 2] >> b) & 1) << 2) | (((v[p + 3] >> b) & 1) << 3)
                    if ci and not prio[y][x]: px[x, y] = pal[16 + ci]
        return img


def st_page_guard(page):
    """Páginas 00-03 da área de sistema: boot e sistema de reserva. Nada pode gravar ali."""
    return page % 8 < 4


def data_end(gg):
    """Fim dos dados do firmware (início + tamanho da área _INITIALIZED, do mapa do ligador)."""
    import re
    t = open(os.path.join(os.path.dirname(gg), 'gearmenu.map')).read()
    return int(re.search(r'([0-9A-F]{8})\s+s__INITIALIZED', t).group(1), 16) + int(re.search(r'([0-9A-F]{8})\s+l__INITIALIZED', t).group(1), 16)


def clone(src, dst):
    """Cópia de trabalho de uma imagem de cartão sem ocupar disco: clone APFS no macOS, reflink/esparsa no Linux."""
    import subprocess
    cmd = ['cp', '-c'] if sys.platform == 'darwin' else ['cp', '--reflink=auto', '--sparse=always']
    subprocess.run(cmd + [src, dst], check=True)


class Sim:
    """Console + fita. A flash de jogo (1 MB) começa com o ROM dado, como se o sistema original
    o tivesse carregado "como jogo". cart=False simula um emulador comum (sem os registradores)."""
    def __init__(self, rom, sd_path, sram_fill=0x00, cart=True, os_image=None):
        """os_image: sistema de 32 KB nas páginas 04-05 da área de sistema; o console parte dele (como depois de
        um "Update OS") e `rom`, se dado, é o que está na área de jogo."""
        self.flash = bytearray((rom or b'').ljust(0x100000, b'\xff'))      # área de jogo
        self.sysflash = bytearray(b'\x76' * 0x20000)                       # área de sistema (HALT onde não há nada)
        self.os_mode = os_image is not None
        if self.os_mode: self.sysflash[0x10000:0x18000] = os_image.ljust(0x8000, b'\xff')[:0x8000]
        self.allow_sys = False              # gravar na área de sistema só quando o teste pede (atualização de sistema)
        self.npages = 64 if cart else max(1, -(-len(rom) // 0x4000))
        self.cart = cart
        self.m = m = z80.Z80Machine()
        self.mem = m.memory
        self.bank = [4, 5, 2] if self.os_mode else [0, 1, 2]     # página em cada slot
        self.area = [0, 0, 2] if self.os_mode else [2, 2, 2]     # área de cada slot: 0 = sistema, 2 = jogo
        self.sram = [bytearray([sram_fill]) * 0x4000, bytearray([sram_fill]) * 0x4000]
        self.page = None                    # página da FRAM mapeada em 0x8000
        self.cfg = 0x00 if self.os_mode else 0x20; self.key = b''; self.regs_on = False
        self.fstate = 'read'; self.bypass = False
        self.erased = []; self.syserased = []; self.programmed = 0; self.fatal = []; self.launches = []
        import hashlib
        self.fhash = hashlib.sha1(); self.fcount = 0; self.fhead = []
        self.sd = SD(sd_path); self.spi = 0xFF
        self.vdp = VDP(); self.pad = 0xFF; self.start = 0xC0
        self.psg = []; self.line = 0; self.frames = 0; self.regwrites = []
        self.vdp_last = -1000; self.vdp_fast = []          # escritas de dados rápidas demais para o VDP real
        self.next_line = LINE; self._ft_last = 0; self._ft_base = 0
        self.on_frame = None                # chamado a cada início de VBlank
        for slot in range(3): self.map_slot(slot)
        m.mark_addrs(0x0000, 0xC000, m.WRITE_MARK)
        m.mark_addrs(0xE000, 0x2000, m.WRITE_MARK)
        m.mark_addrs(0x7F00, 2, m.READ_MARK)
        m.mark_addrs(0xFFF8, 2, m.READ_MARK)
        m.set_read_callback(self.rd); m.set_write_callback(self.wr)
        self.stack_lo = None; self.stack_min = 0xDFF0
        m.set_input_callback(self.inp); m.set_output_callback(self.outp)

    # ---- mapeamento
    def page_bytes(self, slot):
        if slot == 2 and self.page is not None: return self.sram[self.page]
        if self.area[slot]:
            n = self.bank[slot] % self.npages
            return self.flash[n * 0x4000:(n + 1) * 0x4000]
        n = self.bank[slot] % 8
        return self.sysflash[n * 0x4000:(n + 1) * 0x4000]

    def map_slot(self, slot):
        self.mem[slot * 0x4000:(slot + 1) * 0x4000] = self.page_bytes(slot)

    def set_fffc(self, v):
        if self.page is not None: self.sram[self.page][:] = self.mem[0x8000:0xC000]
        self.page = ((v >> 2) & 1) if v & 8 else None
        if self.regs_on: self.area[2] = v & 2            # jogos travados escrevem FFFC=0x08 para o save: a área não muda
        self.map_slot(2)

    def rd(self, a):
        if not self.cart: return self.mem[a]
        if a == 0x7F00: return self.spi if self.regs_on else self.mem[a]
        if a == 0x7F01: return 0x00 if self.regs_on else self.mem[a]
        if a == 0xFFF8: return self.cfg
        return self.mem[a]

    def wr(self, a, v):
        if a >= 0xE000:
            self.mem[a] = v; self.mem[a - 0x2000] = v
            if a < 0xFFF8: return
            self.regwrites.append((a, v))
            if a == 0xFFFC: self.set_fffc(v) if self.cart else None
            elif a in (0xFFFA, 0xFFFB) and self.cart:
                if self.regs_on: self.area[a - 0xFFFA] = v & 2; self.map_slot(a - 0xFFFA)
            elif a in (0xFFFD, 0xFFFE, 0xFFFF):
                slot = a - 0xFFFD; self.bank[slot] = v
                if not (slot == 2 and self.page is not None): self.map_slot(slot)
            elif not self.cart: return
            elif a == 0xFFF8:
                if self.regs_on:
                    self.cfg = v
                    if v & 0x20 and not v & 1: pass
            elif a == 0xFFF9:
                self.key = (self.key + bytes([v]))[-3:]
                if self.key == b'REN': self.regs_on = True
                elif v == 0 and self.regs_on and (self.cfg & 0x20 or self.cfg == 0):
                    self.regs_on = False
            return
        if self.stack_lo is not None and self.stack_lo <= a < 0xDFF0:
            self.mem[a] = v
            if a < self.stack_min and self.m.pc >= 0x0100: self.stack_min = a    # fora da limpeza da RAM na partida
            return
        if not self.cart: return
        if a == 0x7F00 and self.regs_on: self.spi = self.sd.exchange(v); return
        if a >= 0x8000 and self.page is not None: self.mem[a] = v; return
        self.flash_cmd(a, v)

    # ---- flash NOR (comandos AMD) vista pelo slot 2
    def flash_cmd(self, a, v):
        if a < 0x8000 or not self.regs_on:
            self.fatal.append('escrita em ROM fora do slot 2 ou travado: %04X=%02X pc=%04X' % (a, v, self.m.pc)); return
        sysarea = not self.area[2]
        if sysarea and not self.allow_sys:
            self.fatal.append('COMANDO DE FLASH NA ÁREA DE SISTEMA: %04X=%02X pc=%04X' % (a, v, self.m.pc)); return
        if sysarea and st_page_guard(self.bank[2]):
            self.fatal.append('COMANDO DE FLASH NO BOOT/RESERVA (página %d)' % self.bank[2]); return
        fl = self.sysflash if sysarea else self.flash
        off = (self.bank[2] % (8 if sysarea else 64)) * 0x4000 + (a - 0x8000); lo = a & 0xFFF; st = self.fstate
        self.fhash.update(bytes([self.bank[2] & 0xFF, a >> 8, a & 0xFF, v])); self.fcount += 1
        if len(self.fhead) < 40: self.fhead.append((self.bank[2], '%04X' % a, '%02X' % v))
        if st == 'prog':
            if sysarea: fl[off] &= v; self.sysprog = getattr(self, 'sysprog', 0) + 1; self.sysmap()
            else: self.fset(off, self.flash[off] & v); self.programmed += 1
            self.fstate = 'bypass' if self.bypass else 'read'
        elif st == 'bypass':
            if v == 0xA0: self.fstate = 'prog'
            elif v == 0x90: self.fstate = 'bypass_exit'
            else: self.fatal.append('comando inválido no modo bypass: %02X' % v)
        elif st == 'bypass_exit':
            self.bypass = False; self.fstate = 'read'
        elif v == 0xF0: self.fstate = 'read'
        elif st in ('read', 'erase', 'erasing') and lo == 0xAAA and v == 0xAA: self.fstate = 'e1' if st == 'erase' else 'u1'
        elif st == 'u1' and lo == 0x555 and v == 0x55: self.fstate = 'u2'
        elif st == 'u2' and lo == 0xAAA:
            if v == 0x80: self.fstate = 'erase'
            elif v == 0x20: self.bypass = True; self.fstate = 'bypass'
            elif v == 0xA0: self.fstate = 'prog'
            else: self.fatal.append('comando de flash desconhecido: %02X' % v); self.fstate = 'read'
        elif st == 'e1' and lo == 0x555 and v == 0x55: self.fstate = 'e2'
        elif st in ('e2', 'erasing') and v == 0x30:
            size = 0x10000 if sysarea else 0x2000        # sistema: setores de 64 KB (o atualizador apaga 04-07 de uma vez)
            sec = off & ~(size - 1)
            fl[sec:sec + size] = b'\xff' * size
            (self.syserased if sysarea else self.erased).append(sec); self.fstate = 'erasing'
            for slot in range(3): self.map_slot(slot)
        elif st == 'e2' and v == 0x10: self.fatal.append('APAGAR O CHIP INTEIRO pedido')
        else:
            self.fatal.append('sequência de flash inesperada: estado %s %04X=%02X pc=%04X' % (st, a, v, self.m.pc)); self.fstate = 'read'

    def fset(self, off, v):
        self.flash[off] = v
        page, o = divmod(off, 0x4000)
        for slot in range(3):
            if self.bank[slot] % 64 == page and not (slot == 2 and self.page is not None) and self.area[slot]:
                self.mem[slot * 0x4000 + o] = v

    def sysmap(self):
        for slot in range(3):
            if not self.area[slot] and not (slot == 2 and self.page is not None): self.map_slot(slot)

    def inp(self, port):
        p = port & 0xFF
        if p == 0xBF: return self.vdp.stat()
        if p == 0xBE: v = self.vdp.buf; self.vdp.buf = self.vdp.vram[self.vdp.addr]; self.vdp.addr = (self.vdp.addr + 1) & 0x3FFF; return v
        if p == 0x00: return self.start
        if p == 0xDC: return self.pad
        if p == 0xDD: return 0xFF
        if p == 0x7E: return self.line if self.line < 0xDB else self.line - 6
        return 0xFF

    def outp(self, port, v):
        p = port & 0xFF
        if p == 0xBE:
            # o VDP real só aceita uma escrita de dados a cada ~28 ciclos enquanto desenha a tela (fora do VBlank,
            # com a tela ligada); mais rápido que isso, uma escrita atropela a outra
            t = self.now()
            if t - self.vdp_last < 28 and self.vdp.reg[1] & 0x40 and self.line < 192:
                self.vdp_fast.append((self.m.pc, t - self.vdp_last))
            self.vdp_last = t
            self.vdp.data_w(v)
        elif p == 0xBF: self.vdp.ctrl(v)
        elif p == 0x7F: self.psg.append((self.now(), v))

    def now(self):
        """Ciclos desde o reset (o frame_tick do emulador zera a cada 100000)."""
        ft = self.m.frame_tick
        if ft < self._ft_last: self._ft_base += 100000
        self._ft_last = ft
        return self._ft_base + ft

    def watch_stack(self, data_end):
        """Passa a anotar a escrita mais baixa entre o fim dos dados e o topo da pilha (0xDFF0): stack_min."""
        self.stack_lo = data_end; self.stack_min = 0xDFF0
        self.m.mark_addrs(data_end, 0xDFF0 - data_end, self.m.WRITE_MARK)

    def frame(self):
        m, vdp = self.m, self.vdp
        for self.line in range(262):
            m.ticks_to_stop = max(1, self.next_line - self.now()); m.run()
            self.next_line += LINE
            if self.line == 192:
                vdp.status |= 0x80; self.frames += 1
                if self.on_frame: self.on_frame(self)
            if vdp.status & 0x80 and vdp.reg[1] & 0x20: m.on_handle_active_int()
        if self.page is not None: self.sram[self.page][:] = self.mem[0x8000:0xC000]

    def buttons(self, s):
        bits = {'U': 1, 'D': 2, 'L': 4, 'R': 8, '1': 16, '2': 32}
        self.pad = 0xFF
        for ch in s:
            if ch in bits: self.pad &= ~bits[ch]
        self.start = 0x40 if 'S' in s else 0xC0

    def shot(self, path=None, scale=3):
        img = self.vdp.render(gg=True)
        if scale != 1: img = img.resize((160 * scale, 144 * scale), Image.NEAREST)
        if path: img.save(path)
        return img

    def text(self, base=32):
        """Mapa de tiles visível como texto, supondo tile = código ASCII - 32 + base."""
        v = self.vdp; nt = (v.reg[2] & 0x0E) << 10; rows = []
        for ty in range(3, 21):
            row = ''
            for tx in range(6, 26):
                t = (v.vram[nt + ty * 64 + tx * 2] | ((v.vram[nt + ty * 64 + tx * 2 + 1] & 1) << 8))
                c = (t - base) % 96 + 32 if base != 32 else t
                row += chr(c) if 32 <= c < 127 and (base == 32 or t < 288 + base) else '.'
            rows.append(row)
        return rows


PSG_VOL = [10 ** (-a / 10) for a in range(15)] + [0.0]       # 2 dB por passo

def psg_levels(events):
    """Escritas no PSG -> [(ciclo, nível)] somando só canais de tom com período <= 1 (usados como DAC)."""
    vol = [15] * 4; per = [0x3FF] * 3; latch = 0; out = []
    for t, v in events:
        if v & 0x80:
            latch = (v >> 4) & 7; ch = latch >> 1
            if latch & 1: vol[ch] = v & 15
            elif ch < 3: per[ch] = (per[ch] & 0x3F0) | (v & 15)
        else:
            ch = latch >> 1
            if latch & 1: vol[ch] = v & 15
            elif ch < 3: per[ch] = (per[ch] & 0x00F) | ((v & 0x3F) << 4)
        out.append((t, sum(PSG_VOL[vol[c]] for c in range(3) if per[c] <= 1)))
    return out

def psg_wav(events, path, rate=44100):
    """Render do DAC do PSG para WAV mono; devolve (duração em s, amostras float)."""
    import numpy as np
    lv = psg_levels(events)
    if not lv: return 0.0, np.zeros(0)
    t0, t1 = lv[0][0], lv[-1][0]
    n = int((t1 - t0) / CLOCK * rate) + 1
    ticks = np.array([t for t, _ in lv]); vals = np.array([l for _, l in lv])
    idx = np.searchsorted(ticks, t0 + np.arange(n) * (CLOCK / rate), side='right') - 1
    sig = vals[np.clip(idx, 0, len(vals) - 1)]
    ac = sig - sig.mean()
    pcm = np.clip(ac / max(1e-9, np.abs(ac).max()) * 30000, -32767, 32767).astype('<i2')
    with wave.open(str(path), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(pcm.tobytes())
    return n / rate, sig


def main(argv):
    rom = Path(argv[1]).read_bytes(); out = Path(argv[3]); out.mkdir(parents=True, exist_ok=True)
    script = sorted((int(a), b) for a, b in (it.split(':') for it in argv[4].split()))
    fill = int(argv[5], 16) if len(argv) > 5 else 0
    s = Sim(rom, argv[2], fill)
    last = script[-1][0]; i = 0
    for f in range(last + 1):
        while i < len(script) and script[i][0] == f:
            act = script[i][1]; i += 1
            if act == '!':
                s.shot(out / ('f%05d.png' % f))
                print('--- quadro', f, 'pc=%04X' % s.m.pc, 'leituras SD', s.sd.reads, 'escritas SD', len(s.sd.writes))
                for r in s.text(): print('   |' + r + '|')
            else: s.buttons('' if act == '-' else act)
        s.frame()
    print('VDP regs', s.vdp.reg[:11].hex(), 'cfg %02X' % s.cfg, 'regs_on', s.regs_on, 'page', s.page, 'bancos', s.bank)
    print('escritas fora de RAM (flash?):', len(s.flash_writes), [('%04X' % p, '%04X' % a, '%02X' % v) for p, a, v in s.flash_writes[:12]])
    for l in LOG[:20]: print('LOG', l)
    return s

if __name__ == '__main__':
    main(sys.argv)

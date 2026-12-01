"""Imagem de cartão SD (FAT32) em Python puro, com a geometria do cartão real: MBR, partição no setor 8192 e
clusters de 32 KB. A ordem das entradas de cada pasta é a pedida (alfabética ou embaralhada com semente), coisa
que montar a imagem pelo sistema operacional não deixa escolher. O arquivo é esparso: só o conteúdo ocupa disco.
uso: fatimg.py PASTA SAIDA.img [--shuffle SEMENTE]"""
import os, random, struct, sys

TOTAL, START, SIZE, SPC, RSVD, NFATS = 7577600, 8192, 7569408, 64, 32, 2
FATSZ = -(-((SIZE - RSVD) // SPC + 2) * 4 // 512)
DATA = START + RSVD + NFATS * FATSZ
DATE = ((2026 - 1980) << 9) | (1 << 5) | 1
OK83 = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!#$%&'()-@^_`{}~")

def short_name(name, used):
    """Nome 8.3 (11 bytes) único na pasta, se a entrada precisa de nome longo e as marcas de caixa.
    Como o macOS e o Windows: nome 8.3 todo em minúsculas não ganha nome longo, só as marcas 0x08/0x10."""
    base, dot, ext = name.rpartition('.') if '.' in name[1:] else (name, '', '')
    clean = lambda s: ''.join(c if c in OK83 else '_' for c in s.upper() if c not in ' .')
    b, e = clean(base), clean(ext)[:3]
    exact = len(b) <= 8 and len(clean(ext)) <= 3 and (b + ('.' + e if e else '')) == name.upper()
    if not exact or (b, e) in used:
        n = 1; tail = lambda n: b[:8 - len('~%d' % n)][:6] + '~%d' % n
        while (tail(n), e) in used: n += 1
        b = tail(n)
    used.add((b, e))
    sfn = (b.ljust(8) + e.ljust(3)).encode('latin1')
    one_case = lambda s: s == s.upper() or s == s.lower()
    if exact and one_case(base) and one_case(ext):
        return sfn, False, (0x08 if base != base.upper() else 0) | (0x10 if ext != ext.upper() else 0)
    return sfn, True, 0

def entries(name, attr, clus, size, used):
    sfn, lfn, case = short_name(name, used); out = b''
    if lfn:
        chk = 0
        for c in sfn: chk = (((chk & 1) << 7) + (chk >> 1) + c) & 0xFF
        u = name.encode('utf-16-le'); u += b'\0\0' if len(u) % 26 else b''; u += b'\xff' * (-len(u) % 26)
        parts = [u[i:i + 26] for i in range(0, len(u), 26)]
        for k in range(len(parts), 0, -1):
            p = parts[k - 1]
            out += bytes([k | (0x40 if k == len(parts) else 0)]) + p[:10] + bytes([0x0F, 0, chk]) + p[10:22] + b'\0\0' + p[22:26]
    return out + sfn + struct.pack('<BBBHHHHHHHI', attr, case, 0, 0, DATE, DATE, clus >> 16, 0, DATE, clus & 0xFFFF, size)

def build(src, out, shuffle=None):
    rng = random.Random(shuffle); fat = [0x0FFFFFF8, 0x0FFFFFFF]; blobs = []          # blobs: (cluster, bytes ou caminho)
    def alloc(nbytes):
        n = max(1, -(-nbytes // (SPC * 512))); first = len(fat)
        fat.extend(list(range(first + 1, first + n)) + [0x0FFFFFFF])
        return first
    def walk(path, me, parent):                             # devolve os bytes do diretório `path` (já com cluster `me`)
        names = sorted(n for n in os.listdir(path) if not n.startswith('.'))
        if shuffle is not None: rng.shuffle(names)
        raw = entries('GGSIM', 0x08, 0, 0, set()) if parent is None else \
            b'.          ' + struct.pack('<BBBHHHHHHHI', 0x10, 0, 0, 0, DATE, DATE, me >> 16, 0, DATE, me & 0xFFFF, 0) + \
            b'..         ' + struct.pack('<BBBHHHHHHHI', 0x10, 0, 0, 0, DATE, DATE, parent >> 16, 0, DATE, parent & 0xFFFF, 0)
        used = set(); todo = []
        for n in names:
            p = os.path.join(path, n)
            if os.path.isdir(p):
                c = alloc((len(os.listdir(p)) + 3) * 32 * 21)       # folga: cada item pode ter até 20 entradas de nome longo
                raw += entries(n, 0x10, c, 0, used); todo.append((p, c))
            else:
                size = os.path.getsize(p); c = alloc(size) if size else 0
                raw += entries(n, 0x20, c, size, used)
                if size: blobs.append((c, p))
        blobs.append((me, raw))
        for p, c in todo: walk(p, c, 0 if parent is None else me)
    root_n = len([n for n in os.listdir(src) if not n.startswith('.')])
    walk(src, alloc((root_n + 2) * 32 * 21), None)
    assert len(fat) < (SIZE - RSVD - NFATS * FATSZ) // SPC, 'conteúdo maior que o cartão'
    vbr = bytearray(512)
    vbr[0:11] = b'\xeb\x58\x90MSDOS5.0'
    struct.pack_into('<HBHBHHBHHHII', vbr, 11, 512, SPC, RSVD, NFATS, 0, 0, 0xF8, 0, 63, 255, START, SIZE)
    struct.pack_into('<IHHIHH', vbr, 36, FATSZ, 0, 0, 2, 1, 6)
    vbr[64:67] = b'\x80\x00\x29'; vbr[67:71] = b'GEAR'; vbr[71:82] = b'GGSIM      '; vbr[82:90] = b'FAT32   '; vbr[510:512] = b'\x55\xaa'
    info = bytearray(512); info[0:4] = b'RRaA'; info[484:488] = b'rrAa'
    struct.pack_into('<II', info, 488, (SIZE - RSVD - NFATS * FATSZ) // SPC + 2 - len(fat), len(fat)); info[508:512] = b'\0\0\x55\xaa'
    mbr = bytearray(512)
    mbr[446:462] = struct.pack('<B3sB3sII', 0, b'\xfe\xff\xff', 0x0C, b'\xfe\xff\xff', START, SIZE); mbr[510:512] = b'\x55\xaa'
    table = struct.pack('<%dI' % len(fat), *fat)
    with open(out, 'wb') as f:
        f.truncate(TOTAL * 512)
        f.write(mbr)
        for base in (START, START + 6): f.seek(base * 512); f.write(vbr); f.write(info)
        for k in range(NFATS): f.seek((START + RSVD + k * FATSZ) * 512); f.write(table)
        for c, what in blobs:
            f.seek((DATA + (c - 2) * SPC) * 512)
            if isinstance(what, bytes): f.write(what)
            else:
                with open(what, 'rb') as g: f.write(g.read())

if __name__ == '__main__':
    build(sys.argv[1], sys.argv[2], int(sys.argv[4]) if len(sys.argv) > 4 and sys.argv[3] == '--shuffle' else None)

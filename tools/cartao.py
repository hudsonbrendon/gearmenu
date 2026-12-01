"""Prepara o cartão SD para o Gear Menu:
  - copia build/gearmenu.gg para a raiz;
  - cria SAVE/<jogo>.srm (16 KB) para cada jogo que ainda não tem (o firmware só regrava .srm que já existe);
  - monta GEARMENU/covers.gmc com a capa de cada jogo (56x72, 16 cores);
  - monta GEARMENU/info.gmc com ano, gênero, empresa e nº de jogadores (metadat do libretro-database);
  - monta GEARMENU/cheats.gmc com os códigos Game Genie de cada jogo (correções de ROM, aplicadas na carga).
    Códigos Action Replay mexem na RAM e não podem ser aplicados por uma fita: ficam de fora.

Capas: identifica cada ROM pelo CRC32 nas listas No-Intro do libretro-database e busca a arte no
libretro-thumbnails (caixa, senão tela de título). Tudo fica em cache; nenhuma ROM sai do computador.

  - regrava cada pasta de jogos em ordem alfabética no próprio cartão (a FAT guarda a ordem de criação): a lista
    abre mais depressa e em ordem de verdade, porque o console só confere as 3 primeiras letras;
  - compila GEARMENU/themes.txt (temas feitos por você) em GEARMENU/themes.gmc.

uso: cartao.py RAIZ_DO_CARTAO [--sem-capas] [--sem-ordenar] [--offline]
"""
import configparser, json, os, re, struct, sys, urllib.parse, urllib.request, zlib
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
CACHE = Path.home() / 'Library/Caches/gearmenu'
OLD = Path.home() / 'Library/Application Support/MGR GG OS/cache'      # cache do gerenciador MGR, se existir: reaproveita
SKIP = {'save', 'mgr', 'thumbs', 'gearmenu', 'system volume information'}
SYS = {'.gg': ('gg', 'Sega - Game Gear'), '.sms': ('sms', 'Sega - Master System - Mark III'), '.sg': ('sg', 'Sega - SG-1000')}
RAW = 'https://raw.githubusercontent.com/'
W, H = 56, 72

def fetch(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'gearmenu-cartao'})
    try: return urllib.request.urlopen(req, timeout=25).read()
    except Exception: return None

def dat(key, title, offline):
    """{crc32: nome No-Intro} do sistema."""
    p = CACHE / ('dat-%s.dat' % key)
    if not p.exists():
        old = OLD / p.name
        data = old.read_bytes() if old.exists() else (None if offline else fetch(RAW + 'libretro/libretro-database/master/metadat/no-intro/' + urllib.parse.quote(title) + '.dat'))
        if not data: return {}
        p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(data)
    out = {}
    for m in re.finditer(r'\ngame \(\s*name "([^"]+)"(.*?)\n\)', p.read_text(errors='replace'), re.S):
        for c in re.findall(r'crc ([0-9A-Fa-f]{8})', m.group(2)): out[int(c, 16)] = m.group(1)
    return out

def art(key, title, name, offline):
    """PNG da arte do jogo `name` (caminho) ou None."""
    fn = re.sub(r'[&*/:`<>?\\|"]', '_', name) + '.png'
    for kind in ('Named_Boxarts', 'Named_Titles'):
        for base in (CACHE / 'png', OLD / 'png'):
            p = base / key / kind / fn
            if p.exists() and p.stat().st_size > 100: return p
    if offline: return None
    repo = title.replace(' ', '_')
    for kind in ('Named_Boxarts', 'Named_Titles'):
        url = RAW + 'libretro-thumbnails/%s/master/%s/' % (repo, kind)
        data = fetch(url + urllib.parse.quote(fn))
        if data and not data.startswith(b'\x89PNG') and len(data) < 300:          # atalho (link) do repositório
            data = fetch(url + urllib.parse.quote(data.decode(errors='replace').strip()))
        if data and data.startswith(b'\x89PNG'):
            p = CACHE / 'png' / key / kind / fn
            p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(data)
            return p
    return None

def record(png):
    """Imagem -> 2048 bytes: 12 cores (formato do Game Gear) + 8 de folga + 63 tiles de 4 planos.
    Os pixels usam os índices 4-15: as 4 primeiras cores da paleta ficam com as barras do menu."""
    src = Image.open(png).convert('RGB')
    src.thumbnail((W, H), Image.LANCZOS)
    canvas = Image.new('RGB', (W, H), (0, 0, 0))
    canvas.paste(src, ((W - src.width) // 2, (H - src.height) // 2))
    q = canvas.quantize(12, method=Image.MEDIANCUT, dither=Image.FLOYDSTEINBERG)
    pal = (q.getpalette() + [0] * 36)[:36]; px = q.load()
    out = bytearray()
    for i in range(12):
        r, g, b = (min(15, (v + 8) // 17) for v in pal[i * 3:i * 3 + 3])
        out += bytes([(g << 4) | r, b])
    out += bytes(8)
    for ty in range(H // 8):
        for tx in range(W // 8):
            for y in range(8):
                row = [px[tx * 8 + x, ty * 8 + y] + 4 for x in range(8)]
                for plane in range(4): out.append(sum(((row[x] >> plane) & 1) << (7 - x) for x in range(8)))
    assert len(out) == 2048
    return bytes(out)

# ---------------------------------------------------------------- informações (ano, gênero, empresa, jogadores)
META = {'releaseyear': 'releaseyear', 'genre': 'genre', 'developer': 'developer', 'publisher': 'publisher', 'maxusers': 'users'}

def meta(key, title, offline):
    """{crc32: {campo: valor}} a partir dos metadat do libretro-database."""
    out = {}
    for kind, field in META.items():
        p = CACHE / ('meta-%s-%s.dat' % (kind, key))
        if not p.exists():
            data = None if offline else fetch(RAW + 'libretro/libretro-database/master/metadat/%s/' % kind + urllib.parse.quote(title) + '.dat')
            p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(data if data and not data.startswith(b'404') else b'')
        for m in re.finditer(r'\ngame \((.*?)\n\)', p.read_text(errors='replace'), re.S):
            v = re.search(r'\b%s\s+"?([^"\n]+?)"?\s*\n' % field, m.group(1))
            if v:
                for c in re.findall(r'crc ([0-9A-Fa-f]{8})', m.group(1)): out.setdefault(int(c, 16), {})[kind] = v.group(1).strip()
    return out

def info_record(m, nointro):
    asc = lambda t, n: ''.join(c if 32 <= ord(c) <= 126 else '?' for c in t)[:n - 1].encode().ljust(n, b'\0')
    year = int(m['releaseyear']) if m.get('releaseyear', '').isdigit() else 0
    users = int(m['maxusers']) if m.get('maxusers', '').isdigit() else 0
    region = re.search(r'\(([^)]*)\)', nointro)
    rec = struct.pack('<HB', year, min(users, 9)) + asc(m.get('genre', ''), 16) + asc(m.get('developer', ''), 24) \
        + asc(m.get('publisher', ''), 24) + asc(region.group(1) if region else '', 16)
    return rec.ljust(512, b'\0')

# ---------------------------------------------------------------- cheats (Game Genie)
def gg_decode(code):
    """'DDA-AAA' ou 'DDA-AAA-XYX' -> (endereço, valor, comparar, usa comparar) ou None."""
    c = code.replace('-', '').strip().upper()
    if len(c) not in (6, 9) or any(ch not in '0123456789ABCDEF' for ch in c) or code.count('-') not in (1, 2): return None
    d = [int(ch, 16) for ch in c]
    value = (d[0] << 4) | d[1]
    addr = (d[2] << 8) | (d[3] << 4) | d[4] | ((d[5] ^ 0xF) << 12)
    if len(c) == 9:
        x = (d[6] << 4) | d[8]
        return addr, value, (((x >> 2) | (x << 6)) & 0xFF) ^ 0xBA, 1
    return addr, value, 0, 0

def cheat_index(key, title, offline):
    p = CACHE / ('cheats-%s.json' % key)
    if not p.exists():
        old = OLD / p.name; names = None
        if old.exists(): names = json.loads(old.read_text())
        elif not offline:
            data = fetch('https://api.github.com/repos/libretro/libretro-database/contents/' + urllib.parse.quote('cht/' + title))
            if data: names = [e['name'][:-4] for e in json.loads(data) if e['name'].endswith('.cht')]
        if names is None: return []
        p.parent.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps(names))
    return json.loads(p.read_text())

def cheat_text(key, title, name, offline):
    p = CACHE / 'cht' / key / (re.sub(r'[/:]', '_', name) + '.cht')
    if not p.exists():
        if offline: return ''
        data = fetch(RAW + 'libretro/libretro-database/master/cht/' + urllib.parse.quote(title + '/' + name + '.cht'))
        p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(data or b'')
    return p.read_text(errors='replace')

def cheats_for(key, title, nointro, index, offline):
    """[(descrição, [códigos decodificados])] só com correções de ROM."""
    base = nointro.split(' (')[0]
    cands = [n for n in index if n == nointro] + [n for n in index if n.split(' (')[0] == base and '(Game Genie)' in n]
    out = []; seen = set()
    for n in cands:
        t = cheat_text(key, title, n, offline)
        desc = dict(re.findall(r'cheat(\d+)_desc\s*=\s*"([^"]*)"', t)); code = dict(re.findall(r'cheat(\d+)_code\s*=\s*"([^"]*)"', t))
        for i in sorted(code, key=int):
            dec = [gg_decode(c) for c in re.split(r'[+ ]+', code[i]) if c]
            if not dec or any(d is None or d[0] >= 0xC000 for d in dec): continue
            k = tuple(dec)
            if k in seen: continue
            seen.add(k); out.append((desc.get(i, 'Cheat'), dec[:8]))
    return out[:8]

def cheat_record(cheats):
    rec = bytearray([len(cheats)])
    for desc, codes in cheats:
        name = ''.join(c if 32 <= ord(c) <= 126 else '?' for c in desc)[:20].encode()
        rec += name.ljust(21, b'\0') + bytes([len(codes)])
        rec += b''.join(struct.pack('<HBBB', *c) for c in codes).ljust(40, b'\0')
    return bytes(rec).ljust(512, b'\0')

def apply_cheats(rom, codes):
    """A regra do firmware, para conferência: abaixo de 0x4000 é a página 0; acima, com comparação, vale em toda página."""
    rom = bytearray(rom)
    for addr, val, cmp, use in codes:
        if addr >= 0xC000: continue
        if addr >= 0x4000 and use:
            for off in range(addr & 0x3FFF, len(rom), 0x4000):
                if rom[off] == cmp: rom[off] = val
        elif addr < len(rom) and (not use or rom[addr] == cmp): rom[addr] = val
    return bytes(rom)

def name_hash(filename):
    """O mesmo hash que o firmware calcula: djb2 do nome sem extensão, minúsculas, fora do ASCII vira '?'."""
    s = ''.join(c if 32 <= ord(c) <= 126 else '?' for c in filename)[:126]
    for k in range(1, 5):
        if k < len(s) and s[-k] == '.': s = s[:-k]; break
    h = 5381
    for c in s:
        o = ord(c) + 32 if 'A' <= c <= 'Z' else ord(c)
        h = (h * 33 + o) & 0xFFFFFFFF
    return h

# ---------------------------------------------------------------- temas do usuário
THEME_KEYS = ('fundo', 'texto', 'apagado', 'destaque', 'barra', 'barra_texto', 'barra_apagado', 'barra_destaque')
ICONS = (0x2CF, 0x06A, 0xFA3, 0x33F)             # cores dos ícones, iguais às do firmware (src/themes.c)
THEME_TEMPLATE = """# Temas do Gear Menu feitos por voce. Cada [secao] e um tema (ate 8, nome de ate 11 letras sem acento).
# Cores em #RRGGBB; o Game Gear tem 16 niveis por canal, entao #FF8800 e #F08000 saem iguais.
# Depois de editar, rode tools/cartao.py de novo (ou "make card"): ele gera o themes.gmc que o console le.
# Tire o "#" das linhas abaixo para ativar o exemplo.

#[Exemplo]
#fundo          = #102030
#texto          = #FFFFFF
#apagado        = #7090B0
#destaque       = #FFCC22
#barra          = #22BBFF
#barra_texto    = #102030
#barra_apagado  = #105080
#barra_destaque = #FFFFFF
"""

def color(v):
    m = re.fullmatch(r'#?([0-9a-fA-F]{6})', v.strip())
    assert m, 'cor inválida (use #RRGGBB): %r' % v
    r, g, b = (min(15, (int(m.group(1)[i:i + 2], 16) + 8) // 17) for i in (0, 2, 4))
    return (b << 8) | (g << 4) | r

def themes_pack(text):
    """themes.txt -> bytes de themes.gmc (None se não houver tema): setor 0 = marca e nº, setor 1 = registros de 44 bytes."""
    cp = configparser.ConfigParser(); cp.read_string(text)
    recs = []
    for name in cp.sections()[:8]:
        missing = [k for k in THEME_KEYS if k not in cp[name]]
        assert not missing, 'tema [%s]: falta %s' % (name, ', '.join(missing))
        c = [color(cp[name][k]) for k in THEME_KEYS]
        asc = ''.join(ch if 32 <= ord(ch) <= 126 else '?' for ch in name)[:11].encode().ljust(12, b'\0')
        recs.append(asc + struct.pack('<16H', *c[:4], *ICONS, *c[4:], *ICONS))
    if not recs: return None
    return (b'GMCT' + bytes([1, 0, 0, 0]) + struct.pack('<H', len(recs))).ljust(512, b'\0') + b''.join(recs).ljust(512, b'\0')

# ---------------------------------------------------------------- pastas em ordem
def order_key(d, name):
    up = ''.join(c.upper() if c.isascii() else c for c in name)       # como o console compara
    return (name.startswith('.'), not (d / name).is_dir(), up)

def reorder(d, tmp):
    """Move tudo de `d` para a pasta nova `tmp` em ordem (as entradas ficam gravadas nessa ordem) e a põe no lugar."""
    for n in sorted(os.listdir(d), key=lambda n: order_key(d, n)): os.rename(d / n, tmp / n)
    d.rmdir(); tmp.rename(d)

def sort_dirs(root):
    """Ordena no cartão as pastas que têm jogos. Não copia dados: só troca as entradas de pasta. Devolve quantas mexeu."""
    done = 0
    for tmp in [p for p in root.rglob('*.ord') if p.is_dir()]:        # ordenação interrompida antes: termina
        d = tmp.with_name(tmp.name[:-4])
        if d.is_dir(): reorder(d, tmp)
        else: tmp.rename(d)
        done += 1
    for d in sorted({p.parent for p in roms(root)} - {root}, key=lambda p: -len(p.parts)):
        names = os.listdir(d)                                        # na FAT, a ordem em que estão gravadas
        if names == sorted(names, key=lambda n: order_key(d, n)): continue
        tmp = d.with_name(d.name + '.ord'); tmp.mkdir()
        reorder(d, tmp); done += 1
    return done

def roms(root):
    for p in sorted(root.rglob('*')):
        rel = p.relative_to(root).parts
        if p.is_file() and p.suffix.lower() in SYS and not any(x.startswith('.') or x.lower() in SKIP for x in rel) \
                and p.name.lower() not in ('gearmenu.gg', 'mgr-gg-os.gg'):
            yield p

def main(argv):
    root = Path(argv[1]); offline = '--offline' in argv
    assert root.is_dir(), 'pasta do cartão não existe: %s' % root
    fw = ROOT / 'build/gearmenu.gg'
    if fw.exists(): (root / 'gearmenu.gg').write_bytes(fw.read_bytes())     # sem build local: use o gearmenu.gg da página de releases
    files = list(roms(root))
    save = root / 'SAVE'; save.mkdir(exist_ok=True); made = 0
    for p in files:
        s = save / (p.stem + '.srm')
        if not s.exists(): s.write_bytes(bytes(16384)); made += 1
    print('%d jogos; %d saves criados (os que já existiam não foram tocados)' % (len(files), made))
    if '--sem-ordenar' not in argv:
        n = sort_dirs(root)
        print('pastas de jogos em ordem alfabética no cartão: %s' % ('já estavam' if not n else '%d regravada(s)' % n))
        files = list(roms(root))
    gm = root / 'GEARMENU'; gm.mkdir(exist_ok=True)
    tf = gm / 'themes.txt'
    if not tf.exists(): tf.write_text(THEME_TEMPLATE)
    pack = themes_pack(tf.read_text(errors='replace'))
    if pack: (gm / 'themes.gmc').write_bytes(pack)
    else: (gm / 'themes.gmc').unlink(missing_ok=True)
    print('temas do cartão (GEARMENU/themes.txt): %d' % (struct.unpack_from('<H', pack, 8)[0] if pack else 0))
    if '--sem-capas' in argv: return
    dats = {}; recs = {}; missing = []; chts = {}; cidx = {}; hits = total = 0; metas = {}; infos = {}
    for n, p in enumerate(files):
        key, title = SYS[p.suffix.lower()]
        if key not in dats: dats[key] = dat(key, title, offline)
        data = p.read_bytes()
        if len(data) % 1024 == 512: data = data[512:]
        crc = zlib.crc32(data) & 0xFFFFFFFF
        name = dats[key].get(crc, p.stem)
        if key not in metas: metas[key] = meta(key, title, offline)
        if crc in metas[key]: infos.setdefault(name_hash(p.name), info_record(metas[key][crc], name))
        if key not in cidx: cidx[key] = cheat_index(key, title, offline)
        ch = cheats_for(key, title, name, cidx[key], offline)
        if ch:
            chts.setdefault(name_hash(p.name), cheat_record(ch))
            for _, codes in ch:                           # conferência da decodificação: o byte "comparar" tem que estar na ROM
                for addr, val, cmp, use in codes:
                    if use:
                        total += 1
                        hits += any(data[o] == cmp for o in ([addr] if addr < 0x4000 else range(addr & 0x3FFF, len(data), 0x4000)) if o < len(data))
        png = art(key, title, name, offline) or (art(key, title, p.stem, offline) if name != p.stem else None)
        if not png: missing.append(p.name); continue
        try: recs.setdefault(name_hash(p.name), record(png))
        except Exception as e: missing.append('%s (%s)' % (p.name, e))
        if n % 50 == 49: print('  capas: %d/%d' % (n + 1, len(files)), flush=True)
    write_packs(root / 'GEARMENU', recs, chts, infos)
    print('%d jogos com informações (ano, gênero, empresa)' % len(infos))
    print('%d jogos com cheats Game Genie; códigos com comparação que batem com a ROM: %d de %d' % (len(chts), hits, total))
    print('%d capas no pacote (%d KB); sem capa: %d %s' % (len(recs), (1024 + 2048 * len(recs)) // 1024, len(missing), missing[:6]))

def write_packs(gm, recs, chts, infos):
    """Grava covers.gmc / cheats.gmc / info.gmc em `gm` a partir de {hash do nome: registro}."""
    order = sorted(recs)
    head = (b'GMCV' + bytes([2, W // 8, H // 8, 0]) + struct.pack('<H', len(order))).ljust(512, b'\0')
    index = b''.join(struct.pack('<I', h) for h in order); index = index.ljust(-(-len(index) // 512) * 512, b'\0')
    gm.mkdir(exist_ok=True)
    (gm / 'covers.gmc').write_bytes(head + index + b''.join(recs[h] for h in order))
    co = sorted(chts)
    chead = (b'GMCH' + bytes([1, 0, 0, 0]) + struct.pack('<H', len(co))).ljust(512, b'\0')
    cindex = b''.join(struct.pack('<I', h) for h in co); cindex = cindex.ljust(-(-len(cindex) // 512) * 512, b'\0')
    if co: (gm / 'cheats.gmc').write_bytes(chead + cindex + b''.join(chts[h] for h in co))
    io = sorted(infos)
    ihead = (b'GMCI' + bytes([1, 0, 0, 0]) + struct.pack('<H', len(io))).ljust(512, b'\0')
    iindex = b''.join(struct.pack('<I', h) for h in io); iindex = iindex.ljust(-(-len(iindex) // 512) * 512, b'\0')
    if io: (gm / 'info.gmc').write_bytes(ihead + iindex + b''.join(infos[h] for h in io))

if __name__ == '__main__':
    main(sys.argv)

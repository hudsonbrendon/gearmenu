"""Prepara o cartão SD para o Gear Menu:
  - copia build/gearmenu.gg para a raiz;
  - cria SAVE/<jogo>.srm (16 KB) para cada jogo que ainda não tem (o firmware só regrava .srm que já existe);
  - regrava cada pasta de jogos em ordem alfabética no próprio cartão (a FAT guarda a ordem de criação): a lista
    abre mais depressa e em ordem de verdade, porque o console só confere as 3 primeiras letras;
  - GEARMENU/covers.gmc: a capa de cada jogo (56x72, 12 cores). Jogo sem capa (beta, protótipo, tradução) usa a
    de outra versão do mesmo título;
  - GEARMENU/shots.gmc: tela de título e foto em jogo (96x80);
  - GEARMENU/info.gmc: ano, gênero, empresa e nº de jogadores (metadat do libretro-database);
  - GEARMENU/colls.gmc: coleções por gênero, ano e empresa, e a lista de todos os jogos (para o "aleatório");
  - GEARMENU/cheats.gmc: até 16 códigos Game Genie por jogo, os seus (GEARMENU/cheats.txt) primeiro. Códigos Action
    Replay mexem na RAM e não podem ser aplicados por uma fita: ficam de fora;
  - GEARMENU/themes.txt -> themes.gmc (temas feitos por você) e a prévia deles em GEARMENU/temas.png;
  - GEARMENU/saves.gmc: 64 vagas para cópias de save, criado uma vez e nunca sobrescrito.

Identifica cada ROM pelo CRC32 nas listas No-Intro do libretro-database e busca as imagens no libretro-thumbnails.
Tudo fica em cache; nenhuma ROM sai do computador.

uso: cartao.py RAIZ_DO_CARTAO [--sem-capas] [--sem-ordenar] [--offline]
"""
import concurrent.futures, configparser, json, os, re, struct, sys, urllib.parse, urllib.request, zlib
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

def art(key, title, name, offline, kinds=('Named_Boxarts', 'Named_Titles')):
    """PNG (caminho) da primeira arte do jogo `name` entre os tipos `kinds`, ou None."""
    fn = re.sub(r'[&*/:`<>?\\|"]', '_', name) + '.png'
    for kind in kinds:
        for base in (CACHE / 'png', OLD / 'png'):
            p = base / key / kind / fn
            if p.exists() and p.stat().st_size > 100: return p
    if offline: return None
    repo = title.replace(' ', '_')
    for kind in kinds:
        url = RAW + 'libretro-thumbnails/%s/master/%s/' % (repo, kind)
        data = fetch(url + urllib.parse.quote(fn))
        if data and not data.startswith(b'\x89PNG') and len(data) < 300:          # atalho (link) do repositório
            data = fetch(url + urllib.parse.quote(data.decode(errors='replace').strip()))
        if data and data.startswith(b'\x89PNG'):
            p = CACHE / 'png' / key / kind / fn
            p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(data)
            return p
    return None

def tiles(png, w, h):
    """Imagem -> 12 cores (formato do Game Gear) + 8 bytes de folga + tiles de 4 planos, w x h pixels.
    Os pixels usam os índices 4-15: as 4 primeiras cores da paleta ficam com as barras do menu."""
    src = Image.open(png).convert('RGB')
    s = min(w / src.width, h / src.height)
    src = src.resize((max(1, round(src.width * s)), max(1, round(src.height * s))), Image.LANCZOS)
    canvas = Image.new('RGB', (w, h), (0, 0, 0))
    canvas.paste(src, ((w - src.width) // 2, (h - src.height) // 2))
    q = canvas.quantize(12, method=Image.MEDIANCUT, dither=Image.FLOYDSTEINBERG)
    pal = (q.getpalette() + [0] * 36)[:36]; px = q.load()
    out = bytearray()
    for i in range(12):
        r, g, b = (min(15, (v + 8) // 17) for v in pal[i * 3:i * 3 + 3])
        out += bytes([(g << 4) | r, b])
    out += bytes(8)
    for ty in range(h // 8):
        for tx in range(w // 8):
            for y in range(8):
                row = [px[tx * 8 + x, ty * 8 + y] + 4 for x in range(8)]
                for plane in range(4): out.append(sum(((row[x] >> plane) & 1) << (7 - x) for x in range(8)))
    return out

def record(png):
    """Capa: 2048 bytes (cores + 63 tiles de 56x72)."""
    out = tiles(png, W, H)
    assert len(out) == 2048
    return bytes(out)

SW, SH = 96, 80                                      # fotos: 12 x 10 tiles

def shot_record(png):
    """Foto: 4096 bytes (cores, byte 24 = há imagem, 120 tiles de 96x80). None vira uma vaga vazia."""
    if png is None: return bytes(4096)
    out = tiles(png, SW, SH); out[24] = 1
    return bytes(out).ljust(4096, b'\0')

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
    return out

CHEATS_TEMPLATE = """# Seus codigos Game Genie. Uma [secao] por jogo, com o nome do arquivo sem a extensao, igual esta no cartao.
# Cada linha: descricao = codigo (varios codigos para o mesmo cheat: separe com +). Vale para Game Gear e Master System.
# Os seus aparecem primeiro, antes dos da base do libretro (ate 16 por jogo).
# Codigos Action Replay mexem na RAM e uma fita nao consegue aplica-los: sao ignorados.
# Depois de editar, rode tools/cartao.py de novo (ou so plugue o cartao, com a atualizacao automatica ligada).
# Tire o "#" das linhas abaixo e troque pelos seus codigos.

#[Sonic The Hedgehog (World) (Rev 1)]
#Minha descricao = XXX-XXX-XXX
#Outro cheat = XXX-XXX + XXX-XXX-XXX
"""

def user_cheats(text):
    """cheats.txt -> ({nome do arquivo sem extensão, minúsculo: [(descrição, [códigos])]}, [avisos])."""
    cp = configparser.ConfigParser(delimiters=('=',), interpolation=None, strict=False)
    cp.optionxform = str
    cp.read_string(text)
    out, warn = {}, []
    for sec in cp.sections():
        for desc, val in cp[sec].items():
            codes = [gg_decode(c) for c in re.split(r'[+\s]+', val.strip()) if c]
            if not codes or None in codes: warn.append('[%s] %s: código inválido %r' % (sec, desc, val)); continue
            if any(c[0] >= 0xC000 for c in codes): warn.append('[%s] %s: mexe na RAM, a fita não aplica' % (sec, desc)); continue
            out.setdefault(sec.strip().lower(), []).append((desc.strip(), codes[:8]))
    return out, warn

def cheat_record(cheats):
    """Até 16 cheats em 2 setores de 8: no 1º setor, o byte 0 é o total. Cada cheat: nome (21), nº de códigos, 8 códigos."""
    cheats = cheats[:16]; out = b''
    for s in range(2):
        rec = bytearray([len(cheats) if not s else 0])
        for desc, codes in cheats[s * 8:(s + 1) * 8]:
            name = ''.join(c if 32 <= ord(c) <= 126 else '?' for c in desc)[:20].encode()
            rec += name.ljust(21, b'\0') + bytes([len(codes)])
            rec += b''.join(struct.pack('<HBBB', *c) for c in codes).ljust(40, b'\0')
        out += bytes(rec).ljust(512, b'\0')
    return out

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

# ---------------------------------------------------------------- coleções e cópias de save
def fat_name(s):
    """Como o firmware compara nomes: o byte baixo de cada letra do nome longo; fora de Latin-1 vira '?'."""
    return bytes(ord(c) if ord(c) < 256 else 63 for c in s)

def label(path):
    """'Game Gear/Hook (USA).gg' -> 'Hook' (o nome que o menu mostra)."""
    stem = path.rsplit('/', 1)[-1].rsplit('.', 1)[0]
    return re.split(r' [(\[]', stem, maxsplit=1)[0] or stem

def colls_pack(games):
    """games: [(caminho relativo 'Pasta/Jogo.gg', metadat)] -> bytes do colls.gmc.
    Setor 0: marca, nº de coleções, nº de jogos. Coleções de 32 bytes (nome 22, tipo, -, nº, 1º registro), 16 por setor.
    Registros de 128 bytes com o caminho: todos os jogos primeiro (para o aleatório), depois os de cada coleção."""
    games = sorted(games, key=lambda g: (label(g[0]).upper(), g[0].upper()))
    groups = []
    def group(kind, key, min_n, order=str.upper):
        d = {}
        for path, m in games:
            k = key(m).strip()
            if k: d.setdefault(k, []).append(path)
        for k in sorted(d, key=order):
            if len(d[k]) >= min_n: groups.append((k, kind, d[k]))
    group(0, lambda m: m.get('genre', ''), 2)
    group(1, lambda m: m.get('releaseyear', '') if m.get('releaseyear', '').isdigit() else '', 1, order=lambda k: k)
    group(2, lambda m: m.get('publisher') or m.get('developer') or '', 3)
    entries = [p for p, _ in games]; table = b''
    for name, kind, paths in groups:
        asc = ''.join(c if 32 <= ord(c) <= 126 else '?' for c in name)[:21].encode()
        table += (asc.ljust(22, b'\0') + bytes([kind, 0]) + struct.pack('<HH', len(paths), len(entries))).ljust(32, b'\0')
        entries += paths
    assert len(entries) < 0x10000
    head = (b'GMCL' + bytes([1, 0, 0, 0]) + struct.pack('<HH', len(groups), len(games))).ljust(512, b'\0')
    table = table.ljust(-(-len(table) // 512) * 512, b'\0')
    body = b''.join(fat_name(p)[:127].ljust(128, b'\0') for p in entries)
    return head + table + body.ljust(-(-len(body) // 512) * 512, b'\0')

SAVE_SLOTS = 64

def saves_container():
    """saves.gmc vazio: setor 0 = marca e nº de vagas; cada vaga = cabeçalho + 32 setores (16 KB)."""
    return (b'GMCS' + bytes([1, 0, 0, 0]) + struct.pack('<H', SAVE_SLOTS)).ljust(512, b'\0') + bytes(SAVE_SLOTS * 33 * 512)

def title_index(names):
    """{título sem marcas, minúsculo: [nomes No-Intro]}, para achar a capa de outra versão do mesmo jogo."""
    idx = {}
    for n in names: idx.setdefault(n.split(' (')[0].lower(), []).append(n)
    return idx

def other_versions(name, idx):
    """Outras versões do mesmo título, as de loja primeiro (sem Beta, Proto, Demo...)."""
    odd = re.compile(r'\((Beta|Proto|Sample|Demo|Hack|Unl|Pirate)', re.I)
    c = [n for n in idx.get(name.split(' (')[0].lower(), []) if n != name]
    return sorted(c, key=lambda n: (bool(odd.search(n)), 'USA' not in n and 'World' not in n, n))

# ---------------------------------------------------------------- principal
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
    if pack and fw.exists():
        import previa
        previa.render(pack, fw, gm / 'temas.png')
        print('  prévia dos temas: GEARMENU/temas.png')
    elif not pack: (gm / 'temas.png').unlink(missing_ok=True)
    sv = gm / 'saves.gmc'
    if not sv.exists(): sv.write_bytes(saves_container()); print('cópias de save: GEARMENU/saves.gmc criado (%d vagas)' % SAVE_SLOTS)
    cf = gm / 'cheats.txt'
    if not cf.exists(): cf.write_text(CHEATS_TEMPLATE)
    mine, warn = user_cheats(cf.read_text(errors='replace'))
    for w in warn: print('  aviso (cheats.txt):', w)
    if '--sem-capas' in argv: return
    dats = {}; tidx = {}; recs = {}; missing = []; chts = {}; cidx = {}; hits = total = 0; metas = {}; infos = {}
    shots = {}; games = []; jobs = []
    for n, p in enumerate(files):
        key, title = SYS[p.suffix.lower()]
        if key not in dats: dats[key] = dat(key, title, offline); tidx[key] = title_index(dats[key].values())
        data = p.read_bytes()
        if len(data) % 1024 == 512: data = data[512:]
        crc = zlib.crc32(data) & 0xFFFFFFFF
        name = dats[key].get(crc, p.stem)
        h = name_hash(p.name)
        if key not in metas: metas[key] = meta(key, title, offline)
        m = metas[key].get(crc, {})
        if m: infos.setdefault(h, info_record(m, name))
        games.append(('/'.join(p.relative_to(root).parts), m))
        if key not in cidx: cidx[key] = cheat_index(key, title, offline)
        ch = mine.get(p.stem.lower(), []) + cheats_for(key, title, name, cidx[key], offline)
        if ch:
            chts.setdefault(h, cheat_record(ch))
            for _, codes in ch[:16]:                      # conferência da decodificação: o byte "comparar" tem que estar na ROM
                for addr, val, cmp, use in codes:
                    if use:
                        total += 1
                        hits += any(data[o] == cmp for o in ([addr] if addr < 0x4000 else range(addr & 0x3FFF, len(data), 0x4000)) if o < len(data))
        names = [name] + ([p.stem] if name != p.stem else []) + other_versions(name, tidx[key])
        png = next((x for x in (art(key, title, c, offline) for c in names[:5]) if x), None)
        if not png: missing.append(p.name)
        else:
            try: recs.setdefault(h, record(png))
            except Exception as e: missing.append('%s (%s)' % (p.name, e))
        jobs.append((h, key, title, names[:3]))
        if n % 50 == 49: print('  capas: %d/%d' % (n + 1, len(files)), flush=True)
    def shot_pair(job):                                   # tela de título e foto em jogo (baixadas em paralelo)
        h, key, title, names = job
        out = []
        for kind in ('Named_Titles', 'Named_Snaps'):
            png = next((x for x in (art(key, title, c, offline, (kind,)) for c in names) if x), None)
            try: out.append(shot_record(png))
            except Exception: out.append(shot_record(None))
        return h, out
    with concurrent.futures.ThreadPoolExecutor(8) as ex:
        for h, pair in ex.map(shot_pair, jobs):
            if pair[0][24] or pair[1][24]: shots.setdefault(h, pair[0] + pair[1])
    colls = colls_pack(games)
    write_packs(gm, recs, chts, infos, shots, colls)
    print('%d jogos com informações (ano, gênero, empresa)' % len(infos))
    print('%d coleções (gênero, ano, empresa)' % struct.unpack_from('<H', colls, 8)[0])
    print('%d jogos com cheats Game Genie (%d com os seus); códigos com comparação que batem com a ROM: %d de %d'
          % (len(chts), len(mine), hits, total))
    print('%d capas no pacote (%d KB); sem capa: %d %s' % (len(recs), (1024 + 2048 * len(recs)) // 1024, len(missing), missing[:6]))
    print('%d jogos com fotos (%d KB)' % (len(shots), 8 * len(shots)))

def pack_bytes(sig, version, recs, extra=(0, 0)):
    """Cabeçalho (marca, versão, nº) + índice de hashes em ordem + registros."""
    order = sorted(recs)
    head = (sig + bytes([version, *extra, 0]) + struct.pack('<H', len(order))).ljust(512, b'\0')     # nº no byte 8
    index = b''.join(struct.pack('<I', h) for h in order); index = index.ljust(-(-len(index) // 512) * 512, b'\0')
    return head + index + b''.join(recs[h] for h in order)

def write_packs(gm, recs, chts, infos, shots=None, colls=None):
    """Grava os pacotes em `gm` a partir de {hash do nome: registro} (e o colls.gmc já pronto)."""
    gm.mkdir(exist_ok=True)
    (gm / 'covers.gmc').write_bytes(pack_bytes(b'GMCV', 2, recs, (W // 8, H // 8)))
    for f, sig, ver, d in (('cheats.gmc', b'GMCH', 2, chts), ('info.gmc', b'GMCI', 1, infos), ('shots.gmc', b'GMCP', 1, shots or {})):
        if d: (gm / f).write_bytes(pack_bytes(sig, ver, d))
        else: (gm / f).unlink(missing_ok=True)
    if colls: (gm / 'colls.gmc').write_bytes(colls)

if __name__ == '__main__':
    main(sys.argv)

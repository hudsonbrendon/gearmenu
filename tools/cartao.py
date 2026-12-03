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
  - GEARMENU/saves.gmc: 64 vagas para cópias de save, criado uma vez e nunca sobrescrito;
  - GEARMENU/desc.gmc: a descrição de cada jogo (em inglês, da base aberta do LaunchBox);
  - tira do cartão as versões repetidas de um mesmo jogo (betas, protótipos, outras regiões e revisões), deixando a
    principal. As outras vão para ~/Documents/Backups/GameGear-versoes/, não são apagadas; uma versão com save em uso
    fica, e GEARMENU/manter.txt lista as que você quer manter mesmo assim;
  - GEARMENU/painel.html: resumo do cartão (o que tem, o que falta, o que saiu, avisos, histórico dos saves).

Identifica cada ROM pelo CRC32 nas listas No-Intro do libretro-database e busca as imagens no libretro-thumbnails.
Tudo fica em cache; nenhuma ROM sai do computador.

uso: cartao.py RAIZ_DO_CARTAO [--sem-capas] [--sem-ordenar] [--manter-versoes] [--offline] [--painel PASTA_DOS_BACKUPS]
"""
import base64, concurrent.futures, configparser, datetime, html, json, os, re, shutil, struct, sys, textwrap, unicodedata
import urllib.parse, urllib.request, xml.etree.ElementTree as ET, zipfile, zlib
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

# ---------------------------------------------------------------- descrições (LaunchBox)
LB_URL = 'https://gamesdb.launchbox-app.com/Metadata.zip'
LB_PLAT = {'gg': 'Sega Game Gear', 'sms': 'Sega Master System', 'sg': 'Sega SG-1000'}
DESC_LINES = 100                                      # 4 setores de 25 linhas de 20 letras

def norm_title(s):
    """Nome comparável entre bases: minúsculas, 'Jungle Book, The' = 'The Jungle Book', só letras e números."""
    s = s.split(' (')[0].split(' [')[0].strip().lower().replace('&', ' and ')
    m = re.match(r'(.*), (the|a|an)$', s)
    if m: s = m.group(2) + ' ' + m.group(1)
    return re.sub(r'[^a-z0-9]', '', s)

def launchbox(offline):
    """{plataforma: {título normalizado: jogo}} das plataformas Sega de 8 bits (baixa ~110 MB uma vez e guarda só estas)."""
    small = CACHE / 'launchbox-sega8.json'
    if not small.exists():
        big = CACHE / 'launchbox-Metadata.zip'
        if not big.exists():
            if offline: return {}
            print('  baixando a base de descrições do LaunchBox (~110 MB, uma vez só)...', flush=True)
            data = fetch(LB_URL)
            if not data: return {}
            big.parent.mkdir(parents=True, exist_ok=True); big.write_bytes(data)
        games, alts, depth = {}, [], 0
        with zipfile.ZipFile(big) as z, z.open('Metadata.xml') as f:
            for ev, el in ET.iterparse(f, events=('start', 'end')):
                if ev == 'start': depth += 1; continue
                depth -= 1
                if depth != 1: continue
                if el.tag == 'Game' and (el.findtext('Platform') or '') in LB_PLAT.values():
                    d = {c.tag: c.text for c in el}
                    games.setdefault(d['Platform'], []).append({k: d.get(k) for k in ('DatabaseID', 'Name', 'Overview')})
                elif el.tag == 'GameAlternateName': alts.append({c.tag: c.text for c in el})
                el.clear()
        ids = {g['DatabaseID'] for v in games.values() for g in v}
        small.write_text(json.dumps({'games': games, 'alts': [a for a in alts if a.get('DatabaseID') in ids]}))
    data = json.loads(small.read_text()); out = {}
    plat_of = {}
    for plat, gs in data['games'].items():
        d = out.setdefault(plat, {})
        for g in gs:
            plat_of[g['DatabaseID']] = plat
            if g.get('Overview'): d.setdefault(norm_title(g['Name']), g)
    byid = {g['DatabaseID']: g for v in data['games'].values() for g in v}
    for a in data['alts']:                            # nomes alternativos (outras regiões)
        g = byid.get(a.get('DatabaseID'))
        if g and g.get('Overview') and a.get('AlternateName'):
            out[plat_of[g['DatabaseID']]].setdefault(norm_title(a['AlternateName']), g)
    return out

def ascii_text(s):
    for a, b in (('’', "'"), ('‘', "'"), ('“', '"'), ('”', '"'), ('—', '-'), ('–', '-'), ('…', '...')):
        s = s.replace(a, b)
    return ''.join(c for c in unicodedata.normalize('NFKD', s) if 32 <= ord(c) < 127 or c == '\n')

def desc_record(text):
    """Texto -> 2048 bytes: linhas de 20 letras quebradas por palavra, 25 por setor; nº de linhas nos bytes 500-501."""
    lines = []
    for para in re.split(r'\n\s*\n', ascii_text(text).strip()):
        para = ' '.join(para.split())
        if para:
            if lines: lines.append('')
            lines += textwrap.wrap(para, 20, break_long_words=True)
    if len(lines) > DESC_LINES: lines = lines[:DESC_LINES - 1] + ['(...)']
    out = b''
    for s in range(4):
        part = lines[s * 25:(s + 1) * 25]
        sec = b''.join(l.encode().ljust(20, b' ') for l in part).ljust(500, b' ')
        sec += struct.pack('<H', len(lines) if not s else 0)
        out += sec.ljust(512, b'\0')
    return out

# ---------------------------------------------------------------- versões repetidas
BAD_TAG = re.compile(r'\((Beta|Proto|Sample|Demo|Hack|Pirate|Unl|Program|Kiosk|Debug|Promo|Test|Alt)[^)]*\)'
                     r'|\[(b|h|t|a|o|f|p)[^\]]*\]', re.I)
REGIONS = ['World', 'USA, Europe', 'UE', 'USA, Europe, Brazil', 'USA', 'U', 'Europe', 'E', 'Brazil', 'B',
           'Japan, USA', 'Japan, Europe', 'Japan', 'J']
MANTER_TEMPLATE = """# Versoes que voce quer manter no cartao, mesmo repetidas (o cartao.py deixa so a principal de cada jogo).
# Um nome de arquivo por linha, igual esta na pasta de versoes removidas (~/Documents/Backups/GameGear-versoes/).
# Para trazer uma de volta: copie o arquivo para a pasta do jogo no cartao e escreva o nome aqui.
"""

def version_rank(name):
    """Menor = melhor: versão de loja, região (mundial e EUA/Europa primeiro), revisão mais nova, dump verificado."""
    stem = name.rsplit('.', 1)[0]
    tags = re.findall(r'\(([^)]*)\)', stem)
    region = REGIONS.index(tags[0]) if tags and tags[0] in REGIONS else len(REGIONS)
    rev = 0.0
    for tg in tags:
        m = re.fullmatch(r'(?:Rev|v|V)\s*([0-9]+(?:\.[0-9]+)?)', tg.strip())
        if m: rev = max(rev, float(m.group(1)))
    return (bool(BAD_TAG.search(stem)), region, -rev, '[!]' not in stem, len(stem))

def srm_used(p):
    try: return any(p.read_bytes())
    except OSError: return False

def prune_versions(root, files, dest, keep):
    """Deixa no cartão só a versão principal de cada título (por pasta). As outras vão para `dest` (com o .srm vazio delas).
    Devolve (movidos [(caminho, a que ficou)], mantidos por ter save, mantidos por manter.txt)."""
    groups = {}
    for p in files: groups.setdefault((str(p.parent), label(p.name).lower()), []).append(p)
    moved, by_save, by_list = [], [], []
    for k in sorted(groups):
        ps = sorted(groups[k], key=lambda p: version_rank(p.name))
        for p in ps[1:]:
            srm = root / 'SAVE' / (p.stem + '.srm')
            if p.name.lower() in keep: by_list.append(p.name); continue
            if srm_used(srm): by_save.append(p.name); continue
            rel = p.relative_to(root); (dest / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(p), str(dest / rel))
            if srm.exists():
                (dest / 'SAVE').mkdir(parents=True, exist_ok=True); shutil.move(str(srm), str(dest / 'SAVE' / srm.name))
            moved.append((str(rel), ps[0].name))
    return moved, by_save, by_list

# ---------------------------------------------------------------- painel
PAGE = """<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Cartão do Gear Menu</title><style>
:root{--bg:#f6f6f3;--fg:#1c1c1c;--dim:#6b6b6b;--card:#fff;--line:#e2e2dc;--acc:#0060a8}
@media (prefers-color-scheme:dark){:root{--bg:#121417;--fg:#e9e9e6;--dim:#9a9ea5;--card:#1b1e22;--line:#2b2f35;--acc:#5aa9e6}}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 -apple-system,system-ui,sans-serif}
main{max-width:880px;margin:0 auto;padding:24px 16px 48px}h1{margin:0 0 4px}h2{margin:32px 0 8px;font-size:18px}
.dim{color:var(--dim)}.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px;margin-top:16px}
.tile{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px}
.tile b{display:block;font-size:24px;color:var(--acc)}.tile span{color:var(--dim);font-size:13px}
ul{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 10px 10px 30px;margin:0}
li{margin:2px 0}img{max-width:100%;border-radius:10px}
</style></head><body><main>
<h1>Cartão do Gear Menu</h1><p class="dim">Atualizado em {when} · {free:.1f} GB livres de {total:.1f} GB</p>
<div class="grid">{tiles}</div>
<h2>Saíram do cartão nesta atualização (versões repetidas)</h2>{moved}
<h2>Versões repetidas que ficaram</h2>{kept}
<h2>Jogos sem capa</h2>{no_cover}
<h2>Jogos sem descrição</h2>{no_desc}
<h2>Avisos do cheats.txt</h2>{warn}
{img}
<h2>Histórico dos saves</h2>{hist}
<p class="dim">As versões que saíram ficam em ~/Documents/Backups/GameGear-versoes/. Para manter alguma no cartão,
escreva o nome dela em GEARMENU/manter.txt.</p>
</main></body></html>"""

def painel(gm, root, stats, backups):
    """GEARMENU/painel.html (e uma cópia na pasta dos backups): o estado do cartão numa página só."""
    e = html.escape
    def ul(items, empty='nada'):
        return '<ul>' + ''.join('<li>%s</li>' % e(i) for i in items) + '</ul>' if items else '<p class="dim">%s</p>' % empty
    img = ''
    if (gm / 'temas.png').exists():
        img = '<h2>Seus temas</h2><img alt="Prévia dos temas" src="data:image/png;base64,%s">' % base64.b64encode((gm / 'temas.png').read_bytes()).decode()
    hist = []
    if backups and Path(backups).is_dir():
        for d in sorted(Path(backups).glob('2*'), reverse=True)[:30]:
            n = len(list((d / 'SAVE').glob('*.srm'))) if (d / 'SAVE').is_dir() else 0
            when = datetime.datetime.strptime(d.name, '%Y%m%d-%H%M%S').strftime('%d/%m/%Y %H:%M')
            hist.append('%s (%d saves%s)' % (when, n, ', cópias de save' if (d / 'saves.gmc').exists() else ''))
    u = shutil.disk_usage(root)
    fields = {'when': datetime.datetime.now().strftime('%d/%m/%Y %H:%M'), 'free:.1f': '%.1f' % (u.free / 1e9),
              'total:.1f': '%.1f' % (u.total / 1e9),
              'tiles': ''.join('<div class="tile"><b>%s</b><span>%s</span></div>' % (e(str(v)), e(k)) for k, v in stats['nums']),
              'moved': ul(['%s (fica: %s)' % m for m in stats['moved']]),
              'kept': ul(['%s (tem save em uso)' % n for n in stats['by_save']] + ['%s (manter.txt)' % n for n in stats['by_list']]),
              'no_cover': ul(stats['no_cover']), 'no_desc': ul(stats['no_desc']), 'warn': ul(stats['warn']), 'img': img,
              'hist': ul(hist, 'sem backups ainda')}
    page = PAGE
    for k, v in fields.items(): page = page.replace('{%s}' % k, v)      # o CSS também usa chaves: nada de format()
    (gm / 'painel.html').write_text(page)
    if backups: Path(backups).mkdir(parents=True, exist_ok=True); (Path(backups) / 'painel.html').write_text(page)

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
    gm = root / 'GEARMENU'; gm.mkdir(exist_ok=True)
    mf = gm / 'manter.txt'
    if not mf.exists(): mf.write_text(MANTER_TEMPLATE)
    keep = {l.strip().lower() for l in mf.read_text(errors='replace').splitlines() if l.strip() and not l.startswith('#')}
    moved = by_save = by_list = []
    if '--manter-versoes' not in argv:
        moved, by_save, by_list = prune_versions(root, files, Path.home() / 'Documents/Backups/GameGear-versoes', keep)
        print('versões repetidas: %d saíram do cartão (guardadas no Mac), %d ficaram por ter save, %d por manter.txt'
              % (len(moved), len(by_save), len(by_list)))
        files = list(roms(root))
    if '--sem-ordenar' not in argv:
        n = sort_dirs(root)
        print('pastas de jogos em ordem alfabética no cartão: %s' % ('já estavam' if not n else '%d regravada(s)' % n))
        files = list(roms(root))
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
    shots = {}; games = []; jobs = []; descs = {}; no_desc = []; lb = launchbox(offline)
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
        lbp = lb.get(LB_PLAT[key], {})
        lbg = next((lbp[norm_title(c)] for c in (name, p.stem) if norm_title(c) in lbp), None)
        if lbg: descs.setdefault(h, desc_record(lbg['Overview']))
        else: no_desc.append(p.name)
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
    write_packs(gm, recs, chts, infos, shots, colls, descs)
    print('%d jogos com informações (ano, gênero, empresa)' % len(infos))
    print('%d coleções (gênero, ano, empresa)' % struct.unpack_from('<H', colls, 8)[0])
    print('%d jogos com cheats Game Genie (%d com os seus); códigos com comparação que batem com a ROM: %d de %d'
          % (len(chts), len(mine), hits, total))
    print('%d capas no pacote (%d KB); sem capa: %d %s' % (len(recs), (1024 + 2048 * len(recs)) // 1024, len(missing), missing[:6]))
    print('%d jogos com fotos (%d KB)' % (len(shots), 8 * len(shots)))
    print('%d jogos com descrição; sem: %d' % (len(descs), len(no_desc)))
    bk = argv[argv.index('--painel') + 1] if '--painel' in argv else None
    painel(gm, root, {'nums': [('jogos', len(files)), ('com capa', len(recs)), ('com fotos', len(shots)), ('com descrição', len(descs)),
                               ('com cheats', len(chts)), ('com cheats seus', len(mine)), ('coleções', struct.unpack_from('<H', colls, 8)[0]),
                               ('versões que saíram', len(moved))],
                      'moved': moved, 'by_save': by_save, 'by_list': by_list, 'no_cover': missing, 'no_desc': no_desc, 'warn': warn}, bk)
    print('painel: GEARMENU/painel.html' + (' e %s/painel.html' % bk if bk else ''))

def pack_bytes(sig, version, recs, extra=(0, 0)):
    """Cabeçalho (marca, versão, nº) + índice de hashes em ordem + registros."""
    order = sorted(recs)
    head = (sig + bytes([version, *extra, 0]) + struct.pack('<H', len(order))).ljust(512, b'\0')     # nº no byte 8
    index = b''.join(struct.pack('<I', h) for h in order); index = index.ljust(-(-len(index) // 512) * 512, b'\0')
    return head + index + b''.join(recs[h] for h in order)

def write_packs(gm, recs, chts, infos, shots=None, colls=None, descs=None):
    """Grava os pacotes em `gm` a partir de {hash do nome: registro} (e o colls.gmc já pronto)."""
    gm.mkdir(exist_ok=True)
    (gm / 'covers.gmc').write_bytes(pack_bytes(b'GMCV', 2, recs, (W // 8, H // 8)))
    for f, sig, ver, d in (('cheats.gmc', b'GMCH', 2, chts), ('info.gmc', b'GMCI', 1, infos), ('shots.gmc', b'GMCP', 1, shots or {}),
                           ('desc.gmc', b'GMCD', 1, descs or {})):
        if d: (gm / f).write_bytes(pack_bytes(sig, ver, d))
        else: (gm / f).unlink(missing_ok=True)
    if colls: (gm / 'colls.gmc').write_bytes(colls)

if __name__ == '__main__':
    main(sys.argv)

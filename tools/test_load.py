"""Carga de jogo no simulador, conferida de três jeitos:
 1. oráculo independente: a flash tem que ficar igual ao arquivo lido do cartão por um leitor FAT em Python;
 2. referência gravada (GOLD): setores apagados, sequência exata de comandos de flash, registro na FRAM e
    registradores de disparo da versão que funcionou na fita real;
 3. opcional, só com a ROM em mãos: diferencial contra o carregador do MGR-GG OS 0.41 (também comprovado na fita),
    os dois no simulador, mesmo cartão, mesmo jogo.
uso: test_load.py GEARMENU.gg IMAGEM_SD gg|sms [MGR.gg]"""
import sys, subprocess, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim
from test_save import Fat

def run(rom, img, keys, frames, prefill=None):
    work = img + '.run'; sim.clone(img, work)   # clone APFS: não ocupa espaço
    s = sim.Sim(open(rom, 'rb').read(), work)
    if prefill: prefill(s)
    keys = dict(keys)
    for f in range(frames):
        if f in keys: s.buttons(keys[f])
        s.frame()
        if s.programmed and not s.regs_on and s.cfg & 0x20 and s.m.pc < 0x4000: break
    i = max((k for k, (a, v) in enumerate(s.regwrites) if a == 0xFFFA), default=None)       # só o disparo escreve em FFFA
    s.launch = None if i is None else dict(regs=s.regwrites[i - 3:i + 5], cfg=s.cfg)
    return s

def summary(s):
    return dict(flash=bytes(s.flash[:0x100000]), erased=list(s.erased), fhash=s.fhash.hexdigest(), fcount=s.fcount,
                rec=bytes(s.sram[1][:0x80]).split(b'\0')[0], recflags=s.sram[1][0x200], save=bytes(s.sram[0]),
                launch=s.__dict__.get('launch'), fatal=list(s.fatal))

SCEN = {   # teclas: (MGR, Gear Menu)
    'gg':  ({200: '1', 204: '', 300: 'D', 304: '', 320: 'D', 324: '', 360: '1', 364: '', 510: '1', 514: ''},
            {230: '1', 234: '', 330: 'D', 334: '', 345: 'D', 349: '', 400: '1', 404: '', 460: '1', 464: ''}),
    'sms': ({200: 'D', 204: '', 260: '1', 264: '', 390: '1', 394: '', 540: '1', 544: ''},
            {230: 'D', 234: '', 250: '1', 254: '', 400: '1', 404: '', 460: '1', 464: ''}),
}

GAME = {'gg': 'Game Gear/Hook (USA).gg', 'sms': 'Master System/Alex Kidd in Miracle World (UE) (V1.1) [!].sms'}
REGS = lambda cfg: [(0xFFFD, 0), (0xFFFE, 1), (0xFFFF, 2), (0xFFFA, 2), (0xFFFB, 2), (0xFFFC, 2), (0xFFF8, cfg), (0xFFF9, 0)]
GOLD = {   # válido para os jogos de tools/mkfixture.py; se a sequência mudar de propósito, o teste imprime o valor novo
    'gg':  dict(erased=list(range(0, 0x40000, 0x2000)), fcount=526900, fhash='feb21312eb63db279b1fdcd6dc95d4eb751e87bc',
                rec=b'Hook (USA).gg', recflags=0x00, launch=REGS(0x20)),
    'sms': dict(erased=list(range(0, 0x20000, 0x2000)), fcount=263450, fhash='5d3566706bacd0566f703187d0b25adbec31f1c9',
                rec=b'Alex Kidd in Miracle World (UE) (V1.1) [!].sms', recflags=0x40, launch=REGS(0x60)),
}

def facts(S): return dict(erased=S['erased'], fcount=S['fcount'], fhash=S['fhash'], rec=S['rec'], recflags=S['recflags'],
                          launch=S['launch'] and S['launch']['regs'])

if __name__ == '__main__':
    mine, img, scen = sys.argv[1:4]; mgr = sys.argv[4] if len(sys.argv) > 4 else ''
    def sig(s):
        s.sram[1][0x201:0x203] = b'\x55\xaa'                           # fita que já tem o registro, como a real
        s.sram[1][0x3800:0x3808] = bytes([0x47, 0x4D, 1, 0, 0, 0, 0, 0xA5 ^ 0x47 ^ 0x4D ^ 1])   # ajustes: abertura desligada
    b = run(mine, img, SCEN[scen][1], 1900, sig); B = summary(b)
    fat = Fat(img); c, size = fat.find(GAME[scen]); game = b''.join(fat.sec(l) for l in fat.lbas(c, (size + 511) // 512))[:size]
    c, ssize = fat.find('SAVE/' + os.path.splitext(os.path.basename(GAME[scen]))[0] + '.srm'); srm = b''.join(fat.sec(l) for l in fat.lbas(c, 32))
    fmt = lambda L: L and ' '.join('%04X=%02X' % (x, v) for x, v in L)
    t1 = B['flash'][:size] == game and B['save'] == srm and not B['fatal'] and bool(B['launch']) and B['rec'] == os.path.basename(GAME[scen]).encode()
    print('1. flash == arquivo: %s | save == .srm: %s | registro: %s (flags %02X) | alertas: %s'
          % (B['flash'][:size] == game, B['save'] == srm, B['rec'], B['recflags'], B['fatal'][:2]))
    t2 = facts(B) == GOLD.get(scen)
    print('2. referência gravada: %s | %d comandos de flash | disparo: %s' % ('IGUAL' if t2 else 'DIFERENTE', B['fcount'], fmt(facts(B)['launch'])))
    if not t2: print('   GOLD[%r] = %r' % (scen, facts(B)))
    ok = t1 and t2
    if mgr and os.path.exists(mgr):
        A = summary(run(mgr, img, SCEN[scen][0], 1700, sig))
        same = {k: A[k] == B[k] for k in ('flash', 'erased', 'rec', 'recflags', 'save', 'fhash')}
        t3 = all(same.values()) and bool(A['launch']) and A['launch']['regs'] == facts(B)['launch']
        print('3. diferencial contra o MGR-GG OS: %s %s' % ('IGUAL' if t3 else 'DIFERENTE', '' if t3 else [k for k, v in same.items() if not v]))
        print('   disparo MGR:', fmt(A['launch'] and A['launch']['regs']), '| comandos:', A['fcount'], '| alertas:', A['fatal'][:2])
        ok &= t3
    else: print('3. diferencial contra o MGR-GG OS: pulado (sem a ROM de referência)')
    for f in (img + '.run',):
        if os.path.exists(f): os.remove(f)
    print('RESULTADO (%s):' % scen, 'OK' if ok else 'FALHOU')
    sys.exit(0 if ok else 1)

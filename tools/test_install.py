"""Instalação fixa, no simulador, usando o atualizador do PRÓPRIO sistema original (os-v9.mso):
 1. o os-v9 roda como sistema, abre GEARMENU.MSO no cartão e executa "Update OS";
 2. a área de sistema passa a ter o gearmenu.mso nas páginas 04-05; boot e reserva (00-03) não são tocados;
 3. o console reinicia direto no Gear Menu;
 4. caminho de volta: religado com o Gear Menu instalado... (a volta ao os-v9 é pelo sistema de reserva, fora do simulador).
uso: test_install.py SISTEMA.mso ARQUIVO_ESPERADO IMAGEM_COM_OS_DOIS [NOME_NO_CARTAO]
Com NOME_NO_CARTAO = OS-V9.MSO e SISTEMA = os-v8.mso é o caminho de volta (a reserva da fita do Hudson é a v8)."""
import sys, subprocess, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim

def osrows(s):
    v = s.vdp; nt = (v.reg[2] & 0xE) << 10; out = []
    for ty in range(28):
        r = ''.join(chr(c) if 32 <= c < 127 else ' ' for c in (v.vram[nt + ty * 64 + tx * 2] for tx in range(32))).strip()
        if r: out.append(r)
    return out

if __name__ == '__main__':
    v9 = open(sys.argv[1], 'rb').read(); img = sys.argv[3]; work = img + '.run'
    alvo = sys.argv[4] if len(sys.argv) > 4 else 'GEARMENU.MSO'; volta = alvo != 'GEARMENU.MSO'
    subprocess.run(['cp', '-c', img, work], check=True)
    from test_save import Fat
    fat = Fat(work); c, size = fat.find(alvo); mso = b''.join(fat.sec(l) for l in fat.lbas(c, 64))      # o que está no cartão
    if mso != open(sys.argv[2], 'rb').read(): print('aviso: o .mso da imagem de teste não é o build atual (refaça build/inst.img)')
    s = sim.Sim(None, work, os_image=v9); s.allow_sys = True
    boot0 = bytes(s.sysflash[:0x10000])
    def fr(n):
        for _ in range(n): s.frame()
    def tap(k, n=1):
        for _ in range(n): s.buttons(k); fr(5); s.buttons(''); fr(14)
    fr(80); tap('1'); fr(200)
    for _ in range(8):                                # desce até o arquivo (a última linha é o nome destacado)
        if osrows(s)[-1].startswith(alvo.split('.')[0]): break
        tap('D')
    sel = osrows(s)[-1]; tap('1'); fr(60); menu = osrows(s)
    print('selecionado no sistema original: %s | menu do arquivo: %s' % (sel, [m for m in menu if 'Update' in m or 'Menu' in m]))
    tap('D'); tap('1'); fr(30)                       # o menu abre em "Cancel"; "Update OS" é a opção de baixo
    n = 0
    while n < 4000 and not (getattr(s, 'sysprog', 0) >= 0x8000 and not s.regs_on): fr(20); n += 20
    fr(400)
    gm = ' / '.join(osrows(s)) if volta else ' / '.join(r.strip() for r in s.text(base=0) if r.strip(' .'))
    ok = bytes(s.sysflash[0x10000:0x18000]) == mso and bytes(s.sysflash[:0x10000]) == boot0 and s.syserased == [0x10000] \
        and ('page:' if volta else 'GEAR MENU') in gm and not s.fatal
    print('área de sistema 04-05 == arquivo: %s | boot/reserva (00-03) intactos: %s | setores de sistema apagados: %s'
          % (bytes(s.sysflash[0x10000:0x18000]) == mso, bytes(s.sysflash[:0x10000]) == boot0, ['%05X' % x for x in s.syserased]))
    print('bytes gravados no sistema: %d | alertas: %s | tela depois de reiniciar: %s' % (getattr(s, 'sysprog', 0), s.fatal[:2], gm[:70]))
    os.remove(work)
    print('RESULTADO:', 'OK' if ok else 'FALHOU'); sys.exit(0 if ok else 1)

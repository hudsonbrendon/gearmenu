"""Gera a variante do driver para o Gear Menu rodando como sistema (área de sistema, FFFA/FFFB = 0, FFFD/E = 4/5).
A única diferença é a saída das rotinas: o sistema fica destravado (FFF8 = 1) e não mexe nas páginas dos slots 0/1.
uso: osdrv.py src/drv.s build/drv_os.s"""
import sys
s = open(sys.argv[1]).read()
a = s.index(';;LOCK-BEGIN'); b = s.index(';;LOCK-END')
lock = """lock:   ld      a, #0x01                ; sistema: registradores continuam ligados
        ld      (CFG), a
        ld      a, #0x02                ; slot 2 de volta à área de jogo
        ld      (MAPC), a
        ret
"""
open(sys.argv[2], 'w').write(s[:a] + lock + s[b:])

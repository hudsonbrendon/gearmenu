;; Gear Menu - partida da variante que roda como SISTEMA da fita (32 KB nas páginas 04-05 da área de sistema).
;; O atualizador exige "EDOS" em 0x0080; a versão fica em 0x0200. Não mexe no mapper: o boot já deixou
;; FFFA/FFFB = 0 e FFFD/FFFE = 4/5.
        .module crt0
        .globl  _main
        .globl  _frame
        .globl  _key_acc

        .area   _HEADER (ABS)
        .org    0x0000
        jp      start

        .org    0x0038                  ; interrupção de quadro (VBlank)
        jp      irq

        .org    0x0066
        retn

        .org    0x0080
        .ascii  "EDOS"

        .org    0x0090
start:  di
        im      1
        ld      sp, #0xdff0
        ld      hl, #0xc000
        ld      (hl), #0
        ld      de, #0xc001
        ld      bc, #0x1fe0
        ldir
        call    gsinit
        call    _main
hang:   jr      hang

        .org    0x0200
        .db     0x64                    ; versão (o sistema original usa 9)

        .area   _HOME
;; interrupção de quadro: conta o quadro e acumula os botões apertados, para nenhum toque se perder
;; enquanto o menu está ocupado lendo o cartão
irq:    push    af
        in      a, (0xbf)
        push    hl
        ld      hl, #_frame
        inc     (hl)
        in      a, (0xdc)
        cpl
        and     #0x3f
        ld      l, a
        in      a, (0x00)
        rlca
        jr      c, 1$
        set     6, l
1$:     ld      a, (_key_acc)
        or      l
        ld      (_key_acc), a
        ld      a, (_snd)               ; bipe do menu: conta os quadros e cala o canal 0 ao fim
        or      a
        jr      z, 2$
        dec     a
        ld      (_snd), a
        jr      nz, 2$
        ld      a, #0x9f
        out     (0x7f), a
2$:     pop     hl
        pop     af
        ei
        reti
        .area   _CODE
        .area   _INITIALIZER
        .area   _GSINIT
        .area   _GSFINAL
        .area   _DATA
        .area   _INITIALIZED
        .area   _BSEG
        .area   _BSS
        .area   _HEAP

        .area   _GSINIT
gsinit::
        ld      bc, #l__INITIALIZER
        ld      a, b
        or      a, c
        jr      Z, gsinit_next
        ld      de, #s__INITIALIZED
        ld      hl, #s__INITIALIZER
        ldir
gsinit_next:
        .area   _GSFINAL
        ret

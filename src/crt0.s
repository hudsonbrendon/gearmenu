;; Gear Menu - partida (Game Gear, SDCC). Vetores, limpeza da RAM, inicializadores e main().
        .module crt0
        .globl  _main
        .globl  _frame
        .globl  _key_acc
        .globl  _music_tick

        .area   _HEADER (ABS)
        .org    0x0000
        di
        im      1
        ld      sp, #0xdff0
        jp      init

        .org    0x0038                  ; interrupção de quadro (VBlank)
        jp      irq

        .org    0x0066                  ; NMI (não usado no Game Gear)
        retn

        .org    0x0070
init:   xor     a                       ; mapper no estado padrão de um jogo
        ld      (0xfffd), a
        inc     a
        ld      (0xfffe), a
        inc     a
        ld      (0xffff), a
        ld      hl, #0xc000             ; zera a RAM (menos o topo, onde ficam pilha e espelho do mapper)
        ld      (hl), #0
        ld      de, #0xc001
        ld      bc, #0x1fe0
        ldir
        call    gsinit
        call    _main
hang:   jr      hang

        ;; ordem das áreas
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
2$:     push    bc                      ; música de fundo (C): guarda o que a função pode mexer
        push    de
        push    iy
        call    _music_tick
        pop     iy
        pop     de
        pop     bc
        pop     hl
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

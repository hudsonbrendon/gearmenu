;; Gear Menu - cópia do driver para a RAM e chamada das suas entradas.
        .module drvglue
        .globl  _drv_install
        .globl  _drv_call
        .globl  _intro_play

        .area   _CODE
_drv_install::
        ld      hl, #drv_blob
        ld      de, #0xc100
        ld      bc, #drv_end - drv_blob
        ldir
        ld      a, #2
        ld      (0xc016), a             ; IO_BANK: página do slot 2
        ret

_drv_call::                             ; A = nº da entrada
        ld      l, a
        add     a, a
        add     a, l
        ld      l, a
        ld      h, #0xc1
        di
        call    jphl
        ei
        ret
jphl:   jp      (hl)

;; abertura: o player fica na página 2 do ROM (slot 2, 0x8000) e começa com DI (0xF3).
;; Roda com interrupções desligadas, usa o slot 1 para as páginas de PCM e o devolve na saída.
_intro_play::
        ld      a, (0x8000)
        cp      #0xf3
        ret     nz
        di
        call    0x8000
        ei
        ret

drv_blob:
        .incbin "build/drv.bin"
drv_end:

;; Gear Menu - driver de hardware da fita. Montado para rodar em 0xC100 (RAM): o firmware o copia
;; do ROM no boot. Tudo que liga os registradores do cartucho ou grava a flash de jogo fica aqui,
;; porque com os registradores ligados 0x7F00/0x7F01 deixam de ser ROM e, na carga de um jogo,
;; a flash onde o próprio menu está é apagada. Protocolo em docs/hardware.md.
;;
;; Interface: bloco de E/S em 0xC000 (ver hw.h) e tabela de saltos em 0xC100.
;; Chamar sempre com interrupções desligadas.

        .module drv

        IO_LBA   = 0xc000       ; 4: setor (LBA)
        IO_STAT  = 0xc004       ; 1: resultado (0 = ok)
        IO_CARD  = 0xc005       ; 1: 1º byte do OCR (bit6 = SDHC)
        IO_NFRAG = 0xc006       ; 1: nº de extensões do jogo
        IO_FLAGS = 0xc007       ; 1: flags de disparo (0x40 = modo SMS, 0x08 = mapper Codemasters)
        IO_NSECT = 0xc008       ; 2: setores do jogo (sem o cabeçalho de copiadora)
        IO_SKIP  = 0xc00a       ; 1: 1 = pular o 1º setor (cabeçalho de 512 bytes)
        IO_FRAGS = 0xc00b       ; 2: ponteiro para a tabela de extensões (6 bytes: LBA, nº de setores)
        IO_SVN   = 0xc00d       ; 1: setores do save a carregar (0 = nenhum)
        IO_SVFR  = 0xc00e       ; 2: ponteiro para as extensões do save
        IO_NAME  = 0xc010       ; 2: ponteiro para o nome do jogo (para o registro na FRAM)
        IO_BAR   = 0xc012       ; 2: endereço (comando do VDP) da barra de progresso
        IO_STEP  = 0xc014       ; 2: avanço da barra por passo, em 1/256 de célula
        IO_BANK  = 0xc016       ; 1: página a devolver ao slot 2 na saída
        IO_SRC   = 0xc017       ; 2: origem  (cópias da FRAM)
        IO_DST   = 0xc019       ; 2: destino (cópias da FRAM)
        IO_LEN   = 0xc01b       ; 2: tamanho (cópias da FRAM)
        IO_PAGE  = 0xc01d       ; 1: valor de FFFC para a FRAM (0x08 = pág. 0, 0x0C = pág. 1)
        IO_PROBE = 0xc01e       ; 2: o que se lê em 0x7F00/0x7F01 com os registradores ligados
        IO_ERRAD = 0xc020       ; 2: endereço (comando do VDP) da linha de erro
        IO_SUM   = 0xc022       ; 2: soma dos bytes gravados
        IO_NCHT  = 0xc024       ; 1: nº de correções (cheats) a aplicar
        IO_CHT   = 0xc025       ; 2: tabela de correções, 7 bytes: setor (bit15 = em toda página), deslocamento, valor, comparar, usa comparar

        V_BLK    = 0xc030       ; variáveis do driver
        V_IDX    = 0xc031       ; 2: índice do setor do jogo
        V_CNT    = 0xc033       ; 2: setores que faltam na extensão
        V_FRG    = 0xc035       ; 1: extensões que faltam
        V_ACC    = 0xc036       ; 2: acumulador da barra
        V_CELL   = 0xc038       ; 1: células já desenhadas
        V_NBLK   = 0xc039       ; 1: blocos de 64 KB a apagar
        V_FP     = 0xc03a       ; 2: ponteiro corrente na tabela de extensões
        V_SUM2   = 0xc03c       ; 2: soma lida de volta da flash

        BUF      = 0xc800       ; setor de 512 bytes
        CFG      = 0xfff8
        KEY      = 0xfff9
        MAPC     = 0xfffc
        SPI      = 0x7f00
        SPIST    = 0x7f01
        T_FULL   = 0x0120       ; tile "bloco cheio" (ver gfx)
        E_ERASE  = 0x32
        E_READ   = 0x34
        E_PROG   = 0x35
        E_VERIFY = 0x37
        E_SAVE   = 0x38

        .area   _DRV (ABS)
        .org    0xc100

        jp      d_probe                 ; C100
        jp      d_sdinit                ; C103
        jp      d_sdread                ; C106
        jp      d_sdwrite               ; C109
        jp      d_framrd                ; C10C
        jp      d_go                    ; C10F: dispara o jogo que já está na flash (IO_FLAGS)
        jp      d_load                  ; C112

;; ------------------------------------------------------------------ trava / destrava
unlock: xor     a
        ld      (KEY), a
        ld      a, #0x52                ; 'R'
        ld      (KEY), a
        ld      a, #0x45                ; 'E'
        ld      (KEY), a
        ld      a, #0x4e                ; 'N'
        ld      (KEY), a
        ld      a, #0x01
        ld      (CFG), a
        ld      a, #0x02                ; área de jogo, sempre
        ld      (MAPC), a
        ret

;;LOCK-BEGIN (tools/osdrv.py troca este bloco na variante que roda como sistema)
lock:   ld      a, #0x20
        ld      (CFG), a
        ld      a, #0x02
        ld      (MAPC), a
        xor     a
        ld      (0xfffd), a
        inc     a
        ld      (0xfffe), a
        ld      a, (IO_BANK)
        ld      (0xffff), a
        xor     a
        ld      (KEY), a
        ret
;;LOCK-END

;; ------------------------------------------------------------------ detecção
d_probe:
        call    unlock
        ld      a, (SPI)
        ld      (IO_PROBE), a
        ld      a, (SPIST)
        ld      (IO_PROBE + 1), a
        jp      lock

;; ------------------------------------------------------------------ SPI
spi_ff: ld      a, #0xff
spi:    ld      (SPI), a                ; troca 1 byte; devolve o recebido em A
        push    bc
        ld      b, #0
1$:     ld      a, (SPIST)
        rlca
        jr      nc, 2$
        djnz    1$
2$:     pop     bc
        ld      a, (SPI)
        ret

cs_on:  ld      a, (CFG)
        or      #0x02
        ld      (CFG), a
        ret
cs_off: ld      a, (CFG)
        and     #0xfd
        ld      (CFG), a
        ret

;; comando A com argumento DE:HL e CRC C; devolve R1 em A (0xFF = sem resposta)
cmd0arg:
        ld      de, #0
        ld      hl, #0
        ld      c, #0x01
cmd:    push    af
        call    cs_on
        call    spi_ff
        pop     af
        call    spi
        ld      a, d
        call    spi
        ld      a, e
        call    spi
        ld      a, h
        call    spi
        ld      a, l
        call    spi
        ld      a, c
        call    spi
        call    spi_ff
        ld      bc, #0x0800
1$:     call    spi_ff
        cp      #0xff
        jr      nz, 2$
        dec     bc
        ld      a, b
        or      c
        jr      nz, 1$
        ld      a, #0xff
2$:     push    af
        call    cs_off
        pop     af
        ret

rd4:    call    cs_on                   ; 4 bytes de resposta para (HL)
        ld      b, #4
1$:     call    spi_ff
        ld      (hl), a
        inc     hl
        djnz    1$
        jp      cs_off

;; LBA em DE:HL -> endereço do comando (cartão antigo usa bytes)
lba2arg:
        ld      a, (IO_CARD)
        bit     6, a
        ret     nz
        ld      d, e
        ld      e, h
        ld      h, l
        ld      l, #0
        sla     h
        rl      e
        rl      d
        ret

ldlba:  ld      hl, (IO_LBA)
        ld      de, (IO_LBA + 2)
        ret

;; ------------------------------------------------------------------ SD: inicialização
d_sdinit:
        call    unlock
        call    sdinit
        ld      (IO_STAT), a
        jp      lock

sdinit: ld      a, #0x4c                ; CMD12: aborta o que estiver pendente
        call    cmd0arg
        call    cs_off
        ld      b, #0x20
1$:     call    spi_ff
        djnz    1$
        ld      b, #10
2$:     push    bc
        ld      de, #0
        ld      hl, #0
        ld      c, #0x95
        ld      a, #0x40                ; CMD0
        call    cmd
        pop     bc
        cp      #0x01
        jr      z, 3$
        djnz    2$
        ld      a, #1
        ret
3$:     ld      de, #0
        ld      hl, #0x01aa
        ld      c, #0x87
        ld      a, #0x48                ; CMD8
        call    cmd
        cp      #0x01
        ld      de, #0
        jr      nz, 4$
        ld      hl, #BUF
        call    rd4
        ld      de, #0x4000             ; HCS
4$:     push    de
        ld      hl, #0x0fa0
        ld      (V_CNT), hl
5$:     ld      a, #0x77                ; CMD55
        call    cmd0arg
        pop     de
        push    de
        ld      hl, #0
        ld      c, #0x01
        ld      a, #0x69                ; ACMD41
        call    cmd
        or      a
        jr      z, 6$
        ld      hl, (V_CNT)
        dec     hl
        ld      (V_CNT), hl
        ld      a, h
        or      l
        jr      nz, 5$
        pop     de
        ld      a, #2
        ret
6$:     pop     de
        ld      a, #0x7a                ; CMD58
        call    cmd0arg
        or      a
        ld      a, #3
        ret     nz
        ld      hl, #BUF
        call    rd4
        ld      a, (BUF)
        ld      (IO_CARD), a
        xor     a
        ret

;; ------------------------------------------------------------------ SD: ler 1 setor para BUF
d_sdread:
        call    unlock
        ld      a, #0x05
        ld      (CFG), a
        call    sdread
        ld      (IO_STAT), a
        jp      lock

sdread: call    ldlba
        call    lba2arg
        ld      c, #0x01
        ld      a, #0x51                ; CMD17
        call    cmd
        or      a
        ret     nz
        call    cs_on
        call    token
        jr      nz, sdfail
        ld      hl, #BUF
        ld      de, #SPI
        ld      bc, #0x0002             ; 2 x 256
1$:     ld      a, #0xff                ; laço aberto: é o caminho quente da navegação
        ld      (de), a
2$:     ld      a, (SPIST)
        rlca
        jr      c, 2$
        ld      a, (de)
        ld      (hl), a
        inc     hl
        djnz    1$
        dec     c
        jr      nz, 1$
        call    spi_ff
        call    spi_ff
        call    cs_off
        xor     a
        ret
sdfail: call    cs_off
        ld      a, #0xe1
        ret

token:  ld      de, #0                  ; espera 0xFE; Z = achou
1$:     call    spi_ff
        cp      #0xfe
        ret     z
        cp      #0xff
        jr      nz, 2$
        dec     de
        ld      a, d
        or      e
        jr      nz, 1$
2$:     or      #0x01                   ; NZ
        ret

;; ------------------------------------------------------------------ SD: gravar BUF em 1 setor
d_sdwrite:
        call    unlock
        ld      a, #0x05
        ld      (CFG), a
        call    sdwrite
        ld      (IO_STAT), a
        jp      lock

sdwrite:
        call    ldlba
        call    lba2arg
        ld      c, #0x01
        ld      a, #0x58                ; CMD24
        call    cmd
        or      a
        ret     nz
        call    cs_on
        call    spi_ff
        ld      a, #0xfe
        call    spi
        ld      hl, #BUF
        ld      bc, #0x0002
1$:     ld      a, (hl)
        call    spi
        inc     hl
        djnz    1$
        dec     c
        jr      nz, 1$
        call    spi_ff
        call    spi_ff
        ld      b, #0                   ; resposta de dados: xxx00101 = aceito
2$:     call    spi_ff
        cp      #0xff
        jr      nz, 3$
        djnz    2$
        jr      sdfail
3$:     and     #0x1f
        cp      #0x05
        jr      nz, sdfail
        ld      de, #0                  ; espera o cartão terminar (linha em 0 = ocupado)
4$:     call    spi_ff
        or      a
        jr      nz, 5$
        dec     de
        ld      a, d
        or      e
        jr      nz, 4$
        jr      sdfail
5$:     call    cs_off
        xor     a
        ret

;; ------------------------------------------------------------------ FRAM <-> RAM
d_framrd:
        call    unlock
        ld      a, (IO_PAGE)
        ld      (MAPC), a
        ld      hl, (IO_SRC)
        ld      de, (IO_DST)
        ld      bc, (IO_LEN)
        ldir
        jp      lock

;; ------------------------------------------------------------------ barra de progresso e erro
tick:   ld      hl, (V_ACC)
        ld      de, (IO_STEP)
        add     hl, de
        ld      (V_ACC), hl
        ld      a, (V_CELL)
1$:     cp      h
        ret     nc
        cp      #18
        ret     nc
        push    af
        add     a, a
        ld      e, a
        ld      d, #0
        ld      hl, (IO_BAR)
        add     hl, de
        ld      a, l
        out     (0xbf), a
        ld      a, h
        out     (0xbf), a
        ld      a, #<T_FULL
        out     (0xbe), a
        push    af                      ; o VDP real precisa de ~28 ciclos entre duas escritas de dados
        pop     af
        ld      a, #>T_FULL
        out     (0xbe), a
        pop     af
        inc     a
        ld      (V_CELL), a
        ld      hl, (V_ACC)
        jr      1$

;; erro fatal durante a carga: o menu já não existe na flash. Mostra "ERRO xx" e para.
fail:   ld      c, a
        ld      a, #0x02
        ld      (MAPC), a
        ld      hl, (IO_ERRAD)
        ld      a, l
        out     (0xbf), a
        ld      a, h
        out     (0xbf), a
        ld      hl, #errtxt
        ld      b, #5
1$:     ld      a, (hl)
        call    putc
        inc     hl
        djnz    1$
        ld      a, c
        rrca
        rrca
        rrca
        rrca
        call    hex
        ld      a, c
        call    hex
2$:     jr      2$
hex:    and     #0x0f
        add     a, #0x10                ; '0' - 32
        cp      #0x1a
        jr      c, putc
        add     a, #7
putc:   out     (0xbe), a
        push    af
        pop     af
        xor     a
        out     (0xbe), a
        ret
errtxt: .db     0x25, 0x32, 0x32, 0x2f, 0x00   ; "ERRO " em tiles (ASCII - 32)

fidle:  ld      b, #0                   ; espera SPI e flash livres
1$:     ld      a, (SPIST)
        and     #0xc0
        ret     z
        djnz    1$
        ret

;; página e endereço do setor V_IDX no slot 2: FFFF = idx / 32, HL = 0x8000 + (idx % 32) * 512
secmap: ld      hl, (V_IDX)
        ld      a, l
        and     #0x1f
        add     a, a
        or      #0x80
        ld      b, a
        add     hl, hl
        add     hl, hl
        add     hl, hl
        ld      a, h
        and     #0x3f
        ld      (0xffff), a
        ld      h, b
        ld      l, #0
        ret

unlk3:  ld      a, #0xaa                ; prefixo dos comandos da flash
        ld      (0x8aaa), a
        ld      a, #0x55
        ld      (0x8555), a
        ret

;; ------------------------------------------------------------------ cheats: setor corrigido na RAM antes de gravar
;; a correção em IY vale para o setor V_IDX?  Z = sim. Preserva BC e IY.
chtmatch:
        ld      l, 0 (iy)
        ld      h, 1 (iy)
        ld      de, (V_IDX)
        bit     7, h
        jr      z, 1$
        ld      a, l                    ; em toda página: basta o setor dentro da página de 16 KB
        xor     e
        and     #0x1f
        ret
1$:     or      a
        sbc     hl, de
        ret

chtscan:                                ; NZ se alguma correção vale para o setor V_IDX. Preserva HL.
        push    hl
        ld      iy, (IO_CHT)
        ld      a, (IO_NCHT)
        ld      b, a
1$:     call    chtmatch
        jr      z, 2$
        ld      de, #7
        add     iy, de
        djnz    1$
        pop     hl
        xor     a
        ret
2$:     pop     hl
        or      #0x01
        ret

patched:                                ; HL = endereço do setor na flash
        push    hl
        ld      hl, #BUF                ; setor inteiro do SD para a RAM
        ld      de, #SPI
        ld      bc, #0x0002
1$:     ld      a, #0xff
        ld      (de), a
2$:     ld      a, (SPIST)
        rlca
        jr      c, 2$
        ld      a, (de)
        ld      (hl), a
        inc     hl
        djnz    1$
        dec     c
        jr      nz, 1$
        ld      iy, (IO_CHT)            ; aplica as correções que valem para este setor
        ld      a, (IO_NCHT)
        ld      b, a
3$:     push    bc
        call    chtmatch
        jr      nz, 5$
        ld      l, 2 (iy)
        ld      a, 3 (iy)
        and     #0x01
        ld      h, a
        ld      de, #BUF
        add     hl, de
        ld      a, 6 (iy)
        or      a
        jr      z, 4$
        ld      a, 5 (iy)               ; só troca se o byte original for o esperado
        cp      (hl)
        jr      nz, 5$
4$:     ld      a, 4 (iy)
        ld      (hl), a
5$:     ld      de, #7
        add     iy, de
        pop     bc
        djnz    3$
        pop     hl
        call    unlk3                   ; grava da RAM, com os mesmos comandos do caminho direto
        ld      a, #0x20
        ld      (0x8aaa), a
        ld      de, #BUF
6$:     ld      b, #0
7$:     ld      a, (SPIST)
        and     #0xc0
        jr      z, 8$
        djnz    7$
        ld      a, #E_PROG
        jp      fail
8$:     ld      (hl), #0xa0
        ld      a, (de)
        ld      (hl), a
        exx
        ld      c, a
        ld      b, #0
        ld      hl, (IO_SUM)
        add     hl, bc
        ld      (IO_SUM), hl
        exx
        inc     de
        inc     l
        jp      nz, 6$
        inc     h
        ld      a, h
        and     #0x01
        jp      nz, 6$
        jp      secend

;; ------------------------------------------------------------------ disparo sem carga (não retorna)
d_go:   ld      sp, #0xdff0
        call    unlock
        jp      go

;; ------------------------------------------------------------------ carga de jogo (não retorna)
d_load: ld      sp, #0xdff0
        call    unlock
        ld      a, #0x05
        ld      (CFG), a
        ld      hl, #0
        ld      (V_ACC), hl
        ld      (IO_SUM), hl
        xor     a
        ld      (V_CELL), a
        ld      (V_BLK), a
        ld      hl, (IO_NSECT)          ; blocos de 64 KB = (setores + 127) / 128
        ld      de, #0x007f
        add     hl, de
        add     hl, hl
        ld      a, h
        ld      (V_NBLK), a

        ;; ---- apagar
erase:  call    tick
        ld      a, #0x02
        ld      (MAPC), a
        ld      a, (V_BLK)
        add     a, a
        add     a, a
        ld      b, a
        ld      (0xffff), a
        call    unlk3
        ld      a, #0x80
        ld      (0x8aaa), a
        call    unlk3
        ld      c, #4
1$:     ld      a, #0x30
        ld      (0x8000), a
        ld      (0xa000), a
        ld      a, (0xffff)
        inc     a
        ld      (0xffff), a
        dec     c
        jr      nz, 1$
        ld      a, b
        ld      (0xffff), a
        ld      c, #0x20
        ld      de, #0
2$:     ld      a, (0x8000)
        ld      l, a
        ld      a, (0x8000)
        cp      l
        jr      nz, 3$
        cp      #0xff
        jr      z, 4$
3$:     dec     de
        ld      a, d
        or      e
        jr      nz, 2$
        dec     c
        jr      nz, 2$
        ld      a, #E_ERASE
        jp      fail
4$:     ld      hl, #V_BLK
        inc     (hl)
        ld      a, (V_NBLK)
        cp      (hl)
        jr      nz, erase

        ;; ---- gravar
        ld      hl, #0
        ld      (V_IDX), hl
        ld      hl, (IO_FRAGS)
        ld      (V_FP), hl
        ld      a, (IO_NFRAG)
        ld      (V_FRG), a
frag:   ld      ix, (V_FP)
        ld      l, 0 (ix)
        ld      h, 1 (ix)
        ld      e, 2 (ix)
        ld      d, 3 (ix)
        ld      c, 4 (ix)
        ld      b, 5 (ix)
        ld      a, (IO_SKIP)
        or      a
        jr      z, 1$
        xor     a
        ld      (IO_SKIP), a
        inc     hl
        ld      a, h
        or      l
        jr      nz, 0$
        inc     de
0$:     dec     bc
1$:     ld      a, b
        or      c
        jp      z, fnext
        ld      (V_CNT), bc
        call    lba2arg
        ld      c, #0x01
        ld      a, #0x52                ; CMD18: leitura contínua
        call    cmd
        or      a
        jr      z, sect
        ld      a, #E_READ
        jp      fail
sect:   call    cs_on
        call    token
        jr      z, 1$
        ld      a, #E_READ
        jp      fail
1$:     ld      a, #0x02
        ld      (MAPC), a
        call    secmap
        ld      a, (IO_NCHT)            ; cheats ligados? setores com correção vão pela RAM
        or      a
        jr      z, direct
        call    chtscan
        jp      nz, patched
direct: call    unlk3
        ld      a, #0x20                ; modo "unlock bypass"
        ld      (0x8aaa), a
        ld      de, #SPI
byte:   ld      a, #0xff
        ld      (de), a                 ; pede 1 byte ao SD
        ld      b, #0
2$:     ld      a, (SPIST)
        and     #0xc0
        jr      z, 3$
        djnz    2$
        ld      a, #E_PROG
        jp      fail
3$:     ld      (hl), #0xa0             ; programa 1 byte
        ld      a, (de)
        ld      (hl), a
        exx                             ; soma de conferência
        ld      c, a
        ld      b, #0
        ld      hl, (IO_SUM)
        add     hl, bc
        ld      (IO_SUM), hl
        exx
        inc     l
        jp      nz, byte
        inc     h
        ld      a, h
        and     #0x01
        jp      nz, byte
secend: call    fidle
        ld      a, #0x90                ; sai do bypass
        ld      (0x8000), a
        xor     a
        ld      (0x8000), a
        call    spi_ff                  ; CRC
        call    spi_ff
        ld      a, (V_IDX)
        and     #0x1f
        call    z, tick
        ld      hl, (V_IDX)
        inc     hl
        ld      (V_IDX), hl
        ld      hl, (V_CNT)
        dec     hl
        ld      (V_CNT), hl
        ld      a, h
        or      l
        jp      nz, sect
        call    cs_off                  ; fim da extensão: CMD12 e espera o cartão soltar a linha
        ld      a, #0x4c
        call    cmd0arg
        call    cs_on
        ld      bc, #0
4$:     call    spi_ff
        cp      #0xff
        jr      z, 5$
        dec     bc
        ld      a, b
        or      c
        jr      nz, 4$
5$:     call    cs_off
fnext:  ld      hl, (V_FP)
        ld      de, #6
        add     hl, de
        ld      (V_FP), hl
        ld      hl, #V_FRG
        dec     (hl)
        jp      nz, frag

        ;; ---- conferir: soma a flash e compara com o que veio do SD
        ld      hl, #0
        ld      (V_SUM2), hl
        ld      (V_IDX), hl
vsec:   call    secmap
        ld      bc, #0x0002
        ld      de, (V_SUM2)
1$:     ld      a, (hl)
        add     a, e
        ld      e, a
        jr      nc, 2$
        inc     d
2$:     inc     hl
        djnz    1$
        dec     c
        jr      nz, 1$
        ld      (V_SUM2), de
        ld      hl, (V_IDX)
        inc     hl
        ld      (V_IDX), hl
        ld      de, (IO_NSECT)
        or      a
        sbc     hl, de
        jr      nz, vsec
        ld      hl, (V_SUM2)
        ld      de, (IO_SUM)
        or      a
        sbc     hl, de
        jr      z, 3$
        ld      a, #E_VERIFY
        jp      fail
3$:
        ;; ---- save: zera a FRAM e carrega o .srm do jogo, se houver
        ld      a, #0x0c                ; registro: invalida o nome enquanto a FRAM muda
        ld      (MAPC), a
        ld      hl, (0x8201)
        ld      de, #0xaa55
        or      a
        sbc     hl, de
        jr      nz, 4$
        xor     a
        ld      (0x8000), a
4$:     ld      a, #0x08
        ld      (MAPC), a
        ld      hl, #0x8000
        ld      de, #0x8001
        ld      bc, #0x3fff
        ld      (hl), #0
        ldir
        ld      a, #0x02
        ld      (MAPC), a
        ld      a, (IO_SVN)
        or      a
        jr      z, rec
        ld      hl, (IO_SVFR)
        ld      (V_FP), hl
        ld      hl, #0
        ld      (V_CNT), hl             ; setores restantes na extensão do save
        xor     a
        ld      (V_BLK), a              ; setor do save
sv:     ld      hl, (V_CNT)
        ld      a, h
        or      l
        jr      nz, 1$
        ld      hl, (V_FP)              ; próxima extensão
        ld      de, #IO_LBA
        ld      bc, #4
        ldir
        ld      e, (hl)
        inc     hl
        ld      d, (hl)
        inc     hl
        ld      (V_FP), hl
        ex      de, hl
1$:     dec     hl
        ld      (V_CNT), hl
        ld      b, #3
2$:     push    bc
        call    sdread
        pop     bc
        or      a
        jr      z, 3$
        djnz    2$
        ld      a, #E_SAVE
        jp      fail
3$:     ld      hl, (IO_LBA)            ; LBA + 1
        inc     hl
        ld      (IO_LBA), hl
        ld      a, h
        or      l
        jr      nz, 5$
        ld      hl, (IO_LBA + 2)
        inc     hl
        ld      (IO_LBA + 2), hl
5$:     ld      a, (V_BLK)
        add     a, a
        add     a, #0x80
        ld      d, a
        ld      e, #0
        ld      a, #0x08
        ld      (MAPC), a
        ld      hl, #BUF
        ld      bc, #0x0200
        ldir
        ld      a, #0x02
        ld      (MAPC), a
        ld      hl, #V_BLK
        inc     (hl)
        ld      a, (IO_SVN)
        cp      (hl)
        jr      nz, sv

        ;; ---- registro do jogo na FRAM (o sistema original usa para devolver o save ao .srm)
rec:    ld      a, #0x0c
        ld      (MAPC), a
        ld      hl, (0x8201)
        ld      de, #0xaa55
        or      a
        sbc     hl, de
        jr      nz, go
        ld      hl, (IO_NAME)
        ld      de, #0x8000
        ld      b, #0x7f
1$:     ld      a, (hl)
        ld      (de), a
        or      a
        jr      z, 2$
        inc     hl
        inc     de
        djnz    1$
        xor     a
        ld      (de), a
2$:     ld      a, (IO_FLAGS)
        and     #0x48
        ld      (0x8200), a

        ;; ---- disparo
go:     ld      a, #0x02
        ld      (MAPC), a
        xor     a
        out     (0xbf), a
        ld      a, #0x81
        out     (0xbf), a
        ld      a, #0xff
        out     (0xbf), a
        ld      a, #0x82
        out     (0xbf), a
        in      a, (0xbf)
        ld      a, (IO_FLAGS)
        and     #0x40
        jr      z, 2$
        ld      a, (CFG)                ; modo SMS
        set     6, a
        ld      (CFG), a
        ld      a, (SPIST)
        and     #0x08
        jr      z, 2$
        xor     a                       ; paleta fixa (jogos de SG-1000 não programam a CRAM)
        out     (0xbf), a
        ld      a, #0xc0
        out     (0xbf), a
        ld      b, #0x10
        xor     a
1$:     out     (0xbe), a
        djnz    1$
        ld      hl, #tmspal
        ld      bc, #0x10be
        otir
2$:     ld      a, (IO_FLAGS)
        and     #0x48
        or      #0x20
        ld      b, a
        xor     a
        ld      (0xfffd), a
        inc     a
        ld      (0xfffe), a
        inc     a
        ld      (0xffff), a
        ld      (0xfffa), a
        ld      (0xfffb), a
        ld      (0xfffc), a
        ld      a, b
        ld      (CFG), a
        xor     a
        ld      (KEY), a
        ld      sp, #0xdff0
        ld      a, #0x2b
        ld      (0xc000), a
        jp      0x0000

tmspal: .db     0x00, 0x00, 0x08, 0x0c, 0x20, 0x30, 0x02, 0x3c   ; as 16 cores do TMS9918 como o sistema original as usa
        .db     0x02, 0x03, 0x0a, 0x0f, 0x08, 0x33, 0x2a, 0x3f
drvend:

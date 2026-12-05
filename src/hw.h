/* Gear Menu - tipos, portas e a interface com o driver de hardware (src/drv.s, em RAM). */
#ifndef HW_H
#define HW_H

/* FULL: versão que roda como jogo (128 KB). A de sistema (gearmenu.mso, 32 KB) fica sem música, fotos, coleções e
   cópias de save, que não cabem. */
#ifndef OSMODE
#define FULL 1
#endif

typedef unsigned char u8;
typedef unsigned int u16;
typedef unsigned long u32;

__sfr __at 0xBE VDP_DATA;
__sfr __at 0xBF VDP_CTRL;
__sfr __at 0xDC PAD_PORT;
__sfr __at 0x00 START_PORT;
__sfr __at 0x7F PSG_PORT;

/* bloco de E/S do driver (0xC000) */
#define IO_LBA    (*(u32 *)0xC000)
#define IO_STAT   (*(u8 *)0xC004)
#define IO_CARD   (*(u8 *)0xC005)
#define IO_NFRAG  (*(u8 *)0xC006)
#define IO_FLAGS  (*(u8 *)0xC007)
#define IO_NSECT  (*(u16 *)0xC008)
#define IO_SKIP   (*(u8 *)0xC00A)
#define IO_FRAGS  (*(u16 *)0xC00B)
#define IO_SVN    (*(u8 *)0xC00D)
#define IO_SVFR   (*(u16 *)0xC00E)
#define IO_NAME   (*(u16 *)0xC010)
#define IO_BAR    (*(u16 *)0xC012)
#define IO_STEP   (*(u16 *)0xC014)
#define IO_BANK   (*(u8 *)0xC016)
#define IO_SRC    (*(u16 *)0xC017)
#define IO_DST    (*(u16 *)0xC019)
#define IO_LEN    (*(u16 *)0xC01B)
#define IO_PAGE   (*(u8 *)0xC01D)
#define IO_PROBE0 (*(u8 *)0xC01E)
#define IO_PROBE1 (*(u8 *)0xC01F)
#define IO_ERRAD  (*(u16 *)0xC020)
#define IO_NCHT   (*(u8 *)0xC024)
#define IO_CHT    (*(u16 *)0xC025)

/* 0xC027-0xC03F: variáveis do driver. 0xC040-0xC0FF: buffers do menu (main.c, fs.c), fora da faixa da pilha */
#define DRV_BASE   0xC100
#define DRV_PROBE  0
#define DRV_SDINIT 1
#define DRV_SDREAD 2
#define DRV_SDWRITE 3
#define DRV_FRAM   4
#define DRV_GO     5
#define DRV_LOAD   6

#define SECBUF ((u8 *)0xC800)

/* bytes plantados no ROM em 0x7F00/0x7F01: se a sonda os lê, não há fita (emulador comum) */
#define PROBE0 0x47
#define PROBE1 0x4D

#define FRAM_P0 0x08
#define FRAM_P1 0x0C

void drv_install(void);
void intro_play(void);         /* abertura (se o ROM a traz) */
void drv_call(u8 n);            /* desliga interrupções, chama a entrada n, religa */

#endif

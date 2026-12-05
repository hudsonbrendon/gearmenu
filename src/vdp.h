#ifndef VDP_H
#define VDP_H
#include "hw.h"

/* atributos de texto: bits 0-1 = cor (0 texto, 1 apagado, 2 destaque); A_BAR = paleta das barras */
#define A_TXT 0
#define A_DIM 1
#define A_ACC 2
#define A_BAR 0x80

#define K_UP 1
#define K_DOWN 2
#define K_LEFT 4
#define K_RIGHT 8
#define K_1 16
#define K_2 32
#define K_START 64

#define T_GFX 288               /* 1º tile gráfico (assets/gfx.txt) */
#define T_FULL (T_GFX + 0)
#define T_EMPTY (T_GFX + 1)
#define T_FOLDER (T_GFX + 2)
#define T_GG (T_GFX + 3)
#define T_SMS (T_GFX + 4)
#define T_SG (T_GFX + 5)
#define T_UP (T_GFX + 6)
#define T_DOWN (T_GFX + 7)
#define T_BIG 320                /* logotipo: usa os tiles das capas (a capa é recarregada quando a lista volta) */

extern volatile u8 frame;
extern volatile u8 key_acc;
extern u8 snd_on;                               /* bipes do menu ligados */
void beep_off(void);                            /* cala já (antes de entregar o console a um jogo) */
#ifdef FULL
extern u8 music_on;                             /* música de fundo ligada nos ajustes */
void music_start(void);
void music_stop(void);
#endif

void vdp_init(void);
void vdp_on(void);
void vdp_off(void);
void vdp_seek(u16 cmd) __naked;
void vdp_w2(u16 w) __naked;                     /* 2 bytes no VDP, no ritmo que o chip real aceita */
u16 vdp_cell(u8 x, u8 y);                       /* comando de escrita da célula (x, y) da janela 20x18 */
void pal_set(const u16 *pal);                   /* 16 cores: 8 da paleta 0, 8 da paleta 1 */
void cls(void);
void fill(u8 x, u8 y, u8 n, u8 attr);           /* n espaços */
void txt(u8 x, u8 y, const char *s, u8 attr);
void txtn(u8 x, u8 y, const char *s, u8 n, u8 attr);   /* exatamente n células (corta ou completa) */
void tile(u8 x, u8 y, u16 t, u8 attr);
void logo_draw(u8 y);                           /* logotipo grande, centrado, a partir da linha y */
void wait(void);
void waitn(u8 n);
u8 keys(void);                                  /* botões apertados agora */
u8 keys_new(void);                              /* bordas, com repetição em cima/baixo */

#endif

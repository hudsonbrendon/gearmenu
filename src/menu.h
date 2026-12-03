/* Gear Menu - o que main.c (navegador, tela do jogo, menu rápido) e screens.c (telas extras, na página 7 do ROM)
   compartilham. */
#ifndef MENU_H
#define MENU_H
#include "vdp.h"
#include "fs.h"
#include "ui.h"

#define ROWS 14
#define T(i) S[lang][i]
#define LIST_BACK 0xFFFF
#define LIST_START 0xFFFE
typedef void (*item_fn)(u16 i);

extern u8 theme, lang, intro, nmlen;
extern char nm[82], tmp[82];
extern char cache[ROWS][20];
/* buffers só do menu na sobra do bloco de E/S do driver (0xC040-0xC0FF; mapa em hw.h), longe da pilha */
#define aux ((char *)0xC040)              /* 8: texto à direita de uma linha de lista */
#define lst ((u8 *)0xC048)                /* 24: atalhos válidos ou registros dos mais jogados da lista aberta */

u8 slen(const char *s);
void strip_ext(char *s);
char *clean(char *s);
void game_label(char *s);
char *num(u16 v, char *p);
char *cat(char *p, const char *s);
void center(u8 y, const char *s, u8 attr);
u8 wait_key(u8 mask);
u16 list_pick(const char *title, u8 hint, u16 n, u16 *psel, item_fn item);
void not_found(void);
void pic_tiles(u8 x0, u8 y0, u8 w, u8 h);
void name_line(u8 y, u8 attr);
void game_screen(void);

#ifdef FULL     /* screens.c */
void photo_screen(void);
void copies_screen(void);
void colls_screen(void);
void search_screen(void);
void desc_screen(void);
#endif
#endif

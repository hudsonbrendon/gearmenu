#ifndef UI_H
#define UI_H
#include "hw.h"

#define N_THEMES 8
#define N_STR 55
enum { S_HINT, S_HINT_ROOT, S_EMPTY, S_READING, S_NOCARD, S_RDERR, S_FAT32, S_RETRY, S_PLAYHINT, S_LOADING,
       S_SAVING, S_NOPOWER, S_BIG, S_FRAG, S_DEMO, S_DEMO1, S_DEMO2, S_BACK,
       S_THEME, S_LANG, S_INTRO, S_RECENT, S_FAV, S_STORE, S_CARD, S_ABOUT, S_SOUND,      /* itens do menu, nesta ordem */
       S_YES, S_NO, S_LANGNAME, S_MENU, S_STORED, S_NOSAVE, S_AB1, S_AB2, S_AB3, S_MHINT, S_STOREFAIL, S_FOLDER,
       S_DEMOTAG, S_NOTFOUND, S_NONE, S_ISFAV, S_FAVFULL, S_GAMEHINT, S_LISTHINT, S_FAVHINT, S_CHEATS, S_CHTHINT, S_CHTDOWN, S_RESUME, S_NOGAME, S_PLAYER1, S_PLAYERS, S_LOADGAME };

extern const char *const theme_names[N_THEMES];
extern const u16 themes[N_THEMES][16];
extern const u16 splash_pal[16];                /* tela de partida: fundo branco, logotipo azul */
extern const char *const S[2][N_STR];

#endif

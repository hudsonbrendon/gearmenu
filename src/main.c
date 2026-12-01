/* Gear Menu - interface: abertura, navegador de pastas, tela do jogo, carga e menu rápido. */
#include "vdp.h"
#include "fs.h"
#include "ui.h"

#define VERSION "0.3"
#define ROWS 14
#define T(i) S[lang][i]

static u8 theme, lang, intro;
static u8 cth[44], n_custom, mounted;           /* tema do cartão em uso: nome (12) + 16 cores */
static u8 hold2;                                /* botão 2: 1 = apertado, 2 = já serviu de atalho (2 + lado = letra) */
static u16 cur, top;
static u16 curs[FS_DEPTH], tops[FS_DEPTH];
static char cache[ROWS][20];
static u8 ctype[ROWS];
static char nm[82], tmp[82];
static u8 nmlen, mq_pos, mq_wait;
static u8 cfg[8];
static u8 covers_on, lw, cv_timer, cv_shown;   /* painel de capa na lista: largura do texto, espera, estado */

static const u16 icons[4] = {T_FOLDER, T_GG, T_SMS, T_SG};
static const char *const sysname[4] = {"", "Game Gear", "Master System", "SG-1000"};

/* ------------------------------------------------------------------ utilitários */
static u8 slen(const char *s) { u8 n = 0; while (s[n]) n++; return n; }

static void strip_ext(char *s) {                /* tira ".gg", ".sms", ".sg" do fim */
    u8 n = slen(s), i;
    for (i = 1; i <= 4 && i < n; i++) if (s[n - i] == '.') { s[n - i] = 0; return; }
}

static char *num(u16 v, char *p) {              /* decimal sem zeros à esquerda; devolve o fim */
    char b[5];
    u8 n = 0;
    do { b[n++] = '0' + v % 10; v /= 10; } while (v);
    while (n) *p++ = b[--n];
    *p = 0;
    return p;
}

static void center(u8 y, const char *s, u8 attr) {
    u8 n = slen(s);
    fill(0, y, 20, attr & A_BAR);
    txt(n < 20 ? (20 - n) >> 1 : 0, y, s, attr);
}

static void wait_key(u8 mask) {
    while (keys()) wait();
    key_acc = 0;
    while (!(keys_new() & mask)) wait();
}

/* ------------------------------------------------------------------ ajustes (FRAM pág. 1, 0xB800) */
static void cfg_load(void) {
    u8 i, x = 0xA5;
    if (demo) return;
    fs_fram(FRAM_P1, 0xB800, (u16)cfg, 8);
    for (i = 0; i < 7; i++) x ^= cfg[i];
    if (cfg[0] != 'G' || cfg[1] != 'M' || cfg[7] != x) return;
    if (cfg[3] < N_THEMES + 8) theme = cfg[3];  /* os do cartão são conferidos depois de montar */
    lang = cfg[4] & 1; intro = cfg[5] & 1; snd_on = !(cfg[6] & 1);
}

static void cfg_save(void) {
    u8 i, x = 0xA5;
    cfg[0] = 'G'; cfg[1] = 'M'; cfg[2] = 1; cfg[3] = theme; cfg[4] = lang; cfg[5] = intro; cfg[6] = !snd_on;
    for (i = 0; i < 7; i++) x ^= cfg[i];
    cfg[7] = x;
    fs_fram(FRAM_P1, (u16)cfg, 0xB800, 8);
}

/* paleta e nome do tema atual: os 8 do firmware ou um do cartão (GEARMENU/themes.gmc), que só existe depois de montar */
static const u16 *theme_pal(void) {
    if (theme < N_THEMES) return themes[theme];
    if (mounted && fs_theme_load(theme - N_THEMES, cth)) return (const u16 *)(cth + 12);
    return themes[0];
}
static const char *theme_name(void) { return theme < N_THEMES ? theme_names[theme] : (const char *)cth; }

/* ------------------------------------------------------------------ navegador */
static void bars(void) {
    fill(0, 0, 20, A_BAR);
    if (fs_depth) txtn(1, 0, fs_title(), 18, A_BAR);
    else txt(1, 0, "GEAR MENU", A_BAR);
    if (demo) txt(15, 0, T(S_DEMOTAG), A_BAR | A_ACC);
    fill(0, 17, 20, A_BAR);
    txt(0, 17, T(fs_depth ? S_HINT : S_HINT_ROOT), A_BAR);
}

static void load_row(u8 r) {
    u16 i = top + r;
    u8 j;
    if (i >= fs_n) { ctype[r] = FT_NONE; return; }
    ctype[r] = fs_type(i);
    fs_name(i, tmp, 60);
    if (ctype[r] != FT_DIR) strip_ext(tmp);
    for (j = 0; j < 19 && tmp[j]; j++) cache[r][j] = tmp[j];
    cache[r][j] = 0;
}

static void draw_row(u8 r) {
    u8 y = 1 + r, attr = (top + r == cur) ? A_BAR : 0;
    if (ctype[r] == FT_NONE) { fill(0, y, lw + 1, 0); return; }
    tile(0, y, icons[ctype[r]], 0);             /* ícone sempre na paleta 0: as cores 4-15 da paleta 1 são da capa */
    txtn(1, y, cache[r], lw, attr);
}

static void status(void) {                      /* linhas 15-16: nome completo e dados do item */
    char *p;
    u8 t;
    u16 kb;
    fill(0, 15, 20, 0); fill(0, 16, 20, 0);
    nmlen = 0; mq_pos = 0; mq_wait = 50;
    if (!fs_n) { center(8, T(S_EMPTY), A_DIM); return; }
    t = fs_type(cur);
    fs_name(cur, nm, 80);
    if (t != FT_DIR) strip_ext(nm);
    nmlen = slen(nm);
    txtn(0, 15, nm, 20, A_ACC);
    if (t == FT_DIR) txt(0, 16, T(S_FOLDER), A_DIM);
    else {
        kb = (u16)(fs_size(cur) >> 10);
        p = tmp;
        *p++ = t == FT_GG ? 'G' : 'S'; *p++ = t == FT_GG ? 'G' : t == FT_SMS ? 'M' : 'G'; if (t == FT_SMS) *p++ = 'S';
        *p++ = ' ';
        p = num(kb, p); *p++ = ' '; *p++ = 'K'; *p++ = 'B'; *p = 0;
        txt(0, 16, tmp, A_DIM);
    }
    p = num(cur + 1, tmp); *p++ = '/'; num(fs_n, p);
    txt(20 - slen(tmp), 16, tmp, A_DIM);
}

static void marquee(void) {                     /* nomes maiores que a tela correm na linha 15 */
    if (nmlen <= 20) return;
    if (mq_wait) { mq_wait--; return; }
    mq_wait = 9;
    if (++mq_pos > nmlen - 20) { mq_pos = 0; mq_wait = 60; }
    else if (mq_pos == nmlen - 20) mq_wait = 60;
    txtn(0, 15, nm + mq_pos, 20, A_ACC);
}

static void cover_tiles(u8 x0, u8 y0) {         /* os 63 tiles da capa (7x9) com canto em (x0, y0) */
    u8 r, x;
    for (r = 0; r < 9; r++) for (x = 0; x < 7; x++) tile(x0 + x, y0 + r, 320 + r * 7 + x, A_BAR);
}

static void cover_update(void) {                /* capa do item sob o cursor, ao lado da lista */
    u8 r;
    if (fs_n && fs_type(cur) != FT_DIR && !fs_pick(cur) && fs_cover()) { cover_tiles(13, 2); cv_shown = 1; }
    else if (cv_shown) { for (r = 0; r < 9; r++) fill(13, 2 + r, 7, 0); cv_shown = 0; }
}

static void redraw(void) {
    u8 r;
    bars();
    for (r = 0; r < ROWS; r++) { load_row(r); draw_row(r); }
    status();
    cv_shown = 0;
    if (covers_on) cv_timer = 8;                /* a capa entra quando o cursor para um instante */
}

static void go(u16 n) {                         /* leva o cursor ao item n */
    u16 old = cur, oldtop = top;
    u8 r, j;
    if (n == cur) return;
    cur = n;
    if (cur < top) top = cur;
    else if (cur >= top + ROWS) top = cur - ROWS + 1;
    if (top == oldtop) { draw_row((u8)(old - top)); draw_row((u8)(cur - top)); }
    else if (top == oldtop + 1) {               /* rola 1 linha: reaproveita o que já foi lido do cartão */
        for (r = 0; r < ROWS - 1; r++) { ctype[r] = ctype[r + 1]; for (j = 0; j < 20; j++) cache[r][j] = cache[r + 1][j]; }
        load_row(ROWS - 1);
        for (r = 0; r < ROWS; r++) draw_row(r);
    } else if (top + 1 == oldtop) {
        for (r = ROWS - 1; r; r--) { ctype[r] = ctype[r - 1]; for (j = 0; j < 20; j++) cache[r][j] = cache[r - 1][j]; }
        load_row(0);
        for (r = 0; r < ROWS; r++) draw_row(r);
    } else for (r = 0; r < ROWS; r++) { load_row(r); draw_row(r); }
    status();
    if (covers_on) cv_timer = 8;
}

static void move(int d) {
    u16 n;
    if (!fs_n) return;
    if (d == 1) n = cur + 1 < fs_n ? cur + 1 : 0;
    else if (d == -1) n = cur ? cur - 1 : fs_n - 1;
    else if (d > 0) n = cur + ROWS < fs_n ? cur + ROWS : fs_n - 1;
    else n = cur >= ROWS ? cur - ROWS : 0;
    go(n);
}

static void letter(u8 fwd) {                    /* 2 + direita: 1º item da próxima letra; 2 + esquerda: volta uma letra */
    u16 n = cur;
    u8 c;
    if (!fs_n) return;
    c = fs_initial(cur);
    if (fwd) { while (n < fs_n && fs_initial(n) == c) n++; if (n == fs_n) n = 0; }
    else {
        while (n && fs_initial(n - 1) == c) n--;
        if (n == cur) {                         /* já estava no 1º da letra: vai para o 1º da anterior */
            if (!n) n = fs_n;
            c = fs_initial(--n);
            while (n && fs_initial(n - 1) == c) n--;
        }
    }
    go(n);
}

/* ------------------------------------------------------------------ jogo: tela, capa e carga */
static void message(u8 y, u8 id) { center(y, T(id), 0); }

static void name_line(u8 y, u8 attr) {          /* nome do jogo numa linha: centrado se couber */
    if (nmlen > 20) txtn(0, y, nm, 20, attr);
    else center(y, nm, attr);
}

static void launch(void) {
    u8 e, c, by;
    pal_set(theme_pal());
    cls();
    fill(0, 0, 20, A_BAR); center(0, T(S_LOADING), A_BAR);
    center(17, T(S_NOPOWER), A_BAR);            /* vale do começo ao fim: o save do jogo anterior também está sendo gravado */
    if (fs_cover()) { cover_tiles(6, 2); name_line(12, A_ACC); by = 14; }
    else { name_line(6, A_ACC); by = 9; }
    for (c = 0; c < 18; c++) tile(1 + c, by, T_EMPTY, 0);
    center(by + 2, T(S_LOADGAME), A_DIM);
    fs_save_backup();                           /* o save do jogo anterior volta ao seu .srm (faz parte da carga) */
    e = fs_prepare();
    if (e) {
        center(by + 2, T(e == FE_BIG ? S_BIG : e == FE_FRAG ? S_FRAG : S_RDERR), A_ACC);
        center(17, T(S_BACK), A_BAR);
        wait_key(K_2 | K_1);
        return;
    }
    if (demo) {
        for (c = 0; c < 18; c++) { tile(1 + c, by, T_FULL, 0); waitn(3); }
        center(by + 2, T(S_DEMO), A_ACC);
        center(17, T(S_BACK), A_BAR);
        wait_key(K_2 | K_1);
        return;
    }
    fs_recent_push();
    IO_BAR = vdp_cell(1, by);
    IO_ERRAD = vdp_cell(6, by + 1);             /* "ERRO xx" entre a barra e a mensagem */
    beep_off();
    drv_call(DRV_LOAD);                         /* apaga a flash de jogo (este menu) e não volta */
}

static void cheats_screen(void) {               /* liga/desliga os cheats do jogo escolhido (ficam lembrados na fita) */
    u8 n, sel = 0, i, k;
    const char *c;
    for (;;) {
        n = fs_cheats();
        if (!n) return;
        cls();
        fill(0, 0, 20, A_BAR); center(0, T(S_CHEATS), A_BAR);
        fill(0, 17, 20, A_BAR); txt(0, 17, T(S_CHTHINT), A_BAR);
        for (i = 0; i < n; i++) {
            c = fs_cheat_name(i);
            fill(0, 2 + i, 20, i == sel ? A_BAR : 0);
            txt(0, 2 + i, (fs_cheat_mask & (1 << i)) ? "*" : " ", (i == sel ? A_BAR : 0) | A_ACC);
            txtn(1, 2 + i, c, 19, i == sel ? A_BAR : 0);
        }
        for (;;) {
            wait();
            k = keys_new();
            if (k & (K_1 | K_2 | K_UP | K_DOWN)) break;
        }
        if (k & K_2) return;
        if (k & K_UP) sel = sel ? sel - 1 : n - 1;
        else if (k & K_DOWN) sel = sel + 1 < n ? sel + 1 : 0;
        else fs_cheat_mask ^= 1 << sel;
    }
}

static void game_screen(void) {                 /* para o jogo escolhido com fs_pick / fs_pick_slot */
    static char yr[6], genre[17], pub[25];
    u8 t = fs_game_type(), k, cover, w, y, r, nch, users = 0;
    const char *g = fs_game_name();
    char *p;
    for (k = 0; k < 80 && g[k]; k++) nm[k] = g[k];
    nm[k] = 0;
    strip_ext(nm);
    nmlen = slen(nm);
    yr[0] = genre[0] = pub[0] = 0;
    if (fs_info_load()) {                       /* copia já: o registro mora no buffer de setor */
        if (INFO_YEAR) num(INFO_YEAR, yr);
        users = INFO_USERS;
        for (k = 0; k < 16 && INFO_GENRE[k]; k++) genre[k] = INFO_GENRE[k];
        genre[k] = 0;
        g = INFO_PUB[0] ? INFO_PUB : INFO_DEV;
        for (k = 0; k < 24 && g[k]; k++) pub[k] = g[k];
        pub[k] = 0;
    }
    fs_cheat_recall();
    nch = fs_cheats();
    for (;;) {
        cls();
        cover = fs_cover();
        fill(0, 0, 20, A_BAR); txt(1, 0, sysname[t], A_BAR);
        if (cover) cover_tiles(13, 2);
        w = cover ? 12 : 20;
        for (y = 0, k = 0; y < 4 && k < nmlen; y++, k += w) txtn(0, 2 + y, nm + k, w, A_ACC);
        p = tmp;                                /* "1991  256 KB" */
        if (yr[0]) { for (k = 0; yr[k]; k++) *p++ = yr[k]; *p++ = ' '; *p++ = ' '; }
        p = num((u16)(fs_game_size() >> 10), p); *p++ = ' '; *p++ = 'K'; *p++ = 'B'; *p = 0;
        txtn(0, 7, tmp, w, 0);
        txtn(0, 8, genre, w, A_DIM);
        txtn(0, 9, pub, w, A_DIM);
        if (users == 1) txtn(0, 10, T(S_PLAYER1), w, A_DIM);
        else if (users > 1) { p = num(users, tmp); for (g = T(S_PLAYERS); *g; ) *p++ = *g++; *p = 0; txtn(0, 10, tmp, w, A_DIM); }
        if (nch) txt(0, 14, T(S_CHTDOWN), fs_cheat_mask ? A_ACC : A_DIM);
        fill(0, 17, 20, A_BAR); txt(0, 17, T(S_GAMEHINT), A_BAR);
        r = fs_fav_is();
        for (;;) {
            txtn(0, 12, r == 2 ? T(S_FAVFULL) : r ? T(S_ISFAV) : (demo ? "" : T(S_FAVHINT)), 20, r ? A_ACC : A_DIM);
            for (;;) {
                wait();
                k = keys_new();
                if (k & (K_1 | K_2 | K_START | K_DOWN)) break;
            }
            if (k & (K_1 | K_2)) break;
            if ((k & K_DOWN) && nch) break;
            if ((k & K_START) && !demo) r = fs_fav_toggle();
        }
        if (k & K_1) { launch(); return; }
        if (k & K_2) return;
        cheats_screen();
        fs_cheat_store();
    }
}

static void list_screen(u8 base, u8 count, u8 title) {      /* recentes (0, 8) ou favoritos (8, 22) */
    static u8 valid[FS_SLOTS - 8];
    u8 n, sel = 0, ltop = 0, i, k, a;
    for (;;) {
        cls();
        fill(0, 0, 20, A_BAR); center(0, T(title), A_BAR);
        fill(0, 17, 20, A_BAR); txt(0, 17, T(S_LISTHINT), A_BAR);
        n = 0;
        for (i = 0; i < count; i++) if (fs_slot_name(base + i, tmp, 1)) valid[n++] = base + i;
        if (!n) center(8, T(S_NONE), A_DIM);
        if (sel >= n) sel = 0;
        if (sel < ltop) ltop = sel;
        else if (sel >= ltop + ROWS) ltop = sel - ROWS + 1;
        for (i = 0; i < ROWS && ltop + i < n; i++) {
            a = ltop + i == sel ? A_BAR : 0;
            fs_slot_name(valid[ltop + i], tmp, 60);
            strip_ext(tmp);
            fill(0, 2 + i, 20, a);
            txtn(1, 2 + i, tmp, 19, a);
        }
        for (;;) {
            wait();
            k = keys_new();
            if (k & (K_1 | K_2 | K_UP | K_DOWN)) break;
        }
        if (k & K_2) return;
        if (!n) continue;
        if (k & K_UP) sel = sel ? sel - 1 : n - 1;
        else if (k & K_DOWN) sel = sel + 1 < n ? sel + 1 : 0;
        else if (fs_pick_slot(valid[sel])) { center(16, T(S_NOTFOUND), A_ACC); wait_key(K_1 | K_2); }
        else game_screen();
    }
}

/* ------------------------------------------------------------------ menu rápido */
#define M_ROWS 9

static void about(void) {
    cls();
    logo_draw(1);                               /* nas cores do tema (texto e apagado) */
    center(11, "v" VERSION, A_DIM);
    message(12, S_AB1); message(13, S_AB2);
    center(15, T(S_AB3), A_ACC);
    center(17, T(S_BACK), A_BAR);
    wait_key(K_2 | K_1);
}

static void menu_row(u8 r, u8 sel) {
    u8 y = 3 + r, attr = r == sel ? A_BAR : 0, n;
    const char *v = 0;
    char *p;
    fill(0, y, 20, attr);
#ifdef OSMODE
    txt(1, y, r == 2 ? T(S_RESUME) : T(S_THEME + r), attr);     /* como sistema: no lugar da abertura, o jogo já gravado */
    if (r == 0) v = theme_name();
    else if (r == 1) v = T(S_LANGNAME);
#else
    txt(1, y, T(S_THEME + r), attr);
    if (r == 0) v = theme_name();
    else if (r == 1) v = T(S_LANGNAME);
    else if (r == 2) v = T(intro ? S_YES : S_NO);
#endif
    else if (r == 8) v = T(snd_on ? S_YES : S_NO);
    else if (r == 6 && !demo) {
        p = tmp; *p++ = 'F'; *p++ = 'A'; *p++ = 'T'; *p++ = '3'; *p++ = '2'; *p++ = ' ';
        p = num(fs_info(1) >> 1, p); *p++ = 'K'; *p = 0;
        v = tmp;
    }
    if (v) { n = slen(v); txt(19 - n, y, v, attr | (r == sel ? 0 : A_DIM)); }
}

static void menu_draw(u8 sel) {
    u8 r;
    cls();
    fill(0, 0, 20, A_BAR); center(0, T(S_MENU), A_BAR);
    fill(0, 17, 20, A_BAR); txt(1, 17, T(S_MHINT), A_BAR);
    for (r = 0; r < M_ROWS; r++) menu_row(r, sel);
}

static void quick_menu(void) {
    u8 sel = 0, k, r, dirty = 0;
    menu_draw(sel);
    while (keys()) wait();
    for (;;) {
        wait();
        k = keys_new();
        if (k & (K_UP | K_DOWN)) {
            r = sel;
            sel = (k & K_UP) ? (sel ? sel - 1 : M_ROWS - 1) : (sel < M_ROWS - 1 ? sel + 1 : 0);
            menu_row(r, sel); menu_row(sel, sel);
            fill(0, 14, 20, 0);
        }
        if (k & (K_LEFT | K_RIGHT | K_1)) {
            if (sel == 0) {
                r = N_THEMES + n_custom;
                theme = (k & K_LEFT) ? (theme ? theme - 1 : r - 1) : (theme + 1 < r ? theme + 1 : 0);
                pal_set(theme_pal()); dirty = 1;
            } else if (sel == 1) { lang ^= 1; dirty = 1; menu_draw(sel); }
#ifdef OSMODE
            else if (sel == 2) { if (k & K_1) { beep_off(); fs_resume(); center(14, T(S_NOGAME), A_ACC); } }
#else
            else if (sel == 2) { intro ^= 1; dirty = 1; }
#endif
            else if (sel == 3 && (k & K_1)) { list_screen(0, 8, S_RECENT); menu_draw(sel); }
            else if (sel == 4 && (k & K_1)) { list_screen(8, FS_SLOTS - 8, S_FAV); menu_draw(sel); }
            else if (sel == 5 && (k & K_1)) {
                center(14, T(S_SAVING), A_DIM);
                r = fs_save_backup();
                center(14, T(r == 0 ? S_STORED : r == 3 ? S_STOREFAIL : S_NOSAVE), A_ACC);
            } else if (sel == 7 && (k & K_1)) { about(); menu_draw(sel); }
            else if (sel == 8) { snd_on ^= 1; dirty = 1; }
            menu_row(sel, sel);
        }
        if (k & (K_2 | K_START)) break;
    }
    if (dirty && !demo) cfg_save();
    cls();
}

/* ------------------------------------------------------------------ partida */
static void splash(void) {
    u8 f;
    cls();
    logo_draw(3);
    center(14, "v" VERSION, A_DIM);
    for (f = 0; f < 90 && !keys(); f++) wait();
    cls();
    pal_set(theme_pal());
}

void main(void) {
    u8 e, k;
    drv_install();
    theme = 0; lang = 0; intro = 1;
    drv_call(DRV_PROBE);
    demo = IO_PROBE0 == PROBE0 && IO_PROBE1 == PROBE1;
    fs_record_init();
    fs_lists_init();
    fs_cheat_init();
    cfg_load();
#ifndef OSMODE
    if (intro) intro_play();                    /* a abertura só existe na versão que roda como jogo */
#endif
    vdp_init();
    pal_set(splash_pal);
    vdp_on();
    splash();
    for (;;) {
        cls();
        center(8, T(S_READING), A_DIM);
        e = fs_mount();
        if (!e) break;
        center(8, T(e == FE_NOCARD ? S_NOCARD : e == FE_FORMAT ? S_FAT32 : S_RDERR), A_ACC);
        center(11, T(S_RETRY), A_DIM);
        wait_key(K_1);
    }
    mounted = 1;
    n_custom = fs_themes();
    if (theme >= N_THEMES + n_custom) theme = 0;
    if (theme >= N_THEMES) pal_set(theme_pal());
    covers_on = fs_has_covers();
    lw = covers_on ? 11 : 19;
    fs_list();
    cls();
    redraw();
    for (;;) {
        wait();
        k = keys_new();
        marquee();
        if (cv_timer && !--cv_timer) cover_update();
        if (k & K_2) hold2 = 1;
        if (hold2) {                            /* 2 sozinho volta uma pasta ao soltar; 2 + lado pula de letra */
            if (k & (K_LEFT | K_RIGHT)) { letter(k & K_RIGHT); hold2 = 2; continue; }
            if (keys() & K_2) continue;
            k = hold2 == 1 ? K_2 : 0;
            hold2 = 0;
        }
        if (k & K_DOWN) move(1);
        else if (k & K_UP) move(-1);
        else if (k & K_RIGHT) move(ROWS);
        else if (k & K_LEFT) move(-ROWS);
        else if (k & K_1) {
            if (!fs_n) continue;
            if (fs_type(cur) == FT_DIR) {
                if (fs_depth >= FS_DEPTH - 1) continue;
                curs[fs_depth] = cur; tops[fs_depth] = top;
                fill(0, 15, 20, 0); fill(0, 16, 20, 0); center(15, T(S_READING), A_DIM);
                fs_enter(cur);
                cur = top = 0;
            } else if (!fs_pick(cur)) game_screen();
            cls(); redraw();
        } else if ((k & K_2) && fs_depth) {
            fill(0, 15, 20, 0); fill(0, 16, 20, 0); center(15, T(S_READING), A_DIM);
            fs_up();
            cur = curs[fs_depth]; top = tops[fs_depth];
            if (cur >= fs_n) cur = top = 0;
            cls(); redraw();
        } else if (k & K_START) { quick_menu(); redraw(); }
    }
}

/* Gear Menu - interface: abertura, navegador de pastas, tela do jogo, carga e menu rápido. */
#include "vdp.h"
#include "fs.h"
#include "ui.h"

#define VERSION "0.4"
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
/* buffers só do menu na sobra do bloco de E/S do driver (0xC040-0xC0FF), longe da pilha (ver hw.h) */
static __at(0xC040) char aux[8];
static u8 nmlen, mq_pos, mq_wait;
static u8 cfg[8];
static u8 covers_on, lw, cv_timer, cv_shown;   /* painel de capa na lista: largura do texto, espera, estado */

static const u16 icons[4] = {T_FOLDER, T_GG, T_SMS, T_SG};
static const char *const sysname[4] = {"", "Game Gear", "Master System", "SG-1000"};

static void game_screen(void);

/* ------------------------------------------------------------------ utilitários */
static u8 slen(const char *s) { u8 n = 0; while (s[n]) n++; return n; }

static void strip_ext(char *s) {                /* tira ".gg", ".sms", ".sg" do fim */
    u8 n = slen(s), i;
    for (i = 1; i <= 4 && i < n; i++) if (s[n - i] == '.') { s[n - i] = 0; return; }
}

static char *clean(char *s) {                   /* corta as marcas " (USA)", " [!]"...; devolve o que foi cortado */
    u8 i;
    for (i = 1; s[i]; i++)
        if (s[i] == ' ' && (s[i + 1] == '(' || s[i + 1] == '[')) { s[i] = 0; return s + i + 1; }
    return s + i;
}

static void game_label(char *s) { strip_ext(s); clean(s); }     /* "Hook (USA).gg" -> "Hook" */

static char *num(u16 v, char *p) {              /* decimal sem zeros à esquerda; devolve o fim */
    char b[5];
    u8 n = 0;
    do { b[n++] = '0' + v % 10; v /= 10; } while (v);
    while (n) *p++ = b[--n];
    *p = 0;
    return p;
}

static char *cat(char *p, const char *s) { while (*s) *p++ = *s++; *p = 0; return p; }

static void center(u8 y, const char *s, u8 attr) {
    u8 n = slen(s);
    fill(0, y, 20, attr & A_BAR);
    txt(n < 20 ? (20 - n) >> 1 : 0, y, s, attr);
}

static u8 wait_key(u8 mask) {                   /* espera um dos botões de mask; devolve os apertados */
    u8 k;
    while (keys()) wait();
    key_acc = 0;
    while (!((k = keys_new()) & mask)) wait();
    return k;
}

static void message(u8 y, u8 id) { center(y, T(id), 0); }

/* ------------------------------------------------------------------ ajustes (FRAM pág. 1, 0xB800) */
static void cfg_load(void) {
    u8 i, x = 0xA5;
    if (demo) return;
    fs_fram(FRAM_P1, 0xB800, (u16)cfg, 8);
    for (i = 0; i < 7; i++) x ^= cfg[i];
    if (cfg[0] != 'G' || cfg[1] != 'M' || cfg[7] != x) return;
    if (cfg[3] < N_THEMES + 8) theme = cfg[3];  /* os do cartão são conferidos depois de montar */
    lang = cfg[4] < N_LANG ? cfg[4] : 0; intro = cfg[5] & 1; snd_on = !(cfg[6] & 1);
#ifdef FULL
    music_on = !(cfg[6] & 2);
#endif
}

static void cfg_save(void) {
    u8 i, x = 0xA5;
    cfg[0] = 'G'; cfg[1] = 'M'; cfg[2] = 1; cfg[3] = theme; cfg[4] = lang; cfg[5] = intro; cfg[6] = !snd_on;
#ifdef FULL
    if (!music_on) cfg[6] |= 2;
#endif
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

/* ------------------------------------------------------------------ lista com rolagem (recentes, coleções, cheats...)
   item(i) escreve o texto da linha em tmp e, à direita, em aux. Devolve o índice escolhido com 1, LIST_BACK com 2 ou
   LIST_START com START; *psel guarda a posição para quando a lista voltar. */
#define LIST_BACK 0xFFFF
#define LIST_START 0xFFFE
typedef void (*item_fn)(u16 i);

static void list_row(u16 i, u16 ltop, u16 sel, item_fn item) {
    u8 y = 2 + (u8)(i - ltop), a = i == sel ? A_BAR : 0, n;
    aux[0] = 0;
    item(i);
    n = slen(aux);
    fill(0, y, 20, a);
    txtn(1, y, tmp, n ? 18 - n : 19, a);
    if (n) txt(20 - n, y, aux, a | A_ACC);
}

static u16 list_pick(const char *title, u8 hint, u16 n, u16 *psel, item_fn item) {
    u16 sel = *psel, ltop, old, i;
    u8 k;
    cls();
    fill(0, 0, 20, A_BAR); center(0, title, A_BAR);
    fill(0, 17, 20, A_BAR); txt(0, 17, T(hint), A_BAR);
    if (!n) { center(8, T(S_NONE), A_DIM); wait_key(K_1 | K_2); return LIST_BACK; }
    if (sel >= n) sel = 0;
    ltop = sel >= ROWS ? sel - ROWS + 1 : 0;
    for (i = ltop; i < n && i < ltop + ROWS; i++) list_row(i, ltop, sel, item);
    for (;;) {
        wait();
        k = keys_new();
        if (k & (K_UP | K_DOWN | K_LEFT | K_RIGHT)) {
            old = sel;
            if (k & K_UP) sel = sel ? sel - 1 : n - 1;
            else if (k & K_DOWN) sel = sel + 1 < n ? sel + 1 : 0;
            else if (k & K_RIGHT) sel = sel + ROWS < n ? sel + ROWS : n - 1;
            else sel = sel >= ROWS ? sel - ROWS : 0;
            if (sel < ltop || sel >= ltop + ROWS) {
                ltop = sel < ltop ? sel : sel - ROWS + 1;
                for (i = 0; i < ROWS; i++) {
                    if (ltop + i < n) list_row(ltop + i, ltop, sel, item);
                    else fill(0, 2 + i, 20, 0);
                }
            } else if (old != sel) { list_row(old, ltop, sel, item); list_row(sel, ltop, sel, item); }
        }
        *psel = sel;
        if (k & K_1) return sel;
        if (k & K_2) return LIST_BACK;
        if (k & K_START) return LIST_START;
    }
}

static void not_found(void) { center(16, T(S_NOTFOUND), A_ACC); wait_key(K_1 | K_2); }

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
    if (ctype[r] != FT_DIR) game_label(tmp);    /* na lista, só o nome; o nome completo fica na linha 15 */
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

static void pic_tiles(u8 x0, u8 y0, u8 w, u8 h) {   /* imagem de w x h tiles (a partir do 320), na paleta 1 */
    u8 r, x;
    for (r = 0; r < h; r++) for (x = 0; x < w; x++) tile(x0 + x, y0 + r, 320 + r * w + x, A_BAR);
}
#define cover_tiles(x, y) pic_tiles(x, y, 7, 9)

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
#ifdef FULL
    fs_play_count();
    music_stop();
#endif
    IO_BAR = vdp_cell(1, by);
    IO_ERRAD = vdp_cell(6, by + 1);             /* "ERRO xx" entre a barra e a mensagem */
    beep_off();
    drv_call(DRV_LOAD);                         /* apaga a flash de jogo (este menu) e não volta */
}

static void item_cheat(u16 i) {
    const char *c = fs_cheat_name((u8)i);
    u8 n;
    for (n = 0; n < 20 && c[n]; n++) tmp[n] = c[n];
    tmp[n] = 0;
    if (fs_cheat_mask & ((u16)1 << i)) { aux[0] = '*'; aux[1] = 0; }
}

static void cheats_screen(void) {               /* liga/desliga os cheats do jogo escolhido (ficam lembrados na fita) */
    u16 sel = 0, r;
    u8 n = fs_cheats();
    for (;;) {
        r = list_pick(T(S_CHEATS), S_CHTHINT, n, &sel, item_cheat);
        if (r == LIST_BACK) return;
        if (r != LIST_START) fs_cheat_mask ^= (u16)1 << r;
    }
}

#ifdef FULL
static void photo_screen(void) {                /* tela de título e foto em jogo, grandes */
    u8 i = 0, k;
    for (;;) {
        cls();
        fill(0, 0, 20, A_BAR); center(0, T(i ? S_INGAME : S_TITLESCR), A_BAR);
        fill(0, 17, 20, A_BAR); txt(0, 17, T(S_PHOTOHINT), A_BAR);
        if (fs_shot(i)) pic_tiles(4, 2, 12, 10);
        else center(7, T(S_NONE), A_DIM);
        name_line(14, A_ACC);
        k = wait_key(K_LEFT | K_RIGHT | K_1 | K_2);
        if (k & (K_1 | K_2)) return;
        i ^= 1;
    }
}

static u8 cp_n;
static __at(0xC060) u8 cp_vg[8];
static __at(0xC068) u16 cp_seq[8];

static void item_copy(u16 i) {
    if (!i) { cat(cat(tmp, "+ "), T(S_NEWCOPY)); return; }
    num(cp_seq[i - 1], cat(tmp, T(S_COPY)));
}

static void copies_screen(void) {               /* guardar, restaurar e apagar cópias do save do jogo escolhido */
    u16 sel = 0, r;
    u8 e, m, k;
    for (;;) {
        cp_n = fs_copies(cp_vg, cp_seq);
        r = list_pick(T(S_COPIES), S_COPYHINT, cp_n + 1, &sel, item_copy);
        if (r == LIST_BACK) return;
        if (r == LIST_START && !sel) continue;
        if (!sel) {
            e = fs_copy_store(cp_n ? cp_seq[0] + 1 : 1);
            m = e == 0 ? S_COPIED : e == 1 ? S_NOSPACE : e == 2 ? S_NOSRM : S_STOREFAIL;
        } else {
            center(16, T(r == LIST_START ? S_ASKDEL : S_ASKRESTORE), A_ACC);
            k = wait_key(K_1 | K_2);
            if (k & K_2) continue;
            if (r == LIST_START) { e = fs_copy_delete(cp_vg[sel - 1]); m = e ? S_STOREFAIL : S_DELETED; sel = 0; }
            else { e = fs_copy_restore(cp_vg[sel - 1]); m = e == 0 ? S_RESTORED : e == 2 ? S_NOSRM : S_STOREFAIL; }
        }
        center(16, T(m), A_ACC);
        wait_key(K_1 | K_2);
    }
}
#endif

static void game_screen(void) {                 /* para o jogo escolhido com fs_pick / fs_pick_slot / fs_pick_entry */
    static __at(0xC090) char yr[6];
    static __at(0xC098) char genre[17];
    static __at(0xC0B0) char pub[25];
    u8 t = fs_game_type(), k, cover, w, y, r, nch, users = 0, ph = 0, cp = 0;
    const char *g = fs_game_name();
    char *p, *tags;
    for (k = 0; k < 80 && g[k]; k++) nm[k] = g[k];
    nm[k] = 0;
    strip_ext(nm);
    tags = clean(nm);                           /* nome em destaque; região e versão numa linha à parte */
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
#ifdef FULL
    ph = fs_has_shots();
    cp = fs_copies_ok();
#endif
    for (;;) {
        cls();
        cover = fs_cover();
        fill(0, 0, 20, A_BAR); txt(1, 0, sysname[t], A_BAR);
        if (cover) cover_tiles(13, 2);
        w = cover ? 12 : 20;
        for (y = 0, k = 0; y < 4 && k < nmlen; y++, k += w) txtn(0, 2 + y, nm + k, w, A_ACC);
        txtn(0, 2 + y, tags, w, A_DIM);
        p = tmp;                                /* "1991  256 KB" */
        if (yr[0]) { for (k = 0; yr[k]; k++) *p++ = yr[k]; *p++ = ' '; *p++ = ' '; }
        p = num((u16)(fs_game_size() >> 10), p); *p++ = ' '; *p++ = 'K'; *p++ = 'B'; *p = 0;
        txtn(0, 7, tmp, w, 0);
        txtn(0, 8, genre, w, A_DIM);
        txtn(0, 9, pub, w, A_DIM);
        if (users == 1) txtn(0, 10, T(S_PLAYER1), w, A_DIM);
        else if (users > 1) { cat(num(users, tmp), T(S_PLAYERS)); txtn(0, 10, tmp, w, A_DIM); }
        if (nch) txt(0, 13, T(S_CHTDOWN), fs_cheat_mask ? A_ACC : A_DIM);
        if (ph) txt(0, 14, T(S_PHOTOS), A_DIM);
        if (cp) txt(0, 15, T(S_COPYDOWN), A_DIM);
        fill(0, 17, 20, A_BAR); txt(0, 17, T(S_GAMEHINT), A_BAR);
        r = fs_fav_is();
        for (;;) {
            txtn(0, 12, r == 2 ? T(S_FAVFULL) : r ? T(S_ISFAV) : (demo ? "" : T(S_FAVHINT)), 20, r ? A_ACC : A_DIM);
            k = wait_key(K_1 | K_2 | K_START | K_DOWN | K_LEFT | K_RIGHT);
            if (k & (K_1 | K_2)) break;
            if (((k & K_DOWN) && nch) || ((k & K_RIGHT) && ph) || ((k & K_LEFT) && cp)) break;
            if ((k & K_START) && !demo) r = fs_fav_toggle();
        }
        if (k & K_1) { launch(); return; }
        if (k & K_2) return;
        if (k & K_DOWN) { cheats_screen(); fs_cheat_store(); }
#ifdef FULL
        else if (k & K_RIGHT) photo_screen();
        else copies_screen();
#endif
    }
}

/* ------------------------------------------------------------------ recentes, favoritos, mais jogados, coleções */
static __at(0xC048) u8 lst[24];                 /* atalhos válidos (até 22) ou mais jogados (até 24) da lista aberta */

static void item_slot(u16 i) { fs_slot_name(lst[i], tmp, 60); game_label(tmp); }

static void slots_screen(u8 base, u8 count, u8 title) {     /* recentes (0, 8) ou favoritos (8, 22) */
    u16 sel = 0, r;
    u8 i, n;
    for (;;) {
        for (i = n = 0; i < count; i++) if (fs_slot_name(base + i, tmp, 1)) lst[n++] = base + i;
        r = list_pick(T(title), S_LISTHINT, n, &sel, item_slot);
        if (r == LIST_BACK) return;
        if (r == LIST_START) continue;
        if (fs_pick_slot(lst[r])) not_found(); else game_screen();
    }
}

#ifdef FULL
static u16 cl_first;
static __at(0xC078) char cl_name[24];

static void item_top(u16 i) { num(fs_top_name(lst[i], tmp, 60), aux); game_label(tmp); }
static void item_entry(u16 i) { fs_entry_name(cl_first + i, tmp, 60); game_label(tmp); }
static void item_coll(u16 i) {
    const u8 *c;
    u8 n;
    if (!i) { cat(tmp, T(S_MOSTPLAYED)); return; }
    c = fs_coll(i - 1);
    for (n = 0; n < 21 && c[n]; n++) tmp[n] = c[n];
    tmp[n] = 0;
    num(CL_COUNT(c), aux);
}

static void colls_screen(void) {                /* "Mais jogados" e as coleções do cartão (gênero, ano, empresa) */
    u16 sel = 0, gsel, r, nc = fs_colls(), cnt;
    const u8 *c;
    u8 i;
    for (;;) {
        r = list_pick(T(S_COLL), S_LISTHINT, nc + 1, &sel, item_coll);
        if (r == LIST_BACK) return;
        if (r == LIST_START) continue;
        gsel = 0;
        if (!r) {
            for (;;) {
                cnt = fs_top(lst);
                r = list_pick(T(S_MOSTPLAYED), S_LISTHINT, cnt, &gsel, item_top);
                if (r == LIST_BACK) break;
                if (r == LIST_START) continue;
                if (fs_pick_top(lst[r])) not_found(); else game_screen();
            }
            continue;
        }
        c = fs_coll(r - 1);
        for (i = 0; i < 21 && c[i]; i++) cl_name[i] = c[i];
        cl_name[i] = 0;
        cl_first = CL_FIRST(c); cnt = CL_COUNT(c);
        for (;;) {
            r = list_pick(cl_name, S_LISTHINT, cnt, &gsel, item_entry);
            if (r == LIST_BACK) break;
            if (r == LIST_START) continue;
            if (fs_pick_entry(cl_first + r)) not_found(); else game_screen();
        }
    }
}
#endif

/* ------------------------------------------------------------------ menu rápido */
#ifdef FULL
#define M_ROWS 12
static const u8 menu_ids[M_ROWS] = {S_THEME, S_LANG, S_INTRO, S_RECENT, S_FAV, S_COLL, S_RANDOM, S_STORE, S_CARD,
                                    S_SOUND, S_MUSIC, S_ABOUT};
#else
#define M_ROWS 9                                /* como sistema: no lugar da abertura, o jogo já gravado */
static const u8 menu_ids[M_ROWS] = {S_THEME, S_LANG, S_RESUME, S_RECENT, S_FAV, S_STORE, S_CARD, S_SOUND, S_ABOUT};
#endif
#define M_MSG 15                                /* linha das mensagens do menu */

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
    u8 y = 2 + r, id = menu_ids[r], attr = r == sel ? A_BAR : 0, n;
    const char *v = 0;
    char *p;
    fill(0, y, 20, attr);
    txt(1, y, T(id), attr);
    if (id == S_THEME) v = theme_name();
    else if (id == S_LANG) v = T(S_LANGNAME);
    else if (id == S_INTRO) v = T(intro ? S_YES : S_NO);
    else if (id == S_SOUND) v = T(snd_on ? S_YES : S_NO);
#ifdef FULL
    else if (id == S_MUSIC) v = T(music_on ? S_YES : S_NO);
#endif
    else if (id == S_CARD && !demo) {
        p = cat(tmp, "FAT32 ");
        p = num(fs_info(1) >> 1, p); *p++ = 'K'; *p = 0;
        v = tmp;
    }
    if (v) { n = slen(v); txt(19 - n, y, v, attr | (r == sel ? 0 : A_DIM)); }
}

static void menu_draw(u8 sel) {
    u8 r;
    cls();
    fill(0, 0, 20, A_BAR); center(0, T(S_MENU), A_BAR);
    fill(0, 17, 20, A_BAR); txt(0, 17, T(S_MHINT), A_BAR);
    for (r = 0; r < M_ROWS; r++) menu_row(r, sel);
}

static void quick_menu(void) {
    u8 sel = 0, k, r, dirty = 0, id, ok;
    menu_draw(sel);
    while (keys()) wait();
    for (;;) {
        wait();
        k = keys_new();
        if (k & (K_UP | K_DOWN)) {
            r = sel;
            sel = (k & K_UP) ? (sel ? sel - 1 : M_ROWS - 1) : (sel < M_ROWS - 1 ? sel + 1 : 0);
            menu_row(r, sel); menu_row(sel, sel);
            fill(0, M_MSG, 20, 0);
        }
        if (k & (K_2 | K_START)) break;
        if (!(k & (K_LEFT | K_RIGHT | K_1))) continue;
        id = menu_ids[sel]; ok = k & K_1;
        if (id == S_THEME) {
            r = N_THEMES + n_custom;
            theme = (k & K_LEFT) ? (theme ? theme - 1 : r - 1) : (theme + 1 < r ? theme + 1 : 0);
            pal_set(theme_pal()); dirty = 1;
        } else if (id == S_LANG) {
            lang = (k & K_LEFT) ? (lang ? lang - 1 : N_LANG - 1) : (lang + 1 < N_LANG ? lang + 1 : 0);
            dirty = 1; menu_draw(sel);
        } else if (id == S_INTRO) { intro ^= 1; dirty = 1; }
        else if (id == S_SOUND) { snd_on ^= 1; dirty = 1; }
#ifdef FULL
        else if (id == S_MUSIC) { music_on ^= 1; dirty = 1; if (music_on) music_start(); else music_stop(); }
#endif
        else if (!ok) continue;
        else if (id == S_RESUME) { beep_off(); fs_resume(); center(M_MSG, T(S_NOGAME), A_ACC); }
        else if (id == S_RECENT) { slots_screen(0, 8, S_RECENT); menu_draw(sel); }
        else if (id == S_FAV) { slots_screen(8, FS_SLOTS - 8, S_FAV); menu_draw(sel); }
        else if (id == S_STORE) {
            center(M_MSG, T(S_SAVING), A_DIM);
            r = fs_save_backup();
            center(M_MSG, T(r == 0 ? S_STORED : r == 3 ? S_STOREFAIL : S_NOSAVE), A_ACC);
        } else if (id == S_ABOUT) { about(); menu_draw(sel); }
#ifdef FULL
        else if (id == S_COLL) { colls_screen(); menu_draw(sel); }
        else if (id == S_RANDOM) {
            if (fs_random()) center(M_MSG, T(S_NONE), A_ACC);
            else { game_screen(); menu_draw(sel); }
        }
#endif
        menu_row(sel, sel);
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
#ifdef FULL
    fs_play_init();
#endif
    cfg_load();
#ifdef FULL
    if (intro) intro_play();                    /* a abertura só existe na versão que roda como jogo */
    *(volatile u8 *)0xFFFF = 7; IO_BANK = 7;    /* textos, fonte, logotipo e música ficam na página 7 do ROM (slot 2) */
#endif
    vdp_init();
    pal_set(splash_pal);
    vdp_on();
#ifdef FULL
    music_start();
#endif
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

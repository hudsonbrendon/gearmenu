/* Gear Menu - telas extras: fotos, cópias de save, coleções, busca e descrição. Só na versão que roda como jogo, e
   compiladas na página 7 do ROM (BANK7 no Makefile), que fica no slot 2 depois da abertura. */
#include "menu.h"
#ifdef FULL

void photo_screen(void) {                /* tela de título e foto em jogo, grandes */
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

void copies_screen(void) {               /* guardar, restaurar e apagar cópias do save do jogo escolhido */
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

void colls_screen(void) {                /* "Mais jogados" e as coleções do cartão (gênero, ano, empresa) */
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


/* ------------------------------------------------------------------ busca por nome
   Teclado na tela; procura o texto em qualquer parte do nome (sem a região) de todos os jogos do cartão (colls.gmc).
   Os resultados usam o cache de linhas do navegador, que é relido quando a lista volta. */
static const char kb[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 -&.";
#define KB_N 40
#define KB_W 10
#define Q_MAX 12
#define RES_MAX (sizeof cache / 2)
static char q[Q_MAX + 1];
static u8 qn;
static u16 nres;
#define res ((u16 *)cache)

static u8 upc(u8 c) { return (c >= 'a' && c <= 'z') ? c - 32 : c; }

static u8 match(const char *s) {                /* q aparece em s (sem diferenciar maiúsculas)? */
    u8 i, j;
    for (i = 0; s[i]; i++) {
        for (j = 0; j < qn && s[i + j] && upc(s[i + j]) == (u8)q[j]; j++) ;
        if (j == qn) return 1;
    }
    return 0;
}

static void item_res(u16 i) { fs_entry_name(res[i], tmp, 60); game_label(tmp); }

static void kb_key(u8 i, u8 sel) {
    char c[2];
    c[0] = kb[i]; c[1] = 0;
    txt(1 + (i % KB_W) * 2, 6 + (i / KB_W) * 2, c, i == sel ? A_BAR | A_ACC : 0);
}

static void kb_query(void) {
    fill(0, 3, 20, 0);
    txt(1, 3, ">", A_DIM); txt(3, 3, q, A_ACC); txt(3 + qn, 3, "_", A_DIM);
}

void search_screen(void) {
    u8 sel = 0, k, i, old;
    u16 e, n, r, psel;
    for (;;) {
        cls();
        fill(0, 0, 20, A_BAR); center(0, T(S_SEARCH), A_BAR);
        fill(0, 17, 20, A_BAR); txt(0, 17, T(S_KBHINT), A_BAR);
        for (i = 0; i < KB_N; i++) kb_key(i, sel);
        kb_query();
        for (;;) {
            wait();
            k = keys_new();
            if (k & (K_UP | K_DOWN | K_LEFT | K_RIGHT)) {
                old = sel;
                if (k & K_LEFT) sel = sel % KB_W ? sel - 1 : sel + KB_W - 1;
                else if (k & K_RIGHT) sel = sel % KB_W == KB_W - 1 ? sel - KB_W + 1 : sel + 1;
                else if (k & K_UP) sel = sel >= KB_W ? sel - KB_W : sel + KB_N - KB_W;
                else sel = sel + KB_W < KB_N ? sel + KB_W : sel % KB_W;
                kb_key(old, sel); kb_key(sel, sel);
            } else if (k & K_1) {
                if (qn < Q_MAX) { q[qn++] = kb[sel]; q[qn] = 0; kb_query(); }
            } else if (k & K_2) {
                if (!qn) return;
                q[--qn] = 0; kb_query();
            } else if ((k & K_START) && qn) break;
        }
        center(14, T(S_READING), A_DIM);
        n = fs_all_games(); nres = 0;
        for (e = 0; e < n && nres < RES_MAX; e++) {
            fs_entry_name(e, tmp, 60); game_label(tmp);
            if (match(tmp)) res[nres++] = e;
        }
        if (!nres) { center(14, T(S_NOMATCH), A_ACC); wait_key(K_1 | K_2); continue; }
        psel = 0;
        for (;;) {
            r = list_pick(q, S_LISTHINT, nres, &psel, item_res);
            if (r == LIST_BACK) break;
            if (r == LIST_START) continue;
            if (fs_pick_entry(res[r])) not_found(); else game_screen();
        }
    }
}

/* ------------------------------------------------------------------ descrição do jogo escolhido */
#define D_ROWS 15
void desc_screen(void) {
    u16 n = fs_desc(), top = 0, i, old = 0xFFFF;
    u8 k;
    cls();
    fill(0, 0, 20, A_BAR); center(0, T(S_DESC), A_BAR);
    fill(0, 17, 20, A_BAR); txt(0, 17, T(S_DESCHINT), A_BAR);
    if (!n) { center(8, T(S_NONE), A_DIM); wait_key(K_1 | K_2); return; }
    for (;;) {
        if (top != old) {
            for (i = 0; i < D_ROWS; i++) txtn(0, 2 + i, top + i < n ? fs_desc_line(top + i) : "", 20, 0);
            old = top;
        }
        wait();
        k = keys_new();
        if (k & (K_1 | K_2)) return;
        if ((k & K_DOWN) && top + D_ROWS < n) top++;
        else if ((k & K_UP) && top) top--;
        else if (k & K_RIGHT) top = top + 2 * D_ROWS <= n ? top + D_ROWS : (n > D_ROWS ? n - D_ROWS : 0);
        else if (k & K_LEFT) top = top > D_ROWS ? top - D_ROWS : 0;
    }
}
#endif

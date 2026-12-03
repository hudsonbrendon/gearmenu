/* Gear Menu - vídeo (VDP modo 4, janela 160x144 do Game Gear) e controles. */
#include "vdp.h"

extern const u8 font_bin[];
extern const u8 gfx_tiles[];
extern const u16 gfx_len;
extern const u8 logo_tiles[], logo_map[];
extern const u16 logo_len;
extern const u8 logo_w, logo_h;

volatile u8 frame;
volatile u8 key_acc;                            /* botões vistos pela interrupção desde a última leitura */
volatile u8 snd;                                /* quadros que faltam para o bipe calar (a interrupção conta) */
u8 snd_on = 1;
static u8 last_keys, rep;

static const u8 regs[] = {0x06, 0xA0, 0xFF, 0xFF, 0xFF, 0xFF, 0xFB, 0x00, 0x00, 0x00, 0xFF};

void vdp_seek(u16 cmd) __naked {
    (void)cmd;
    __asm
        di
        ld a, l
        out (0xbf), a
        ld a, h
        out (0xbf), a
        ei
        ret
    __endasm;
}

/* O VDP real só aceita uma escrita de dados a cada ~28 ciclos enquanto desenha a tela; duas seguidas mais
   rápidas que isso se atropelam (no emulador passa, no console vira lixo). Toda célula do mapa passa por aqui. */
void vdp_w2(u16 w) __naked {
    (void)w;
    __asm
        ld a, l
        out (0xbe), a
        push af
        pop af
        ld a, h
        out (0xbe), a
        ret
    __endasm;
}

static void reg(u8 r, u8 v) { vdp_seek(0x8000 | ((u16)r << 8) | v); }

void vdp_on(void) { reg(1, 0xE0); }
void vdp_off(void) { reg(1, 0xA0); }

void vdp_init(void) {
    u16 i; u8 v, r, g;
    const u8 *p;
    for (r = 0; r < sizeof regs; r++) reg(r, regs[r]);
    vdp_seek(0x4000);                           /* fonte: 96 letras x 3 cores (planos 0, 1 e 0+1) */
    for (v = 0; v < 3; v++) {
        p = font_bin;
        for (i = 0; i < 768; i++) {
            g = *p++;
            VDP_DATA = (v != 1) ? g : 0;
            VDP_DATA = (v != 0) ? g : 0;
            VDP_DATA = 0; VDP_DATA = 0;
        }
    }
    p = gfx_tiles;
    for (i = gfx_len; i; i--) VDP_DATA = *p++;
    vdp_seek(0x7800);                           /* mapa de tiles e sprites: tudo vazio */
    for (i = 0; i < 0x700; i++) VDP_DATA = 0;
    vdp_seek(0x7F00); VDP_DATA = 0xD0;
    PSG_PORT = 0x9F; PSG_PORT = 0xBF; PSG_PORT = 0xDF; PSG_PORT = 0xFF;     /* os 4 canais calados */
    __asm__("ei");
}

u16 vdp_cell(u8 x, u8 y) { return 0x7800 + (((u16)(y + 3) << 6) | ((u16)(x + 6) << 1)); }

#ifdef FULL
static const u16 *cur_pal;                      /* paleta do tema na tela, para as transições */
static u8 faded;                                /* 1 = cls() escureceu a tela; o próximo wait() a acende */
#endif

void pal_set(const u16 *pal) {
    u8 i, j;
#ifdef FULL
    cur_pal = pal; faded = 0;
#endif
    for (j = 0; j < 2; j++) {
        vdp_seek(0xC000 + j * 32);
        for (i = 0; i < 8; i++) vdp_w2(pal[i]);
        pal += 8;
    }
}

void fill(u8 x, u8 y, u8 n, u8 attr) {
    u16 w = (attr & A_BAR) ? 0x0800 : 0;
    vdp_seek(vdp_cell(x, y));
    while (n--) vdp_w2(w);
}

#ifdef FULL
static u16 dim(u16 c, u8 l) {                   /* cor com brilho l/4, canal a canal */
    return ((c & 15) * l >> 2) | (((c >> 4 & 15) * l >> 2) << 4) | (((c >> 8 & 15) * l >> 2) << 8);
}

static void pal_level(u8 l) {                   /* só as 8 cores da tela e as 4 das barras: as 4-15 da paleta 1 são da capa */
    u8 i;
    __asm__("halt");
    vdp_seek(0xC000); for (i = 0; i < 8; i++) vdp_w2(dim(cur_pal[i], l));
    vdp_seek(0xC020); for (i = 8; i < 12; i++) vdp_w2(dim(cur_pal[i], l));
}
#endif

void cls(void) {
    u8 y;
#ifdef FULL
    if (cur_pal && !faded) { for (y = 3; y != 0xFF; y--) pal_level(y); faded = 1; }   /* apaga em 4 quadros */
#endif
    for (y = 0; y < 18; y++) fill(0, y, 20, 0);
}

static void put(u8 c, u8 attr) {
    u16 t;
    if (c < 32 || c > 127) c = '?';
    t = (u16)(attr & 3) * 96 + (c - 32);
    vdp_w2((attr & A_BAR) ? t | 0x0800 : t);
}

void txt(u8 x, u8 y, const char *s, u8 attr) {
    vdp_seek(vdp_cell(x, y));
    while (*s) put(*s++, attr);
}

void txtn(u8 x, u8 y, const char *s, u8 n, u8 attr) {
    vdp_seek(vdp_cell(x, y));
    while (n--) put(*s ? *s++ : ' ', attr);
}

void tile(u8 x, u8 y, u16 t, u8 attr) {
    vdp_seek(vdp_cell(x, y));
    vdp_w2((attr & A_BAR) ? t | 0x0800 : t);
}

void logo_draw(u8 y) {
    const u8 *p = logo_tiles;
    u16 i;
    u8 r, c, v;
    vdp_seek(0x4000 + T_BIG * 32);              /* 2 planos guardados; os outros 2 ficam zerados */
    for (i = logo_len >> 1; i; i--) { vdp_w2(p[0] | ((u16)p[1] << 8)); vdp_w2(0); p += 2; }
    p = logo_map;
    for (r = 0; r < logo_h; r++) {
        vdp_seek(vdp_cell((20 - logo_w) >> 1, y + r));
        for (c = logo_w; c; c--) { v = *p++; vdp_w2(v ? T_BIG - 1 + v : 0); }
    }
}

void wait(void) {
    __asm__("halt");
#ifdef FULL
    u8 l;
    if (faded) { faded = 0; for (l = 1; l <= 4; l++) pal_level(l); }               /* e acende no próximo wait() */
#endif
}
void waitn(u8 n) { while (n--) wait(); }

u8 keys(void) {
    u8 k = ~PAD_PORT & 0x3F;
    if (!(START_PORT & 0x80)) k |= K_START;
    return k;
}

void beep_off(void) { snd = 0; PSG_PORT = 0x9F; }

#ifdef FULL
/* ------------------------------------------------------------------ música de fundo (canais 1 e 2; partitura em music.c) */
extern const u16 music_period[];
extern const u8 music_score[];
#define MU_STEP 9                               /* quadros por colcheia */
u8 music_on = 1;
static volatile u8 mu_run;
static const u8 *mu_p;
static u8 mu_t, mu_v1, mu_v2;

static void tone(u8 ch, u8 note) {              /* ch = 0xA0 (canal 1) ou 0xC0 (canal 2) */
    u16 p = music_period[note - 45];
    PSG_PORT = ch | (p & 15); PSG_PORT = p >> 4;
}

void music_tick(void) {                         /* chamada pela interrupção de quadro */
    u8 n;
    if (!mu_run) return;
    if (!--mu_t) {
        mu_t = MU_STEP;
        if (*mu_p == 0xFF) mu_p = music_score;
        if ((n = *mu_p++)) { tone(0xA0, n); mu_v1 = 3; }
        if ((n = *mu_p++)) { tone(0xC0, n); mu_v2 = 5; }
    } else {                                    /* nota que se apaga aos poucos */
        if (mu_v1 < 11) mu_v1++;
        if (!(mu_t & 1) && mu_v2 < 12) mu_v2++;
    }
    PSG_PORT = 0xB0 | mu_v1; PSG_PORT = 0xD0 | mu_v2;
}

void music_start(void) {
    if (!music_on || mu_run) return;
    mu_p = music_score; mu_t = 1; mu_v1 = mu_v2 = 15;
    mu_run = 1;
}

void music_stop(void) { mu_run = 0; PSG_PORT = 0xBF; PSG_PORT = 0xDF; }
#endif

static void beep(u8 k) {                        /* agudo curto ao mover, mais agudo ao confirmar, grave ao voltar */
    u8 p;
    if (!snd_on) return;
    p = (k & (K_1 | K_START)) ? 0x38 : (k & K_2) ? 0x90 : 0x58;
    __critical {                                /* a música escreve no PSG na interrupção: o par (registro, dado) não pode ser partido */
        PSG_PORT = 0x80 | (p & 15); PSG_PORT = p >> 4; PSG_PORT = 0x94;
    }
    snd = (k & (K_1 | K_2 | K_START)) ? 4 : 2;
}

u8 keys_new(void) {
    u8 k = keys() | key_acc, n;
    key_acc = 0;
    n = k & ~last_keys;
    if (k != last_keys) rep = 0;
    else if (k & (K_UP | K_DOWN | K_LEFT | K_RIGHT)) {
        if (++rep == 18) { n = k; rep = 14; }      /* repete a cada 4 quadros depois de 0,3 s */
    }
    last_keys = k;
    if (n) beep(n);
    return n;
}

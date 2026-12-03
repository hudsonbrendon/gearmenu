#ifndef FS_H
#define FS_H
#include "hw.h"

#define FS_MAX 512              /* entradas por pasta */
#define FS_DEPTH 6
#define FS_FRAGS 48             /* fragmentos aceitos num jogo */
#define FS_SAVEFRAGS 8

#define FT_DIR 0
#define FT_GG 1
#define FT_SMS 2
#define FT_SG 3
#define FT_NONE 7

#define FE_NOCARD 1
#define FE_READ 2
#define FE_FORMAT 3
#define FE_BIG 4
#define FE_FRAG 5

extern u16 fs_n;                /* entradas da pasta atual (pastas primeiro, depois jogos, em ordem) */
extern u8 fs_depth;
extern u8 demo;                 /* 1 = sem a fita (emulador comum): árvore de demonstração */

u8 fs_mount(void);
void fs_list(void);
u8 fs_type(u16 i);
u8 fs_initial(u16 i);           /* 1ª letra do item (maiúscula) */
void fs_name(u16 i, char *out, u8 max);
u32 fs_size(u16 i);
const char *fs_title(void);
void fs_enter(u16 i);
void fs_up(void);
u8 fs_pick(u16 i);              /* escolhe o item i da pasta atual como "o jogo" */
u8 fs_pick_slot(u8 slot);       /* idem, a partir de um atalho (recente/favorito); 0 = achou */
u8 fs_game_type(void);
u32 fs_game_size(void);
const char *fs_game_name(void);
u8 fs_prepare(void);            /* monta extensões e parâmetros da carga do jogo escolhido; 0 = ok */
u8 fs_cover(void);              /* capa do jogo escolhido para a VRAM (tiles 320.., cores 4-15 da paleta 1); 1 = há */
u8 fs_has_covers(void);
u8 fs_info_load(void);          /* registro de informações do jogo escolhido em SECBUF; 1 = há */
#define INFO_YEAR (*(u16 *)SECBUF)
#define INFO_USERS (SECBUF[2])
#define INFO_GENRE ((const char *)SECBUF + 3)
#define INFO_DEV ((const char *)SECBUF + 19)
#define INFO_PUB ((const char *)SECBUF + 43)
#define INFO_REGION ((const char *)SECBUF + 67)
u8 fs_cheats(void);             /* nº de cheats do jogo escolhido (registro fica em SECBUF até a próxima leitura) */
const char *fs_cheat_name(u8 i);
extern u16 fs_cheat_mask;       /* cheats ligados do jogo escolhido (bit i = cheat i, até 16) */
void fs_cheat_init(void);
void fs_cheat_recall(void);     /* traz a máscara lembrada para o jogo escolhido */
void fs_cheat_store(void);      /* guarda a máscara do jogo escolhido na fita */
u8 fs_themes(void);             /* nº de temas do usuário no cartão (0-8) */
u8 fs_theme_load(u8 i, u8 *out);    /* 44 bytes: nome (12) + 16 cores; 1 = ok */
void fs_lists_init(void);
#define FS_SLOTS 30             /* atalhos: 0-7 recentes, 8-29 favoritos */
u8 fs_slot_name(u8 slot, char *out, u8 max);    /* 0 = vazio */
void fs_recent_push(void);
u8 fs_fav_is(void);
u8 fs_fav_toggle(void);
u8 fs_save_backup(void);        /* FRAM -> SAVE/<jogo anterior>.srm (só os setores que mudaram); 0 = em dia */
void fs_fram(u8 page, u16 src, u16 dst, u16 len);
void fs_record_init(void);
u8 fs_resume(void);             /* dispara o jogo já gravado na flash; volta só se não houver */
u8 fs_info(u8 what);            /* 0: cartão SDHC?  1: setores por cluster */
#ifdef FULL
void fs_play_init(void);
void fs_play_count(void);       /* mais uma partida do jogo escolhido (mais jogados) */
u8 fs_top(u8 *idx);             /* registros dos mais jogados, em ordem; devolve quantos */
u16 fs_top_name(u8 rec, char *out, u8 max);     /* nome e nº de partidas */
u8 fs_pick_top(u8 rec);
u8 fs_has_shots(void);
u8 fs_shot(u8 i);               /* foto i (0 título, 1 em jogo) do jogo escolhido para a VRAM; 1 = há */
u16 fs_colls(void);             /* nº de coleções do cartão */
const u8 *fs_coll(u16 i);       /* registro da coleção i: nome (22), tipo, -, nº de jogos (u16), 1º registro (u16) */
#define CL_COUNT(c) (*(const u16 *)((c) + 24))
#define CL_FIRST(c) (*(const u16 *)((c) + 26))
void fs_entry_name(u16 e, char *out, u8 max);
u8 fs_pick_entry(u16 e);
u8 fs_random(void);
u16 fs_all_games(void);         /* nº de jogos no colls.gmc (lista de todos) */
u16 fs_desc(void);              /* nº de linhas da descrição do jogo escolhido (0 = não há) */
const char *fs_desc_line(u16 i);    /* linha i (20 letras, sem 0 no fim) */
u16 fs_play_get(void);          /* partidas do jogo escolhido */
u8 fs_copies_ok(void);
u8 fs_copies(u8 *vg, u16 *seq); /* cópias de save do jogo escolhido (vagas e números), mais nova primeiro */
u8 fs_copy_store(u16 seq);      /* 0 ok, 1 sem vaga, 2 sem .srm, 3 erro */
u8 fs_copy_restore(u8 v);
u8 fs_copy_delete(u8 v);
#endif

#endif

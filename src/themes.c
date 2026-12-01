/* Gear Menu - temas. Cada tema: 8 cores da tela (fundo, texto, apagado, destaque, 4 dos ícones)
   e 8 das barras/seleção, no formato do Game Gear (0x0BGR, 4 bits por canal). */
#include "ui.h"

#define C(r, g, b) (((b) << 8) | ((g) << 4) | (r))
#define ICONS C(15, 12, 2), C(10, 6, 0), C(3, 10, 15), C(15, 3, 3)

const char *const theme_names[N_THEMES] = {"Gear", "SEGA", "Noite", "Game Gear", "Master", "Fosforo", "Claro", "Por do Sol"};

const u16 themes[N_THEMES][16] = {
    /* Gear: azul-marinho com ciano */
    {C(0, 1, 3), C(15, 15, 15), C(7, 9, 12), C(15, 12, 2), ICONS,
     C(2, 11, 15), C(0, 1, 3), C(0, 5, 9), C(15, 15, 15), ICONS},
    /* SEGA: azul e branco */
    {C(0, 4, 10), C(15, 15, 15), C(9, 12, 15), C(15, 13, 3), ICONS,
     C(15, 15, 15), C(0, 4, 10), C(6, 9, 13), C(15, 3, 3), ICONS},
    /* Noite */
    {C(0, 0, 0), C(12, 12, 12), C(6, 6, 6), C(0, 15, 15), ICONS,
     C(2, 2, 7), C(15, 15, 15), C(9, 9, 12), C(0, 15, 15), ICONS},
    /* Game Gear: grafite com as três cores do logotipo */
    {C(1, 1, 1), C(14, 14, 14), C(8, 8, 8), C(15, 3, 3), ICONS,
     C(12, 0, 0), C(15, 15, 15), C(15, 10, 10), C(15, 15, 0), ICONS},
    /* Master: preto e vermelho */
    {C(0, 0, 0), C(15, 15, 15), C(9, 9, 9), C(15, 0, 0), ICONS,
     C(15, 0, 0), C(0, 0, 0), C(6, 0, 0), C(15, 15, 15), ICONS},
    /* Fosforo: monitor verde */
    {C(0, 1, 0), C(3, 12, 3), C(1, 5, 1), C(10, 15, 8), C(8, 15, 6), C(1, 6, 1), C(5, 14, 5), C(12, 15, 10),
     C(3, 12, 3), C(0, 1, 0), C(1, 5, 1), C(12, 15, 12), C(0, 3, 0), C(1, 6, 1), C(0, 4, 0), C(0, 2, 0)},
    /* Claro */
    {C(14, 14, 13), C(2, 2, 2), C(8, 8, 8), C(11, 0, 0), ICONS,
     C(2, 3, 5), C(15, 15, 15), C(10, 11, 12), C(15, 13, 3), ICONS},
    /* Por do Sol */
    {C(3, 1, 5), C(15, 13, 10), C(10, 6, 9), C(15, 8, 2), ICONS,
     C(15, 8, 2), C(3, 1, 5), C(9, 4, 3), C(15, 15, 15), ICONS},
};

const u16 splash_pal[16] = {C(15, 15, 15), C(0, 6, 10), C(8, 11, 13), C(0, 6, 10), ICONS,
                            C(15, 15, 15), C(0, 6, 10), C(8, 11, 13), C(0, 6, 10), ICONS};

/* textos: [idioma][id] */
const char *const S[2][N_STR] = {
    {"1:ABRIR 2:VOLTA ST:+", "1:ABRIR        ST:+", "PASTA VAZIA", "LENDO...", "SEM CARTAO SD", "ERRO DE LEITURA",
     "USE FAT32", "1: tentar de novo", "1:JOGAR     2:VOLTAR", "CARREGANDO", "Guardando o save...", "Nao desligue",
     "MAIOR QUE 1 MB", "MUITO FRAGMENTADO", "MODO DEMONSTRACAO", "Sem a fita: nada foi", "gravado.", "2:VOLTAR",
     "Tema", "Idioma", "Abertura", "Recentes", "Favoritos", "Guardar save", "Cartao", "Sobre", "Som",
     "Sim", "Nao", "Portugues", "MENU", "Save guardado", "Sem save a guardar", "Firmware livre para",
     "Flash Gear / EDGG", "por Hudson Brendon", "<>:MUDA 1:OK 2:SAI", "Falha ao guardar", "pasta",
     "DEMO", "NAO ESTA NO CARTAO", "(vazio)", "* Favorito", "Favoritos: cheio", "1:JOGA 2:VOLTA ST:*",
     "1:ABRIR     2:VOLTAR", "ST: favorito", "CHEATS", "1:LIGA      2:VOLTAR", "Baixo:cheats", "Jogo na flash", "Flash sem jogo", "1 jogador", " jogadores", "Carregando o jogo..."},
    {"1:OPEN  2:BACK  ST:+", "1:OPEN         ST:+", "EMPTY FOLDER", "READING...", "NO SD CARD", "READ ERROR",
     "USE FAT32", "1: try again", "1:PLAY       2:BACK", "LOADING", "Storing the save...", "Do not power off",
     "LARGER THAN 1 MB", "TOO FRAGMENTED", "DEMO MODE", "No cartridge: nothing", "was written.", "2:BACK",
     "Theme", "Language", "Intro", "Recent", "Favourites", "Store save", "Card", "About", "Sound",
     "Yes", "No", "English", "MENU", "Save stored", "No save to store", "Free firmware for",
     "Flash Gear / EDGG", "by Hudson Brendon", "<>:SET 1:OK 2:EXIT", "Could not store", "folder",
     "DEMO", "NOT ON THE CARD", "(empty)", "* Favourite", "Favourites: full", "1:PLAY 2:BACK ST:*",
     "1:OPEN       2:BACK", "ST: favourite", "CHEATS", "1:TOGGLE     2:BACK", "Down: cheats", "Game in flash", "No game in flash", "1 player", " players", "Loading the game..."},
};

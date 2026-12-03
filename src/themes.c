/* Gear Menu - temas. Cada tema: 8 cores da tela (fundo, texto, apagado, destaque, 4 dos ícones)
   e 8 das barras/seleção, no formato do Game Gear (0x0BGR, 4 bits por canal). */
#include "ui.h"

/* sem os (u16), o SDCC dobra C(15, 8, 0) como char com sinal (0x8F vira 0xFF8F, e o azul liga sozinho) */
#define C(r, g, b) (((u16)(b) << 8) | ((u16)(g) << 4) | (u16)(r))
#define ICONS C(15, 12, 2), C(10, 6, 0), C(3, 10, 15), C(15, 3, 3)

const char *const theme_names[N_THEMES] = {"Gear", "SEGA", "Noite", "Game Gear", "Master", "Fosforo", "Claro", "Por do Sol",
                                           "Oceano", "Vinho", "Grafite", "Areia"};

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
    /* Oceano: azul-petróleo com areia */
    {C(0, 2, 4), C(13, 15, 15), C(5, 10, 11), C(15, 14, 6), ICONS,
     C(0, 10, 11), C(0, 2, 4), C(0, 5, 6), C(15, 15, 15), ICONS},
    /* Vinho */
    {C(4, 0, 1), C(15, 13, 13), C(10, 6, 7), C(15, 11, 3), ICONS,
     C(11, 1, 3), C(15, 15, 15), C(15, 8, 9), C(15, 13, 3), ICONS},
    /* Grafite: cinza e laranja */
    {C(2, 2, 2), C(14, 14, 14), C(8, 8, 8), C(15, 8, 0), ICONS,
     C(15, 8, 0), C(2, 2, 2), C(9, 4, 0), C(15, 15, 15), ICONS},
    /* Areia: claro e quente */
    {C(14, 13, 10), C(4, 3, 2), C(9, 8, 6), C(12, 5, 1), ICONS,
     C(6, 4, 2), C(15, 14, 11), C(11, 9, 7), C(15, 12, 4), ICONS},
};

const u16 splash_pal[16] = {C(15, 15, 15), C(0, 6, 10), C(8, 11, 13), C(0, 6, 10), ICONS,
                            C(15, 15, 15), C(0, 6, 10), C(8, 11, 13), C(0, 6, 10), ICONS};

/* textos: [idioma][id]: português, inglês, espanhol (gerados da tabela em tools/strings.py) */
const char *const S[N_LANG][N_STR] = {
    {"1:ABRIR 2:VOLTA ST:+", "1:ABRIR        ST:+", "PASTA VAZIA", "LENDO...", "SEM CARTAO SD", "ERRO DE LEITURA", "USE FAT32", "1: tentar de novo", "1:JOGAR     2:VOLTAR", "CARREGANDO", "Guardando o save...", "Nao desligue", "MAIOR QUE 1 MB", "MUITO FRAGMENTADO", "MODO DEMONSTRACAO", "Sem a fita: nada foi", "gravado.", "2:VOLTAR", "Tema", "Idioma", "Abertura", "Recentes", "Favoritos", "Guardar save", "Cartao", "Sobre", "Som", "Musica", "Colecoes", "Aleatorio", "Sim", "Nao", "Portugues", "MENU", "Save guardado", "Sem save a guardar", "Firmware livre para", "Flash Gear / EDGG", "por Hudson Brendon", "<>:MUDA 1:OK 2:SAI", "Falha ao guardar", "pasta", "DEMO", "NAO ESTA NO CARTAO", "(vazio)", "* Favorito", "Favoritos: cheio", "1:JOGA 2:VOLTA ST:*", "1:ABRIR     2:VOLTAR", "ST: favorito", "CHEATS", "1:LIGA      2:VOLTAR", "Baixo: cheats", "Jogo na flash", "Flash sem jogo", "1 jogador", " jogadores", "Carregando o jogo...", "Mais jogados", "Direita: fotos", "Tela de titulo", "Em jogo", "<>:TROCA   2:VOLTAR", "Esquerda: copias", "COPIAS DO SAVE", "Nova copia", "Copia ", "1:OK ST:APAGA 2:SAI", "Copia guardada", "Save restaurado", "Copia apagada", "Sem espaco", "Jogo sem .srm", "Restaurar? 1:SIM", "Apagar? 1:SIM", "Buscar", "1:+  2:APAGA  ST:OK", "Nada encontrado", "DESCRICAO", "Cima: descricao", "^v:ROLA    2:VOLTAR", "Jogado "},
    {"1:OPEN  2:BACK  ST:+", "1:OPEN         ST:+", "EMPTY FOLDER", "READING...", "NO SD CARD", "READ ERROR", "USE FAT32", "1: try again", "1:PLAY       2:BACK", "LOADING", "Storing the save...", "Do not power off", "LARGER THAN 1 MB", "TOO FRAGMENTED", "DEMO MODE", "No cartridge: none", "was written.", "2:BACK", "Theme", "Language", "Intro", "Recent", "Favourites", "Store save", "Card", "About", "Sound", "Music", "Collections", "Random game", "Yes", "No", "English", "MENU", "Save stored", "No save to store", "Free firmware for", "Flash Gear / EDGG", "by Hudson Brendon", "<>:SET 1:OK 2:EXIT", "Could not store", "folder", "DEMO", "NOT ON THE CARD", "(empty)", "* Favourite", "Favourites: full", "1:PLAY 2:BACK ST:*", "1:OPEN       2:BACK", "ST: favourite", "CHEATS", "1:TOGGLE     2:BACK", "Down: cheats", "Game in flash", "No game in flash", "1 player", " players", "Loading the game...", "Most played", "Right: pictures", "Title screen", "In game", "<>:SWITCH    2:BACK", "Left: save copies", "SAVE COPIES", "New copy", "Copy ", "1:OK ST:DEL  2:BACK", "Copy stored", "Save restored", "Copy deleted", "No space left", "Game has no .srm", "Restore? 1:YES", "Delete? 1:YES", "Search", "1:+  2:DEL  ST:FIND", "Nothing found", "DESCRIPTION", "Up: description", "^v:SCROLL     2:BACK", "Played "},
    {"1:ABRIR 2:ATRAS ST:+", "1:ABRIR        ST:+", "CARPETA VACIA", "LEYENDO...", "SIN TARJETA SD", "ERROR DE LECTURA", "USA FAT32", "1: reintentar", "1:JUGAR     2:ATRAS", "CARGANDO", "Guardando partida..", "No apagues", "MAYOR QUE 1 MB", "MUY FRAGMENTADO", "MODO DEMOSTRACION", "Sin cartucho: no se", "grabo nada.", "2:ATRAS", "Tema", "Idioma", "Intro", "Recientes", "Favoritos", "Guardar partida", "Tarjeta", "Acerca de", "Sonido", "Musica", "Colecciones", "Al azar", "Si", "No", "Espanol", "MENU", "Partida guardada", "Nada que guardar", "Firmware libre para", "Flash Gear / EDGG", "por Hudson Brendon", "<>:CAMBIA 1:OK 2:SAL", "Error al guardar", "carpeta", "DEMO", "NO ESTA EN TARJETA", "(vacio)", "* Favorito", "Favoritos: lleno", "1:JUGAR 2:ATRAS ST:*", "1:ABRIR     2:ATRAS", "ST: favorito", "TRUCOS", "1:ACTIVA    2:ATRAS", "Abajo: trucos", "Juego en flash", "Flash sin juego", "1 jugador", " jugadores", "Cargando el juego..", "Mas jugados", "Derecha: fotos", "Pantalla de titulo", "En juego", "<>:CAMBIA   2:ATRAS", "Izquierda: copias", "COPIAS DE PARTIDA", "Nueva copia", "Copia ", "1:OK ST:BORRA 2:SAL", "Copia guardada", "Partida restaurada", "Copia borrada", "Sin espacio", "Juego sin .srm", "Restaurar? 1:SI", "Borrar? 1:SI", "Buscar", "1:+  2:BORRA  ST:OK", "Sin resultados", "DESCRIPCION", "Arriba: descripcion", "^v:MUEVE   2:ATRAS", "Jugado "},
};

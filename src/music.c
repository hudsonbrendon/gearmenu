/* Gear Menu - música de fundo do menu (composição original). Tocada pela interrupção de quadro (music_tick, vdp.c)
   nos canais 1 e 2 do PSG; o canal 0 fica para os bipes. Só na versão que roda como jogo (a de sistema não tem espaço).
   Partitura: C | Am | F | G, duas vezes; colcheias de 9 quadros; melodia em arpejo, baixo em fundamental e quinta.
   Cada passo: (melodia, baixo) em notas MIDI; 0 = segura a nota anterior; 0xFF = volta ao começo. */
#include "hw.h"
#ifdef FULL

/* períodos do PSG (clock / (32 * f)) das notas MIDI 45 a 96 */
const u16 music_period[] = {
    1017, 960, 906, 855, 807, 762, 719, 679, 641, 605, 571, 539,
    508, 480, 453, 428, 404, 381, 360, 339, 320, 302, 285, 269,
    254, 240, 226, 214, 202, 190, 180, 170, 160, 151, 143, 135,
    127, 120, 113, 107, 101, 95, 90, 85, 80, 76, 71, 67,
    64, 60, 57, 53
};

const u8 music_score[] = {
    76, 48, 0, 0, 79, 0, 0, 0, 84, 55, 0, 0, 79, 0, 0, 0,
    76, 45, 0, 0, 72, 0, 0, 0, 69, 52, 0, 0, 72, 0, 0, 0,
    77, 53, 0, 0, 81, 0, 0, 0, 84, 48, 0, 0, 81, 0, 79, 0,
    79, 55, 0, 0, 74, 0, 0, 0, 71, 50, 0, 0, 74, 0, 0, 0,
    76, 48, 0, 0, 79, 0, 0, 0, 84, 55, 0, 0, 86, 0, 84, 0,
    81, 45, 0, 0, 76, 0, 0, 0, 72, 52, 0, 0, 76, 0, 0, 0,
    77, 53, 0, 0, 76, 0, 0, 0, 74, 48, 0, 0, 72, 0, 0, 0,
    71, 55, 0, 0, 74, 0, 0, 0, 79, 50, 0, 0, 0, 0, 0, 0,
    255
};

#endif

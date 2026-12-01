__sfr __at 0xBE VDP_DATA;
__sfr __at 0xBF VDP_CTRL;
volatile unsigned char frame;
static const unsigned char regs[] = {0x06,0x80, 0xA0,0x81, 0xFF,0x82, 0xFF,0x83, 0xFF,0x84, 0xFF,0x85, 0xFB,0x86, 0x00,0x87, 0x00,0x88, 0x00,0x89, 0xFF,0x8A};
void main(void) {
    unsigned char i;
    for (i = 0; i < sizeof regs; i++) VDP_CTRL = regs[i];
    VDP_CTRL = 0x00; VDP_CTRL = 0xC0;            /* CRAM: cor 0 = azul, cor 16 = azul */
    VDP_DATA = 0x00; VDP_DATA = 0x0A;
    VDP_CTRL = 0x20; VDP_CTRL = 0xC0; VDP_DATA = 0x00; VDP_DATA = 0x0A;
    VDP_CTRL = 0xE0; VDP_CTRL = 0x81;            /* liga a tela e a interrupção de quadro */
    __asm__("ei");
    for (;;) { __asm__("halt"); }
}

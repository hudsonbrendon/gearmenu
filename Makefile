# Gear Menu - firmware próprio para a fita Flash Gear / EverDrive GG (uso: make, make mso, make test, make card)
CC      = sdcc
AS      = sdasz80
CFLAGS  = -mz80 --opt-code-size --std-c11 -Isrc
LDFLAGS = -mz80 --no-std-crt0 --code-loc 0x0100 --data-loc 0xca00 -Wl-b_BANK7=0x8000
# textos, temas, fonte, logotipo e música: página 7 do ROM, vista no slot 2 depois da abertura (src/main.c)
BANK7   = build/themes.rel build/music.rel build/assets.rel
$(BANK7): CFLAGS += --constseg BANK7
build/screens.rel: CFLAGS += --codeseg BANK7 --constseg BANK7      # telas extras: código também na página 7
SRC     = $(filter-out src/hello.c,$(wildcard src/*.c))
OBJ     = build/crt0.rel $(patsubst src/%.c,build/%.rel,$(SRC)) build/assets.rel build/drvglue.rel
# Python com pillow, numpy e z80. Caminhos desta máquina (outro Python, ROMs de referência) vão em local.mk.
PY     ?= python3 -I

all: build/gearmenu.gg

build/crt0.rel: src/crt0.s
	@mkdir -p build
	$(AS) -g -o $@ $<

build/drv.bin: src/drv.s
	@mkdir -p build
	$(AS) -g -o build/drv.rel $<
	sdldz80 -i build/drv.ihx build/drv.rel > /dev/null
	sdobjcopy -I ihex -O binary build/drv.ihx $@
	@test `wc -c < $@` -le 1792 || (echo "driver maior que a area 0xC100-0xC7FF"; exit 1)

build/drvglue.rel: src/drvglue.s build/drv.bin
	$(AS) -g -o $@ $<

build/assets.c: tools/gfx.py assets/font.bin
	@mkdir -p build
	$(PY) tools/gfx.py $@

build/assets.rel: build/assets.c
	$(CC) $(CFLAGS) -c -o $@ $<

build/%.rel: src/%.c $(wildcard src/*.h)
	@mkdir -p build
	$(CC) $(CFLAGS) -c -o $@ $<

build/gearmenu.ihx: $(OBJ)
	$(CC) $(LDFLAGS) -o $@ $(OBJ)

# Abertura: se local.mk apontar SONIC_ROM para a ROM do Sonic de Game Gear do usuário, grava a tela SEGA dela
# (tools/intro_sonic.py); senão usa a abertura sintetizada (tools/intro.py). A ROM nunca entra no repositório.
-include local.mk
ifneq ($(wildcard $(SONIC_ROM)),)
build/intro_player.bin: tools/intro_sonic.py tools/sim.py local.mk
	@mkdir -p build
	$(PY) tools/intro_sonic.py "$(SONIC_ROM)" build/intro_player.bin build/intro_pcm.bin
else
build/intro_player.bin: tools/intro.py
	@mkdir -p build
	$(PY) tools/intro.py build/intro_player.bin build/intro_pcm.bin
endif

# páginas do ROM: 0-1 código, 2 player da abertura, 3-6 PCM da abertura
build/gearmenu.gg: build/gearmenu.ihx tools/mkrom.py build/intro_player.bin
	$(PY) tools/mkrom.py build/gearmenu.ihx $@ build/intro_player.bin build/intro_pcm.bin

# prepara o cartão montado: firmware na raiz, .srm que faltam e pacote de capas
card: build/gearmenu.gg
	@test -d /Volumes/GAMEGEAR || (echo "cartao GAMEGEAR nao montado"; exit 1)
	$(PY) tools/cartao.py /Volumes/GAMEGEAR
	sync && dot_clean -m /Volumes/GAMEGEAR
	@echo "pronto. Ejete o cartao antes de tirar (diskutil eject /Volumes/GAMEGEAR)."

# ---- cartões de teste: conteúdo sem ROM comercial (tools/mkfixture.py) em imagens FAT32 esparsas com a geometria
#      do cartão real, escritas em Python puro (tools/fatimg.py)
build/test.img: tools/mkfixture.py tools/fatimg.py
	$(PY) tools/mkfixture.py build/fix/plain $(wildcard $(MGR_ROM))
	$(PY) tools/fatimg.py build/fix/plain $@

build/card.img: tools/mkfixture.py tools/cartao.py tools/fatimg.py | build/gearmenu.gg
	$(PY) tools/mkfixture.py build/fix/card --packs build/gearmenu.gg
	$(PY) tools/fatimg.py build/fix/card $@

build/inst.img: build/gearmenu.mso tools/mkfixture.py tools/fatimg.py
	$(PY) tools/mkfixture.py build/fix/inst build/gearmenu.mso $(wildcard ref/os-v9.mso)
	$(PY) tools/fatimg.py build/fix/inst $@

# Opcionais, só com os arquivos em mãos (local.mk / ref/): diferencial contra o MGR-GG OS (MGR_ROM), abertura gravada
# (SONIC_ROM) e instalação pelo atualizador do sistema original (ref/os-v9.mso, ref/os-v8.mso).
test: build/gearmenu.gg build/gearmenu.mso build/test.img build/card.img
	$(PY) tools/test_load.py build/gearmenu.gg build/test.img gg $(MGR_ROM)
	$(PY) tools/test_load.py build/gearmenu.gg build/test.img sms $(MGR_ROM)
	$(PY) tools/test_save.py build/gearmenu.gg build/test.img
	$(PY) tools/test_extras.py build/gearmenu.gg build/card.img
	$(PY) tools/test_cheats.py build/gearmenu.gg build/card.img
	$(PY) tools/test_ui.py build/gearmenu.gg build/card.img
	$(PY) tools/test_features.py build/gearmenu.gg build/card.img
	$(PY) tools/test_cartao.py build/cartaotest
	$(PY) tools/test_sort.py build/gearmenu.gg build/sorttest
	$(PY) tools/test_os.py build/gearmenu.mso build/card.img
	@if [ -n "$(SONIC_ROM)" ] && [ -e "$(SONIC_ROM)" ]; then $(PY) tools/test_intro.py build/gearmenu.gg "$(SONIC_ROM)" | tail -4; \
	 else echo "test_intro: pulado (sem SONIC_ROM)"; fi
	@if [ -e ref/os-v9.mso ] && [ -e ref/os-v8.mso ]; then $(MAKE) test-install; else echo "test_install: pulado (sem ref/os-v9.mso e ref/os-v8.mso)"; fi

test-install: build/gearmenu.mso build/inst.img
	$(PY) tools/test_install.py ref/os-v9.mso build/gearmenu.mso build/inst.img
	$(PY) tools/test_install.py ref/os-v8.mso build/gearmenu.mso build/inst.img
	$(PY) tools/test_install.py ref/os-v8.mso ref/os-v9.mso build/inst.img OS-V9.MSO

# atualização automática do cartão no macOS: ao plugar, guarda os saves com histórico, roda o cartao.py e ejeta
card-auto-on: build/gearmenu.gg
	$(PY) tools/cartao_auto.py on $(BACKUP)

card-auto-off:
	$(PY) tools/cartao_auto.py off

hello: build/crt0.rel
	$(CC) $(CFLAGS) -c -o build/hello.rel src/hello.c
	$(CC) $(LDFLAGS) -o build/hello.ihx build/crt0.rel build/hello.rel
	makebin -s 32768 build/hello.ihx build/hello.gg

# ---- variante que roda como SISTEMA da fita (instalação fixa): 32 KB, sem a abertura
OSOBJ = build/os/crt0.rel $(patsubst src/%.c,build/os/%.rel,$(SRC)) build/os/assets.rel build/os/drvglue.rel

build/os/crt0.rel: src/crt0_os.s
	@mkdir -p build/os
	$(AS) -g -o $@ $<

build/os/drv.bin: src/drv.s tools/osdrv.py
	@mkdir -p build/os
	$(PY) tools/osdrv.py src/drv.s build/os/drv.s
	$(AS) -g -o build/os/drv.rel build/os/drv.s
	sdldz80 -i build/os/drv.ihx build/os/drv.rel > /dev/null
	sdobjcopy -I ihex -O binary build/os/drv.ihx $@
	@test `wc -c < $@` -le 1792 || (echo "driver maior que a area 0xC100-0xC7FF"; exit 1)

build/os/drvglue.rel: src/drvglue.s build/os/drv.bin
	sed 's|build/drv.bin|build/os/drv.bin|' src/drvglue.s > build/os/drvglue.s
	$(AS) -g -o $@ build/os/drvglue.s

build/os/assets.rel: build/assets.c
	@mkdir -p build/os
	$(CC) $(CFLAGS) -c -o $@ $<

build/os/%.rel: src/%.c $(wildcard src/*.h)
	@mkdir -p build/os
	$(CC) $(CFLAGS) -DOSMODE -c -o $@ $<

build/os/gearmenu.ihx: $(OSOBJ)
	$(CC) -mz80 --no-std-crt0 --code-loc 0x0210 --data-loc 0xca00 -o $@ $(OSOBJ)

build/gearmenu.mso: build/os/gearmenu.ihx tools/mkmso.py
	$(PY) tools/mkmso.py build/os/gearmenu.ihx $@

mso: build/gearmenu.mso

.PHONY: all card card-auto-on card-auto-off test test-install hello mso clean
clean:
	rm -rf build

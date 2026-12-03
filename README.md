<p align="center"><img src="docs/logo.png" width="360" alt="Gear Menu"></p>

<p align="center"><b>An open game menu for the Game Gear flash cartridge (EverDrive GG / Flash Gear clones):
covers, game info, cheats, themes and saves, written from scratch.</b></p>

<p align="center">
<a href="https://github.com/hudsonbrendon/gearmenu/actions/workflows/build.yml"><img src="https://github.com/hudsonbrendon/gearmenu/actions/workflows/build.yml/badge.svg" alt="build"></a>
<a href="https://github.com/hudsonbrendon/gearmenu/releases"><img src="https://img.shields.io/github/v/release/hudsonbrendon/gearmenu" alt="release"></a>
<a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-green" alt="MIT"></a>
<a href="https://buymeacoffee.com/hudsonbrendon"><img src="https://img.shields.io/badge/Buy%20me%20a%20coffee-%E2%98%95-FFDD00?logo=buymeacoffee&logoColor=black" alt="Buy me a coffee"></a>
</p>

<p align="center"><img src="docs/demo.gif" width="480" alt="Gear Menu running in the simulator: boot logo, game list with covers, game screen, cheats, loading, themes"></p>

Gear Menu is a firmware of its own for the **Flash Gear / EverDrive GG** cartridge (the Game Gear clone of the
Master EverDrive v1). It reads the SD card, lists your folders and loads Game Gear, Master System and SG-1000 games.
It is the sibling of [Cube Menu](https://github.com/hudsonbrendon/cubemenu) (GameCube) and
[Cast Menu](https://github.com/hudsonbrendon/castmenu) (Dreamcast).

It runs **as a game**: copy `gearmenu.gg` to the root of the card and open it from the cartridge's stock menu.
It does not replace the system stored in the cartridge; power off and on and the stock menu is back.

## Features

- **Covers in the list**: the box art of the selected game shows up next to the file list, on the game screen and
  on the loading screen (56x72, 12 colours, from `GEARMENU/covers.gmc`). Betas, prototypes and other versions with no
  art of their own borrow the cover of the same title.
- **Clean names**: the list shows "Sonic The Hedgehog", not "Sonic The Hedgehog (World) (Rev 1)"; the full name scrolls
  at the bottom and the region and version get their own line on the game screen.
- **Pictures**: Right on the game screen shows the title screen and an in-game shot, large (96x80, `GEARMENU/shots.gmc`).
- **Descriptions**: Up on the game screen shows what the game is about (English, from the open
  [LaunchBox Games Database](https://gamesdb.launchbox-app.com)), scrolled with Up / Down.
- **Search**: type part of a name on an on-screen keyboard (quick menu) and get every game that has it.
- **Play count** on the game screen ("Played 3x").
- **Fast, really alphabetical lists**: the card tool rewrites each game folder in alphabetical order on the card, so a
  folder of 400 games opens about 10 times faster and in true order (the console itself only compares 3 letters).
  Hold **2** and press Left / Right to jump to the previous / next letter.
- **Game screen**: year, genre, publisher and number of players (`GEARMENU/info.gmc`).
- **Game Genie cheats**: up to 16 per game (Down on the game screen), your own from `GEARMENU/cheats.txt` first. They
  are ROM patches applied while the game is written to the cartridge, and the ones you turn on are remembered per game.
  Action Replay codes change RAM and a flash cartridge cannot apply them.
- **Saves**: before loading another game, the save of the previous one goes back to `SAVE/<game>.srm`, and only the
  sectors that changed are written (most loads write nothing); the `.srm` of the new one is restored. It uses the
  same record as the stock system, so saves stay valid if you go back to it.
- **Save copies**: Left on the game screen keeps copies of the game's save (64 slots in `GEARMENU/saves.gmc`) and
  brings any of them back. Real save states are not possible on this cartridge: nothing can pause a running game,
  and the video and sound chips cannot be read back.
- **Collections**: by genre, year and company, plus **Most played** (counted in the cartridge) and a **Random game**.
- **22 favourites and 8 recents**, kept in the cartridge and opened from the quick menu.
- **12 themes plus your own**: write up to 8 more in `GEARMENU/themes.txt` (see below); the card tool draws a preview
  of them in `GEARMENU/temas.png`. Screens fade in and out. Portuguese, English and Spanish. Settings are kept in the
  cartridge (FRAM).
- **Intro with sound**, which can be skipped (1, 2 or START) or turned off, **menu sounds** and an original
  **background tune** (both optional).
- **Checked loading**: games up to 1 MB, progress bar, and a checksum pass after writing. If it fails the game does
  not start (`ERRO 37`).
- Folder browser with long names, alphabetical order (folders first), up to 512 entries per folder.
- **Demo mode**: on a plain emulator (no cartridge) it shows a sample tree, so you can look at screens and themes.

<p align="center"><img src="docs/telas.png" alt="Boot logo, game list with cover, game screen, title screen, collections and loading screen"></p>

<p align="center"><img src="docs/temas.png" alt="The 12 built-in themes"></p>

## Install

1. Download `gearmenu.gg` from the [releases](https://github.com/hudsonbrendon/gearmenu/releases) and copy it to the
   root of the SD card.
2. Optional, for covers, game info, cheats and saves: with the card mounted, run
   `python3 tools/cartao.py /Volumes/YOURCARD` (needs `pillow`). It identifies each ROM by CRC32 in the No-Intro lists
   of [libretro-database](https://github.com/libretro/libretro-database), downloads the art from
   [libretro-thumbnails](https://github.com/libretro-thumbnails), builds the packs in `GEARMENU/`, creates the
   missing `SAVE/<game>.srm` files and puts the game folders in alphabetical order on the card (it only moves
   directory entries, no data is copied; `--sem-ordenar` skips it). No ROM leaves your computer.
   It also keeps **one version of each game**: betas, prototypes, other regions and revisions of a title leave the card
   for `~/Documents/Backups/GameGear-versoes/` (moved, not deleted). A version with a save in use stays, and
   `GEARMENU/manter.txt` lists any you want to keep anyway (`--manter-versoes` skips this step).
   A summary of the card (what is there, what is missing, what left, warnings, save history) is written to
   `GEARMENU/painel.html`. The first run downloads the LaunchBox metadata once (~110 MB, cached).
3. Eject the card, put it in the cartridge and open `gearmenu.gg` from the stock menu.

### Update the card by just plugging it in (macOS)

`make card-auto-on` installs a LaunchAgent and a small helper app (`~/Applications/Gear Menu Cartao.app`): every time the card is mounted, the Mac copies `SAVE/` and
`GEARMENU/saves.gmc` to `~/Documents/Backups/GameGear-saves/<date>/` (only when something changed; unchanged files
are hard links to the previous copy), runs `tools/cartao.py`, checks the file system, ejects the card and shows a
notification when it can be pulled. `make card-auto-off` removes it; `make card-auto-on BACKUP=/other/folder` keeps
the history somewhere else. The log is in `~/Library/Logs/gearmenu-card.log`. macOS only lets an app read an SD card
(a removable volume) after permission is given to it, which is why the update runs inside that helper app; if it is
ever denied, allow "Gear Menu Cartao" under System Settings > Privacy & Security > Files and Folders.

## Controls

| Button | List | Game screen |
|---|---|---|
| Up / Down | move | Up: description |
| Left / Right | page | Left: save copies, Right: pictures |
| 2 + Left / Right | previous / next letter | |
| 1 | open the folder or the game | play |
| 2 | back one folder (on release) | back |
| START | quick menu (theme, language, intro, recents, favourites, search, collections, random game, store save, card, sound, music, about) | toggle favourite |
| Down | | cheats of the game (1 turns on/off) |

## Your own themes

The first run of `tools/cartao.py` leaves a commented template at `GEARMENU/themes.txt` on the card. Each `[section]`
is a theme (up to 8, name up to 11 letters) with 8 colours in `#RRGGBB`:

```ini
[Sunset]
fundo          = #201040
texto          = #FFEEDD
apagado        = #8070A0
destaque       = #FF8800
barra          = #FF8800
barra_texto    = #201040
barra_apagado  = #904020
barra_destaque = #FFFFFF
```

`fundo` is the background, `texto` the text, `apagado` the dimmed text, `destaque` the highlight; `barra*` are the same four
for the bars. Run `tools/cartao.py` again and the new themes show up after the built-in ones in the quick menu.

## Your own cheats

`GEARMENU/cheats.txt` (a commented template is created on the first run) takes Game Genie codes per game. The section
is the file name without the extension, as it is on the card:

```ini
[Sonic The Hedgehog (World) (Rev 1)]
My cheat = XXX-XXX-XXX
Two codes for one cheat = XXX-XXX + XXX-XXX-XXX
```

They are listed before the ones from libretro-database. Invalid codes and RAM codes are reported and skipped.

## Build and test

Needs [SDCC](https://sdcc.sourceforge.net) 4.6 (`brew install sdcc`) and a Python with `pillow`, `numpy` and `z80`.
A different Python or local reference files go in `local.mk` (not versioned), for example `PY = /path/to/python -I`.

```sh
make            # build/gearmenu.gg (128 KB)
make test       # everything below, in the simulator
make card       # prepares the card mounted at /Volumes/GAMEGEAR: firmware, missing .srm files, covers, info, cheats
```

- `tools/sim.py`: simulator of the console with the cartridge (game flash, system flash, FRAM, SD over SPI, VDP, PSG).
  It also flags VDP writes that are too fast for the real chip.
- `tools/mkfixture.py` + `tools/fatimg.py`: test cards with **no commercial ROM**: the "games" are fixed pseudo-random
  bytes, the covers are drawn by the script and the cheats come from those bytes. The card images are FAT32, written in
  pure Python with the geometry of a real card and the directory order the test asks for.
- `tools/test_load.py`: game loading. The flash must equal the file read from the card by an independent FAT reader,
  and the erased sectors, the exact sequence of flash commands, the FRAM record and the launch registers must equal
  the recorded reference of the version that works on the real cartridge.
- `tools/test_save.py`: save goes back to the right `.srm` and only the sectors that changed are written; restore;
  a flash bit that does not program is caught by the checksum.
- `tools/test_ui.py`: menu sounds, letter jump, 22 favourites (and migration from the old layout), remembered cheats,
  a theme from the card, the About screen.
- `tools/test_cartao.py`: the card tool on its own: which version stays, saves in use and `manter.txt`, nothing lost,
  descriptions, your cheats, the summary page.
- `tools/test_features.py`: search, description, play count, screen fades, background tune (right notes, off from the menu, silent before the game starts), Spanish,
  collections, most played, random game, pictures, a 10th cheat patching the ROM, save copies (store, restore into the
  `.srm` and the FRAM, delete), and the stack depth on all those paths.
- `tools/test_sort.py`: a folder of 400 games shuffled and in order (listing time and order); on macOS it also mounts
  a shuffled image and checks that the card tool leaves the FAT entries in order.
- `tools/test_extras.py`, `tools/test_cheats.py`: covers, favourites, recents; a cheat is turned on and the flash is
  compared with the ROM patched by an oracle in Python.
- `tools/test_os.py`, `tools/test_install.py`: the system-image variant (see below).
- `tools/strings.py`: the menu texts in Portuguese, English and Spanish, kept in one table.
- `tools/shots.py`, `tools/logo.py`: the screenshots, the demo GIF and the logo of this page, straight from the simulator
  and from the same drawing the firmware uses.
- `tools/gearsys.py`: drives [Gearsystem](https://github.com/drhelius/Gearsystem) through its MCP server, to check the
  screens on a real emulator.

CI builds and tests on Linux with the same SDCC; the release ROM is built on macOS because the voice of the
synthesised intro comes from the system speech synthesiser.

Some checks only run when you have the files at hand (they are never in this repository): the intro recorded from
your own ROM (`SONIC_ROM`), and the install path through the stock updater (`ref/os-v9.mso`, `ref/os-v8.mso`).

### The intro

By default the build synthesises its own intro (logo animation, bells, choir). If `local.mk` sets `SONIC_ROM` to
your own Sonic The Hedgehog (Game Gear) ROM, the build records that game's opening screen in the simulator and plays
it back instead. The recording is local, for personal use: nothing from the ROM is in this repository or in the releases.

## Booting straight into Gear Menu (experimental)

`make mso` builds `build/gearmenu.mso`, a 32 KB variant that runs as the cartridge's **system** (no intro, it does
not fit, and neither do the tune, pictures, collections and save copies). In the simulator the stock updater installs it and the stock system can be put back the same way.
**It has not been installed on a real cartridge**, replacing the system can leave the cartridge without its main
menu, and that is why it is not in the releases. Read [docs/instalacao-fixa.md](docs/instalacao-fixa.md) (Portuguese) first.

## Safety

- The **system** flash is never selected by the game build: every write happens with `FFFC = 0x02` (game area).
  Rewriting the game area is what the stock system does for every game it loads.
- On the console the SD card is only written in the sectors of a `.srm` that already exists (the firmware does not
  create files or touch the FAT); `tools/cartao.py` creates the `.srm` files on the computer.
- Error codes: 32 erase, 34 SD read, 35 program, 37 verify, 38 save.

Tested on one cartridge (a Flash Gear Pro, CPLD version 3, stock OS v9). Hardware notes in
[docs/hardware.md](docs/hardware.md) and project status in [docs/STATUS.md](docs/STATUS.md) (both in Portuguese).

## Credits

Font: [unscii-8](http://viznut.fi/unscii/) (public domain). The hardware interface was worked out by reverse
engineering and with the help of [ggflashcart](https://github.com/sveggeth/ggflashcart) (MIT).
Contains no code from Krikzz or from MGR-GG OS.
The logo is original lettering in the spirit of the classic SEGA wordmark; this project is not affiliated with SEGA.

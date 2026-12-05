# Gear Menu — estado (01/12/2026)

Firmware próprio para a fita Flash Gear / EverDrive GG do Hudson. Roda "como jogo" (`gearmenu.gg` na raiz do SD,
aberto pelo sistema original). Não toca a área de sistema da flash.

## Pronto e verificado no simulador (`tools/sim.py`)
- Build: `make` (SDCC 4.6 + sdasz80) → `build/gearmenu.gg` (128 KB: páginas 0-1 código C em 0x0100, página 2 player da
  abertura, 3-6 PCM; driver de hardware em assembly copiado para a RAM em 0xC100, dados em 0xCA00).
- Abertura SEGA com som (`tools/intro.py`), desligável nos ajustes.
- Validado também no Gearsystem 3.9.7 (emulador de verdade, modo demonstração): abertura, mapper, telas, temas.
- Pasta de 492 jogos lista em ~5 s na imagem de teste (diretório inchado, 277 setores); jogo de 1 MB carrega certo.
- SD por SPI + FAT32 (MBR ou sem partição, qualquer tamanho de cluster): listagem ordenada (pastas primeiro),
  nomes longos, até 512 entradas por pasta, 6 níveis.
- Carga de jogo: apaga e grava a flash de jogo, confere por soma, restaura o `.srm`, atualiza o registro na FRAM e
  dispara. `tools/test_load.py` confere a flash contra o arquivo do cartão e a sequência exata de comandos de flash
  (526.900 num jogo de 256 KB), o registro e os registradores de disparo contra a versão comprovada na fita.
- 8 temas, PT/EN, ajustes guardados na FRAM (pág. 1, 0xB800), menu rápido (START), tela do jogo, barra de progresso.
- Modo demonstração: sem a fita (emulador comum) mostra uma árvore de exemplo; nada é gravado.

## Como validar
- `make test` (imagens de teste: `tools/mkfixture.py` + `tools/mkimg.sh`, sem ROM comercial).
- Emulador para ver as telas: Gearsystem (`/Applications/Gearsystem.app`), abre `build/gearmenu.gg` em modo demonstração.

## Hardware real
Roda na fita do Hudson (Flash Gear Pro, CPLD 3, sistema v9) desde 01/12/2026: lista, capas, carga e jogo confirmados
por ele em duas versões. A área de sistema nunca é selecionada pela versão "jogo" (`FFFC` sempre com bit1 = 1 nas gravações).

## Acrescentado depois
- Capas (`GEARMENU/covers.gmc`), favoritos e recentes (FRAM pág. 1, 0xB000, 16 atalhos de 126 bytes: cluster da pasta + nome).
- `tools/cartao.py` / `make card`: firmware na raiz, `.srm` de 16 KB para os jogos que não têm, pacote de capas.
- `make test` roda 4 suítes (diferencial GG e SMS, saves, capas/listas). Imagens: `build/test.img` (limpa) e `build/card.img`
  (com os pacotes), feitas por `tools/mkfixture.py` + `tools/mkimg.sh`.

- Cheats Game Genie (`GEARMENU/cheats.gmc`): setores com correção são lidos para a RAM, corrigidos e gravados de lá;
  os demais seguem pelo caminho direto, que continua idêntico ao de referência (`make test` roda 5 suítes).
  A decodificação foi conferida contra as ROMs: o byte "comparar" bate em 20 de 21 códigos da amostra.
- O driver ocupa exatamente os 1792 bytes de 0xC100-0xC7FF: para crescer, mover o buffer de setor (0xC800).

## Depois do 1º teste na fita (01/12/2026: funcionou, jogo iniciou)
- **Defeito visto na fita, invisível no simulador**: o VDP real só aceita uma escrita de dados a cada ~28 ciclos fora do
  VBlank; a barra de progresso (driver) e `fill()` escreviam 2 bytes em 15-18 ciclos e viravam letras. Corrigido
  (`vdp_w2`, `push af/pop af` no driver) e o simulador agora acusa (`Sim.vdp_fast`); os testes exigem lista vazia.
- Capa já na listagem (painel à direita, entra quando o cursor para), tela do jogo com informações, tela de carregamento
  com capa e barra segmentada. Capas passaram para 12 cores nas posições 4-15 da paleta 1 (pacote versão 2), para
  conviverem com as barras.
- Botões amostrados na interrupção de quadro (`key_acc`): toque não se perde enquanto o menu lê o cartão.
- Abertura gravada do Sonic (`tools/intro_sonic.py`, via `local.mk`): quadros idênticos aos do jogo, áudio com correlação 0,9997.

## Versão 0.3 (01/12/2026)
- Save só regrava os setores que mudaram (a maioria das cargas não grava nada no cartão).
- `tools/cartao.py` regrava as pastas de jogos em ordem alfabética no cartão: pasta de 400 jogos abre ~10x mais depressa
  (98 quadros contra 1033 no simulador) e em ordem de verdade. 2 + esquerda/direita pula de letra; 2 sozinho volta ao soltar.
- Temas do usuário (`GEARMENU/themes.txt` -> `themes.gmc`), som no menu (PSG, canal 0, calado pela interrupção), 22 favoritos
  (atalhos 16-29 em 0xB900), cheats lembrados por jogo (0xB810), logotipo grande também no Sobre.
- Imagens de teste em Python puro (`tools/fatimg.py`, conferidas com `fsck_msdos` e montando no macOS); CI em Linux.
- Não rodou na fita ainda.

## Versão 0.5 (03/12/2026)
- Busca por nome (teclado na tela), descrição do jogo (LaunchBox, em inglês; `desc.gmc`), contador de partidas na tela do
  jogo, transições suaves entre telas, 4 temas novos (12 no total).
- `tools/cartao.py` deixa só a versão principal de cada jogo (as outras vão para ~/Documents/Backups/GameGear-versoes/;
  save em uso e `GEARMENU/manter.txt` seguram) e escreve `GEARMENU/painel.html`.
- Telas extras (fotos, cópias, coleções, busca, descrição) compiladas na página 7 do ROM (`src/screens.c`, `--codeseg BANK7`).
- **Defeito corrigido (desde a 0.1)**: cores com azul zero e valor >= 128 (ex.: o amarelo do tema Game Gear) saíam com o
  azul no máximo, porque o SDCC dobrava a constante como char com sinal. `test_ui.py` passo 12 confere as 192 cores.

## Versão 0.4 (02/12/2026)
- Nomes limpos na lista; fotos (tela de título e em jogo, `shots.gmc`); coleções por gênero/ano/empresa, mais jogados
  (FRAM 0x9000) e jogo aleatório (`colls.gmc`); até 16 cheats por jogo e os do `cheats.txt`; cópias de save em
  `saves.gmc` (64 vagas); capa de outra versão para betas e protótipos; música de fundo original (canais 1 e 2 do PSG,
  pela interrupção de quadro); espanhol; prévia dos temas (`temas.png`); atualização automática do cartão no macOS
  (`make card-auto-on`).
- Textos, temas, fonte, logotipo e música foram para a página 7 do ROM (slot 2 depois da abertura): o código tinha
  menos de 3 KB livres. Buffers só do menu foram para 0xC040-0xC0FF (sobra do bloco do driver), longe da pilha.
- **Defeito corrigido (existia desde a 0.2)**: depois de abrir a tela de um jogo e voltar, a lista passava a mostrar os
  arquivos de `GEARMENU/` (a busca de arquivo dos pacotes trocava a pasta que a lista lê). `test_extras.py` passo 2b.
- A versão de sistema (`gearmenu.mso`) não tem música, fotos, coleções nem cópias de save (não cabem em 32 KB).
- Não rodou na fita ainda.

## De fora, de propósito
- **Instalação fixa** (trocar o sistema nos bancos 04-05): risco de inutilizar a fita; só com pedido explícito.
- Criar arquivos no cartão pelo console (o firmware não mexe na FAT; quem cria `.srm` é `tools/cartao.py`).
- Códigos Action Replay (RAM).

## Falta
- Instalação fixa (`gearmenu.mso`) numa fita de verdade: só simulada. Ver `docs/instalacao-fixa.md`.

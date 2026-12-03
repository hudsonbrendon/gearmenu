# Hardware da fita (Flash Gear Pro / clone do Master EverDrive v1 em formato Game Gear)

Fontes: engenharia reversa do carregador do MGR-GG OS 0.41 (comprovado na fita do Hudson em 30/11/2026),
`ref/ggflashcart` (MIT, sveggeth) e `ref/os-v9.mso` (sistema original da Krikzz, só referência).
Tudo aqui é interface de hardware; nenhum código de terceiros é reaproveitado no firmware.

## Memória

| Recurso | Detalhe |
|---|---|
| Flash de jogo | 1 MB, NOR tipo AMD. É onde fica o "jogo carregado" — inclusive o próprio menu quando roda como jogo |
| Flash de sistema | bancos 00-03 = boot + sistema de reserva (Direita+2 ao ligar); 04-05 = sistema (32 KB, `.mso`, "EDOS" em 0x80) |
| Save | FRAM (não precisa de bateria), 2 páginas de 16 KB |
| RAM do console | 0xC000-0xDFFF (8 KB) |

## Registradores (escritos em 0xFFF8-0xFFFF, espelho da RAM)

| End. | Função |
|---|---|
| 0xFFF9 | chave: escrever `00 'R' 'E' 'N'` destrava; escrever 0 trava |
| 0xFFF8 | config. bit0 = registradores ligados (modo sistema); bit1 = CS do SD; bit2 = SPI rápido; bit3 = mapper Codemasters (?); bit5 (0x20) = estado de jogo/travado; bit6 = modo SMS |
| 0xFFFA / 0xFFFB | área dos slots 0 / 1: 0 = sistema, 2 = jogo (ver docs/instalacao-fixa.md) |
| 0xFFFC | área do **slot 2**: bit1 = 1 jogo, 0 sistema. bit3 = FRAM em 0x8000; bit2 = página da FRAM. Valores usados: 0x02 (jogo), 0x08 (FRAM pág. 0), 0x0C (FRAM pág. 1) |
| 0xFFFD/E/F | página de 16 KB nos slots 0/1/2 (mapper Sega) |
| 0x7F00 | SPI: escrever dispara a troca de 1 byte; ler devolve o byte recebido (só com registradores ligados) |
| 0x7F01 | status: bit7 = SPI ocupado; bit6 = flash ocupada; bit3 = (?) usado ao entrar em modo SMS |

Estado que o sistema deixa ao iniciar um `.gg`: `FFF8 = flags | 0x20`, `FFFC = 0x02`, `FFFD/E/F = 0/1/2`, `FFF9 = 0`.
Extensão `.sms`/`.sg` inicia em modo SMS (bit6).

Tudo que mexe nesses registradores roda **da RAM**: com os registradores ligados, 0x7F00/0x7F01 deixam de ser ROM,
e durante a gravação a flash de jogo (onde está o menu) é apagada.

## SD (SPI)

Sequência do MGR: FFF8=0x01 (lento) na inicialização; CMD12, 32 clocks, CMD0 (até 10x, espera 0x01), CMD8 (0x1AA),
laço CMD55+ACMD41 (HCS), CMD58 (OCR; bit6 do 1º byte = SDHC). Leitura: FFF8=0x05, CMD17, espera 0xFE, 512 bytes, 2 de CRC.
Carga de jogo: CMD18 (multi-bloco) por extensão contígua do arquivo, CMD12 ao fim. Escrita: CMD24.
Cartão não-SDHC: endereço = LBA * 512.

## Carga de um jogo (flash de jogo)

1. Destrava, `FFF8 = 0x05`.
2. **Apagar**: para cada bloco de 64 KB `k` usado pelo jogo: `FFFC = 0x02`, `FFFF = 4k`;
   `AA→0x8AAA, 55→0x8555, 80→0x8AAA, AA→0x8AAA, 55→0x8555`; depois, para as 4 páginas de 16 KB do bloco,
   `30→0x8000` e `30→0xA000` (FFFF+1 a cada página). Espera: ler 0x8000 duas vezes até dar igual e 0xFF (com limite).
3. **Gravar**: para cada setor de 512 bytes (índice `i`): `FFFF = i / 32`, endereço `0x8000 + (i % 32) * 512`.
   Modo "unlock bypass": `AA→0x8AAA, 55→0x8555, 20→0x8AAA`. Para cada byte: escreve 0xFF em 0x7F00 (pede 1 byte ao SD),
   espera `(0x7F01 & 0xC0) == 0`, `A0→(end)`, lê 0x7F00, grava o byte em `(end)`. Ao fim do setor: espera livre,
   `90→0x8000, 00→0x8000` (sai do bypass) e descarta os 2 bytes de CRC.
4. **Save**: `FFFC = 0x08`, zera 16 KB em 0x8000; se o jogo tem `.srm`, lê os setores do arquivo para lá.
5. **Registro** (FRAM pág. 1, `FFFC = 0x0C`): se `(0x8201) == 0xAA55`, grava o nome do jogo (até 127 chars + 0)
   em 0x8000 e as flags (`& 0x48`) em 0x8200. É por esse registro que o sistema sabe para qual `SAVE/<nome>.srm`
   devolver a FRAM depois (o OS v9 e o MGR usam o mesmo).
6. **Disparo**: VDP reg1=0, reg2=0xFF, lê status; se modo SMS: liga bit6 de FFF8 (e ajusta paleta);
   `FFFD/E/F = 0/1/2`, `FFFA = FFFB = FFFC = 2`, `FFF8 = flags | 0x20`, `FFF9 = 0`, `SP = 0xDFF0`, `(0xC000) = 0x2B`, `JP 0`.

Limites do MGR que adoto: jogo ≤ 1 MB (2048 setores), ≤ 48 extensões (fragmentos), save ≤ 32 setores.
Cabeçalho de copiadora de 512 bytes (tamanho ímpar em setores) é pulado.

## FRAM página 1 — quem usa o quê

| Faixa | Dono |
|---|---|
| 0x8000-0x807F nome do jogo na flash, 0x8100-0x811F (?), 0x8200 flags, 0x8201 = 55 AA | sistema original (OS v9, conferido no simulador: só grava aí) e MGR |
| 0x8FFC `GMP1` + 0x9000-0x9BFF: 24 registros de 128 bytes (atalho + nº de partidas) | **Gear Menu**: mais jogados e contador da tela do jogo |
| 0x9F80.. ajustes; 0xA000.. favoritos/recentes | MGR |
| 0xB000-0xB7FF | **Gear Menu**: `GML2` + atalhos 0-15 de 126 bytes (0-7 recentes, 8-15 favoritos) |
| 0xB800-0xB807 | **Gear Menu**: ajustes (`G`,`M`,1, tema, idioma 0-2, abertura, bit0 som desligado / bit1 música desligada, soma) |
| 0xB808-0xB8FF | **Gear Menu**: `GMK2` + 40 registros de 6 bytes (hash do jogo, máscara de 16 cheats) em 0xB810 |
| 0xB900-0xBFE3 | **Gear Menu**: atalhos 16-29 (mais 14 favoritos) |

## Riscos

- A área de **sistema** da flash só é tocada com `FFFC bit1 = 0`. O firmware nunca escreve 0 nesse bit:
  toda gravação usa `FFFC = 0x02`. Apagar/gravar a área de jogo é o que o sistema original faz a cada jogo.
- Instalação fixa (trocar o sistema nos bancos 04-05) não faz parte desta versão.

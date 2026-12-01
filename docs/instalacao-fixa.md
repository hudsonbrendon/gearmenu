# Instalação fixa (ligar o console direto no Gear Menu)

Estado: **`make mso` gera `build/gearmenu.mso` (32 KB) e ele passa no simulador, inclusive instalado pelo "Update OS"
do próprio os-v9 (`tools/test_install.py`). Em fita de verdade: nada instalado, nada testado.** Fonte: `ref/os-v9.mso` (rotinas
`hw_unlock_init` 0x020E, stub de disparo 0x04F5, `ram_os_update` 0x0532) e `ref/ggflashcart/patch/check_mso.py`.

## Como a fita organiza a flash
- **Área de sistema**: páginas de 16 KB. 00-03 = programa de boot + sistema de reserva (Direita+2 ao ligar);
  04-05 = sistema (32 KB). O apagamento do sistema manda `30` só na página 04: o setor de 64 KB das páginas 04-07.
  As páginas 00-03 ficam em outro setor e não são tocadas pela atualização.
- **Área de jogo**: 1 MB.

## Registradores de mapeamento (corrige a tabela antiga de hardware.md)
| Reg. | Função |
|---|---|
| 0xFFFA / 0xFFFB | área dos slots 0 / 1: `0` = sistema, `2` = jogo |
| 0xFFFC | área do slot 2 (bit1: 1 = jogo, 0 = sistema) + FRAM (bit3, bit2) |
| 0xFFFD / E / F | página de cada slot dentro da sua área |
| 0xFFF8 | config: `0`/`1` no sistema; `0x20 \| flags` ao disparar um jogo |

- O sistema roda com `FFFA = FFFB = 0`, `FFFD = 4`, `FFFE = 5` (é assim que o atualizador reinicia o sistema novo:
  ainda `FFF8 = 0`, `FFF9 = 0`, `JP 0`). Ao iniciar, ele mesmo destrava (`00 R E N`), põe `FFF8 = 1`, `FFFC = 2`.
- Um jogo roda com `FFFA = FFFB = FFFC = 2`, `FFFD/E/F = 0/1/2`.
- O sistema acessa o SD direto do código em flash (só 0x7F00-0x7F03 viram registradores). Só o que **grava flash**
  e o **disparo** rodam da RAM: com a flash em modo de comando não dá para executar dela, e o disparo troca os slots 0/1.

## O que o atualizador exige de um `.mso`
- Exatamente 32768 bytes (senão erro $37) e `EDOS` em 0x0080 (senão erro $38). Não há soma de verificação.
- Byte de versão em 0x0200; entrada por `JP` em 0x0000.
- O "Update OS" grava primeiro o arquivo na **área de jogo** (páginas 04-05) e depois copia byte a byte para a área de
  sistema (`AA,55,A0` + dado), sem conferir. Queda de energia nesse momento deixa a fita sem sistema principal;
  resta o de reserva.

## O que muda no Gear Menu para virar sistema
1. Caber em 32 KB: sem a abertura SEGA (o código hoje vai até ~0x5890, cabe).
2. Cabeçalho: `JP` na entrada, `EDOS` em 0x80, versão em 0x200; **não** escrever `FFFD/E/F = 0/1/2` na partida.
3. Saída do driver ("lock"): em vez de `FFF8 = 0x20`, `FFFD/E = 0/1`, `FFF9 = 0`, manter `FFF8 = 1` e `FFFD/E = 4/5`.
   O resto do driver (SD, FRAM, carga, disparo) é o mesmo.
4. Extras naturais de um sistema: "iniciar o jogo que já está na flash" sem regravar; opção de atualizar o sistema
   (para poder voltar ao `os-v9.mso` sem depender do sistema de reserva).

## Como validar antes de qualquer gravação real
- Simulador com a área de sistema e os registradores acima; partir do estado que o atualizador deixa.
- Rodar o próprio `os-v9.mso` no simulador e mandá-lo instalar o `gearmenu.mso` pelo "Update OS": prova a instalação
  com o código real do atualizador.
- Carga de jogo do Gear Menu-sistema comparada com a do `os-v9` (mesmo teste diferencial).
- Caminho de volta: Gear Menu-sistema instalando o `os-v9.mso`.

## Riscos que a simulação não cobre
- O programa de boot e o sistema de reserva (páginas 00-03) não foram lidos da fita do Hudson; `ref/ggflashcart/sysdump`
  serve para copiá-los sem gravar nada.
- Antes de instalar: confirmar na fita que Direita+2 abre o sistema de reserva e que ele lista `os-v9.mso`.

## O que já está validado no simulador (`make test`)
- `tools/test_os.py`: o `.mso` parte como sistema (FFFA/FFFB = 0, páginas 4/5), lista o cartão, carrega um jogo
  (flash == arquivo, registro, disparo, área de sistema intacta) e, depois de "desligar e ligar", volta sozinho e
  dispara o jogo já gravado ("Jogo na flash" no menu rápido) sem regravar nada.
- `tools/test_install.py`: o os-v9 real, rodando como sistema no simulador, abre `GEARMENU.MSO`, executa "Update OS"
  (no menu do arquivo a 1ª opção é "Cancel"; "Update OS" é a de baixo), grava 32768 bytes nas páginas 04-05, apaga só o
  setor 0x10000 da área de sistema, não toca nas páginas 00-03, e o console reinicia no Gear Menu.

- `tools/test_install.py` com `ref/os-v8.mso`: o atualizador da v8 (versão da reserva da fita) instala o `gearmenu.mso`
  e também o `os-v9.mso` por cima (caminho de volta), com o mesmo resultado.

## Visto na fita do Hudson (01/12/2026, fotos)
- Ligando com Direita+2: "Device Info" mostra `OS Version: 8`, `CPLD Version: 3`, `Asm date: 24.10.2018`. Na partida normal
  (sem botões) o mesmo menu mostra `OS Version: 9`. Ou seja: a reserva existe, é a v8, e Direita+2 abre ela.

## Passo a passo para instalar (só com decisão do Hudson)
1. Antes: rodar o Gear Menu como jogo na fita e confirmar que Direita+2 abre o sistema de reserva.
2. Pilhas novas ou fonte. No cartão, na raiz: `gearmenu.mso` e `os-v9.mso` (este é a volta).
3. No menu de fábrica: destacar `gearmenu.mso`, botão 1, descer até "Update OS", botão 1. Não desligar.
4. Para voltar: ligar com Direita+2 (sistema de reserva), escolher `os-v9.mso`, "Update OS".

## Não feito
- O Gear Menu-sistema não tem "atualizar sistema" próprio: a volta ao os-v9 depende do sistema de reserva.
  (Implementar exige gravar a área de sistema pelo meu código; só com teste diferencial contra `ram_os_update`.)
- Sem abertura SEGA nessa variante (não cabe em 32 KB).

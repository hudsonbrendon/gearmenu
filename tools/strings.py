"""Tabela dos textos do menu (português, inglês, espanhol). Depois de editar, rode este arquivo: ele reescreve S[] em
src/themes.c e o enum em src/ui.h, na mesma ordem, então os três idiomas nunca ficam desalinhados.
A fonte só tem ASCII (sem acentos) e a tela tem 20 letras de largura.
uso: strings.py"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

STR = [   # (id, português, inglês, espanhol)
    ('S_HINT', '1:ABRIR 2:VOLTA ST:+', '1:OPEN  2:BACK  ST:+', '1:ABRIR 2:ATRAS ST:+'),
    ('S_HINT_ROOT', '1:ABRIR        ST:+', '1:OPEN         ST:+', '1:ABRIR        ST:+'),
    ('S_EMPTY', 'PASTA VAZIA', 'EMPTY FOLDER', 'CARPETA VACIA'),
    ('S_READING', 'LENDO...', 'READING...', 'LEYENDO...'),
    ('S_NOCARD', 'SEM CARTAO SD', 'NO SD CARD', 'SIN TARJETA SD'),
    ('S_RDERR', 'ERRO DE LEITURA', 'READ ERROR', 'ERROR DE LECTURA'),
    ('S_FAT32', 'USE FAT32', 'USE FAT32', 'USA FAT32'),
    ('S_RETRY', '1: tentar de novo', '1: try again', '1: reintentar'),
    ('S_PLAYHINT', '1:JOGAR     2:VOLTAR', '1:PLAY       2:BACK', '1:JUGAR     2:ATRAS'),
    ('S_LOADING', 'CARREGANDO', 'LOADING', 'CARGANDO'),
    ('S_SAVING', 'Guardando o save...', 'Storing the save...', 'Guardando partida..'),
    ('S_NOPOWER', 'Nao desligue', 'Do not power off', 'No apagues'),
    ('S_BIG', 'MAIOR QUE 1 MB', 'LARGER THAN 1 MB', 'MAYOR QUE 1 MB'),
    ('S_FRAG', 'MUITO FRAGMENTADO', 'TOO FRAGMENTED', 'MUY FRAGMENTADO'),
    ('S_DEMO', 'MODO DEMONSTRACAO', 'DEMO MODE', 'MODO DEMOSTRACION'),
    ('S_DEMO1', 'Sem a fita: nada foi', 'No cartridge: none', 'Sin cartucho: no se'),
    ('S_DEMO2', 'gravado.', 'was written.', 'grabo nada.'),
    ('S_BACK', '2:VOLTAR', '2:BACK', '2:ATRAS'),
    ('S_THEME', 'Tema', 'Theme', 'Tema'),
    ('S_LANG', 'Idioma', 'Language', 'Idioma'),
    ('S_INTRO', 'Abertura', 'Intro', 'Intro'),
    ('S_RECENT', 'Recentes', 'Recent', 'Recientes'),
    ('S_FAV', 'Favoritos', 'Favourites', 'Favoritos'),
    ('S_STORE', 'Guardar save', 'Store save', 'Guardar partida'),
    ('S_CARD', 'Cartao', 'Card', 'Tarjeta'),
    ('S_ABOUT', 'Sobre', 'About', 'Acerca de'),
    ('S_SOUND', 'Som', 'Sound', 'Sonido'),
    ('S_MUSIC', 'Musica', 'Music', 'Musica'),
    ('S_COLL', 'Colecoes', 'Collections', 'Colecciones'),
    ('S_RANDOM', 'Aleatorio', 'Random game', 'Al azar'),
    ('S_YES', 'Sim', 'Yes', 'Si'),
    ('S_NO', 'Nao', 'No', 'No'),
    ('S_LANGNAME', 'Portugues', 'English', 'Espanol'),
    ('S_MENU', 'MENU', 'MENU', 'MENU'),
    ('S_STORED', 'Save guardado', 'Save stored', 'Partida guardada'),
    ('S_NOSAVE', 'Sem save a guardar', 'No save to store', 'Nada que guardar'),
    ('S_AB1', 'Firmware livre para', 'Free firmware for', 'Firmware libre para'),
    ('S_AB2', 'Flash Gear / EDGG', 'Flash Gear / EDGG', 'Flash Gear / EDGG'),
    ('S_AB3', 'por Hudson Brendon', 'by Hudson Brendon', 'por Hudson Brendon'),
    ('S_MHINT', '<>:MUDA 1:OK 2:SAI', '<>:SET 1:OK 2:EXIT', '<>:CAMBIA 1:OK 2:SAL'),
    ('S_STOREFAIL', 'Falha ao guardar', 'Could not store', 'Error al guardar'),
    ('S_FOLDER', 'pasta', 'folder', 'carpeta'),
    ('S_DEMOTAG', 'DEMO', 'DEMO', 'DEMO'),
    ('S_NOTFOUND', 'NAO ESTA NO CARTAO', 'NOT ON THE CARD', 'NO ESTA EN TARJETA'),
    ('S_NONE', '(vazio)', '(empty)', '(vacio)'),
    ('S_ISFAV', '* Favorito', '* Favourite', '* Favorito'),
    ('S_FAVFULL', 'Favoritos: cheio', 'Favourites: full', 'Favoritos: lleno'),
    ('S_GAMEHINT', '1:JOGA 2:VOLTA ST:*', '1:PLAY 2:BACK ST:*', '1:JUGAR 2:ATRAS ST:*'),
    ('S_LISTHINT', '1:ABRIR     2:VOLTAR', '1:OPEN       2:BACK', '1:ABRIR     2:ATRAS'),
    ('S_FAVHINT', 'ST: favorito', 'ST: favourite', 'ST: favorito'),
    ('S_CHEATS', 'CHEATS', 'CHEATS', 'TRUCOS'),
    ('S_CHTHINT', '1:LIGA      2:VOLTAR', '1:TOGGLE     2:BACK', '1:ACTIVA    2:ATRAS'),
    ('S_CHTDOWN', 'Baixo: cheats', 'Down: cheats', 'Abajo: trucos'),
    ('S_RESUME', 'Jogo na flash', 'Game in flash', 'Juego en flash'),
    ('S_NOGAME', 'Flash sem jogo', 'No game in flash', 'Flash sin juego'),
    ('S_PLAYER1', '1 jogador', '1 player', '1 jugador'),
    ('S_PLAYERS', ' jogadores', ' players', ' jugadores'),
    ('S_LOADGAME', 'Carregando o jogo...', 'Loading the game...', 'Cargando el juego..'),
    ('S_MOSTPLAYED', 'Mais jogados', 'Most played', 'Mas jugados'),
    ('S_PHOTOS', 'Direita: fotos', 'Right: pictures', 'Derecha: fotos'),
    ('S_TITLESCR', 'Tela de titulo', 'Title screen', 'Pantalla de titulo'),
    ('S_INGAME', 'Em jogo', 'In game', 'En juego'),
    ('S_PHOTOHINT', '<>:TROCA   2:VOLTAR', '<>:SWITCH    2:BACK', '<>:CAMBIA   2:ATRAS'),
    ('S_COPYDOWN', 'Esquerda: copias', 'Left: save copies', 'Izquierda: copias'),
    ('S_COPIES', 'COPIAS DO SAVE', 'SAVE COPIES', 'COPIAS DE PARTIDA'),
    ('S_NEWCOPY', 'Nova copia', 'New copy', 'Nueva copia'),
    ('S_COPY', 'Copia ', 'Copy ', 'Copia '),
    ('S_COPYHINT', '1:OK ST:APAGA 2:SAI', '1:OK ST:DEL  2:BACK', '1:OK ST:BORRA 2:SAL'),
    ('S_COPIED', 'Copia guardada', 'Copy stored', 'Copia guardada'),
    ('S_RESTORED', 'Save restaurado', 'Save restored', 'Partida restaurada'),
    ('S_DELETED', 'Copia apagada', 'Copy deleted', 'Copia borrada'),
    ('S_NOSPACE', 'Sem espaco', 'No space left', 'Sin espacio'),
    ('S_NOSRM', 'Jogo sem .srm', 'Game has no .srm', 'Juego sin .srm'),
    ('S_ASKRESTORE', 'Restaurar? 1:SIM', 'Restore? 1:YES', 'Restaurar? 1:SI'),
    ('S_ASKDEL', 'Apagar? 1:SIM', 'Delete? 1:YES', 'Borrar? 1:SI'),
    ('S_SEARCH', 'Buscar', 'Search', 'Buscar'),
    ('S_KBHINT', '1:+  2:APAGA  ST:OK', '1:+  2:DEL  ST:FIND', '1:+  2:BORRA  ST:OK'),
    ('S_NOMATCH', 'Nada encontrado', 'Nothing found', 'Sin resultados'),
    ('S_DESC', 'DESCRICAO', 'DESCRIPTION', 'DESCRIPCION'),
    ('S_DESCUP', 'Cima: descricao', 'Up: description', 'Arriba: descripcion'),
    ('S_DESCHINT', '^v:ROLA    2:VOLTAR', '^v:SCROLL     2:BACK', '^v:MUEVE   2:ATRAS'),
    ('S_PLAYED', 'Jogado ', 'Played ', 'Jugado '),
]


def main():
    for sid, *txt in STR:
        for s in txt:
            assert len(s) <= 20 and all(32 <= ord(c) < 127 for c in s), (sid, s)
    rows = ['    {' + ', '.join('"%s"' % t[col + 1] for t in STR) + '},' for col in range(3)]
    p = ROOT / 'src/themes.c'; t = p.read_text(); a = t.index('/* textos: [idioma][id]')
    p.write_text(t[:a] + '/* textos: [idioma][id]: português, inglês, espanhol (gerados da tabela em tools/strings.py) */\n'
                 'const char *const S[N_LANG][N_STR] = {\n' + '\n'.join(rows) + '\n};\n')
    p = ROOT / 'src/ui.h'; u = p.read_text(); a = u.index('#define N_STR'); b = u.index('};', a) + 2
    enum, row = 'enum {\n', '      '
    for sid, *_ in STR:
        if len(row) + len(sid) + 2 > 118: enum += row + '\n'; row = '      '
        row += ' ' + sid + ','
    p.write_text(u[:a] + '#define N_STR %d\n' % len(STR) + enum + row.rstrip(',') + ' };' + u[b:])
    print('%d textos x 3 idiomas' % len(STR))


if __name__ == '__main__':
    main()

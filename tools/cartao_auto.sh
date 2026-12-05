#!/bin/sh
# Gear Menu: atualização automática do cartão. O launchd chama este script a cada volume montado (StartOnMount);
# ele só age no cartão do Gear Menu (gearmenu.gg e SAVE/ na raiz):
#  1. cópia dos saves (SAVE/ e GEARMENU/saves.gmc) com histórico em $GEARMENU_BACKUP/<data-hora>/, só quando algo mudou;
#     arquivos iguais aos da cópia anterior viram links para ela e não ocupam espaço;
#  2. tools/cartao.py: firmware, pastas em ordem, capas, fotos, informações, coleções, cheats e temas;
#  3. confere o sistema de arquivos, ejeta e avisa que já pode tirar o cartão.
# Liga e desliga com "make card-auto-on" e "make card-auto-off". Registro em ~/Library/Logs/gearmenu-card.log.
REPO=${GEARMENU_REPO:?}
PY=${GEARMENU_PY:-python3}
BK=${GEARMENU_BACKUP:-$HOME/Documents/Backups/GameGear-saves}

notify() { osascript -e "display notification \"$2\" with title \"Gear Menu\" subtitle \"$1\"" >/dev/null 2>&1; }

V=
for d in /Volumes/*; do
    if [ -f "$d/gearmenu.gg" ] && [ -d "$d/SAVE" ]; then V=$d; break; fi
done
[ -n "$V" ] || exit 0
if ! ls "$V/SAVE" >/dev/null 2>&1; then          # o macOS pede permissão para volumes removíveis uma vez por app
    notify "Sem permissão" "Ajustes > Privacidade > Arquivos e Pastas: libere Volumes Removíveis para Gear Menu Cartao."
    echo "sem permissão para ler $V"; exit 1
fi
LOCK=/tmp/gearmenu-card.lock
mkdir "$LOCK" 2>/dev/null || { echo "$(date '+%Y-%m-%d %H:%M:%S') $V: leitura ok; outra atualização já está rodando"; exit 0; }
trap 'rmdir "$LOCK"' EXIT
sleep 3                                          # deixa o volume terminar de montar
echo "=== $(date '+%Y-%m-%d %H:%M:%S') $V"
notify "Cartão encontrado" "Guardando os saves e atualizando..."

mkdir -p "$BK" || { notify "Falhou" "Não consegui criar $BK"; exit 1; }
LAST=$(ls -1d "$BK"/2* 2>/dev/null | tail -1)
NEW="$BK/$(date +%Y%m%d-%H%M%S)"
SRC="$V/SAVE"
[ -f "$V/GEARMENU/saves.gmc" ] && SRC="$SRC $V/GEARMENU/saves.gmc"
mkdir -p "$NEW"
# shellcheck disable=SC2086
if ! rsync -a ${LAST:+--link-dest="$LAST"} $SRC "$NEW/"; then
    notify "Falhou" "A cópia dos saves não terminou: o cartão não foi alterado."; exit 1
fi
if [ -n "$LAST" ] && diff -rq "$LAST" "$NEW" >/dev/null 2>&1; then
    rm -rf "$NEW"; echo "saves iguais aos de $(basename "$LAST")"
else
    echo "saves copiados para $NEW"
fi

cd "$REPO" || exit 1
if ! "$PY" -I tools/cartao.py "$V" --painel "$BK"; then
    notify "Falhou" "tools/cartao.py deu erro: veja ~/Library/Logs/gearmenu-card.log"; exit 1
fi

sync
dot_clean -m "$V" 2>/dev/null
DEV=$(diskutil info "$V" | awk '/Device Node/ {print $3}')
diskutil unmount "$V" >/dev/null 2>&1 || diskutil unmount force "$V"
if ! diskutil verifyVolume "$DEV"; then
    notify "Atenção" "O sistema de arquivos do cartão acusou erro: veja o registro antes de usar."; exit 1
fi
diskutil eject "$(echo "$DEV" | sed 's/s[0-9]*$//')" >/dev/null 2>&1
echo "pronto"
notify "Cartão pronto" "Já pode tirar. Resumo em $BK/painel.html"

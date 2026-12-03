"""Liga ou desliga a atualização automática do cartão (macOS): um LaunchAgent que, a cada volume montado, abre o app
"Gear Menu Cartao" (em ~/Applications), que roda tools/cartao_auto.sh. O script só age no cartão do Gear Menu.
O app existe porque o macOS só deixa ler um cartão SD (volume removível) quem recebeu permissão, e a permissão é dada
a um app: na primeira vez aparece o pedido; um script solto, rodado pelo launchd, seria barrado sem pedido.
uso: cartao_auto.py on [PASTA_DOS_BACKUPS] | off | status"""
import os, plistlib, subprocess, sys
from pathlib import Path

LABEL = 'com.github.gearmenu.card'
PLIST = Path.home() / 'Library/LaunchAgents' / (LABEL + '.plist')
REPO = Path(__file__).resolve().parent.parent
DOMAIN = 'gui/%d' % os.getuid()
APP = Path.home() / 'Applications/Gear Menu Cartao.app'
LOG = Path.home() / 'Library/Logs/gearmenu-card.log'

def launchctl(*args):
    return subprocess.run(['launchctl', *args], capture_output=True, text=True)

def q(s): return "'" + str(s).replace("'", "'\\''") + "'"       # aspas do shell

def make_app(backup):
    env = 'GEARMENU_REPO=%s GEARMENU_PY=%s PATH=/usr/bin:/bin:/usr/sbin:/sbin' % (q(REPO), q(sys.executable))
    if backup: env += ' GEARMENU_BACKUP=%s' % q(Path(backup).expanduser())
    cmd = '%s /bin/sh %s >> %s 2>&1' % (env, q(REPO / 'tools/cartao_auto.sh'), q(LOG))
    script = 'do shell script "%s"' % cmd.replace('\\', '\\\\').replace('"', '\\"')
    APP.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(['rm', '-rf', str(APP)], check=True)
    subprocess.run(['osacompile', '-o', str(APP), '-e', script], check=True)
    info = APP / 'Contents/Info.plist'; d = plistlib.loads(info.read_bytes())
    d.update({'LSUIElement': True, 'CFBundleIdentifier': LABEL, 'CFBundleName': 'Gear Menu Cartao',
              'NSRemovableVolumesUsageDescription': 'Guardar os saves e atualizar o cartão do Gear Menu.'})
    info.write_bytes(plistlib.dumps(d))
    subprocess.run(['codesign', '--force', '--deep', '-s', '-', str(APP)], check=True, capture_output=True)

def on(backup=None):
    make_app(backup)
    PLIST.parent.mkdir(parents=True, exist_ok=True)
    PLIST.write_bytes(plistlib.dumps({
        'Label': LABEL, 'ProgramArguments': ['/usr/bin/open', '-g', '-a', str(APP)], 'StartOnMount': True}))
    launchctl('bootout', DOMAIN, str(PLIST))
    r = launchctl('bootstrap', DOMAIN, str(PLIST))
    if r.returncode: sys.exit('launchctl bootstrap falhou: ' + r.stderr.strip())
    print('ligado: ao plugar o cartão, o Mac guarda os saves, atualiza o cartão e ejeta (registro em %s)' % LOG)

def off():
    launchctl('bootout', DOMAIN, str(PLIST))
    PLIST.unlink(missing_ok=True)
    subprocess.run(['rm', '-rf', str(APP)])
    print('desligado')

def status():
    r = launchctl('print', '%s/%s' % (DOMAIN, LABEL))
    print('ligado' if r.returncode == 0 else 'desligado')

if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'status'
    {'on': lambda: on(sys.argv[2] if len(sys.argv) > 2 else None), 'off': off, 'status': status}[cmd]()

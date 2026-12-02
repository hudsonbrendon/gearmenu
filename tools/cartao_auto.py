"""Liga ou desliga a atualização automática do cartão (macOS): um LaunchAgent que roda tools/cartao_auto.sh a cada
volume montado. O script só age no cartão do Gear Menu.
uso: cartao_auto.py on [PASTA_DOS_BACKUPS] | off | status"""
import os, plistlib, subprocess, sys
from pathlib import Path

LABEL = 'com.github.gearmenu.card'
PLIST = Path.home() / 'Library/LaunchAgents' / (LABEL + '.plist')
REPO = Path(__file__).resolve().parent.parent
DOMAIN = 'gui/%d' % os.getuid()

def launchctl(*args):
    return subprocess.run(['launchctl', *args], capture_output=True, text=True)

def on(backup=None):
    env = {'GEARMENU_REPO': str(REPO), 'GEARMENU_PY': sys.executable, 'PATH': '/usr/bin:/bin:/usr/sbin:/sbin'}
    if backup: env['GEARMENU_BACKUP'] = str(Path(backup).expanduser())
    PLIST.parent.mkdir(parents=True, exist_ok=True)
    log = str(Path.home() / 'Library/Logs/gearmenu-card.log')
    PLIST.write_bytes(plistlib.dumps({
        'Label': LABEL, 'ProgramArguments': ['/bin/sh', str(REPO / 'tools/cartao_auto.sh')],
        'StartOnMount': True, 'EnvironmentVariables': env, 'StandardOutPath': log, 'StandardErrorPath': log}))
    launchctl('bootout', DOMAIN, str(PLIST))
    r = launchctl('bootstrap', DOMAIN, str(PLIST))
    if r.returncode: sys.exit('launchctl bootstrap falhou: ' + r.stderr.strip())
    print('ligado: ao plugar o cartão, o Mac guarda os saves, atualiza o cartão e ejeta (registro em %s)' % log)

def off():
    launchctl('bootout', DOMAIN, str(PLIST))
    PLIST.unlink(missing_ok=True)
    print('desligado')

def status():
    r = launchctl('print', '%s/%s' % (DOMAIN, LABEL))
    print('ligado' if r.returncode == 0 else 'desligado')

if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'status'
    {'on': lambda: on(sys.argv[2] if len(sys.argv) > 2 else None), 'off': off, 'status': status}[cmd]()

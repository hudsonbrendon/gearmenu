"""Cliente mínimo do servidor MCP (HTTP) do Gearsystem, para validar o firmware num emulador de verdade.
Subir antes: /Applications/Gearsystem.app/Contents/MacOS/gearsystem --headless --mcp-http --mcp-http-port 7791 ROM
uso como módulo: g = Gearsys(); g.call('get_screenshot'); g.shot('x.png'); g.press('1')"""
import base64, json, time, urllib.request

class Gearsys:
    def __init__(self, port=7791):
        self.url = 'http://127.0.0.1:%d/mcp' % port; self.n = 0
        self.rpc('initialize', {'protocolVersion': '2025-03-26', 'capabilities': {}, 'clientInfo': {'name': 'gearmenu', 'version': '0.1'}})

    def rpc(self, method, params):
        self.n += 1
        req = urllib.request.Request(self.url, json.dumps({'jsonrpc': '2.0', 'id': self.n, 'method': method, 'params': params}).encode(),
                                     {'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream'})
        body = urllib.request.urlopen(req, timeout=20).read().decode()
        if not body.lstrip().startswith('{'): body = body.split('data:', 1)[1]
        return json.loads(body)

    def call(self, name, **args):
        r = self.rpc('tools/call', {'name': name, 'arguments': args})
        return r.get('result', r)

    def tools(self):
        return self.rpc('tools/list', {})['result']['tools']

    def shot(self, path):
        for c in self.call('get_screenshot').get('content', []):
            if c.get('type') == 'image':
                open(path, 'wb').write(base64.b64decode(c['data'])); return path
        return None

    def press(self, button, hold=0.12, settle=0.35):
        self.call('controller_button', player=1, button=button, action='press'); time.sleep(hold)
        self.call('controller_button', player=1, button=button, action='release'); time.sleep(settle)

if __name__ == '__main__':
    g = Gearsys()
    for t in g.tools():
        if t['name'] in ('controller_button', 'get_screenshot', 'load_media', 'debug_step_frame', 'get_media_info'):
            print(t['name'], json.dumps(t.get('inputSchema', {}).get('properties', {}))[:400])

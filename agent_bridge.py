#!/usr/bin/env python3
'''
Instinct PC Bridge
==================

A tiny local HTTP server that lets your Instinct agent run commands on this
computer while you keep the window open.

* Listens on 127.0.0.1 only. Nothing is exposed until you also start a tunnel.
* Every command is printed in the window and appended to commands.log.
* The access token is generated once, stored in token.txt, and never leaves
  this folder. Do not commit token.txt anywhere.
* The control panel (index.html) is served from here, so open
  http://127.0.0.1:8787/?k=<panel key> to see the link, the token and the
  commands as they happen. The panel key is in panel.key.

Run:  python agent_bridge.py
'''

import datetime
import json
import os
import secrets
import time
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

HOST = '127.0.0.1'
PORT = 8787
TIMEOUT = 120

BASE = os.path.dirname(os.path.abspath(__file__))
TOKEN_FILE = os.path.join(BASE, 'token.txt')
LOG_FILE = os.path.join(BASE, 'commands.log')
CHAT_FILE = os.path.join(BASE, 'chat.log')
READY_FILE = os.path.join(BASE, 'ready.txt')
PANEL_FILE = os.path.join(BASE, 'index.html')
KEY_FILE = os.path.join(BASE, 'panel.key')


def _read(path):
    try:
        with open(path, 'r', encoding='utf-8') as fh:
            return fh.read()
    except Exception:
        return ''


def load_token():
    token = _read(TOKEN_FILE).strip()
    if token:
        return token
    token = secrets.token_urlsafe(24)
    with open(TOKEN_FILE, 'w', encoding='utf-8') as fh:
        fh.write(token)
    return token


def load_key():
    key = _read(KEY_FILE).strip()
    if key:
        return key
    key = secrets.token_urlsafe(16)
    with open(KEY_FILE, 'w', encoding='utf-8') as fh:
        fh.write(key)
    return key


TOKEN = load_token()
PANEL_KEY = load_key()


def log(line):
    stamp = datetime.datetime.now().strftime('%H:%M:%S')
    text = '[' + stamp + '] ' + line
    try:
        print(text, flush=True)
    except Exception:
        pass
    try:
        with open(LOG_FILE, 'a', encoding='utf-8') as fh:
            fh.write(text + '\n')
        trim_log()
    except Exception:
        pass


LOG_MAX_BYTES = 200000
LOG_KEEP_LINES = 300


def _decode(data):
    """Decode console output: UTF-8 first, then the Arabic and OEM code pages."""
    if not data:
        return ''
    for enc in ('utf-8', 'cp1256', 'cp437', 'cp1252'):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode('utf-8', errors='replace')


def trim_log():
    """Keep commands.log small: once it passes the cap, keep the newest lines only."""
    try:
        if os.path.getsize(LOG_FILE) <= LOG_MAX_BYTES:
            return
        with open(LOG_FILE, encoding='utf-8', errors='replace') as fh:
            lines = fh.read().splitlines()
        keep = lines[-LOG_KEEP_LINES:]
        with open(LOG_FILE, 'w', encoding='utf-8') as fh:
            fh.write('\n'.join(keep) + '\n')
    except Exception:
        pass


def stop_tunnel():
    """Close the Cloudflare quick tunnel. The bridge itself keeps running."""
    killed = False
    try:
        if os.name == 'nt':
            subprocess.run('taskkill /F /IM cloudflared.exe', shell=True,
                           capture_output=True, timeout=20)
        else:
            subprocess.run('pkill -f cloudflared', shell=True,
                           capture_output=True, timeout=20)
        killed = True
    except Exception:
        killed = False
    try:
        if os.path.exists(READY_FILE):
            os.remove(READY_FILE)
    except Exception:
        pass
    log('TUNNEL CLOSED by the panel' if killed else 'TUNNEL CLOSE FAILED')
    return killed


def tunnel_link():
    for line in _read(READY_FILE).splitlines():
        if line.upper().startswith('LINK:'):
            return line.split(':', 1)[1].strip()
    return ''


def recent_log(limit=15):
    lines = [l for l in _read(LOG_FILE).splitlines() if l.strip()]
    return lines[-limit:]


CHAT_KEEP = 200


def add_chat(who, text):
    """Append one chat line. who is 'you' (the person at the PC) or 'layla'."""
    text = (text or '').strip()
    if not text:
        return False
    entry = {'ts': datetime.datetime.now().strftime('%H:%M'), 'who': who, 'text': text[:4000]}
    try:
        with open(CHAT_FILE, 'a', encoding='utf-8') as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + '\n')
        lines = _read(CHAT_FILE).splitlines()
        if len(lines) > CHAT_KEEP:
            with open(CHAT_FILE, 'w', encoding='utf-8') as fh:
                fh.write('\n'.join(lines[-CHAT_KEEP:]) + '\n')
        return True
    except Exception:
        return False


def recent_chat(limit=60):
    out = []
    for line in _read(CHAT_FILE).splitlines()[-limit:]:
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except Exception:
            continue
    return out


LAST_AGENT = 0.0
LAST_AWAKE = 0.0

class Handler(BaseHTTPRequestHandler):
    def _send(self, code, payload, ctype='application/json; charset=utf-8'):
        if isinstance(payload, (dict, list)):
            body = json.dumps(payload, ensure_ascii=False).encode('utf-8')
        elif isinstance(payload, bytes):
            body = payload
        else:
            body = str(payload).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _authorised(self):
        ok = self.headers.get('X-Token', '') == TOKEN
        if ok:
            global LAST_AGENT
            LAST_AGENT = time.time()
        return ok

    def _query(self):
        return parse_qs(urlparse(self.path).query)

    def do_GET(self):
        path = urlparse(self.path).path
        key = self._query().get('k', [''])[0]

        if path in ('/', '/index.html'):
            page = _read(PANEL_FILE)
            if not page:
                return self._send(200, '<h1>index.html is missing next to agent_bridge.py</h1>',
                                  'text/html; charset=utf-8')
            return self._send(200, page, 'text/html; charset=utf-8')

        if path == '/status':
            if not key or key != PANEL_KEY:
                return self._send(401, {'error': 'bad panel key'})
            return self._send(200, {
                'ok': True,
                'link': tunnel_link(),
                'token': TOKEN,
                'host': os.environ.get('COMPUTERNAME', ''),
                'log': recent_log(),
            })

        if path == '/chat':
            if not key or key != PANEL_KEY:
                return self._send(401, {'error': 'bad panel key'})
            return self._send(200, {'messages': recent_chat(),
                                    'awake': (time.time() - LAST_AWAKE) < 12})

        if not self._authorised():
            return self._send(401, {'error': 'bad token'})
        return self._send(200, {'ok': True, 'host': os.environ.get('COMPUTERNAME', '')})

    def do_POST(self):
        path = urlparse(self.path).path
        if path == '/awake':
            if not self._authorised():
                return self._send(401, {'error': 'bad token'})
            global LAST_AWAKE
            LAST_AWAKE = time.time()
            return self._send(200, {'ok': True, 'messages': recent_chat()})
        if path == '/say':
            if self._query().get('k', [''])[0] != PANEL_KEY:
                return self._send(401, {'error': 'bad panel key'})
            length = int(self.headers.get('Content-Length', '0'))
            try:
                data = json.loads(self.rfile.read(length) or b'{}')
            except Exception:
                return self._send(400, {'error': 'bad json'})
            ok = add_chat('you', data.get('text', ''))
            return self._send(200, {'ok': ok})
        if path == '/reply':
            if not self._authorised():
                return self._send(401, {'error': 'bad token'})
            length = int(self.headers.get('Content-Length', '0'))
            try:
                data = json.loads(self.rfile.read(length) or b'{}')
            except Exception:
                return self._send(400, {'error': 'bad json'})
            ok = add_chat('layla', data.get('text', ''))
            return self._send(200, {'ok': ok})
        if path == '/stop-tunnel':
            if self._query().get('k', [''])[0] != PANEL_KEY:
                return self._send(401, {'error': 'bad panel key'})
            ok = stop_tunnel()
            return self._send(200, {'ok': ok, 'link': ''})
        if not self._authorised():
            return self._send(401, {'error': 'bad token'})
        length = int(self.headers.get('Content-Length', '0'))
        try:
            data = json.loads(self.rfile.read(length) or b'{}')
        except Exception:
            return self._send(400, {'error': 'bad json'})
        cmd = data.get('cmd', '')
        cwd = data.get('cwd') or os.path.expanduser('~')
        if not cmd:
            return self._send(400, {'error': 'no cmd'})
        log('RUN  ' + cmd.replace('\n', ' ; ')[:500])
        try:
            full = 'chcp 65001>nul & ' + cmd
            proc = subprocess.run(
                full, shell=True, cwd=cwd, timeout=TIMEOUT,
                capture_output=True, text=False,
                stdin=subprocess.DEVNULL,
            )
            log('DONE rc=' + str(proc.returncode))
            return self._send(200, {
                'rc': proc.returncode,
                'out': _decode(proc.stdout)[-20000:],
                'err': _decode(proc.stderr)[-8000:],
            })
        except subprocess.TimeoutExpired:
            log('TIMEOUT')
            return self._send(200, {'rc': None, 'out': '', 'err': 'timeout after ' + str(TIMEOUT) + 's'})
        except Exception as exc:
            log('ERROR ' + str(exc))
            return self._send(200, {'rc': None, 'out': '', 'err': str(exc)})

    def log_message(self, *args):
        pass


def main():
    print('Instinct PC Bridge')
    print('Listening on http://' + HOST + ':' + str(PORT))
    print('Token (keep it secret): ' + TOKEN)
    print('Panel: http://' + HOST + ':' + str(PORT) + '/?k=' + PANEL_KEY)
    print('Every command will be printed here and saved to commands.log')
    print('Press Ctrl+C or close this window to stop.')
    print('')
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()


if __name__ == '__main__':
    main()

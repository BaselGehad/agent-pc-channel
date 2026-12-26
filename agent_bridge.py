#!/usr/bin/env python3
'''
Agent PC Channel
================

A tiny local HTTP server that lets an AI agent run commands on this computer
while you keep the window open. It works with any agent: the agent only needs
the public link and the token.

* Listens on 127.0.0.1 only. Nothing is exposed until you also start a tunnel.
* Two tunnels are supported, Cloudflare and ngrok, and both can run at once.
  The panel shows one tab per tunnel with its own link.
* Every command is printed in the window and appended to commands.log.
* The access token is generated once, stored in token.txt, and never leaves
  this folder. Do not commit token.txt anywhere.
* The control panel (index.html) is served from here, so open
  http://127.0.0.1:8787/?k=<panel key> to see the links, the token and the
  commands as they happen. The panel key is in panel.key.

Run:  python agent_bridge.py
'''

import datetime
import glob
import json
import os
import re
import secrets
import shutil
import sys
import time
import subprocess
import tempfile
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

HOST = '127.0.0.1'
PORT = 8787
TIMEOUT = 120

BASE = os.path.dirname(os.path.abspath(__file__))
TOKEN_FILE = os.path.join(BASE, 'token.txt')
LOG_FILE = os.path.join(BASE, 'commands.log')
CHAT_FILE = os.path.join(BASE, 'chat.log')
CF_LOG = os.path.join(BASE, 'tunnel.log')
NGROK_LOG = os.path.join(BASE, 'ngrok.log')
PANEL_FILE = os.path.join(BASE, 'index.html')
KEY_FILE = os.path.join(BASE, 'panel.key')
# start.bat keeps its window open after the page opens. When a pick needs a
# program that is not installed, the bridge drops the pick and the missing
# program here, and that window asks the user about the download then.
NEED_FILE = os.path.join(tempfile.gettempdir(), 'agent-pc-channel-needs.txt')

NGROK_API = 'http://127.0.0.1:4040/api/tunnels'
CF_URL_RE = re.compile(r'https://[a-z0-9][a-z0-9-]*\.trycloudflare\.com')
NGROK_URL_RE = re.compile(r'https://[a-z0-9][a-z0-9.-]*\.ngrok(?:-free)?\.(?:app|dev|io)')
TUNNELS = ('cloudflare', 'ngrok')

# One channel per agent. The tunnel is fixed per agent; the token is new every time.
# Tunnels per agent, in the order they are tried. ngrok is the default for both;
# Instinct falls back to cloudflared when ngrok is missing or refuses to start.
AGENTS = {
    'instinct': {'name': 'Instinct', 'tunnels': ['ngrok', 'cloudflare']},
    'muse': {'name': 'Muse', 'tunnels': ['ngrok']},
}
PRESETS = {
    'instinct': {'tunnel': 'ngrok', 'port': PORT, 'new_token': True, 'autostart': True},
    'muse': {'tunnel': 'ngrok', 'port': PORT, 'new_token': True, 'autostart': True},
}
ACTIVE = None          # the agent whose channel is open, or None
ACTIVE_TUNNEL = None   # the tunnel that channel actually uses
CHANNEL_NOTE = ''      # a plain sentence when the page had to fall back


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


def new_token():
    """A fresh token for every channel. Written to token.txt."""
    global TOKEN
    TOKEN = secrets.token_urlsafe(24)
    try:
        with open(TOKEN_FILE, 'w', encoding='utf-8') as fh:
            fh.write(TOKEN)
    except Exception:
        pass
    return TOKEN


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


def _kill_posix(name):
    """Stop the tunnel program we started, and nothing else."""
    wanted = os.path.join(BASE, name)
    killed = False
    try:
        out = subprocess.run(['ps', '-eo', 'pid,args'], capture_output=True,
                             timeout=10).stdout.decode('utf-8', 'replace')
        for line in out.splitlines()[1:]:
            parts = line.strip().split(None, 1)
            if len(parts) != 2:
                continue
            pid, args = parts
            if wanted in args or args.split()[0] == name:
                try:
                    os.kill(int(pid), 15)
                    killed = True
                except Exception:
                    pass
    except Exception:
        pass
    return killed


def _kill(which):
    """Stop one tunnel program. The bridge itself keeps running."""
    try:
        if os.name == 'nt':
            exe = 'cloudflared.exe' if which == 'cloudflare' else 'ngrok.exe'
            subprocess.run('taskkill /F /IM ' + exe, shell=True,
                           capture_output=True, timeout=20)
        else:
            _kill_posix('cloudflared' if which == 'cloudflare' else 'ngrok')
        log('TUNNEL CLOSED (' + which + ')')
        return True
    except Exception:
        log('TUNNEL CLOSE FAILED (' + which + ')')
        return False


def stop_tunnel(which='all'):
    if which in ('all', ''):
        ok = True
        for name in TUNNELS:
            ok = _kill(name) and ok
        return ok
    if which not in TUNNELS:
        return False
    return _kill(which)


def _last_match(pattern, text):
    found = pattern.findall(text)
    return found[-1] if found else ''


def _ngrok_api_url():
    """The ngrok agent answers on its own local API while it is running."""
    try:
        with urllib.request.urlopen(NGROK_API, timeout=1.2) as resp:
            data = json.loads(resp.read().decode('utf-8', 'replace'))
        for item in data.get('tunnels', []):
            url = (item.get('public_url') or '').strip()
            if url.startswith('https://'):
                return url
    except Exception:
        pass
    return ''


_procs = {'at': 0.0, 'value': {}}


def _running_processes():
    """Which tunnel programs are running right now. Cached for a few seconds."""
    now = time.time()
    if now - _procs['at'] < 4:
        return _procs['value']
    text = ''
    try:
        if os.name == 'nt':
            text = subprocess.run(['tasklist', '/FO', 'CSV', '/NH'],
                                  capture_output=True, timeout=10).stdout.decode('utf-8', 'replace')
        else:
            text = subprocess.run(['ps', '-eo', 'args'],
                                  capture_output=True, timeout=10).stdout.decode('utf-8', 'replace')
    except Exception:
        text = ''
    low = text.lower()
    value = {}
    if low:
        value = {'cloudflare': 'cloudflared' in low, 'ngrok': 'ngrok' in low}
    _procs['at'] = now
    _procs['value'] = value
    return value


def tunnel_state():
    """Link and liveness for each tunnel. A dead tunnel reports no link."""
    procs = _running_processes()

    cf_link = _last_match(CF_URL_RE, _read(CF_LOG))
    cf_live = bool(cf_link) and procs.get('cloudflare', True)

    ng_api = _ngrok_api_url()
    ng_link = ng_api or _last_match(NGROK_URL_RE, _read(NGROK_LOG))
    ng_live = bool(ng_api) or (bool(ng_link) and procs.get('ngrok', True))

    return {
        'cloudflare': {'link': cf_link if cf_live else '', 'running': cf_live},
        'ngrok': {'link': ng_link if ng_live else '', 'running': ng_live},
    }


SCAN_BUDGET = 8                            # seconds, the whole search stops there
FOUND = {'ngrok': '', 'cloudflare': ''}     # resolved paths, once found
SCAN = {'running': False, 'started': 0.0, 'finished': 0.0}
SCAN_SKIP = {'windows', 'winsxs', '$recycle.bin', 'system volume information',
             'appdata', 'node_modules', '.git', 'programdata', 'recovery'}


# start.bat looks for the two programs first and passes the exact path it
# found here, so the page uses the same copy even when it sits somewhere
# shutil.which would not reach.
ENV_PATHS = {'ngrok': 'AGENT_PC_NGROK', 'cloudflare': 'AGENT_PC_CLOUDFLARED'}


def tool_names(which):
    if which == 'ngrok':
        return ['ngrok.exe', 'ngrok'] if os.name == 'nt' else ['ngrok']
    return ['cloudflared.exe', 'cloudflared'] if os.name == 'nt' else ['cloudflared']


def _search_dirs():
    """Folders worth looking in before scanning a whole drive."""
    home = os.path.expanduser('~')
    dirs = [BASE, home, os.path.join(home, 'ngrok')]
    for env in ('USERPROFILE', 'LOCALAPPDATA', 'APPDATA', 'ProgramFiles',
                'ProgramFiles(x86)', 'ProgramData'):
        value = os.environ.get(env)
        if value:
            dirs.append(value)
    for sub in ('Downloads', 'Desktop', 'Documents', 'Programs'):
        dirs.append(os.path.join(home, sub))
    out = []
    for d in dirs:
        if d and os.path.isdir(d) and d not in out:
            out.append(d)
    return out


def _quick_find(which):
    """PATH, this folder, and the usual download spots. Cheap enough per request."""
    if FOUND.get(which) and os.path.isfile(FOUND[which]):
        return FOUND[which]
    env_path = os.environ.get(ENV_PATHS.get(which, ''), '')
    if env_path and os.path.isfile(env_path):
        FOUND[which] = env_path
        return env_path
    names = tool_names(which)
    for name in names:
        path = shutil.which(name)
        if path:
            FOUND[which] = path
            return path
    for folder in _search_dirs():
        for name in names:
            path = os.path.join(folder, name)
            if os.path.isfile(path):
                FOUND[which] = path
                return path
    return ''


def _deep_scan(which, budget):
    """A short, bounded look: one level inside the usual folders, then a few
    levels down the user and program trees. Never a whole-drive walk."""
    names = tool_names(which)
    for folder in _search_dirs():
        try:
            for sub in os.listdir(folder)[:600]:
                sub_path = os.path.join(folder, sub)
                if os.path.isdir(sub_path):
                    for name in names:
                        path = os.path.join(sub_path, name)
                        if os.path.isfile(path):
                            return path
        except Exception:
            pass
    deadline = time.time() + budget
    roots = _search_dirs()
    max_depth = 4
    for root in roots:
        if time.time() > deadline:
            return ''
        base_depth = root.rstrip(os.sep).count(os.sep)
        try:
            for dirpath, dirnames, filenames in os.walk(root):
                if time.time() > deadline:
                    return ''
                depth = dirpath.rstrip(os.sep).count(os.sep) - base_depth
                if depth >= max_depth:
                    dirnames[:] = []
                else:
                    dirnames[:] = [d for d in dirnames if d.lower() not in SCAN_SKIP]
                for name in names:
                    if name in filenames:
                        return os.path.join(dirpath, name)
        except Exception:
            pass
    return ''


def start_scan(budget=SCAN_BUDGET):
    """Search for the tunnel programs in the background, so the page never waits."""
    if SCAN['running']:
        return False
    SCAN['running'] = True
    SCAN['started'] = time.time()

    def run():
        try:
            for which in ('ngrok', 'cloudflare'):
                if not _quick_find(which):
                    path = _deep_scan(which, budget)
                    if path:
                        FOUND[which] = path
                        log('FOUND ' + which + ' at ' + path)
        finally:
            SCAN['running'] = False
            SCAN['finished'] = time.time()
            log('SCAN DONE in %.1fs' % (time.time() - SCAN['started']))
    threading.Thread(target=run, daemon=True).start()
    return True


def preflight():
    """What the page needs. ngrok first, cloudflared as the optional stand-in."""
    ngrok_path = _quick_find('ngrok')
    cf_path = _quick_find('cloudflare')
    return {
        'python': {
            'ok': True,
            'version': '%d.%d.%d' % sys.version_info[:3],
            'url': 'https://www.python.org/downloads/windows/',
        },
        'ngrok': {
            'ok': bool(ngrok_path),
            'path': ngrok_path,
            'url': 'https://bin.equinox.io/c/bNyj1mQVY4c/ngrok-v3-stable-windows-amd64.zip',
        },
        'cloudflare': {
            'ok': bool(cf_path),
            'path': cf_path,
            'optional': True,
            'url': 'https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe',
        },
        'scan': {'running': SCAN['running'], 'finished': SCAN['finished']},
    }


def ngrok_config_paths():
    """Config locations in preference order, with the Store path after the usual one."""
    if os.name == 'nt':
        base = os.environ.get('LOCALAPPDATA') or os.path.expanduser('~')
        paths = [os.path.join(base, 'ngrok', 'ngrok.yml')]
        paths.extend(sorted(glob.glob(os.path.join(
            base, 'Packages', 'ngrok.ngrok_*', 'LocalCache', 'Local', 'ngrok', 'ngrok.yml'))))
        return paths
    return [os.path.join(os.path.expanduser('~'), '.config', 'ngrok', 'ngrok.yml')]


def ngrok_config_path():
    paths = ngrok_config_paths()
    return next((path for path in paths if 'authtoken' in _read(path)), paths[0])


def ngrok_has_token():
    """True once ngrok has an authtoken on this machine. Asked only once."""
    return any('authtoken' in _read(path) for path in ngrok_config_paths())


def save_ngrok_token(token):
    """Hand the authtoken to ngrok once. ngrok keeps it; we never store or log it."""
    token = (token or '').strip()
    if not token or len(token) < 20 or any(c.isspace() for c in token):
        return False
    path = _quick_find('ngrok') or tool_names('ngrok')[0]
    flags = 0x08000000 if os.name == 'nt' else 0
    try:
        proc = subprocess.run([path, 'config', 'add-authtoken', token], cwd=BASE,
                              capture_output=True, timeout=40, creationflags=flags)
        ok = (proc.returncode == 0) and ngrok_has_token()
    except Exception as exc:
        log('NGROK TOKEN FAILED: ' + str(exc))
        return False
    log('NGROK TOKEN SAVED' if ok else 'NGROK TOKEN REJECTED')
    return ok


def start_tunnel(which):
    """Start one tunnel program, hidden, logging to its own file."""
    exe = tool_names(which)[0]
    path = _quick_find(which) or exe
    logfile = CF_LOG if which == 'cloudflare' else NGROK_LOG
    try:
        if os.path.exists(logfile):
            os.remove(logfile)
    except Exception:
        pass
    if which == 'cloudflare':
        cmd = [path, 'tunnel', '--url', 'http://127.0.0.1:' + str(PORT), '--no-autoupdate', '--logfile', logfile]
    else:
        cmd = [path, 'http', '127.0.0.1:' + str(PORT), '--log', logfile, '--log-format=json']
    flags = 0
    if os.name == 'nt':
        flags = 0x08000000          # CREATE_NO_WINDOW: no console pops up
    try:
        subprocess.Popen(cmd, cwd=BASE, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                         creationflags=flags)
        log('TUNNEL START ' + which)
        return True
    except Exception as exc:
        log('TUNNEL START FAILED ' + which + ': ' + str(exc))
        return False


def channel_state():
    """What the panel needs: both agents, the active one, the token, the presets."""
    tunnels = tunnel_state()
    agents = {}
    for key, cfg in AGENTS.items():
        first = cfg['tunnels'][0]
        st = tunnels.get(first) or {'link': '', 'running': False}
        agents[key] = {
            'name': cfg['name'],
            'tunnel': first,
            'tunnels': cfg['tunnels'],
            'link': st['link'],
            'running': bool(st['running']),
        }
    active = ACTIVE if ACTIVE in AGENTS else None
    token = TOKEN if active else ''
    pf = preflight()
    return {
        'ok': True,
        'active': active,
        'active_tunnel': ACTIVE_TUNNEL if active else None,
        'note': CHANNEL_NOTE if active else '',
        'tunnels_available': {'cloudflare': pf['cloudflare']['ok'], 'ngrok': pf['ngrok']['ok']},
        'token': token,
        'agents': agents,
        'ngrok_needs_token': not ngrok_has_token(),
        'preflight': preflight(),
        'presets': PRESETS,
        'host': os.environ.get('COMPUTERNAME', ''),
        'log': recent_log(),
    }


def note_need(agent, tool):
    """Tell start.bat which program this pick needs and does not have."""
    try:
        with open(NEED_FILE, 'w', encoding='utf-8') as fh:
            fh.write(agent + ',' + tool + '\n')
    except Exception as exc:
        log('NEED NOTE FAILED: ' + str(exc))


def clear_need():
    """The pick went through, so there is nothing left to ask about."""
    try:
        os.remove(NEED_FILE)
    except OSError:
        pass


def open_channel(agent, fresh_token=False, tunnel=None):
    """Open the channel for one agent, on the first tunnel that works.

    ngrok is the default for both agents. Instinct falls back to cloudflared
    when ngrok is missing; Muse has ngrok only. Nothing is remembered between
    runs, so every run starts from the same order again.
    """
    global ACTIVE, ACTIVE_TUNNEL, CHANNEL_NOTE
    if agent not in AGENTS:
        return False
    pf = preflight()
    available = {'cloudflare': pf['cloudflare']['ok'], 'ngrok': pf['ngrok']['ok']}
    order = AGENTS[agent]['tunnels']
    wanted = tunnel if tunnel in order else order[0]
    candidates = [wanted] + [t for t in order if t != wanted]
    if not any(available.values()):
        note_need(agent, wanted)
        log('CHANNEL BLOCKED ' + agent + ': no tunnel program is available')
        return False
    which = None
    for name in candidates:
        if available.get(name):
            which = name
            break
    if not which:
        note_need(agent, wanted)
        log('CHANNEL BLOCKED ' + agent + ': ' + wanted + ' is missing')
        return False
    note = ''
    if which != wanted:
        note = ('ngrok.exe مش موجود على الجهاز، ففتحنا الشانل على كلاودفلير.'
                if which == 'cloudflare' else
                'cloudflared.exe مش موجود على الجهاز، ففتحنا الشانل على ngrok.')
    for name in TUNNELS:
        if name != which:
            _kill(name)
    already = tunnel_state().get(which, {}).get('running')
    if fresh_token or not TOKEN or not already:
        new_token()
    if which == 'ngrok' and not ngrok_has_token():
        ACTIVE = agent
        ACTIVE_TUNNEL = which
        CHANNEL_NOTE = note
        clear_need()
        log('CHANNEL OPEN ' + agent + ' (ngrok needs a token)')
        return True
    if not already:
        start_tunnel(which)
    ACTIVE = agent
    ACTIVE_TUNNEL = which
    CHANNEL_NOTE = note
    clear_need()
    log('CHANNEL OPEN ' + agent + ' (' + which + ')' + (' [fallback]' if note else ''))
    return True


def close_channel(agent=None):
    global ACTIVE, ACTIVE_TUNNEL, CHANNEL_NOTE
    if agent in AGENTS:
        _kill(AGENTS[agent]['tunnels'][0])
    else:
        for name in TUNNELS:
            _kill(name)
    if agent is None or agent == ACTIVE:
        ACTIVE = None
        ACTIVE_TUNNEL = None
        CHANNEL_NOTE = ''
    log('CHANNEL CLOSED')
    return True


def recent_log(limit=15):
    lines = [l for l in _read(LOG_FILE).splitlines() if l.strip()]
    return lines[-limit:]


CHAT_KEEP = 200


def add_chat(who, text):
    """Append one chat line. who is 'you' (the person at the PC) or 'agent'."""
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
            return self._send(200, channel_state())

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
            ok = add_chat('agent', data.get('text', ''))
            return self._send(200, {'ok': ok})
        if path == '/open':
            q = self._query()
            if q.get('k', [''])[0] != PANEL_KEY:
                return self._send(401, {'error': 'bad panel key'})
            agent = (q.get('agent', [''])[0] or '').lower()
            tunnel = (q.get('tunnel', [''])[0] or '').lower()
            ok = open_channel(agent, fresh_token=(q.get('fresh', [''])[0] == '1'), tunnel=tunnel)
            return self._send(200 if ok else 400, channel_state() if ok else {'error': 'bad agent'})

        if path == '/scan':
            if self._query().get('k', [''])[0] != PANEL_KEY:
                return self._send(401, {'error': 'bad panel key'})
            start_scan()
            return self._send(200, channel_state())

        if path == '/ngrok-token':
            if self._query().get('k', [''])[0] != PANEL_KEY:
                return self._send(401, {'error': 'bad panel key'})
            length = int(self.headers.get('Content-Length', '0') or '0')
            try:
                data = json.loads(self.rfile.read(length) or b'{}')
            except Exception:
                return self._send(400, {'error': 'bad json'})
            ok = save_ngrok_token(data.get('token', ''))
            if ok and ACTIVE == 'muse':
                start_tunnel('ngrok')
            payload = channel_state()
            payload['saved'] = ok
            return self._send(200 if ok else 400, payload)

        if path == '/close':
            q = self._query()
            if q.get('k', [''])[0] != PANEL_KEY:
                return self._send(401, {'error': 'bad panel key'})
            agent = (q.get('agent', [''])[0] or '').lower()
            close_channel(agent if agent in AGENTS else None)
            return self._send(200, channel_state())

        if path == '/stop-tunnel':
            if self._query().get('k', [''])[0] != PANEL_KEY:
                return self._send(401, {'error': 'bad panel key'})
            which = (self._query().get('t', ['all'])[0] or 'all').lower()
            ok = stop_tunnel(which)
            tunnels = tunnel_state()
            return self._send(200, {'ok': ok, 'tunnels': tunnels,
                                    'link': tunnels['cloudflare']['link']})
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
    print('Agent PC Channel')
    print('Listening on http://' + HOST + ':' + str(PORT))
    print('Token (keep it secret): ' + TOKEN)
    print('Panel: http://' + HOST + ':' + str(PORT) + '/?k=' + PANEL_KEY)
    print('Every command will be printed here and saved to commands.log')
    print('Press Ctrl+C or close this window to stop.')
    print('')
    start_scan()
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()


if __name__ == '__main__':
    main()

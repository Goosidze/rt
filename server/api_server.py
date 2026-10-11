#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RemoteLab Server v2.1 — универсальный удалённый раннер для ЛЮБЫХ проектов.

Философия:
  - Вся работа выполняется на ПК пользователя. Агент управляет через HTTP API.
  - Каждая команда агента пишется в общую КОНСОЛЬ (как PowerShell) —
    пользователь в реальном времени видит, что делает агент.
  - Дашборд: графики CPU/RAM/GPU/диски + живая консоль (SSE).

Эндпоинты (заголовок X-RemoteLab-Token обязателен):
  GET  /ping | /info | /metrics | /ls | /download | /tasks | /tasklog | /videos | /video
  GET  /stream               -> SSE: живая консоль (история + новые события)
  GET  /                     -> веб-дашборд (консоль + графики)
  POST /exec | /task | /taskkill | /upload | /script | /buildvideo
"""
import os, sys, json, subprocess, threading, time, urllib.parse, base64, shutil, glob, signal, queue, ssl
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

# ── Chimera Arena Proxy ──
PROXY_TARGETS = {
    'lmarena': 'https://lmarena.ai',
    'discord': 'https://discord.com',
    'youtube': 'https://www.youtube.com',
    'twitter': 'https://x.com',
    'telegram': 'https://web.telegram.org',
}
TARGET_STATIC_PATHS = {
    'lmarena': ['/_next/', '/api/', '/_vercel/', '/favicon'],
    'discord': ['/assets/', '/api/', '/applications/', '/login'],
    'youtube': ['/s/', '/ytcfg/', '/player/', '/api/', '/watch'],
    'twitter': ['/static/', '/i/', '/api/', '/2/', '/responsive-web/'],
    'telegram': ['/web/', '/api/', '/static/', '/assets/'],
}

# ---------------------------------------------------------------- config
HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(HERE, 'config.json')

DEFAULT_CONFIG = {
    "port": 8080,
    "token": "CHANGE_ME_REMOTELAB",
    "allow_exec": True,
    "allow_tasks": True,
    "work_dir": "C:/RemoteLab_work",
    "scripts_dir": "<here>/scripts",
    "output_dir": "C:/Users/USERNAME/Desktop/RemoteLab",
    "whitelist": [],
    "project_dir": "C:/Users/georg/Desktop/clear1",
    "ffmpeg": "ffmpeg",
    "autostart_tunnel": True,
    "tunnel_mode": "auto"
}

def load_config():
    cfg = dict(DEFAULT_CONFIG)
    if os.path.isfile(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, encoding='utf-8') as f:
                for k, v in json.load(f).items():
                    cfg[k] = v
        except Exception:
            pass
    return cfg


# ---- tee: дублировать вывод в server.log ----
class _Tee:
    def __init__(self, *streams):
        self.streams = streams
    def write(self, s):
        for st in self.streams:
            try:
                st.write(s); st.flush()
            except Exception:
                pass
    def flush(self):
        for st in self.streams:
            try:
                st.flush()
            except Exception:
                pass
try:
    _lf = open(os.path.join(HERE, 'server.log'), 'a', encoding='utf-8', errors='replace')
    sys.stdout = _Tee(sys.stdout, _lf)
    sys.stderr = _Tee(sys.stderr, _lf)
except Exception:
    pass

CFG = load_config()
TOKEN = str(CFG['token'])
PORT = int(CFG['port'])
WORK_DIR = CFG['work_dir']
SCRIPTS = os.path.expandvars(CFG['scripts_dir'].replace('<here>', HERE))
OUTPUT = CFG['output_dir']
FFMPEG = CFG['ffmpeg']
WHITELIST = [os.path.abspath(os.path.expandvars(p)) for p in CFG.get('whitelist', [])]
ALLOW_EXEC = bool(CFG['allow_exec'])
ALLOW_TASKS = bool(CFG['allow_tasks'])

for d in (WORK_DIR, SCRIPTS, OUTPUT, os.path.join(WORK_DIR, 'tasks'), os.path.join(WORK_DIR, 'videos')):
    os.makedirs(d, exist_ok=True)

for d in (os.path.abspath(WORK_DIR), os.path.abspath(OUTPUT), os.path.abspath(SCRIPTS)):
    if d not in WHITELIST:
        WHITELIST.append(d)
PROJECT_DIR = os.path.abspath(os.path.expandvars(CFG.get('project_dir', '')))
if PROJECT_DIR and PROJECT_DIR not in WHITELIST:
    WHITELIST.append(PROJECT_DIR)

# ---------------------------------------------------------------- console log
class ConsoleLog:
    """Общий лог всех команд агента + подписчики SSE."""
    def __init__(self, maxlen=3000):
        self.lines = []
        self.maxlen = maxlen
        self.lock = threading.Lock()
        self.subs = []

    def push(self, text):
        with self.lock:
            self.lines.append({'t': time.time(), 'text': text})
            if len(self.lines) > self.maxlen:
                del self.lines[:self.maxlen // 2]
        ev = {'type': 'line', 'text': text}
        for q in list(self.subs):
            try:
                q.put_nowait(ev)
            except queue.Full:
                pass

    def subscribe(self):
        q = queue.Queue(maxsize=500)
        with self.lock:
            self.subs.append(q)
        return q

    def unsubscribe(self, q):
        with self.lock:
            if q in self.subs:
                self.subs.remove(q)

    def history(self):
        with self.lock:
            return list(self.lines)

CONSOLE = ConsoleLog()

def ts():
    return time.strftime('%H:%M:%S')

def log_cmd(cmd, cwd=None):
    loc = cwd or WORK_DIR
    line = '[%s] PS %s> %s' % (ts(), loc, cmd)
    CONSOLE.push(line)
    try:
        print(line, flush=True)
    except Exception:
        pass

def log_out(text):
    for line in text.splitlines():
        if line.strip():
            l = '[%s]   %s' % (ts(), line)
            CONSOLE.push(l)
            try:
                print(l, flush=True)
            except Exception:
                pass

def log_info(text):
    l = '[%s] %s' % (ts(), text)
    CONSOLE.push(l)
    try:
        print(l, flush=True)
    except Exception:
        pass

# ---------------------------------------------------------------- metrics
try:
    from metrics import MetricsCollector
    METRICS = MetricsCollector()
except Exception as e:
    METRICS = None
    log_info('metrics unavailable: %s' % e)

TASKS = {}
TASKS_LOCK = threading.Lock()
START_TIME = time.time()

# ---------------------------------------------------------------- helpers
def in_whitelist(path):
    ap = os.path.abspath(path)
    for w in WHITELIST:
        if ap == w or ap.startswith(w + os.sep):
            return True
    return False

def run_cmd(cmd, cwd=None, timeout=3600):
    try:
        if isinstance(cmd, str):
            r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                               timeout=timeout, shell=True)
        else:
            r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                               timeout=timeout, shell=False)
        return {'ok': r.returncode == 0, 'returncode': r.returncode,
                'stdout': (r.stdout or '')[-8000:], 'stderr': (r.stderr or '')[-4000:]}
    except subprocess.TimeoutExpired:
        return {'ok': False, 'returncode': -1, 'stdout': '', 'stderr': 'TIMEOUT'}
    except Exception as e:
        return {'ok': False, 'returncode': -1, 'stdout': '', 'stderr': str(e)}

def start_task(name, cmd, cwd=None):
    jid = 'task_%d' % int(time.time())
    log = os.path.join(WORK_DIR, 'tasks', jid + '.log')
    flags = 0
    if os.name == 'nt':
        flags = 0x00000008 | 0x08000000
    shell = isinstance(cmd, str)
    try:
        with open(log, 'w', encoding='utf-8') as lf:
            proc = subprocess.Popen(cmd, cwd=cwd, stdout=lf, stderr=subprocess.STDOUT,
                                    shell=shell,
                                    creationflags=flags if os.name == 'nt' else 0)
    except Exception as e:
        return None, str(e)
    t = {'id': jid, 'name': name, 'cmd': cmd if isinstance(cmd, str) else ' '.join(cmd),
         'proc': proc, 'log': log, 'started': time.time(), 'status': 'running'}
    TASKS[jid] = t
    log_info('Задача запущена: [%s] %s' % (name, t['cmd']))
    # tailer: живой вывод задачи в консоль
    def tail():
        last = 0
        while True:
            try:
                st = task_status(t)
                if os.path.isfile(t['log']):
                    sz = os.path.getsize(t['log'])
                    if sz > last:
                        with open(t['log'], encoding='utf-8', errors='replace') as f:
                            f.seek(last)
                            for line in f.read().splitlines():
                                if line.strip():
                                    CONSOLE.push('[%s] [%s] %s' % (ts(), name, line))
                        last = sz
                if st['status'] in ('done', 'error', 'killed'):
                    log_info('Задача завершена: [%s] status=%s rc=%s'
                             % (name, st['status'], st.get('returncode')))
                    break
            except Exception:
                pass
            time.sleep(1)
    threading.Thread(target=tail, daemon=True).start()
    return jid, None

def task_status(t):
    if t['status'] == 'running' and t['proc'].poll() is not None:
        t['status'] = 'done' if t['proc'].returncode == 0 else 'error'
        t['returncode'] = t['proc'].returncode
    return t

def build_video(frames_dir, fps, name):
    frames = sorted(glob.glob(os.path.join(frames_dir, '*.png')))
    if not frames:
        return None, 'no png frames in %s' % frames_dir
    out = os.path.join(WORK_DIR, 'videos', os.path.basename(name))
    pattern = 'f_%04d.png' if os.path.isfile(os.path.join(frames_dir, 'f_0000.png')) else '%04d.png'
    cmd = [FFMPEG, '-y', '-framerate', str(fps),
           '-i', os.path.join(frames_dir, pattern),
           '-c:v', 'libx264', '-crf', '18', '-preset', 'medium',
           '-pix_fmt', 'yuv420p', '-r', str(fps), out]
    log_cmd('ffmpeg (сборка видео %s)' % os.path.basename(name), frames_dir)
    r = run_cmd(cmd, timeout=3600)
    if not r['ok']:
        return None, r['stderr'][-800:] or r['stdout'][-800:]
    log_out(r['stdout'])
    try:
        shutil.copy2(out, os.path.join(OUTPUT, os.path.basename(name)))
    except Exception:
        pass
    log_info('Видео готово: %s (%d МБ)' % (os.path.basename(name), os.path.getsize(out) // 1048576))
    return os.path.basename(name), None

# ---------------------------------------------------------------- HTTP
class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *a):
        pass

    def check_auth(self):
        h = self.headers.get('X-RemoteLab-Token', '')
        if h and h == TOKEN:
            return True
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        return q.get('token', [''])[0] == TOKEN

    def _send(self, code, body, ctype='application/json', headers=None):
        if isinstance(body, str):
            body = body.encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Access-Control-Allow-Origin', '*')
        if headers:
            for k, v in headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, ensure_ascii=False))

    def _err(self, msg, code=400):
        self._json({'ok': False, 'err': msg}, code)

    def _read_json_body(self):
        ln = int(self.headers.get('Content-Length', 0))
        if not ln:
            return {}
        return json.loads(self.rfile.read(ln).decode('utf-8'))

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        p = u.path
        # Arena proxy: no token required (public reverse proxy)
        if p == '/arena' or p == '/arena/' or p.startswith('/arena/'):
            pass  # skip auth for arena
        elif not self.check_auth():
            self._err('bad or missing token', 401)
            return
        q = urllib.parse.parse_qs(u.query)
        try:
            if p in ('/', '/index.html', '/dashboard'):
                html_path = os.path.join(HERE, 'static', 'index.html')
                if os.path.isfile(html_path):
                    html = open(html_path, encoding='utf-8').read()
                else:
                    html = '<html><body><h1>RemoteLab</h1><p>dashboard missing</p></body></html>'
                self._send(200, html, 'text/html; charset=utf-8')
            elif p == '/stream':
                self._stream_console()
            elif p == '/ping':
                self._json({'ok': True, 'service': 'RemoteLab', 'version': '2.1',
                            'uptime': int(time.time() - START_TIME),
                            'python': sys.version.split()[0],
                            'ffmpeg': self._has_ffmpeg(),
                            'work_dir': WORK_DIR, 'output_dir': OUTPUT,
                            'project_dir': PROJECT_DIR,
                            'tasks': len(TASKS)})
            elif p == '/info':
                import shutil as sh
                disks = []
                if os.name == 'nt':
                    for d in 'CDEFGH':
                        try:
                            t = sh.disk_usage(d + ':/')
                            disks.append({'drive': d, 'free_gb': round(t.free / 1073741824, 1)})
                        except Exception:
                            pass
                else:
                    try:
                        t = sh.disk_usage('/')
                        disks.append({'drive': '/', 'free_gb': round(t.free / 1073741824, 1)})
                    except Exception:
                        pass
                self._json({'ok': True, 'info': {
                    'os': os.name, 'hostname': os.environ.get('COMPUTERNAME') or os.uname().nodename,
                    'cpu': os.cpu_count(), 'python': sys.version.split()[0],
                    'ffmpeg': FFMPEG,
                    'dirs': {'work': WORK_DIR, 'scripts': SCRIPTS, 'output': OUTPUT},
                    'whitelist': WHITELIST, 'disks': disks,
                    'allow_exec': ALLOW_EXEC, 'allow_tasks': ALLOW_TASKS}})
            elif p == '/metrics':
                if METRICS:
                    self._json({'ok': True, 'metrics': METRICS.get()})
                else:
                    self._err('metrics unavailable', 500)
            elif p == '/ls':
                path = q.get('path', [WORK_DIR])[0]
                if not in_whitelist(path) or not os.path.isdir(path):
                    self._err('path not allowed or not a dir', 404)
                    return
                out = []
                for f in sorted(os.listdir(path)):
                    fp = os.path.join(path, f)
                    try:
                        out.append({'name': f, 'size': os.path.getsize(fp),
                                    'dir': os.path.isdir(fp)})
                    except Exception:
                        pass
                self._json({'ok': True, 'path': path, 'files': out})
            elif p == '/read':
                path = q.get('path', [''])[0]
                limit = int(q.get('limit', ['40000'])[0])
                if not in_whitelist(path) or not os.path.isfile(path):
                    self._err('file not allowed or missing', 404)
                    return
                with open(path, 'r', encoding='utf-8', errors='replace') as f:
                    content = f.read(limit)
                self._json({'ok': True, 'path': path, 'content': content,
                            'size': os.path.getsize(path), 'truncated': limit < os.path.getsize(path)})
            elif p == '/download':
                path = q.get('path', [''])[0]
                if not in_whitelist(path) or not os.path.isfile(path):
                    self._err('file not allowed or missing', 404)
                    return
                with open(path, 'rb') as f:
                    self._send(200, f.read(), 'application/octet-stream',
                               {'Content-Disposition': 'attachment; filename="%s"'
                                % os.path.basename(path)})
            elif p == '/tasks':
                out = []
                for t in TASKS.values():
                    task_status(t)
                    out.append({'id': t['id'], 'name': t['name'], 'cmd': t['cmd'],
                                'status': t['status'],
                                'returncode': t.get('returncode'),
                                'started': t['started']})
                self._json({'ok': True, 'tasks': out})
            elif p == '/tasklog':
                tid = q.get('id', [''])[0]
                t = TASKS.get(tid)
                if not t or not os.path.isfile(t['log']):
                    self._err('no task', 404)
                    return
                task_status(t)
                tail = open(t['log'], encoding='utf-8', errors='replace').read()[-8000:]
                self._json({'ok': True, 'log': tail, 'status': t['status']})
            elif p == '/video':
                name = q.get('name', [''])[0]
                for base in (os.path.join(WORK_DIR, 'videos'), OUTPUT):
                    fp = os.path.join(base, os.path.basename(name))
                    if os.path.isfile(fp):
                        with open(fp, 'rb') as f:
                            self._send(200, f.read(), 'video/mp4')
                        return
                self._err('no video', 404)
            elif p == '/videos':
                fs = []
                for base in (os.path.join(WORK_DIR, 'videos'), OUTPUT):
                    if os.path.isdir(base):
                        fs += [{'name': f, 'size': os.path.getsize(os.path.join(base, f))}
                               for f in os.listdir(base) if f.lower().endswith('.mp4')]
                self._json({'ok': True, 'videos': fs})
            elif p == '/arena' or p == '/arena/':
                self._do_arena_index()
            elif p.startswith('/arena/'):
                if not self._do_arena(u, p):
                    self._err('unknown arena target', 404)
            else:
                # Static asset passthrough for arena targets
                handled = self._do_arena(u, p)
                if not handled:
                    self._err('unknown: ' + p, 404)
        except Exception as e:
            self._err(str(e), 500)

    def _stream_console(self):
        """SSE: живая консоль."""
        q = CONSOLE.subscribe()
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.send_header('Cache-Control', 'no-cache')
        self.send_header('Connection', 'keep-alive')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        try:
            for line in CONSOLE.history():
                ev = json.dumps({'type': 'line', 'text': line['text']}, ensure_ascii=False)
                self.wfile.write(('data: %s\n\n' % ev).encode('utf-8'))
            self.wfile.flush()
            while True:
                try:
                    ev = q.get(timeout=15)
                    self.wfile.write(('data: %s\n\n' % json.dumps(ev, ensure_ascii=False)).encode('utf-8'))
                    self.wfile.flush()
                except queue.Empty:
                    self.wfile.write(b': keepalive\n\n')
                    self.wfile.flush()
        except Exception:
            pass
        finally:
            CONSOLE.unsubscribe(q)

    def do_POST(self):
        if not self.check_auth():
            self._err('bad or missing token', 401)
            return
        p = urllib.parse.urlparse(self.path).path
        try:
            body = self._read_json_body()
            if p == '/exec':
                if not ALLOW_EXEC:
                    self._err('exec disabled')
                    return
                cmd = body.get('cmd', '')
                if not cmd:
                    self._err('no cmd')
                    return
                cwd = body.get('cwd') or None
                timeout = int(body.get('timeout', 3600))
                log_cmd(cmd, cwd)
                r = run_cmd(cmd, cwd=cwd, timeout=timeout)
                if r['stdout']:
                    log_out(r['stdout'])
                if r['stderr']:
                    log_out('[stderr] ' + r['stderr'])
                log_info('exit=%s' % r['returncode'])
                self._json({'ok': r['ok'], 'returncode': r['returncode'],
                            'stdout': r['stdout'], 'stderr': r['stderr']})
            elif p == '/task':
                if not ALLOW_TASKS:
                    self._err('tasks disabled')
                    return
                name = body.get('name', 'task')
                cmd = body.get('cmd', [])
                cwd = body.get('cwd') or None
                if not cmd:
                    self._err('no cmd')
                    return
                log_cmd(cmd if isinstance(cmd, str) else ' '.join(cmd), cwd)
                jid, err = start_task(name, cmd, cwd)
                if err:
                    self._err(err)
                else:
                    self._json({'ok': True, 'task': jid})
            elif p == '/control':
                action = body.get('action', '')
                if action == 'screenshot':
                    # скриншот экрана через PowerShell
                    sp = os.path.join(WORK_DIR, 'screenshot.png')
                    ps = (
                        "Add-Type -AssemblyName System.Windows.Forms;"
                        "$b=[System.Windows.Forms.Screen]::PrimaryScreen.Bounds;"
                        "$bmp=New-Object System.Drawing.Bitmap $b.Width,$b.Height;"
                        "$g=[System.Drawing.Graphics]::FromImage($bmp);"
                        "$g.CopyFromScreen($b.Location,[System.Drawing.Point]::Empty,$b.Size);"
                        "$bmp.Save('%s');" % sp.replace("'", "''")
                    )
                    r = run_cmd(['powershell', '-NoProfile', '-Command', ps], timeout=30)
                    if os.path.isfile(sp):
                        self._json({'ok': True, 'screenshot': '/download?path=' + sp})
                    else:
                        self._err(r.get('stderr', 'screenshot failed'))
                elif action == 'volume':
                    # Громкость: delta (например +10/-10). Относительный шаг надёжнее,
                    # чем абсолютный (не знаем текущий уровень).
                    delta = int(body.get('delta', body.get('value', 10)))
                    steps = max(1, min(30, abs(delta) // 2))
                    key = 175 if delta > 0 else 174   # VK_VOLUME_UP / VK_VOLUME_DOWN
                    cmd = ("$w=New-Object -ComObject WScript.Shell;"
                           "for($i=0;$i -lt %d;$i++){$w.SendKeys([char]%d)}" % (steps, key))
                    run_cmd(['powershell', '-NoProfile', '-Command', cmd], timeout=20)
                    self._json({'ok': True, 'volume_delta': delta})
                elif action == 'run':
                    # произвольная команда с ПК
                    cmd = body.get('cmd', '')
                    if not cmd:
                        self._err('no cmd')
                        return
                    r = run_cmd(cmd, timeout=int(body.get('timeout', 3600)))
                    self._json({'ok': r['ok'], 'stdout': r['stdout'], 'stderr': r['stderr']})
                elif action == 'screensaver':
                    # Погасить монитор: WM_SYSCOMMAND SC_MONITORPOWER=2
                    ps = (
                        "Add-Type -TypeDefinition 'using System;using System.Runtime.InteropServices;"
                        "public class M{[DllImport(\"user32.dll\")]public static extern IntPtr SendMessage("
                        "IntPtr h,uint m,IntPtr w,IntPtr l);}';"
                        "[M]::SendMessage([IntPtr]0xffff,0x0112,[IntPtr]0xF170,[IntPtr]2)"
                    )
                    run_cmd(['powershell', '-NoProfile', '-Command', ps], timeout=20)
                    self._json({'ok': True, 'monitor': 'off'})
                else:
                    self._err('unknown action: ' + action)
            elif p == '/taskkill':
                tid = body.get('id', '')
                t = TASKS.get(tid)
                if not t:
                    self._err('no task', 404)
                    return
                try:
                    if os.name == 'nt':
                        subprocess.run(['taskkill', '/F', '/T', '/PID', str(t['proc'].pid)],
                                       capture_output=True, timeout=30)
                    else:
                        os.killpg(os.getpgid(t['proc'].pid), signal.SIGKILL)
                    t['status'] = 'killed'
                    log_info('Задача убита: %s' % tid)
                    self._json({'ok': True, 'task': tid, 'status': 'killed'})
                except Exception as e:
                    self._err(str(e))
            elif p == '/upload':
                path = body.get('path', '')
                data_b64 = body.get('data_b64', '')
                if not in_whitelist(path):
                    self._err('path not allowed')
                    return
                try:
                    os.makedirs(os.path.dirname(path), exist_ok=True)
                    with open(path, 'wb') as f:
                        f.write(base64.b64decode(data_b64))
                    log_info('Файл загружен: %s (%d байт)' % (path, os.path.getsize(path)))
                    self._json({'ok': True, 'path': path, 'size': os.path.getsize(path)})
                except Exception as e:
                    self._err(str(e))
            elif p == '/script':
                name = body.get('name', 'script.py')
                data_b64 = body.get('data_b64', '')
                path = os.path.join(SCRIPTS, os.path.basename(name))
                try:
                    os.makedirs(SCRIPTS, exist_ok=True)
                    with open(path, 'wb') as f:
                        f.write(base64.b64decode(data_b64))
                    log_info('Скрипт загружен: %s (%d байт)' % (path, os.path.getsize(path)))
                    self._json({'ok': True, 'path': path, 'size': os.path.getsize(path)})
                except Exception as e:
                    self._err(str(e))
            elif p == '/buildvideo':
                frames_dir = body.get('frames_dir', '')
                fps = int(body.get('fps', 30))
                name = body.get('name', 'out.mp4')
                if not in_whitelist(frames_dir):
                    self._err('frames_dir not allowed')
                    return
                vname, err = build_video(frames_dir, fps, name)
                if err:
                    self._err(err)
                else:
                    self._json({'ok': True, 'video': vname,
                                'url': '/video?name=%s' % urllib.parse.quote(vname)})
            else:
                self._err('unknown: ' + p, 404)
        except Exception as e:
            self._err(str(e), 500)

    def _has_ffmpeg(self):
        try:
            r = subprocess.run([FFMPEG, '-version'], capture_output=True, timeout=10)
            return r.returncode == 0
        except Exception:
            return False

    def _do_arena(self, u, p):
        """Reverse proxy через Cloudflare Tunnel — обход РКН."""
        target_name = None
        sub_path = None
        # /arena/<target>/<path>
        if p.startswith('/arena/'):
            rest = p[7:]
            parts = rest.split('/', 1)
            target_name = parts[0]
            sub_path = '/' + parts[1] if len(parts) > 1 else '/'
        else:
            # Static asset passthrough
            for tn, paths in TARGET_STATIC_PATHS.items():
                for sp in paths:
                    if p.startswith(sp):
                        target_name = tn
                        sub_path = p
                        break
                if target_name:
                    break
        if not target_name or target_name not in PROXY_TARGETS:
            return False
        target_base = PROXY_TARGETS[target_name]
        clean_search = ''
        if u.query:
            clean_search = u.query
            # Strip key= param
            clean_search = '&'.join(x for x in clean_search.split('&') if not x.startswith('key='))
        target_url = target_base + sub_path + ('?' + clean_search if clean_search else '')
        try:
            req = urllib.request.Request(target_url, headers={
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.9',
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                'Host': target_base.split('://')[1].split('/')[0],
            })
            ctx = ssl.create_default_context()
            with urllib.request.urlopen(req, timeout=20, context=ctx) as resp:
                status = resp.status
                headers = dict(resp.headers)
                ct = headers.get('Content-Type', '')
                for h in ['Content-Security-Policy', 'Content-Security-Policy-Report-Only', 'X-Frame-Options']:
                    headers.pop(h, None)
                headers['X-Proxied-By'] = 'Chimera-Arena'
                body_bytes = resp.read()
                is_text = any(x in ct for x in ['text/', 'json', 'javascript', 'xml'])
                if is_text:
                    body = body_bytes.decode('utf-8', errors='replace')
                    target_origin = target_base
                    target_host = target_base.split('://')[1].split('/')[0]
                    proxy_prefix = '/arena/' + target_name
                    body = body.replace(target_origin, proxy_prefix)
                    body = body.replace('//' + target_host, proxy_prefix)
                    if 'text/html' in ct and '<head>' in body:
                        body = body.replace('<head>', '<head><base href="%s/">' % proxy_prefix, 1)
                    body_bytes = body.encode('utf-8')
                resp_headers = {}
                for k, v in headers.items():
                    if isinstance(v, str):
                        resp_headers[k] = v
                resp_headers['Content-Length'] = str(len(body_bytes))
                self.send_response(status)
                for k, v in resp_headers.items():
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(body_bytes)
                return True
        except Exception as e:
            log_info('arena proxy error %s: %s' % (target_url, e))
            self._json({'ok': False, 'err': str(e)}, 502)
            return True

    def _do_arena_index(self):
        """HTML index page со списком сайтов."""
        links = ''.join(
            '<li><a href="/arena/%s/" style="font-size:1.2em;margin:8px 0;display:block">%s</a> <span style="color:#888">→ %s</span></li>'
            % (n, n, u) for n, u in PROXY_TARGETS.items()
        )
        html = ('<!DOCTYPE html><html><head><title>Chimera Arena Proxy</title>'
                '<meta charset="utf-8">'
                '<style>body{font-family:system-ui;max-width:600px;margin:40px auto;padding:0 20px;'
                'background:#1a1a2e;color:#eee}a{color:#4a9eff;text-decoration:none}'
                'a:hover{text-decoration:underline}li{list-style:none}'
                'h1{background:linear-gradient(90deg,#ff6b35,#f7c59f);'
                '-webkit-background-clip:text;-webkit-text-fill-color:transparent}</style>'
                '</head><body><h1>Chimera Arena Proxy</h1>'
                '<p>Reverse proxy через Cloudflare Tunnel (обход РКН)</p>'
                '<ul>%s</ul><hr>'
                '<p style="color:#888;font-size:0.9em">RemoteLab v2.1 + Chimera Arena</p>'
                '</body></html>') % links
        self._send(200, html, 'text/html; charset=utf-8')

# ---------------------------------------------------------------- tunnels
def start_cloudflared():
    """Keep a quick tunnel up. Do not kill the HTTP server if cloudflared dies.

    trycloudflare URLs change on every process restart. Protocol http2 avoids
    the QUIC/DNS resolver timeouts that drop the Windows client every ~5 min.
    """
    import re
    cf = os.path.join(HERE, 'cloudflared.exe' if os.name == 'nt' else 'cloudflared')
    if not os.path.isfile(cf):
        print('[tunnel] cloudflared not found, skipping')
        return
    url_re = re.compile(r'https://[a-z0-9-]+\.trycloudflare\.com', re.I)
    work = Path(WORK_DIR) if 'WORK_DIR' in dir() else Path(r'C:/RemoteLab_work')
    try:
        work.mkdir(parents=True, exist_ok=True)
    except Exception:
        pass

    def write_url(u):
        u = u.rstrip('/')
        for dest in (work / 'tunnel_url.txt', Path(OUTPUT) / 'tunnel_url.txt' if OUTPUT else None):
            if dest is None:
                continue
            try:
                dest.write_text(u + '\n', encoding='utf-8')
            except Exception:
                pass
        print('[tunnel] URL', u)

    def run():
        backoff = 3
        while True:
            cmd = [
                cf, 'tunnel', '--url', 'http://127.0.0.1:%d' % PORT,
                '--protocol', 'http2',
                '--no-autoupdate',
            ]
            print('[tunnel] starting', ' '.join(cmd))
            try:
                proc = subprocess.Popen(
                    cmd, cwd=HERE,
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, encoding='utf-8', errors='replace',
                )
                assert proc.stdout is not None
                for line in proc.stdout:
                    line = line.rstrip()
                    print(line)
                    m = url_re.search(line)
                    if m:
                        write_url(m.group(0))
                        backoff = 3
                rc = proc.wait()
                print('[tunnel] cloudflared exited', rc, 'restart in', backoff, 's')
            except Exception as e:
                print('[tunnel] error', e)
            time.sleep(backoff)
            backoff = min(60, backoff * 2)

    threading.Thread(target=run, daemon=True, name='cloudflared-keep').start()

# ---------------------------------------------------------------- main
if __name__ == '__main__':
    print('=' * 56)
    print('  RemoteLab Server v2.1 (universal + console)')
    print('=' * 56)
    print('  port   :', PORT)
    print('  token  :', TOKEN)
    print('  work   :', WORK_DIR)
    print('  scripts:', SCRIPTS)
    print('  output :', OUTPUT)
    print('  exec   :', ALLOW_EXEC, '| tasks:', ALLOW_TASKS)
    if CFG.get('autostart_tunnel'):
        start_cloudflared()
        print('  tunnel : cloudflared starting... (URL appears in ~10s)')
    print('=' * 56)
    log_info('RemoteLab сервер запущен')
    srv = ThreadingHTTPServer(('0.0.0.0', PORT), Handler)
    srv.serve_forever()

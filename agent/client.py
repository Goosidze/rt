#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RemoteLab Agent Client v2 — универсальный клиент для агента.
Подключается к RemoteLab Server на ПК пользователя через HTTP-туннель.

Использование:
  python client.py --url https://xxx.trycloudflare.com --token SECRET ping
  python client.py --url ... --token ... info
  python client.py --url ... --token ... exec "dir"
  python client.py --url ... --token ... task "python C:/RemoteLab_work/run.py" --cwd C:/RemoteLab_work --name myjob
  python client.py --url ... --token ... tasks
  python client.py --url ... --token ... tasklog TASK_ID
  python client.py --url ... --token ... taskkill TASK_ID
  python client.py --url ... --token ... ls C:/RemoteLab_work
  python client.py --url ... --token ... upload local.py C:/RemoteLab_work/x.py
  python client.py --url ... --token ... download C:/RemoteLab_work/out.txt out.txt
  python client.py --url ... --token ... script myscript.py
  python client.py --url ... --token ... buildvideo C:/path/frames 30 out.mp4
  python client.py --url ... --token ... video out.mp4 local.mp4
  python client.py --url ... --token ... videos
"""
import sys, os, json, base64, urllib.request, urllib.error, argparse, time

UA = {'User-Agent': 'RemoteLabAgent/2.0'}

def http(url, method='GET', body=None, token=None, timeout=600):
    headers = dict(UA)
    if token:
        headers['X-RemoteLab-Token'] = token
    data = None
    if body is not None:
        data = json.dumps(body).encode('utf-8')
        headers['Content-Type'] = 'application/json'
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read()

def api(base, token, path, body=None, timeout=600):
    url = base.rstrip('/') + path
    st, data = http(url, 'POST' if body is not None else 'GET', body, token, timeout)
    return json.loads(data.decode('utf-8'))

def dl(base, token, path, out, timeout=600):
    url = base.rstrip('/') + path
    st, data = http(url, 'GET', None, token, timeout)
    with open(out, 'wb') as f:
        f.write(data)
    return len(data)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--url', required=True)
    ap.add_argument('--token', required=True)
    ap.add_argument('cmd')
    ap.add_argument('args', nargs='*')
    ap.add_argument('--cwd', default=None)
    ap.add_argument('--name', default=None)
    ap.add_argument('--timeout', type=int, default=600)
    a = ap.parse_args()

    try:
        if a.cmd == 'ping':
            print(json.dumps(api(a.url, a.token, '/ping', timeout=a.timeout), ensure_ascii=False, indent=1))
        elif a.cmd == 'info':
            print(json.dumps(api(a.url, a.token, '/info', timeout=a.timeout), ensure_ascii=False, indent=1))
        elif a.cmd == 'ls':
            path = a.args[0] if a.args else ''
            print(json.dumps(api(a.url, a.token, '/ls?path=' + path, timeout=a.timeout), ensure_ascii=False, indent=1))
        elif a.cmd == 'exec':
            cmd = ' '.join(a.args)
            r = api(a.url, a.token, '/exec', {'cmd': cmd, 'cwd': a.cwd}, timeout=a.timeout)
            print('ok:', r.get('ok'), '| rc:', r.get('returncode'))
            if r.get('stdout'): print('STDOUT:\n' + r['stdout'])
            if r.get('stderr'): print('STDERR:\n' + r['stderr'])
            sys.exit(0 if r.get('ok') else 2)
        elif a.cmd == 'task':
            cmd = ' '.join(a.args)
            body = {'name': a.name or 'task', 'cmd': cmd, 'cwd': a.cwd}
            print(json.dumps(api(a.url, a.token, '/task', body, timeout=a.timeout), ensure_ascii=False))
        elif a.cmd == 'tasks':
            print(json.dumps(api(a.url, a.token, '/tasks', timeout=a.timeout), ensure_ascii=False, indent=1))
        elif a.cmd == 'tasklog':
            print(json.dumps(api(a.url, a.token, '/tasklog?id=' + a.args[0], timeout=a.timeout), ensure_ascii=False, indent=1))
        elif a.cmd == 'taskkill':
            print(json.dumps(api(a.url, a.token, '/taskkill', {'id': a.args[0]}, timeout=a.timeout), ensure_ascii=False))
        elif a.cmd == 'upload':
            local, remote = a.args[0], a.args[1]
            data_b64 = base64.b64encode(open(local, 'rb').read()).decode()
            print(json.dumps(api(a.url, a.token, '/upload', {'path': remote, 'data_b64': data_b64}, timeout=a.timeout), ensure_ascii=False))
        elif a.cmd == 'read':
            path = a.args[0]
            limit = int(a.args[1]) if len(a.args) > 1 else 40000
            r = api(a.url, a.token, '/read?path=' + path + '&limit=' + str(limit), timeout=a.timeout)
            print(json.dumps(r, ensure_ascii=False))
        elif a.cmd == 'download':
            remote, local = a.args[0], a.args[1]
            n = dl(a.url, a.token, '/download?path=' + remote, local, timeout=a.timeout)
            print('saved', local, n, 'bytes')
        elif a.cmd == 'script':
            local = a.args[0]
            data_b64 = base64.b64encode(open(local, 'rb').read()).decode()
            print(json.dumps(api(a.url, a.token, '/script', {'name': os.path.basename(local), 'data_b64': data_b64}, timeout=a.timeout), ensure_ascii=False))
        elif a.cmd == 'buildvideo':
            frames_dir = a.args[0]
            fps = int(a.args[1]) if len(a.args) > 1 else 30
            name = a.args[2] if len(a.args) > 2 else 'out.mp4'
            print(json.dumps(api(a.url, a.token, '/buildvideo', {'frames_dir': frames_dir, 'fps': fps, 'name': name}, timeout=a.timeout), ensure_ascii=False))
        elif a.cmd == 'video':
            name, local = a.args[0], a.args[1]
            n = dl(a.url, a.token, '/video?name=' + name, local, timeout=a.timeout)
            print('saved', local, n, 'bytes')
        elif a.cmd == 'videos':
            print(json.dumps(api(a.url, a.token, '/videos', timeout=a.timeout), ensure_ascii=False, indent=1))
        else:
            print('unknown cmd', a.cmd)
            sys.exit(2)
    except urllib.error.HTTPError as e:
        try:
            print('HTTP', e.code, e.read().decode()[:500])
        except Exception:
            print('HTTP', e.code)
        sys.exit(2)
    except Exception as e:
        print('ERR:', e)
        sys.exit(2)

if __name__ == '__main__':
    main()

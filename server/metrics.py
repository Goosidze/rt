#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RemoteLab metrics collector — CPU/RAM/диски/GPU без внешних зависимостей.
Windows: ctypes (GetSystemTimes, GlobalMemoryStatusEx).
Linux:   /proc/stat, /proc/meminfo.
GPU:     nvidia-smi (если есть).
"""
import os, time, threading, shutil, subprocess

try:
    import ctypes
    from ctypes import wintypes
    _HAS_CTYPES = True
except Exception:
    _HAS_CTYPES = False

class MetricsCollector:
    def __init__(self, maxlen=180, interval=2.0):
        self.maxlen = maxlen
        self.interval = interval
        self.lock = threading.Lock()
        self.history = {'cpu': [], 'ram': [], 'gpu': []}
        self.last = None
        self._prev_cpu = None
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    # ------------------------------------------------------------ sampling
    def _cpu_windows(self):
        class FILETIME(ctypes.Structure):
            _fields_ = [("dwLowDateTime", wintypes.DWORD), ("dwHighDateTime", wintypes.DWORD)]
        idle, kernel, user = FILETIME(), FILETIME(), FILETIME()
        ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle),
                                              ctypes.byref(kernel),
                                              ctypes.byref(user))
        def to64(ft):
            return (ft.dwHighDateTime << 32) | ft.dwLowDateTime
        idle_v, kernel_v, user_v = to64(idle), to64(kernel), to64(user)
        total = kernel_v + user_v
        if self._prev_cpu:
            p_idle, p_total = self._prev_cpu
            d_total = total - p_total
            d_idle = idle_v - p_idle
            pct = 100.0 * (1.0 - d_idle / d_total) if d_total > 0 else 0.0
        else:
            pct = 0.0
        self._prev_cpu = (idle_v, total)
        return max(0.0, min(100.0, pct))

    def _cpu_linux(self):
        try:
            with open('/proc/stat') as f:
                parts = f.readline().split()
            vals = [int(x) for x in parts[1:]]
            idle = vals[3] + (vals[4] if len(vals) > 4 else 0)
            total = sum(vals)
            if self._prev_cpu:
                p_idle, p_total = self._prev_cpu
                d_total = total - p_total
                d_idle = idle - p_idle
                pct = 100.0 * (1.0 - d_idle / d_total) if d_total > 0 else 0.0
            else:
                pct = 0.0
            self._prev_cpu = (idle, total)
            return max(0.0, min(100.0, pct))
        except Exception:
            return 0.0

    def _ram_windows(self):
        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
        m = MEMORYSTATUSEX()
        m.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        total = m.ullTotalPhys
        avail = m.ullAvailPhys
        return {'total': total, 'used': total - avail, 'percent': m.dwMemoryLoad}

    def _ram_linux(self):
        try:
            mem = {}
            with open('/proc/meminfo') as f:
                for line in f:
                    k, v = line.split(':')[0], line.split()[1]
                    mem[k] = int(v) * 1024
            total = mem.get('MemTotal', 0)
            avail = mem.get('MemAvailable', mem.get('MemFree', 0))
            used = total - avail
            return {'total': total, 'used': used,
                    'percent': round(100.0 * used / total, 1) if total else 0}
        except Exception:
            return {'total': 0, 'used': 0, 'percent': 0}

    def _disks(self):
        out = []
        if os.name == 'nt':
            for d in 'CDEFGH':
                try:
                    t = shutil.disk_usage(d + ':/')
                    out.append({'drive': d, 'total': t.total, 'used': t.used, 'free': t.free,
                                'percent': round(100.0 * t.used / t.total, 1)})
                except Exception:
                    pass
        else:
            try:
                t = shutil.disk_usage('/')
                out.append({'drive': '/', 'total': t.total, 'used': t.used, 'free': t.free,
                            'percent': round(100.0 * t.used / t.total, 1)})
            except Exception:
                pass
        return out

    def _gpu(self):
        try:
            r = subprocess.run(
                ['nvidia-smi', '--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu',
                 '--format=csv,noheader,nounits'],
                capture_output=True, text=True, timeout=5)
            if r.returncode == 0 and r.stdout.strip():
                line = r.stdout.strip().splitlines()[0]
                parts = [p.strip() for p in line.split(',')]
                return {'name': parts[0], 'util': int(parts[1]),
                        'mem_used': int(parts[2]), 'mem_total': int(parts[3]),
                        'temp': int(parts[4])}
        except Exception:
            pass
        return None

    def sample_once(self):
        cpu = self._cpu_windows() if os.name == 'nt' else self._cpu_linux()
        ram = self._ram_windows() if os.name == 'nt' else self._ram_linux()
        disks = self._disks()
        gpu = self._gpu()
        with self.lock:
            self.last = {'cpu': round(cpu, 1), 'ram': ram, 'disks': disks, 'gpu': gpu,
                         'ts': time.time()}
            for key, val in (('cpu', cpu), ('ram', ram['percent']), ('gpu', gpu['util'] if gpu else None)):
                if val is not None:
                    h = self.history[key]
                    h.append(round(val, 1))
                    if len(h) > self.maxlen:
                        del h[0]
        return self.last

    def _loop(self):
        while self._running:
            try:
                self.sample_once()
            except Exception:
                pass
            time.sleep(self.interval)

    def get(self):
        with self.lock:
            if self.last is None:
                self.sample_once()
            return {'last': self.last,
                    'history': {k: list(v) for k, v in self.history.items()},
                    'interval': self.interval}

    def stop(self):
        self._running = False

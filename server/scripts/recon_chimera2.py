# -*- coding: utf-8 -*-
"""Recon v2: writes report to C:/RemoteLab_work/recon_report.txt"""
import os, io

ROOT = r"C:\Users\georg\Desktop\химера"
OUT = r"C:\RemoteLab_work\recon_report.txt"

buf = io.StringIO()

def p(s=""):
    buf.write(str(s) + "\n")

def read_text(path, maxbytes=8000):
    with open(path, "rb") as f:
        raw = f.read(maxbytes)
    if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
        return "UTF-16", raw.decode("utf-16", "replace")
    try:
        return "UTF-8", raw.decode("utf-8-sig", "strict")
    except UnicodeDecodeError:
        try:
            return "CP1251", raw.decode("cp1251", "replace")
        except Exception:
            return "RAW", repr(raw[:200])

p("=== TOP-LEVEL TEXT FILES ===")
for name in sorted(os.listdir(ROOT)):
    pp = os.path.join(ROOT, name)
    if os.path.isfile(pp) and (name.endswith(".md") or name.endswith(".txt")):
        enc, _ = read_text(pp, 16)
        p(f"{name:36s} {os.path.getsize(pp):>8d} B  {enc}")

p()
p("=== README_NN.md ===")
enc, txt = read_text(os.path.join(ROOT, "README_NN.md"), 20000)
p(f"[enc={enc}]")
p(txt)

p()
p("=== chimera-protocol-rs/README.md ===")
enc, txt = read_text(os.path.join(ROOT, "chimera-protocol-rs", "README.md"), 20000)
p(f"[enc={enc}]")
p(txt[:6000])

p()
p("=== docs/ list ===")
dp = os.path.join(ROOT, "docs")
for name in sorted(os.listdir(dp)):
    p(f"  {name}  {os.path.getsize(os.path.join(dp, name))} B")

p()
p("=== DIR STRUCTURE (top level -> children) ===")
for d1 in sorted(os.listdir(ROOT)):
    p1 = os.path.join(ROOT, d1)
    if os.path.isdir(p1):
        total = 0; nfiles = 0
        for dpp, dn, fn in os.walk(p1):
            for f in fn:
                try:
                    total += os.path.getsize(os.path.join(dpp, f)); nfiles += 1
                except OSError:
                    pass
        p(f"[{d1}] {nfiles} files, {total/1e6:.1f} MB")
        try:
            for item in sorted(os.listdir(p1))[:50]:
                ip = os.path.join(p1, item)
                mark = "/" if os.path.isdir(ip) else ""
                p(f"   {item}{mark}")
        except PermissionError:
            p("   <access denied>")

with open(OUT, "w", encoding="utf-8") as f:
    f.write(buf.getvalue())
print("REPORT_WRITTEN", OUT, os.path.getsize(OUT))

# -*- coding: utf-8 -*-
"""Recon script for химера folder (run on Windows via RemoteLab)."""
import os, sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"C:\Users\georg\Desktop\химера"

def read_text(path, maxbytes=6000):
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

# 1) encodings of the top-level text files
print("=== ENCODINGS (top-level .md/.txt) ===")
for name in sorted(os.listdir(ROOT)):
    p = os.path.join(ROOT, name)
    if os.path.isfile(p) and (name.endswith(".md") or name.endswith(".txt")):
        enc, _ = read_text(p, 16)
        print(f"{name:36s} {os.path.getsize(p):>8d} B  {enc}")

# 2) main docs content
print("\n=== README_NN.md ===")
enc, txt = read_text(os.path.join(ROOT, "README_NN.md"))
print(f"[enc={enc}]")
print(txt[:3500])

print("\n=== chimera-protocol-rs/README.md (head) ===")
enc, txt = read_text(os.path.join(ROOT, "chimera-protocol-rs", "README.md"))
print(f"[enc={enc}]")
print(txt[:3000])

# 3) structure: depth-2 dirs with sizes
print("\n=== DIR STRUCTURE (depth 2) ===")
for d1 in sorted(os.listdir(ROOT)):
    p1 = os.path.join(ROOT, d1)
    if os.path.isdir(p1):
        total = 0; nfiles = 0
        for dp, dn, fn in os.walk(p1):
            for f in fn:
                try: total += os.path.getsize(os.path.join(dp, f)); nfiles += 1
                except OSError: pass
        print(f"[{d1}] {nfiles} files, {total/1e6:.1f} MB")
        try:
            for item in sorted(os.listdir(p1))[:40]:
                ip = os.path.join(p1, item)
                mark = "/" if os.path.isdir(ip) else ""
                print(f"   {item}{mark}")
        except PermissionError:
            print("   <access denied>")

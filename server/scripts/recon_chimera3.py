# -*- coding: utf-8 -*-
"""Recon v3: dump key docs."""
import os

ROOT = r"C:\Users\georg\Desktop\химера"
OUT = r"C:\RemoteLab_work\recon_report3.txt"

FILES = [
    ("docs/CHIMERA_PROJECT_STATUS.md", 14000),
    ("docs/CHIMERA_STATUS.md", 12000),
    ("PORTABLE_MAGISK_0.3.4.md", 3000),
    ("docs/TRANSPORT_ARCHITECTURE.md", 3000),
]

def read_text(path, maxbytes):
    with open(path, "rb") as f:
        raw = f.read(maxbytes)
    try:
        return raw.decode("utf-8-sig", "strict")
    except UnicodeDecodeError:
        return raw.decode("cp1251", "replace")

parts = []
for rel, mx in FILES:
    p = os.path.join(ROOT, *rel.split("/"))
    parts.append(f"\n===== {rel} =====\n")
    try:
        parts.append(read_text(p, mx))
    except Exception as e:
        parts.append(f"<ERR {e}>")

# kernel tree
kp = os.path.join(ROOT, "kernel", "chimera-kernel-0.1")
parts.append("\n===== kernel/chimera-kernel-0.1 tree =====\n")
for dp, dn, fn in os.walk(kp):
    depth = dp[len(kp):].count(os.sep)
    ind = "  " * depth
    parts.append(f"{ind}{os.path.basename(dp) or 'chimera-kernel-0.1'}/")
    for f in sorted(fn):
        parts.append(f"{ind}  {f}")

with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(parts))
print("OK", os.path.getsize(OUT))

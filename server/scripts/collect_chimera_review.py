from pathlib import Path
import shutil

source = Path(r"C:\Users\georg\Desktop\химера")
stage = Path(r"C:\RemoteLab_work\chimera_review")
archive = Path(r"C:\RemoteLab_work\chimera_review.zip")
skip_dirs = {
    ".git", ".idea", ".gradle", ".next", ".svelte-kit", 
    "node_modules", "target", "build", "dist", "out", "releases",
}
skip_ext = {".apk", ".exe", ".dll", ".so", ".a", ".class", ".jar", ".png", ".jpg", ".jpeg", ".webp", ".ico"}

if stage.exists():
    shutil.rmtree(stage)
if archive.exists():
    archive.unlink()
stage.mkdir(parents=True)

count = 0
bytes_copied = 0
for src in source.rglob("*"):
    rel = src.relative_to(source)
    if any(part in skip_dirs for part in rel.parts):
        continue
    if src.is_dir():
        continue
    if src.suffix.lower() in skip_ext or src.stat().st_size > 2_000_000:
        continue
    dst = stage / "project" / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    count += 1
    bytes_copied += src.stat().st_size

sdk_doc = Path(r"C:\Users\georg\Desktop\sdk\12.txt")
if sdk_doc.is_file():
    dst = stage / "reference" / "sdk_12.txt"
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(sdk_doc, dst)
    count += 1
    bytes_copied += sdk_doc.stat().st_size

shutil.make_archive(str(archive.with_suffix("")), "zip", stage)
print(f"review_bundle={archive} files={count} source_bytes={bytes_copied} zip_bytes={archive.stat().st_size}")

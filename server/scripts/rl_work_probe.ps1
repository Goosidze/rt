$ErrorActionPreference='SilentlyContinue'
$root='C:\RemoteLab_work'
"=== TOP LEVEL (dirs+files, sorted by size) ==="
Get-ChildItem -LiteralPath $root -Force | ForEach-Object {
  if ($_.PSIsContainer) {
    $b=(Get-ChildItem -LiteralPath $_.FullName -Recurse -File -Force -ErrorAction SilentlyContinue | Measure-Object -Property Length -Sum).Sum
    "{0,10:N2} GB  DIR   {1}" -f ($b/1GB), $_.Name
  } else {
    "{0,10:N2} MB  FILE  {1}" -f ($_.Length/1MB), $_.Name
  }
} | Sort-Object -Descending
""
"=== DEPTH 2 (only >0.5 GB) ==="
Get-ChildItem -LiteralPath $root -Directory -Force | ForEach-Object {
  $t=$_.FullName
  Get-ChildItem -LiteralPath $t -Directory -Force | ForEach-Object {
    $b=(Get-ChildItem -LiteralPath $_.FullName -Recurse -File -Force -ErrorAction SilentlyContinue | Measure-Object -Property Length -Sum).Sum
    if ($b -gt 0.5GB) { "{0,10:N2} GB  {1}" -f ($b/1GB), ($_.FullName.Replace($root+'\','')) }
  }
}
""
"=== TOP 15 BIGGEST FILES in RemoteLab_work ==="
Get-ChildItem -LiteralPath $root -Recurse -File -Force -ErrorAction SilentlyContinue |
  Sort-Object Length -Descending | Select-Object -First 15 |
  ForEach-Object { "{0,10:N2} GB  {1}" -f ($_.Length/1GB), ($_.FullName.Replace($root+'\','')) }
"=== DONE ==="

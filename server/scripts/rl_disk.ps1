$ErrorActionPreference = 'SilentlyContinue'
function SzB($p) {
  if (Test-Path -LiteralPath $p) {
    (Get-ChildItem -LiteralPath $p -Recurse -File -Force -ErrorAction SilentlyContinue | Measure-Object -Property Length -Sum).Sum
  } else { -1 }
}
$drive = Get-PSDrive C
"FREE_GB={0:N2}  USED_GB={1:N2}  TOTAL_GB={2:N2}" -f ($drive.Free/1GB), ($drive.Used/1GB), (($drive.Free+$drive.Used)/1GB)
""
"=== SIZES ==="
$dirs = @(
 'C:\Users\georg\Desktop\clear1',
 'C:\Users\georg\Desktop\clear1\2',
 'C:\Users\georg\Desktop\clear1\2\target',
 'C:\Users\georg\Desktop\clear1\2\agent-core',
 'C:\Users\georg\Desktop\clear1\trx\trx-core\target',
 'C:\Users\georg\Desktop\clear1\clear',
 'C:\Users\georg\Desktop\clear1\xla-project',
 'C:\Users\georg\Desktop\clear1\xla_review',
 'C:\Users\georg\Desktop\clear1\mma-probe',
 'C:\Users\georg\Desktop\clear1\ffn_patch',
 'C:\Users\georg\Desktop\clear1\candle-fix',
 'C:\Users\georg\Desktop\clear1\drop33_batch_argmax',
 'C:\RemoteLab_work',
 'C:\Users\georg\Desktop\RemoteLab',
 'C:\Users\georg\AppData\Local\senior-agent',
 'C:\Users\georg\.cargo',
 'C:\Users\georg\.rustup'
)
foreach ($d in $dirs) {
  $b = SzB $d
  if ($b -lt 0) { "      n/a     $d" } else { "{0,10:N2} GB  {1}" -f ($b/1GB), $d }
}

""
"=== PS1 COUNT BY TOP DIR (under clear1) ==="
$root = 'C:\Users\georg\Desktop\clear1\'
$ps = Get-ChildItem -LiteralPath 'C:\Users\georg\Desktop\clear1' -Recurse -File -Filter *.ps1 -Force -ErrorAction SilentlyContinue
"PS1_TOTAL=$($ps.Count)"
$ps | Group-Object { ($_.FullName -replace [regex]::Escape($root), '').Split('\')[0] } |
  Sort-Object Count -Descending |
  ForEach-Object { "  {0,5}  {1}" -f $_.Count, $_.Name }
""
"PS1_IN_TRX_ADAPTER=$((Get-ChildItem -LiteralPath 'C:\Users\georg\Desktop\clear1\trx\adapters' -Recurse -File -Filter *.ps1 -Force -ErrorAction SilentlyContinue).Count)"
"PS1_IN_2_SCRIPTS=$((Get-ChildItem -LiteralPath 'C:\Users\georg\Desktop\clear1\2\scripts' -Recurse -File -Filter *.ps1 -Force -ErrorAction SilentlyContinue).Count)"
""

"=== TOP 20 BIGGEST FILES under clear1 ==="
Get-ChildItem -LiteralPath 'C:\Users\georg\Desktop\clear1' -Recurse -File -Force -ErrorAction SilentlyContinue |
  Sort-Object Length -Descending | Select-Object -First 20 |
  ForEach-Object { "{0,10:N1} MB  {1}" -f ($_.Length/1MB), ($_.FullName -replace [regex]::Escape($root), '') }

""
"=== MODELS ==="
Get-ChildItem -LiteralPath 'C:\Users\georg\AppData\Local\senior-agent\models' -File -Force -ErrorAction SilentlyContinue |
  ForEach-Object { "{0,10:N2} GB  {1}" -f ($_.Length/1GB), $_.Name }

""
"=== DONE ==="

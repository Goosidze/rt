$ErrorActionPreference='SilentlyContinue'
$root='C:\RemoteLab_work'
$rows=@()
Get-ChildItem -LiteralPath $root -Force | ForEach-Object {
  if ($_.PSIsContainer) {
    $b=(Get-ChildItem -LiteralPath $_.FullName -Recurse -File -Force -ErrorAction SilentlyContinue | Measure-Object -Property Length -Sum).Sum
  } else { $b=$_.Length }
  if ($b -gt 50MB) {
    $rows += [pscustomobject]@{ GB=[math]::Round($b/1GB,2); Kind=($(if($_.PSIsContainer){'DIR '}else{'FILE'})); Name=$_.Name }
  }
}
$rows | Sort-Object GB -Descending | ForEach-Object { "{0,9:N2} GB  {1}  {2}" -f $_.GB, $_.Kind, $_.Name }
""
"--- free ---"
$d=Get-PSDrive C; "{0:N2} GB free" -f ($d.Free/1GB)

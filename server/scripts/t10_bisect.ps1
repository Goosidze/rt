# t10_bisect.ps1 - which vec flag removes the G1 mismatch in the bench env.
# ASCII only: PowerShell 5.1 reads UTF-8-without-BOM as ANSI and mangles
# non-ASCII inside string literals.
$ErrorActionPreference = 'Continue'
$root = 'C:\Users\georg\Desktop\clear1'
$trx  = Join-Path $root 'trx\trx-core\target\release\trx.exe'
Set-Location $root

function Bench([string]$id, [string[]]$flags) {
  $a = @('bench','run','--id',$id,'--steps','8')
  foreach ($f in $flags) { $a += @('--flag', $f) }
  $a += @('--project-root', $root)
  & $trx @a *>&1 | Tee-Object -FilePath "C:\RemoteLab_work\t10_$id.log" | Out-Null
  Write-Output ("### $id EXIT=$LASTEXITCODE flags=" + ($flags -join ','))
}

Bench 'bis-vecdown'   @('CLS_S8_GEMV_VEC_DOWN=1')
Bench 'bis-vecdownv2' @('CLS_S8_GEMV_VEC_DOWN_V2=1')
Bench 'bis-vecgateup' @('CLS_S8_GEMV_VEC_GATE_UP=1')
Bench 'bis-kvsplit'   @('CLS_S8_KV_SPLIT=1')
Bench 'bis-rmswarp'   @('CLS_S8_RMS_WARP_ALL=1')
Bench 'bis-vrmswarp'  @('CLS_S8_VRMS_WARP=1')

Write-Output '=== acceptance: cls run --mode g1 (128 steps, fresh binary) ==='
& $trx cls run --mode g1 --no-build --project-root $root *>&1 | Tee-Object -FilePath 'C:\RemoteLab_work\t10_cls_g1.log' | Out-Null
Write-Output ("### g1 EXIT=$LASTEXITCODE")
Write-Output 'T10 DONE'

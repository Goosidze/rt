# t9_g1_matrix.ps1 — разделяющий эксперимент по G1-mismatch в bench-окружении.
# Вопрос: виноват ли MMA-маршрут (ffn-mono PTX) или сам bench-env без vec-флагов.
# 4 прогона по 8 шагов: control/MMA x (голый env | vec-флаги).
$ErrorActionPreference = 'Continue'
$root = 'C:\Users\georg\Desktop\clear1'
$trx  = Join-Path $root 'trx\trx-core\target\release\trx.exe'
$ptx  = Join-Path $root 'mma-probe\ffn_mono_gateup_geglu.ptx'
Set-Location $root

function Bench([string]$id, [string[]]$flags, [int]$steps) {
  $a = @('bench','run','--id',$id,'--steps',"$steps")
  foreach ($f in $flags) { $a += @('--flag', $f) }
  $a += @('--project-root', $root)
  Write-Output ("### $id steps=$steps flags=" + ($flags -join ','))
  & $trx @a *>&1 | Tee-Object -FilePath "C:\RemoteLab_work\t9_$id.log" | Out-Null
  Write-Output ("### EXIT=$LASTEXITCODE")
}

$vec = @(
  'CLS_S8_GEMV_VEC_DOWN=1','CLS_S8_GEMV_VEC_DOWN_V2=1','CLS_S8_GEMV_VEC_GATE_UP=1',
  'CLS_S8_KV_SPLIT=1','CLS_S8_RMS_WARP_ALL=1','CLS_S8_VRMS_WARP=1'
)
$mma = @('CLS_S8_GEMV_Q8_MMA=1', "CLS_S8_GEMV_Q8_MMA_PTX=$ptx")

Bench 'ctl-plain-8'  @()            8
Bench 'ctl-vec-8'    $vec           8
Bench 'mma-plain-8'  $mma           8
Bench 'mma-vec-8'    ($vec + $mma)  8
Write-Output 'T9 DONE'

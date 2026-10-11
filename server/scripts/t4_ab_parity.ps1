# t4_ab_parity.ps1 — T4 diagnostics.
#  Phase 1: parity rows, solo mode, 8 steps:  ctrl (policy route) vs mma (ffn-mono PTX).
#  Phase 2: interleaved perf A/B at CTX=1024, 128 steps: ctrl, mma, ctrl2, mma2.
$ErrorActionPreference = 'Continue'
$root = 'C:\Users\georg\Desktop\clear1'
$exe  = Join-Path $root '2\target\release\native_cls_s8.exe'
$gguf = 'C:/Users/georg/AppData/Local/senior-agent/models/gemma-4-12B-it-Q4_K_M.gguf'
$orac = Join-Path $root 'mma-probe\down_qk_f32_batch8_oracle.ptx'
$ptx  = Join-Path $root 'mma-probe\ffn_mono_gateup_geglu.ptx'
Set-Location $root

function BaseEnv {
  $env:CLS_S8                  = '1'
  $env:CLS_S8_CTX              = '1024'
  $env:CLS_S8_GEMV_VEC_DOWN    = '1'
  $env:CLS_S8_GEMV_VEC_DOWN_V2 = '1'
  $env:CLS_S8_GEMV_VEC_GATE_UP = '1'
  $env:CLS_S8_KV_SPLIT         = '1'
  $env:CLS_S8_RMS_WARP_ALL     = '1'
  $env:CLS_S8_VRMS_WARP        = '1'
  $env:CLS_S8_UPLOAD_PREFLIGHT = '1'
  $env:CLS_S8_KPROF            = ''
  $env:CLS_S8_PARITY           = ''
  $env:CLS_S8_PARITY_DOWN      = ''
  $env:CLS_S8_PARITY_GEGLU     = ''
  $env:CLS_S8_PARITY_FFN_FULL  = ''
  $env:CLS_S8_PARITY_KV        = ''
  $env:CLS_S8_SOLO             = ''
  $env:CLS_S8_COHORT           = ''
  $env:CLS_S8_PERFZONES        = ''
  $env:CLS_S8_GEMV_Q8_MMA      = ''
  $env:CLS_S8_GEMV_Q8_MMA_PTX  = ''
}

function RunArm([string]$tag, [bool]$mma, [string]$mode, [int]$steps, [bool]$parity, [bool]$zones) {
  BaseEnv
  $env:CLS_S8_STEPS = "$steps"
  if ($mma) { $env:CLS_S8_GEMV_Q8_MMA = '1'; $env:CLS_S8_GEMV_Q8_MMA_PTX = $ptx }
  if ($parity) {
    $env:CLS_S8_PARITY          = '1'
    $env:CLS_S8_PARITY_DOWN     = '1'
    $env:CLS_S8_PARITY_GEGLU    = '1'
    $env:CLS_S8_PARITY_FFN_FULL = '1'
    $env:CLS_S8_PARITY_KV       = '1'
  }
  if ($zones) { $env:CLS_S8_PERFZONES = '1' }
  if ($mode -eq 'solo') { $env:CLS_S8_SOLO = '1' } else { $env:CLS_S8_COHORT = '1' }
  $log = "C:\RemoteLab_work\t4_$tag.log"
  Write-Output ("### RUN tag=$tag mma=$mma mode=$mode steps=$steps parity=$parity zones=$zones " + (Get-Date -Format HH:mm:ss))
  & $exe $gguf $orac *>&1 | Tee-Object -FilePath $log | Out-Null
  Write-Output ("### EXIT tag=$tag rc=" + $LASTEXITCODE)
}

RunArm 'parity_ctrl' $false 'solo' 8 $true  $false
RunArm 'parity_mma'  $true  'solo' 8 $true  $false
RunArm 'perf_ctrl1'  $false 'cohort' 128 $false $true
RunArm 'perf_mma1'   $true  'cohort' 128 $false $true
RunArm 'perf_ctrl2'  $false 'cohort' 128 $false $true
RunArm 'perf_mma2'   $true  'cohort' 128 $false $true
Write-Output 'T4 DONE'

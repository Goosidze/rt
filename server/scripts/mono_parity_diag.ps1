# mono_parity_diag.ps1 — CLS S=8 parity diagnostics: control route vs Q8_MMA(v6) route.
# Writes two logs into C:\RemoteLab_work\. Read-only w.r.t. project sources.
$ErrorActionPreference = 'Continue'
$root = 'C:\Users\georg\Desktop\clear1'
$exe  = Join-Path $root '2\target\release\native_cls_s8.exe'
$gguf = 'C:/Users/georg/AppData/Local/senior-agent/models/gemma-4-12B-it-Q4_K_M.gguf'
$orac = Join-Path $root 'mma-probe\down_qk_f32_batch8_oracle.ptx'
$ptx  = Join-Path $root 'mma-probe\mma_v6_gateup_only_opt2.ptx'

if (-not (Test-Path $exe))  { Write-Output "MISSING exe $exe"; exit 2 }
if (-not (Test-Path $ptx))  { Write-Output "MISSING ptx $ptx"; exit 2 }
if (-not (Test-Path $gguf)) { Write-Output "MISSING gguf $gguf"; exit 2 }

$env:PATH = 'C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v13.3\bin;' + $env:PATH

function Set-BaseEnv {
  $env:CLS_S8                 = '1'
  $env:CLS_S8_COHORT          = '1'
  $env:CLS_S8_CTX             = '2048'
  $env:CLS_S8_GEMV_VEC_DOWN    = '1'
  $env:CLS_S8_GEMV_VEC_DOWN_V2 = '1'
  $env:CLS_S8_GEMV_VEC_GATE_UP = '1'
  $env:CLS_S8_KV_SPLIT        = '1'
  $env:CLS_S8_RMS_WARP_ALL    = '1'
  $env:CLS_S8_UPLOAD_PREFLIGHT = '1'
  $env:CLS_S8_VRMS_WARP       = '1'
  $env:CLS_S8_STEPS           = '8'
  $env:CLS_S8_PARITY_GEGLU    = '1'
  $env:CLS_S8_PARITY_DOWN     = '1'
  $env:CLS_S8_GEMV_Q8_MMA     = ''
  $env:CLS_S8_GEMV_Q8_MMA_PTX = ''
  $env:CLS_S8_KPROF           = '1'
}

Set-Location $root

Write-Output '=== [1/2] CONTROL route (no Q8_MMA) ==='
Set-BaseEnv
& $exe $gguf $orac *>&1 | Tee-Object -FilePath 'C:\RemoteLab_work\mono_ctrl.log'
Write-Output ('CONTROL_EXIT=' + $LASTEXITCODE)

Write-Output '=== [2/2] MMA route (Q8_MMA + mma-v6-opt2) ==='
Set-BaseEnv
$env:CLS_S8_GEMV_Q8_MMA     = '1'
$env:CLS_S8_GEMV_Q8_MMA_PTX = $ptx
& $exe $gguf $orac *>&1 | Tee-Object -FilePath 'C:\RemoteLab_work\mono_mma.log'
Write-Output ('MMA_EXIT=' + $LASTEXITCODE)

Write-Output 'DONE'

# mono_g1_full.ps1 — full registered G1 gate (128 steps, solo+cohort) on the Q8_MMA(v6) route.
$ErrorActionPreference = 'Continue'
$root = 'C:\Users\georg\Desktop\clear1'
$exe  = Join-Path $root '2\target\release\native_cls_s8.exe'
$gguf = 'C:/Users/georg/AppData/Local/senior-agent/models/gemma-4-12B-it-Q4_K_M.gguf'
$orac = Join-Path $root 'mma-probe\down_qk_f32_batch8_oracle.ptx'
$ptx  = Join-Path $root 'mma-probe\mma_v6_gateup_only_opt2.ptx'
$env:PATH = 'C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v13.3\bin;' + $env:PATH

$env:CLS_S8                  = '1'
$env:CLS_S8_COHORT           = '1'
$env:CLS_S8_CTX              = '2048'
$env:CLS_S8_GEMV_VEC_DOWN    = '1'
$env:CLS_S8_GEMV_VEC_DOWN_V2 = '1'
$env:CLS_S8_GEMV_VEC_GATE_UP = '1'
$env:CLS_S8_KV_SPLIT         = '1'
$env:CLS_S8_RMS_WARP_ALL     = '1'
$env:CLS_S8_UPLOAD_PREFLIGHT = '1'
$env:CLS_S8_VRMS_WARP        = '1'
$env:CLS_S8_STEPS            = '128'
$env:CLS_S8_PARITY_DOWN      = '1'
$env:CLS_S8_KPROF            = '1'
$env:CLS_S8_GEMV_Q8_MMA      = '1'
$env:CLS_S8_GEMV_Q8_MMA_PTX  = $ptx
Set-Location $root
& $exe $gguf $orac *>&1 | Tee-Object -FilePath 'C:\RemoteLab_work\mono_g1_full.log'
Write-Output ('G1FULL_EXIT=' + $LASTEXITCODE)
Write-Output 'DONE'

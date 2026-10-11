# t2_t3.ps1 — T2: registered G1 gate for the NEW ffn-mono PTX through the fixed TRX bench path.
#              T3: pure perf (no KPROF, no PARITY), CTX=1024, control vs mono.
$ErrorActionPreference = 'Continue'
$root = 'C:\Users\georg\Desktop\clear1'
$trx  = Join-Path $root 'trx\trx-core\target\release\trx.exe'
$exe  = Join-Path $root '2\target\release\native_cls_s8.exe'
$gguf = 'C:/Users/georg/AppData/Local/senior-agent/models/gemma-4-12B-it-Q4_K_M.gguf'
$orac = Join-Path $root 'mma-probe\down_qk_f32_batch8_oracle.ptx'
$ptx  = Join-Path $root 'mma-probe\ffn_mono_gateup_geglu.ptx'
$env:PATH = 'C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v13.3\bin;' + $env:PATH
Set-Location $root

Write-Output '=== T2: trx bench run --id ffn-mono (128 steps, new ffn-mono PTX) ==='
$flags = @(
  '--flag','CLS_S8_CTX=2048',
  '--flag','CLS_S8_GEMV_VEC_DOWN=1',
  '--flag','CLS_S8_GEMV_VEC_DOWN_V2=1',
  '--flag','CLS_S8_GEMV_VEC_GATE_UP=1',
  '--flag','CLS_S8_KV_SPLIT=1',
  '--flag','CLS_S8_RMS_WARP_ALL=1',
  '--flag','CLS_S8_VRMS_WARP=1',
  '--flag','CLS_S8_GEMV_Q8_MMA=1',
  '--flag',("CLS_S8_GEMV_Q8_MMA_PTX=" + $ptx)
)
& $trx bench run --id ffn-mono --steps 128 @flags --project-root $root *>&1 | Tee-Object -FilePath 'C:\RemoteLab_work\t2_ffn_mono_gate.log'
Write-Output ('T2_EXIT=' + $LASTEXITCODE)

Write-Output '=== T3: pure perf (perf mode, CTX=1024, no KPROF/PARITY) ==='
function PerfEnv([string]$mma) {
  $env:CLS_S8                  = '1'
  $env:CLS_S8_COHORT           = '1'
  $env:CLS_S8_PERFZONES        = '1'
  $env:CLS_S8_CTX              = '1024'
  $env:CLS_S8_GEMV_VEC_DOWN    = '1'
  $env:CLS_S8_GEMV_VEC_DOWN_V2 = '1'
  $env:CLS_S8_GEMV_VEC_GATE_UP = '1'
  $env:CLS_S8_KV_SPLIT         = '1'
  $env:CLS_S8_RMS_WARP_ALL     = '1'
  $env:CLS_S8_UPLOAD_PREFLIGHT = '1'
  $env:CLS_S8_VRMS_WARP        = '1'
  $env:CLS_S8_STEPS            = '128'
  $env:CLS_S8_KPROF            = ''
  $env:CLS_S8_PARITY_DOWN      = ''
  $env:CLS_S8_PARITY_GEGLU     = ''
  $env:CLS_S8_GEMV_Q8_MMA      = $mma
  $env:CLS_S8_GEMV_Q8_MMA_PTX  = if ($mma -eq '1') { $ptx } else { '' }
}
PerfEnv ''
& $exe $gguf $orac *>&1 | Tee-Object -FilePath 'C:\RemoteLab_work\t3_perf_ctrl.log'
Write-Output ('T3_CTRL_EXIT=' + $LASTEXITCODE)
PerfEnv '1'
& $exe $gguf $orac *>&1 | Tee-Object -FilePath 'C:\RemoteLab_work\t3_perf_mma.log'
Write-Output ('T3_MMA_EXIT=' + $LASTEXITCODE)
Write-Output 'DONE'

# t12_ablation.ps1 - run the VRMS_WARP bug hunt through the new TRX ablation engine.
# Base kills the policy-provided fix (CLS_S8_VRMS_WARP=0), so the control must FAIL
# and exactly one test flag is expected to repair identity.
$root = 'C:\Users\georg\Desktop\clear1'
$trx  = Join-Path $root 'trx\trx-core\target\release\trx.exe'
Set-Location $root

& $trx experiment ablate `
  --id 'cls-s8-bug-hunt' `
  --steps 8 `
  --repeat 2 `
  --base-flags 'CLS_S8_VRMS_WARP=0' `
  --test-flags 'CLS_S8_GEMV_VEC_DOWN=1,CLS_S8_GEMV_VEC_DOWN_V2=1,CLS_S8_GEMV_VEC_GATE_UP=1,CLS_S8_KV_SPLIT=1,CLS_S8_RMS_WARP_ALL=1,CLS_S8_VRMS_WARP=1' `
  --project-root $root *>&1 | Tee-Object -FilePath 'C:\RemoteLab_work\t12_ablation.log' | Out-Null
Write-Output ("### EXIT=$LASTEXITCODE")
Write-Output 'T12 DONE'

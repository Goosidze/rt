# t11_verify.ps1 - verify: (a) bench run now inherits the policy env, (b) cls run
# writes the merged result artifact. ASCII only (see t10 note).
$root = 'C:\Users\georg\Desktop\clear1'
$trx  = Join-Path $root 'trx\trx-core\target\release\trx.exe'
Set-Location $root

& $trx bench run --id ffn-mono --steps 8 --project-root $root *>&1 | Tee-Object -FilePath 'C:\RemoteLab_work\t11_bench.log' | Out-Null
Write-Output ("### bench EXIT=$LASTEXITCODE")

& $trx cls run --mode smoke --no-build --project-root $root *>&1 | Tee-Object -FilePath 'C:\RemoteLab_work\t11_smoke.log' | Out-Null
Write-Output ("### smoke EXIT=$LASTEXITCODE")
Write-Output 'T11 DONE'

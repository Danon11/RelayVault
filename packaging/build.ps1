$ErrorActionPreference="Stop"
Set-Location (Split-Path $PSScriptRoot)
$env:RV_ORT=(Resolve-Path "$env:ORT_ROOT/capi/onnxruntime.dll").Path
$env:RV_LICENSE=(Resolve-Path "$env:ORT_ROOT/LICENSE").Path
$env:RV_NOTICES=(Resolve-Path "$env:ORT_ROOT/ThirdPartyNotices.txt").Path
cargo build --release --locked --features bundle
if($LASTEXITCODE){throw 'Build failed'}
Copy-Item target/release/relayvault.exe ../RelayVault-Setup.exe -Force

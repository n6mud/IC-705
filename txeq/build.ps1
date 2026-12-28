$ErrorActionPreference='Stop'
Push-Location $PSScriptRoot
try {
python -m ziglang build-exe txeq.c -target wasm32-freestanding -O ReleaseSmall -fno-entry '--export=band_count' '--export=set_bands' '--export=frequency' '--export=set_frequency' '--export=gain' '--export=gain_db' '--export=quality' '--export=enabled' '--export=selected' '--export=configure' '--export=edit' '--export=bypass' '--export=reset_eq' '--export=tx_sample' '--export=response' '--export=xband' '--export=xfreq' '--export=graph_scale' '--export=move_touch' '--export=release_touch' '--export=touch' '--export=render' '--export=export_cascade' -fallow-shlib-undefined '-femit-bin=txeq.wasm'
if ($LASTEXITCODE) {throw "WASM build failed"}
python -m ziglang cc -target arm-freestanding-eabihf -mcpu=cortex_a9 -Os -c txeq.c -o txeq-arm.o
if ($LASTEXITCODE) {throw "ARM build failed"}
python -m ziglang ld.lld -Ttext 0x100000 -e configure '--defsym=eqsin=0x80000' '--defsym=eqcos=0x80004' '--defsym=eqpow=0x80008' '--defsym=eqlog=0x8000c' '--defsym=line=0x80010' '--defsym=rect=0x80014' '--defsym=dot=0x80018' '--defsym=label=0x8001c' txeq-arm.o -o test.elf
if ($LASTEXITCODE) {throw "ARM simulation link failed"}
$wasm=[Convert]::ToBase64String([IO.File]::ReadAllBytes((Resolve-Path txeq.wasm)))
(Get-Content preview.in.html -Raw).Replace('WASM_DATA',$wasm) | Set-Content TX-EQ.html -Encoding utf8
} finally {Pop-Location}



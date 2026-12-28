$ErrorActionPreference='Stop'
Push-Location $PSScriptRoot
try {
 python -m ziglang cc -target arm-freestanding-eabihf -mcpu=cortex_a9 -Os -c txeq.c -o native-txeq-arm.o
 if ($LASTEXITCODE) {throw 'EQ core build failed'}
 python -m ziglang cc -target arm-freestanding-eabihf -mcpu=cortex_a9 -Os -c radio_settings.c -o radio-settings-arm.o
 if ($LASTEXITCODE) {throw 'Settings adapter build failed'}
 python -m ziglang cc -target arm-freestanding-eabihf -mcpu=cortex_a9 -Os -DEQ_VIRTUAL_BUS -c ssb_live.c -o ssb-live.o
 if ($LASTEXITCODE) {throw 'DSP model build failed'}
 python -m ziglang cc -target arm-freestanding-eabihf -mcpu=cortex_a9 -Os -c panel_runtime.c -o panel-runtime.o
 if ($LASTEXITCODE) {throw 'Panel runtime build failed'}
 python -m ziglang ld.lld -T panel_lab.ld -e radio_init '--defsym=read_touch=0x20108674' '--defsym=stock_dial=0x20379510' '--defsym=stock_present=0x20379520' '--defsym=settings_read=0x2005e698' '--defsym=settings_write=0x2005e464' '--defsym=prepare=0x200ad150' '--defsym=stock_touch_map=0x201075b4' '--defsym=route_hit=0x20107e8c' '--defsym=decoded_turn=0x20379500' '--defsym=fill_native=0x20147794' panel-runtime.o native-txeq-arm.o radio-settings-arm.o ssb-live.o -o native-settings.test.elf
 if ($LASTEXITCODE) {throw 'Settings adapter simulation link failed'}
} finally {Pop-Location}



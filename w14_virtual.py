"""Build and reload the W1.4 virtual CPU address space. No flash format."""
from test_eq_loader import *
from native_settings_lab import *
from w14_eq_lab import blocks
import zipfile,re
lab=ROOT/'build/w14-eq-lab'
bundle=lab/'TX-EQ.emulator.zip'
def digest(b):return hashlib.sha256(b).hexdigest()
def build(limited=False):
    raw=(lab/'W1.4-eq.test-container').read_bytes()
    assert digest(raw)=='720460fd167cb61b5487ad7703b3f815716a66e91ecfb99bd9bec126e54aaf1f'
    assert all(w.parse(raw)['checks'].values())
    with TemporaryDirectory() as folder:
        w.decode_file(lab/'W1.4-eq.test-container',Path(folder),independent=True)
        app=(Path(folder)/'main.application.bin').read_bytes()
        dsp=(Path(folder)/'dsp.image.bin').read_bytes()
    assert app==load_application()[0] and dsp==(lab/'verified/dsp.image.bin').read_bytes()
    if limited:
        from sharc_limiter import image
        dsp=image().translate(flip)
        assert dsp==(lab/'limited.dsp-lab').read_bytes()
    # Both mode table readers must exclude the extended selector.
    assert app[0x1148cc:0x1148d4]==bytes.fromhex('5024e7e75104e7e7')
    app=app[:0x1148cc]+bytes.fromhex('5024e6e75104e6e7')+app[0x1148d4:]
    cpu=machine(app)
    symbols,entries=install_overlay(cpu,app,initialize=False)
    if limited:
        cpu.mem_write(symbols['eq_sd_enabled'],struct.pack('<I',1))
        cpu.mem_write(symbols['eq_transport_enabled'],struct.pack('<I',1))
    mem={'cpu.bin':bytes(cpu.mem_read(BASE,0x2037f000-BASE)),'dsp.bin':dsp}
    gaps=[(x.start(),len(x[0])) for x in re.finditer(b'\0{64,}|\xff{64,}',app)]
    with (ROOT/'txeq/native-settings.test.elf').open('rb') as f:
        segments=[(s.header.p_vaddr,s.header.p_memsz) for s in ELFFile(f).iter_segments() if s.header.p_type=='PT_LOAD' and s.header.p_vaddr>=0x20379e00]
    regions=[(SIM_TREE,(NEW_SCREEN+11)*12),(SIM_SCREENS,(NEW_SCREEN+11)*24),(SIM_ROWS,(NEW_ROW+41)*60),(SIM_DATA,0x800),(SIM_ROUTES,(NEW_SCREEN+11)*28),(0x20379300,53*8),(0x20379500,76)]+segments
    for (a,n),(b,_) in zip(sorted(regions),sorted(regions)[1:]):assert a+n<=b
    assert max(a+n for a,n in regions)<=0x2037f000
    info=dict(scope='Emulator only. No bootloader or hardware allocation.',regions=regions,largest_fill=max(gaps,key=lambda x:x[1]),segments=segments,entries=entries,symbols={k:v for k,v in symbols.items() if k and not k.startswith('$')},hashes={k:digest(v) for k,v in mem.items()})
    # Run the recovered Thumb startup copy/clear stage in isolated memory.
    startup=machine(mem['cpu.bin'])
    startup.mem_map(0x20600000,0x400000)
    startup.mem_write(0x20380000,b'X'*0x1f4c)
    startup.reg_write(UC_ARM_REG_SP,0x20830b40)
    startup.emu_start(BASE+0x2c9,BASE+0x2e0,count=9000000)
    assert startup.reg_read(UC_ARM_REG_PC)==BASE+0x2e0
    assert bytes(startup.mem_read(BASE,len(mem['cpu.bin'])))==mem['cpu.bin']
    assert startup.mem_read(0x20380000,0x1f48)==startup.mem_read(0x20368258,0x1f48)
    assert startup.mem_read(0x20381f48,4)==bytes(4)
    target=lab/'TX-EQ-limited.emulator.zip' if limited else bundle
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as z:
        for k,v in mem.items():z.writestr(k,v)
        z.writestr('manifest.json',json.dumps(info,indent=2))
    print('Largest uniform fill, ARM segments',info['largest_fill'],segments)
def boot(source=bundle,initialize=True):
    with zipfile.ZipFile(source) as z:
        info=json.loads(z.read('manifest.json'))
        data={k:z.read(k) for k in info['hashes']}
        assert all(digest(v)==info['hashes'][k] for k,v in data.items())
    c=machine(data['cpu.bin'])

    assert len(data['cpu.bin'])==0x2037f000-BASE
    c.reg_write(UC_ARM_REG_C1_C0_2,0xf00000)
    c.reg_write(UC_ARM_REG_FPEXC,0x40000000)
    symbols=info['symbols']
    if initialize:assert invoke(c,symbols['radio_init']-BASE)==1
    return c,symbols,list(map(tuple,info['entries']))
if __name__=='__main__':
    import sys
    limited="--limited" in sys.argv
    build(limited)
    start=lambda:boot(lab/"TX-EQ-limited.emulator.zip" if limited else bundle)
    with TemporaryDirectory() as folder:
        path=Path(folder)/'state'
        p=Panel(path,start,slots=limited)
        p.tap(430,20);p.tap(48,180);p.turn(2)
        p.tap(245,20);p.tap(456,180);p.turn(-3)
        p=Panel(path,start,slots=limited)
        assert p.call('band_count')==10 and p.call('gain',9)==7
        p.call('panel_draw')
        p.tap(245,20)
        assert p.call('gain',0)==2
        p.back();p.open()
        print('Packaged CPU and extension reloaded, both edits restored')

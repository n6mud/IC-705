"""Exercise patched firmware dispatch sites without invoking panel events from Python."""
from test_native_panel import *
with TemporaryDirectory() as folder:
    p=Panel(Path(folder)/'profile')
    c=p.cpu
    from settings_device import SettingsDevice
    nv=SettingsDevice(p)
    assert not p.call('eq_storage_flush')
    assert not p.call('eq_storage_start',0x1000,0x1000)
    assert p.call('eq_storage_start',*nv.offsets)
    def segment(start,end):
        c.reg_write(UC_ARM_REG_SP,0x20580000)
        c.emu_start(BASE+start,BASE+end,count=5000000)
        assert c.reg_read(UC_ARM_REG_PC)==BASE+end
    def touch(x,y):
        c.mem_write(0x203e1f23,struct.pack('>BHH',0,x,y))
        segment(0x10372c,0x10373c)
        return struct.unpack('<H2xH',c.mem_read(0x20580000,6))
    assert touch(430,20)==(9999,9999)
    assert p.call('enabled')==1
    touch(9999,9999)
    touch(48,180)
    touch(9999,9999)
    c.mem_write(0x203801a1,bytes([2]))
    c.mem_write(0x203801a7,bytes([128]))
    invoke(c,0x3fd58,0)
    assert p.call('gain',0)==2
    segment(0x1385ec,0x25e4a8)
    assert p.frame.getpixel((0,100))==(7,16,29)
    p.back()
    q=Panel(Path(folder)/'cold')
    cold=SettingsDevice(q)
    cold.memory[:]=nv.memory
    assert q.call('eq_storage_start',*cold.offsets)
    assert q.call('gain',0)==2 and q.call('enabled')==1
    q.tap(245,20)
    cold.budget=30
    assert q.call('eq_storage_flush')==0
    cold.budget=None
    assert q.call('eq_storage_flush')==1
    assert touch(110,100)==(100,110)
    segment(0x3fd58,0x3fd60)
    assert p.call('gain',0)==2
    print('Stock touch read, dial entry, render before presentation and inactive passthrough passed')
    # One intact slot must never grant write access to its neighbour.
    for side in (0,1):
        r=Panel(Path(folder)/('foreign'+str(side)))
        dev=SettingsDevice(r)
        dev.seed(side,nv.read(nv.offsets[0],108))
        dev.seed(1-side,b'unrelated data')
        assert not r.call('eq_storage_start',*dev.offsets)
        assert r.call('gain',0)==2
        r.tap(245,20)
        assert not r.call('eq_storage_flush')
        assert not any(w for w,_,_ in dev.calls)
    for side in (0,1):
        r=Panel(Path(folder)/('conflict'+str(side)))
        dev=SettingsDevice(r)
        assert r.call('eq_storage_start',*dev.offsets)
        dev.seed(side,b'changed after startup')
        r.tap(245,20)
        assert not r.call('eq_storage_flush')
        assert not any(w for w,_,_ in dev.calls)
    print('Foreign slot and concurrent change protections passed for both positions')
    # Exercise the actual ARM retry path at each byte boundary.
    r=Panel(Path(folder)/'retry')
    dev=SettingsDevice(r)
    for budget in range(109):
        dev.memory[:]=nv.memory
        assert r.call('eq_storage_start',*dev.offsets)
        r.tap(245,20)
        dev.budget=budget
        assert not r.call('eq_storage_flush'),budget
        dev.budget=None
        assert r.call('eq_storage_flush'),budget
        assert r.call('eq_storage_start',*dev.offsets)
        assert r.call('band_count')==10,budget
    print('ARM retry and reload passed for all 109 interrupted write budgets')

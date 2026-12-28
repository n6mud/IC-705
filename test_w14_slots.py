"""Power cut model. Two independent storage slots, no hardware writes."""
from w14_virtual import Panel,boot,TemporaryDirectory,Path
with TemporaryDirectory() as tmp:
    p=Panel(Path(tmp)/'source',boot)
    a,b=p.buf,p.buf+256
    assert not p.call('make_slot',a,107,1)
    p.tap(430,20)
    p.tap(48,180)
    p.turn(3)
    assert p.call('make_slot',a,108,0xffffffff)==108
    old=bytes(p.cpu.mem_read(a,108))
    p.tap(245,20)
    p.tap(456,180)
    p.turn(-3)
    assert p.call('make_slot',b,108,0)==108
    new=bytes(p.cpu.mem_read(b,108))
    q=Panel(Path(tmp)/'target',boot)
    def load(first,second):
        q.cpu.mem_write(a,first)
        q.cpu.mem_write(b,second)
        return q.call('restore_slots',a,b)
    blank=bytes([255])*108
    assert load(blank,blank)==0
    for cut in range(108):
        assert load(old,new[:cut]+blank[cut:])==1
        assert q.call('band_count')==5 and q.call('gain',0)==3
        bad=bytearray(new)
        bad[cut]^=1
        assert load(old,bytes(bad))==1
    assert load(old,new)==2 and q.call('band_count')==10
    assert q.call('gain',9)==7
    assert load(new,old)==1
    q.tap(245,20)
    assert q.call('gain',0)==3
    print('108 interrupted writes, 108 corruptions, sequence wrap, both slot orders and both profiles passed')
    # Exercise automatic commits, a fresh boot and an interrupted latest save.
    path=Path(tmp)/'reboot'
    fresh=lambda:Panel(path,boot,slots=True)
    p=fresh()
    p.tap(430,20)
    p.tap(48,180)
    p.turn(2)
    p.tap(245,20)
    p.tap(456,180)
    p.turn(-3)
    q=fresh()
    assert q.call('gain',9)==7 and q.call('band_count')==10
    newest=q.slot_paths[q.active_slot-1]
    newest.write_bytes(newest.read_bytes()[:-1])
    r=fresh()
    assert r.call('gain',9)==10
    r.tap(245,20)
    assert fresh().call('gain',0)==2
    print('Automatic storage and cold boot recovery passed')
    device=r.storage
    # Distinctive data across all three preset pairs in the native block.
    raw=bytes([15,7,5,1,0,0])
    device.write(0x392c0+0x2a,raw)
    assert device.read(0x392c0+0x2a,6)==raw
    c=r.cpu
    from native_settings_lab import BASE,UC_ARM_REG_R4
    c.reg_write(UC_ARM_REG_R4,0x20403740)
    c.emu_start(BASE+0xd6c24,BASE+0xd6c38,count=200000)
    c.reg_write(UC_ARM_REG_R4,0x20403740)
    c.emu_start(BASE+0x63cd8,BASE+0x63cec,count=200000)
    assert c.mem_read(0x203eaa73,6)==raw
    snapshot=device.memory[:]
    active=r.active_slot-1
    prev=device.read(device.offsets[active],108)
    for budget in range(109):
        device.memory[:]=snapshot
        device.budget=budget
        try:device.commit(1-active,new)
        except IOError:pass
        assert device.read(device.offsets[active],108)==prev
        assert device.read(device.offsets[1-active],108)!=new
        assert device.read(0x392c0+0x2a,6)==raw
    device.budget=None
    device.commit(1-active,new)
    assert device.read(device.offsets[1-active],108)==new
    print('Native bandwidth restore, 109 interrupted storage writes and verified commit passed')

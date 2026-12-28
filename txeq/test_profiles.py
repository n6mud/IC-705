from test_native_panel import Panel,Path,TemporaryDirectory
from binascii import crc_hqx
with TemporaryDirectory() as folder:
    path=Path(folder)/'eq.bin'
    p=Panel(path)
    p.tap(430,20)
    p.tap(48,180)
    p.turn(4)
    p.tap(180,20)
    p.turn(45)
    p.tap(245,20)
    p.tap(456,180)
    p.turn(-3)
    p.tap(350,240)
    p.turn(14)
    saved=path.read_bytes()
    assert len(saved)==100 and saved[3]==4
    assert p.call('save_profiles',p.buf,99)==0
    for n in (10,5,10):
        p=Panel(path)
        assert p.call('band_count')==n and p.call('enabled')==1
        if n==10:
            assert p.call('gain',9)==7 and p.call('quality',9)==24
        else:
            assert p.call('frequency',0)==115 and p.call('gain',0)==4
        p.tap(245,20)
    # Reject invalid inactive frequency even with a matching CRC.
    bad=bytearray(saved)
    bad[8:10]=bytes(2)
    bad[98:]=crc_hqx(bad[:98],65535).to_bytes(2,'little')
    before=p.call('radio_revision')
    p.cpu.mem_write(p.buf,bytes(bad))
    assert not p.call('radio_restore',p.buf,100)
    assert p.call('radio_revision')==before
    for size in range(100):
        p.cpu.mem_write(p.buf,saved)
        assert not p.call('radio_restore',p.buf,size)
    path.write_bytes(b'broken')
    p=Panel(path)
    assert p.call('band_count')==10 and p.call('gain',9)==7
    p.tap(245,20)
    assert p.call('gain',0)==4
    print('Both profiles, cold restarts, backup, invalid inactive profile and all truncations passed')

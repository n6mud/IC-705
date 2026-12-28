"""Independent CPU address spaces. Simulated link, no hardware I/O."""
from test_eq_loader import Panel,Path,TemporaryDirectory,descriptor,words
import struct,zlib
with TemporaryDirectory() as folder:
    tx,rx=[Panel(Path(folder)/f'{s}.bin') for s in ('tx','rx')]
    def frame():
        size=tx.call('read_eq_frame',tx.buf,180)
        assert size==180
        data=bytes(tx.cpu.mem_read(tx.buf,size))
        assert zlib.crc32(data[:-4])==int.from_bytes(data[-4:],'little')
        return data
    def deliver(data):
        rx.cpu.mem_write(rx.buf,data)
        return rx.call('receive_eq_frame',rx.buf,len(data))
    def settle():
        for _ in range(240):rx.block([0]*4)
        assert rx.call('applied_eq')==tx.call('radio_revision')
        assert rx.call('export_dm_bank',rx.buf,65)==65
        assert bytes(rx.cpu.mem_read(rx.buf,260))==descriptor(tx)[:-4]+words(1)
    tx.tap(430,20)
    tx.tap(330,180)
    tx.turn(3)
    first=frame()
    for i in range(len(first)):
        assert not deliver(first[:i])
    assert deliver(first) and not deliver(first)
    settle()
    tx.tap(245,20)
    second=frame()
    bad=bytearray(second)
    bad[20]^=1
    assert not deliver(bytes(bad))
    bad[16:20]=struct.pack('<f',float('nan'))
    bad[-4:]=words(zlib.crc32(bad[:-4]))
    assert not deliver(bytes(bad))
    assert deliver(second) and not deliver(first)
    rx.block([0]*4)
    assert not rx.call('export_dm_bank',rx.buf,65)
    tx.tap(456,180)
    tx.turn(-2)
    assert deliver(frame())
    for _ in range(239):rx.block([0]*4)
    settle()
    tx.tap(430,20)
    assert deliver(frame())
    for _ in range(240):rx.block([0]*4)
    assert rx.block([.25,-.5,.125,0])==(.25,-.5,.125,0)
    print('Isolated ARM models passed. Both DSP layouts, replay, CRC, NaN, truncation, queued edit and bypass verified.')

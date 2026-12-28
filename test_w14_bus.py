"""Lab framing only. Each write lands in Unicorn RAM, never a device."""
from w14_virtual import *
from unicorn import UC_HOOK_MEM_WRITE
from test_eq_loader import descriptor
from test_sharc_limiter import core_for,BOX,image,RETURN,COMMAND
candidate=lab/'TX-EQ-limited.emulator.zip'
with zipfile.ZipFile(candidate) as archive:
    binary=archive.read('dsp.bin').translate(flip)
assert binary==image()
dsp=core_for(binary)
with TemporaryDirectory() as tmp:
    tx,rx=[Panel(Path(tmp)/name,lambda:boot(candidate),slots=True) for name in ['source','receiver']]
    c=tx.cpu
    port=0xe800e000
    c.mem_map(port,4096)
    c.mem_map(0xe8201000,4096)
    wire=[]
    def write(cpu,access,address,size,value,data):
        assert size==1
        wire.append((address-port,value))
    c.hook_add(UC_HOOK_MEM_WRITE,write,begin=port,end=port+4)
    previous=[]
    def send():
        assert tx.call('read_eq_frame',tx.buf,180)==180
        frame=bytes(c.mem_read(tx.buf,180))
        # Synthetic marker, never assigned or sent to physical equipment.
        packets=[0xfe000000|(i<<16)|v for i,v in enumerate(struct.unpack('<90H',frame))]
        seq=tx.call('radio_revision')
        assert not tx.call('lab_queue_eq',seq-1,0)
        assert not tx.call('lab_queue_eq',seq,1)
        result=bytearray()
        def dispatch(word):
            entry=dsp.vectors[word>>24]
            assert entry==COMMAND
            dsp.r['R4']=word
            dsp.execute(0x125c41,0x125c55)
            assert dsp.r['I6']==0x70010
        old=dsp.mem[D]
        for bad in (packets[:4]+packets[5:],packets[:5]+[packets[4]]+packets[5:],
                    packets[:8]+[packets[8]^1]+packets[9:],packets[:89]):
            for word in bad:dispatch(word)
            assert dsp.mem[BOX]==0
            dsp.block([0]*4)
            assert dsp.mem[D]==old and dsp.mem[BOX+45]!=seq
        for start in (0,45):
            assert tx.call('lab_queue_eq',seq,start)==45
            assert not tx.call('lab_queue_eq',seq,start)
            for expected in packets[start:start+45]:
                assert c.mem_read(0xe8201114,4)==words(4)
                c.mem_write(0xe8201114,words(0))
                queued=struct.unpack('<I',c.mem_read(0x20380b38,4))[0]
                assert queued==expected
                wire.clear()
                invoke(c,0x113e40,queued)
                assert wire[:2]==[(0,232),(4,254)] and len(wire)==5
                assert all(addr==4 for addr,_ in wire[2:])
                word=int.from_bytes(bytes(v for _,v in wire[1:]),'big')
                assert word==expected
                dispatch(word)
                result.extend(struct.pack('<H',word&65535))
                invoke(c,0x119ee8)
            assert dsp.mem[BOX]==int(start==45)
            if start==0:
                dsp.block([0]*4)
                assert dsp.mem[D]==old and dsp.mem[BOX+45]!=seq
        assert result==frame
        rx.cpu.mem_write(rx.buf,bytes(result))
        assert rx.call('receive_eq_frame',rx.buf,len(result))
        for _ in range(240):rx.block([0]*4)
        assert rx.call('applied_eq')==tx.call('radio_revision')
        # A busy receiver must preserve the pending bank until the audio block.
        dispatch(packets[0]^1)
        assert dsp.mem[BOX]==1 and dsp.mem[BOX+1]==seq
        dsp.block([0]*4)
        assert dsp.mem[BOX]==0 and dsp.mem[BOX+45]==seq
        assert dsp.mem[D+1]==struct.unpack_from('<f',result,12)[0]
        assert np.array_equal([dsp.mem[D+4+i] for i in range(40)],np.frombuffer(result,'<f4',40,16))
        for packet in packets:dispatch(packet)
        assert not dsp.mem[BOX], 'duplicate revision accepted'
        for packet in previous:dispatch(packet)
        assert not dsp.mem[BOX], 'older revision accepted'
        previous[:]=packets
        import zlib
        for offset,value in [(4,2),(8,7)]:
            invalid=bytearray(result)
            struct.pack_into('<I',invalid,0,seq+1)
            struct.pack_into('<I',invalid,offset,value)
            struct.pack_into('<I',invalid,176,zlib.crc32(invalid[:176]))
            for i,v in enumerate(struct.unpack('<90H',invalid)):
                dispatch(0xfe000000|(i<<16)|v)
            assert not dsp.mem[BOX], 'invalid metadata accepted'
        assert dsp.mem[D]==tx.call('band_count')
        assert dsp.mem[D+64]==tx.call('enabled')
    tx.tap(430,20)
    for n in (5,10):
        if n==10:tx.tap(245,20)
        tx.tap(180,180);tx.turn(1)
        send()
        assert rx.call('export_dm_bank',rx.buf,65)==65
        assert bytes(rx.cpu.mem_read(rx.buf,260))==descriptor(tx)[:-4]+words(1)
        pulse=dsp.block([.125,0,0,0])
        assert np.allclose(pulse,rx.block([.125,0,0,0]),atol=1e-5)
    tx.tap(430,20)
    send()
    assert dsp.block([.25,-.5,.125,0])==[.25,-.5,.125,0]
    assert rx.block([.25,.5,-.25,-.5])==(.25,.5,-.25,-.5)
    print('270 queued words, SHARC packet rejection, native byte order, two profile acknowledgments and bypass passed')

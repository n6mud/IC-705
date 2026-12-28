"""Extend the shared USB/LSB voice RX width table by one code."""
import struct
import trace_filters as arm
from function_tile import jump
from unicorn.arm_const import UC_ARM_REG_LR,UC_ARM_REG_R0

def widen(image):
    a=bytearray(image)
    assert a[0x2dd4f3]==42
    assert struct.unpack_from('<4I',a,0x31b930)==(0xe2410004,jump(0x31b934,0x6cfe4),0,0)
    a[0x2dd4f3]=43
    # Code 43 -> virtual 64. Existing code computes (64 - 4) * 100 Hz.
    struct.pack_into('<4I',a,0x31b930,0xe351002b,0x03a01040,0xe2410004,jump(0x31b93c,0x6cfe4))
    return bytes(a)

def verify(app):
    arm.cpu.mem_write(arm.base,app)
    arm.cpu.ctl_flush_tb()
    def call(start,*args):
        for j,v in enumerate(args):arm.reg(UC_ARM_REG_R0+j,v)
        arm.reg(UC_ARM_REG_LR,arm.base+0x5000)
        arm.run(start,0x5000)
        return arm.cpu.reg_read(UC_ARM_REG_R0)
    for mode in range(9):
        limit=call(0x6cf98,mode,0)
        assert limit==(43 if mode==0 else arm.code[0x2dd4f3+mode])
        for index in range(limit+1):
            expected=200*(index+1) if mode==4 else 50*(index+1) if index<10 else 100*(index-4)
            if mode==0 and index>40:expected=(index-37)*1000
            assert call(0x6cfb0,mode,index)==expected
    for mode in (0,1):
        assert call(0x29544,mode,0)==0
        for idx in range(44):
            width=call(0x6cfb0,0,idx)
            center=call(0x6d068,0,width)
            arm.write(0x203e213c,bytes(44))
            arm.write(0x203e2140,bytes([50]))
            arm.write(arm.stack,bytes(8))
            dst=0x20500000
            call(0x6d1cc,0,dst,width,center)
            left,right,span=struct.unpack('<hhH',arm.cpu.mem_read(dst+6,6))
            assert span==width and right-left==width and left+right==2*center
            if idx>40:assert left==50 and right==width+50
            packet=arm.rx(left,right)
            assert (packet&511)*25==right and ((packet>>9)&511)*25-8000==left
        print('SSB mode',mode,'width',span,'neutral PBT',left,right,'command',hex(packet))
    print('88 voice RX cases and all nine mode group limits passed')
if __name__=='__main__':
    from pathlib import Path
    verify(widen(Path('build/ew124-trace/main.application.bin').read_bytes()))

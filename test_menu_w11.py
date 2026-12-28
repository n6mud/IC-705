from experimental_w11 import lab, arm, check, high, low
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3
from struct import unpack
m=(lab/'verified/main.application.bin').read_bytes()
arm.cpu.mem_write(arm.base,m)
def call(start,*args):
    for n,value in zip((UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3),args):
        arm.reg(n,value)
    arm.reg(UC_ARM_REG_LR,arm.base+0x5000)
    arm.run(start,0x5000)
    return arm.cpu.reg_read(UC_ARM_REG_R0)
dest=0x20500000
for p in range(3):
    for l,lo in enumerate(low):
        for h,hi in enumerate(high+(4000,5000)):
            arm.tx(p,l,h)
            check(call(0x147e94,dest,arm.base+0x2e9f90+120*p)==11,'length')
            text=bytes(arm.cpu.mem_read(dest,11)).decode()
            check(text==f'{lo:4} - {hi:4}',text)
print('72 TX menu strings verified')
for mode in (0,1):
    check(call(0x29544,mode,0)==0,'SSB mode')
    for idx in range(43):
        width=call(0x6cfb0,0,idx)
        center=call(0x6d068,0,width)
        arm.write(0x203e213c,bytes(44))
        arm.write(0x203e2140,bytes([50]))
        arm.write(arm.stack,bytes(8))
        call(0x6d1cc,0,dest,width,center)
        left,right,span=unpack('<hhH',arm.cpu.mem_read(dest+6,6))
        check(span==width and left+right==center*2,'PBT')
        packet=arm.rx(left,right)
        check((packet&511)*25==right and ((packet>>9)&511)*25-8000==left,'RX packet')
        if idx>40:check((left,right)==(50,width+50),"50 Hz edge");print(mode,idx,span,left,right,hex(packet))
print('86 RX width and edge tests verified')
def test_loader(d,orig):
    # Parse all records including the new table. Reject any overlap with a previous
    # 32-bit block and verify that the original trailer moved intact.
    import struct
    data=d.translate(flip)
    base=0x40608
    count=0
    while base<0x65000:
        tag,n,v=struct.unpack_from('<III',data,base)
        if tag==0:
            break
        check(tag in (1,2,3,4,5),'unknown tag')
        if tag in (1,4) and base!=0x62dd8:
            check(v+n<=0xc2000 or v>=0xc2420,'overlap')
        size=(0,0,0,2,4,6)[tag]
        base+=12+size*(n+(n%2 if tag in (3,5) else 0))
        count+=1
    check(count==231 and base==0x62dd8+4236,'record count')
    check(d[base:base+0x60c]==orig[0x62dd8:0x633e4],'trailer')
    check(d[0x80000:]==orig[0x80000:] and d[:0x40000]==orig[:0x40000] and d[0x40000:0x40008]==b'31101120','other images')
    print('231 DSP records parsed and original trailer preserved')

from experimental_w11 import flip,original
test_loader((lab/'verified/dsp.image.bin').read_bytes(),(original/'dsp.image.bin').read_bytes())

prior=(original.parent/'experimental-W1.0/verified')
old=(prior/'main.application.bin').read_bytes()
check(m==old[:0x74cc4]+b'3.11'+old[0x74cc8:0x35ffec]+b'CPU W1.1:'+old[0x35fff5:],'unexpected CPU difference')
before=(prior/'dsp.image.bin').read_bytes()
check(before[:0x40000]+b'3110'+before[0x40004:]==(lab/'verified/dsp.image.bin').read_bytes(),'DSP changed')
arm.run(0x17bf18,0x17bf38)
label=bytes(arm.cpu.mem_read(arm.cpu.reg_read(UC_ARM_REG_R2),arm.cpu.reg_read(UC_ARM_REG_R3)))
check(label==b'CPU W1.1:', 'Version screen text')
print('Version row verified',label)

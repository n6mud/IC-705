from w13_lab import lab, arm, check, test_controls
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
test_controls(m,(lab/'verified/dsp.image.bin').read_bytes())
arm.run(0x17bf18,0x17bf38)
label=bytes(arm.cpu.mem_read(arm.cpu.reg_read(UC_ARM_REG_R2),arm.cpu.reg_read(UC_ARM_REG_R3)))
check(label==b'CPU W1.3:', 'Version screen text')
print('Version row verified',label)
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


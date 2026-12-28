"""Execute W1.4 command change, queue, dequeue and simulated IRQ request."""
from w14_virtual import *
from unicorn import UC_HOOK_MEM_READ
c,_,_=boot()
c.mem_map(0xe8201000,4096)
def read(a):return struct.unpack('<I',c.mem_read(a,4))[0]
def run(start,end):
    c.emu_start(BASE+start,BASE+end,count=5000)
    assert c.reg_read(UC_ARM_REG_PC)==BASE+end
buf=0x204987c0
q=0x204988e0
c.mem_write(0x20380b29,b'\1')
c.mem_write(0x204987b9,b'\1')
c.mem_write(q+0x250,b'II')
lookups=[]
c.hook_add(UC_HOOK_MEM_READ,lambda cpu,t,a,n,v,u:lookups.append(a),begin=0x2030c254,end=0x2030c353)
for j in range(384):
    lo,h=divmod(j%128,8)
    mode=j%18
    cmd=0x22000000|mode<<8|lo|(h&3)<<6|(h>>2)<<15
    for reg,value in [(UC_ARM_REG_R4,buf+108),(UC_ARM_REG_R5,buf),(UC_ARM_REG_R7,0),(UC_ARM_REG_SP,0x20580000)]:
        c.reg_write(reg,value)
    c.mem_write(buf+24,words(cmd))
    c.mem_write(buf+132,words(cmd^0x8000))
    c.mem_write(0xe8201114,words(0))
    run(0x114894,0x114908)
    assert not lookups and read(buf+132)==cmd
    assert read(0x20380b38)==cmd and read(0xe8201114)==4
    assert bytes(c.mem_read(q+0x250,2))==bytes([j%74]*2)
    invoke(c,0x119ee8)
    c.mem_write(0xe8201114,words(0))
    run(0x114894,0x114908)
    assert read(0xe8201114)==0
print('384 command changes, selector isolation, 74-slot ring wrap, simulated IRQ and duplicate suppression passed')

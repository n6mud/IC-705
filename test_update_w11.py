"""Offline version and sector selection, no device access."""
from experimental_w11 import lab, root, check, parse
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM
from unicorn.arm_const import UC_ARM_REG_R5,UC_ARM_REG_R8,UC_ARM_REG_R9,UC_ARM_REG_R11,UC_ARM_REG_SP,UC_ARM_REG_PC
from ic705_decode import feedback_decode, lzss_decode
candidate=(lab/'E141.test-container').read_bytes()
stock=(root/'experimental-W1.0-unverified/705E141.dat').read_bytes()
dsp=(lab/'verified/dsp.image.bin').read_bytes()
part=next(p for p in parse(candidate)['parts'] if p['name']=='dsp')
stream,_=feedback_decode(candidate[part['offset']:part['md5_offset']],100,sum(candidate[28:44])%256)
result,n=lzss_decode(stream,len(dsp))
check(result==dsp and n==len(stream),'header-seeded decoding')
check(candidate[32:36]==b'3.11' and dsp[0x40000:0x40008]==b'31101120','tags')
check(candidate[:32]==stock[:32] and candidate[36:84]==stock[36:84] and candidate[88:100]==stock[88:100],'other header fields')
for folder,delta,stateoff,ram in [('decoded131',-0x1408,27,0x203e1a98),('experimental-W1.1/verified',0,28,0x203e1b40)]:
    cpu=Uc(UC_ARCH_ARM,UC_MODE_ARM)
    base,sp,state=0x20005000,0x20500000,0x20400000
    cpu.mem_map(0x20000000,0x600000)
    cpu.mem_write(base,(root/'build'/folder/'main.application.bin').read_bytes())
    cpu.reg_write(UC_ARM_REG_SP,sp)
    def run(pc,end):
        cpu.emu_start(base+pc+delta,base+end+delta,count=500)
        check(cpu.reg_read(UC_ARM_REG_PC)==base+end+delta,'control flow')
    for installed,target in [(b'3.06',candidate),(b'3.11',candidate),(b'3.11',stock),(b'3.06',stock)]:
        cpu.mem_write(ram,installed)
        cpu.mem_write(sp+0x130,target[32:36])
        cpu.mem_write(state+stateoff,bytes(1))
        cpu.reg_write(UC_ARM_REG_R8,state)
        cpu.reg_write(UC_ARM_REG_R5,1)
        cpu.reg_write(UC_ARM_REG_R9,1)
        run(0x67a44,0x67a6c)
        mask=cpu.mem_read(state+stateoff,1)[0]
        check(mask==(2 if installed!=target[32:36] else 0),'selection')
        cpu.reg_write(UC_ARM_REG_R11,state)
        for addr in range(0,0x200000,0x10000):
            cpu.reg_write(UC_ARM_REG_R8,addr)
            run(0x65e2c,0x65e40 if mask and 0x40000<=addr<0x80000 else 0x65db0)
        print(folder,installed,'->',target[32:36], 'selected' if mask else 'skipped')

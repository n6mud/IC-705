"""Offline version and sector selection, no device access."""
from w13_lab import lab,root,check,parse
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM
from unicorn.arm_const import UC_ARM_REG_R5,UC_ARM_REG_R8,UC_ARM_REG_R9,UC_ARM_REG_R11,UC_ARM_REG_SP,UC_ARM_REG_PC
from ic705_decode import feedback_decode, lzss_decode
import sys
from hashlib import sha256
from pathlib import Path
limited='--limited' in sys.argv
eq=limited or '--eq' in sys.argv
lab=root/'build'/('w14-eq-lab' if eq else 'w14-isolated-lab')
candidate=(lab/('W1.4-eq.test-container' if eq else 'W1.4-bandwidth.test-container')).read_bytes()
if limited:
    import zipfile
    candidate=(lab/'eq-navigation-unverified/705E141.dat').read_bytes()
    check(all(parse(candidate)['checks'].values()),'export checks')
    with zipfile.ZipFile(lab/'TX-EQ-limited.emulator.zip') as z:
        packed_cpu=z.read('cpu.bin')
        packed_dsp=z.read('dsp.bin')
original=Path('C:/Ham Radio/Icom 705/705E141/705E141.dat').read_bytes()
check(sha256(original).hexdigest()=='707d40103806f15d757767c0859315200a58322b6f0e32a3e7c87d8467db74c6','E141 source')
check(all(parse(original)['checks'].values()),'E141 checks')
previous=(root/'experimental-W1.1-unverified/705E141.dat').read_bytes()
dsp=packed_dsp if limited else (lab/'verified/dsp.image.bin').read_bytes()
part=next(p for p in parse(candidate)['parts'] if p['name']=='dsp')
stream,_=feedback_decode(candidate[part['offset']:part['md5_offset']],100,sum(candidate[28:44])%256)
result,n=lzss_decode(stream,len(dsp))
check(result==dsp and n==len(stream),'header-seeded decoding')
check(candidate[32:36]==b'3.14' and dsp[0x40000:0x40008]==b'31401120','tags')
check(candidate[:32]==previous[:32] and candidate[36:84]==previous[36:84] and candidate[88:100]==previous[88:100],'other header fields')
for folder,delta,stateoff,ram in [('decoded',0,28,0x203e1b40),(lab.name+'/verified',0,28,0x203e1b40),('w13-shared-tx-lab/verified',0,28,0x203e1b40),('experimental-W1.1/verified',0,28,0x203e1b40)]:
    cpu=Uc(UC_ARCH_ARM,UC_MODE_ARM)
    base,sp,state=0x20005000,0x20500000,0x20400000
    cpu.mem_map(0x20000000,0x600000)
    cpu.mem_write(base,packed_cpu if limited and folder==lab.name+'/verified' else (root/'build'/folder/'main.application.bin').read_bytes())
    cpu.reg_write(UC_ARM_REG_SP,sp)
    def run(pc,end):
        cpu.emu_start(base+pc+delta,base+end+delta,count=500)
        check(cpu.reg_read(UC_ARM_REG_PC)==base+end+delta,'control flow')
    for installed,target in [(b'3.14',original),(b'3.06',candidate),(b'3.06',original),(b'3.14',candidate),(b'3.14',previous),(b'3.11',candidate),(b'3.13',candidate),(b'3.13',previous),(b'3.11',previous)]:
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

"""Offline E131 region-selection test. No radio I/O."""
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM
from unicorn.arm_const import UC_ARM_REG_R5, UC_ARM_REG_R8, UC_ARM_REG_R9, UC_ARM_REG_R11, UC_ARM_REG_SP, UC_ARM_REG_PC
root=Path(__file__).resolve().parent
raw=(root/'1.31/705E131/705E131.dat').read_bytes()
assert raw==ZipFile(root/'1.31/705E131.zip').read('705E131.dat')
assert sha256(raw).hexdigest()=='0b7efd09884bae42edc4cbeacc75a5bbaad4e364d731351e8d90396c067f3a09'
target=(root/'experimental-W1.0-unverified/705E141.dat').read_bytes()
assert sha256(target).hexdigest()=='18d9d2622415c4e63d4390ba5144df881004862aef0efa4cd8e0dec88bc30ce2'
def decoded(folder,name='dsp.image'):
    return (root/'build'/folder/(name+'.bin')).read_bytes()
d=decoded('decoded131')
s=decoded('decoded')
w=decoded('experimental-W1.0/verified')
assert d[0x40000:0x80000]==s[0x40000:0x80000]
print('Program region changes vs W1.0',sum(a!=b for a,b in zip(d[0x40000:0x80000],w[0x40000:0x80000])))
cpu=Uc(UC_ARCH_ARM,UC_MODE_ARM)
base=0x20005000
sp=0x20500000
state=0x20400000
cpu.mem_map(0x20000000,0x600000)
cpu.mem_write(base,decoded('decoded131','main.application'))
cpu.reg_write(UC_ARM_REG_SP,sp)
def run(start,end):
    cpu.emu_start(base+start,base+end,count=500)
    assert cpu.reg_read(UC_ARM_REG_PC)==base+end
for installed in (raw[32:36],b'3.05'):
    # Assume the installed internal tag matches the E131 header, then test a different tag.
    cpu.mem_write(0x203e1a98,installed)
    cpu.mem_write(sp+0x130,target[32:36])
    cpu.mem_write(state+27,b'\0')
    cpu.reg_write(UC_ARM_REG_R8,state)
    cpu.reg_write(UC_ARM_REG_R5,1)
    cpu.reg_write(UC_ARM_REG_R9,1)
    run(0x6663c,0x66664)
    mask=cpu.mem_read(state+27,1)[0]
    assert mask== (0 if installed==b'3.06' else 2)
    cpu.reg_write(UC_ARM_REG_R11,state)
    for addr in range(0x40000,0x80000,0x10000):
        cpu.reg_write(UC_ARM_REG_R8,addr)
        run(0x64a24,0x649a8 if not mask else 0x64a38)
    print(installed,'->',target[32:36], 'four blocks', 'eligible for comparison' if mask else 'skipped')

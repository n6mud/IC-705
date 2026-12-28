"""Conservative internal-slot eligibility for the W1.4 image.

The bulk writer covers the low region. An edit path takes an unsigned halfword
from a settings table with no local bounds check. Report which high-region
slots require an upstream invariant before internal allocation is justified.
"""
from txeq.native_settings_lab import ROOT, BASE, machine, invoke, UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R2, UC_ARM_REG_PC, UC_ARM_REG_LR
import json,struct
image=(ROOT/'build/w14-eq-lab/verified/main.application.bin').read_bytes()
def literal(pc,disp):
    return struct.unpack_from('<I',image,pc+8+disp)[0]
base=literal(0x10911c,0xb3c)
selector=literal(0x1090d4,0xb7c)+0x5c
table=literal(0x1090d8,0xb7c)+0x1527
cpu=machine(image)
writes=[]
def hook(c,pc,size,data):
    if pc==BASE+0x59464:writes.append((c.reg_read(UC_ARM_REG_R0),c.reg_read(UC_ARM_REG_R2)))
    c.reg_write(UC_ARM_REG_PC,c.reg_read(UC_ARM_REG_LR))
for off in [0x21a98c,0x59464]:
    cpu.hook_add(UC_HOOK_CODE,hook,begin=BASE+off,end=BASE+off)
cpu.mem_write(selector,b'\0\0')
report=[]
for slot in range(0,0x40000,128):
    if slot<0x355c0:
        report.append([hex(slot),'bulk write'])
        continue
    index=(slot-base)//16
    cpu.mem_write(table,struct.pack('<H',index))
    writes.clear()
    invoke(cpu,0x1090d0)
    addr,n=writes[-1]
    assert addr<=slot<addr+n and n==16
    report.append([hex(slot),'requires upstream selector bound',index,hex(addr)])
path=ROOT/'build/w14-eq-lab/internal-slot-eligibility.json'
path.write_text(json.dumps(report,indent=1))
print(len(report),'slots assessed;',sum(len(r)==4 for r in report),'with conditional overlap')

"""Exercise the stock bulk commit with differing buffers. Capture logical writes."""
from txeq.native_settings_lab import machine, BASE, ROOT, UC_HOOK_CODE, UC_ARM_REG_R0, UC_ARM_REG_R2, UC_ARM_REG_LR, UC_ARM_REG_PC, invoke
import json
image=(ROOT/"build/w14-eq-lab/verified/main.application.bin").read_bytes()
limit=0x355c0
report=[]
for length in (0,1,1023,1024,1025,limit-1,limit,0x40000):
    cpu=machine(image)
    cpu.mem_map(0x20600000,0x100000)
    cpu.mem_write(0x20625d84,b'X'*limit)
    cpu.mem_write(0x20625d84+0x40000,length.to_bytes(4,'little'))
    writes=[]
    def record(cpu,pc,size,unused):
        writes.append((cpu.reg_read(UC_ARM_REG_R0),cpu.reg_read(UC_ARM_REG_R2)))
        cpu.reg_write(UC_ARM_REG_R0,0)
        cpu.reg_write(UC_ARM_REG_PC,cpu.reg_read(UC_ARM_REG_LR))
    cpu.hook_add(UC_HOOK_CODE,record,begin=BASE+0x59464,end=BASE+0x59464)
    invoke(cpu,0x63c10)
    end=0
    for offset,size in writes:
        assert offset==end and size>0
        end+=size
    assert end==limit
    report.append(dict(input_length=length,writes=len(writes),first=0,end_exclusive=end))
(ROOT/'build/w14-eq-lab/bulk-write-map.json').write_text(json.dumps(report,indent=2))
print('Covered 0..0x355bf across eight modeled lengths')

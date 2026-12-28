"""Trace logical NVRAM spans used by bulk readers in the W1.4 application."""
from txeq.native_settings_lab import machine, invoke, BASE, ROOT, UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_LR, UC_ARM_REG_PC
import json
image = (ROOT/'build/w14-eq-lab/verified/main.application.bin').read_bytes()
rows = []
for entry in (0xd1050, 0xd6bd8):
    for selector in range(8):
        cpu = machine(image)
        def read(cpu, pc, size, user):
            addr, buf, length = [cpu.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2)]
            rows.append(dict(reader=hex(entry), selector=selector, start=hex(addr), end_exclusive=hex(addr+length)))
            if addr == 0x3fc80:
                cpu.mem_write(buf, bytes([selector]))
            cpu.reg_write(UC_ARM_REG_R0, 0)
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))
        cpu.hook_add(UC_HOOK_CODE, read, begin=BASE+0x59698, end=BASE+0x59698)
        invoke(cpu, entry, 0x20400000, 0x20480000, 0x20500000)
target = ROOT/'build/w14-eq-lab/storage-read-map.json'
target.write_text(json.dumps(rows, indent=2))
print(len(rows), 'logical reads traced')

"""Inventory direct ARM calls into storage routines. Unknown arguments stay unknown."""
import csv
from pathlib import Path
import struct
import re
import capstone
root=Path(__file__).resolve().parent
data=(root/'build/w14-eq-lab/verified/main.application.bin').read_bytes()
dis=capstone.Cs(capstone.CS_ARCH_ARM,capstone.CS_MODE_ARM)
rows=[]
routines={0x59464:'settings_write',0x59698:'settings_read',0x56b18:'physical_write',0x56bc4:'physical_read'}
for pc in range(0,len(data)-4,4):
    word=struct.unpack_from('<I',data,pc)[0]
    if (word>>25)&7!=5 or word>>28==15:continue
    disp=(word&0xffffff)<<2
    target=pc+8+(disp if disp<0x2000000 else disp-0x4000000)
    if target not in routines:continue
    regs={}
    for ins in dis.disasm(data[max(0,pc-48):pc],max(0,pc-48)):
        args=ins.op_str.split(', ')
        dst=args[0]
        if ins.mnemonic.startswith('b') or ins.mnemonic.startswith(('ldm','pop')):
            regs.clear()
            continue
        if ins.mnemonic in ('str','strb','strh','cmp','tst'):continue
        value=None
        if ins.mnemonic in ('mov','movw') and len(args)==2:
            value=int(args[1][1:],0) if args[1].startswith('#') else regs.get(args[1])
        elif ins.mnemonic=='ldr':
            m=re.fullmatch(r'r\d+, \[pc, #(-?0x[0-9a-f]+)\]',ins.op_str)
            if m:value=struct.unpack_from('<I',data,ins.address+8+int(m[1],0))[0]
        regs[dst]=value
    kind='call' if word&(1<<24) else 'branch'
    rows.append([hex(pc),routines[target],kind,*(hex(regs[r]) if regs.get(r) is not None else '' for r in ('r0','r2'))])
out=root/'build/w14-eq-lab/storage-call-inventory.csv'
with out.open('w',newline='') as f:
    writer=csv.writer(f)
    writer.writerow(['call_offset','callee','transfer','possible_address','possible_length'])
    writer.writerows(rows)
from collections import Counter
print(Counter(row[1] for row in rows))

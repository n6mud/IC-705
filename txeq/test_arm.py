"""Run the TX EQ ARM object with host math and a display recorder, never radio I/O."""
import math,struct
from pathlib import Path
from elftools.elf.elffile import ELFFile
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_ARM,UC_HOOK_CODE
from unicorn.arm_const import *
from collections import Counter
cpu=Uc(UC_ARCH_ARM,UC_MODE_ARM)
cpu.mem_map(0x10000,0x200000)
cpu.reg_write(UC_ARM_REG_C1_C0_2,0xf00000)
cpu.reg_write(UC_ARM_REG_FPEXC,0x40000000)
with Path('test.elf').open('rb') as f:
 elf=ELFFile(f)
 for p in elf.iter_segments():
  if p.header.p_type=='PT_LOAD':cpu.mem_write(p.header.p_vaddr,p.data())
 symbols={s.name:s.entry.st_value for s in elf.get_section_by_name('.symtab').iter_symbols()}
cpu.mem_write(0x80000,bytes.fromhex('1eff2fe1')*8)
def f64(r):
 return struct.unpack('<d',struct.pack('<Q',cpu.reg_read(r)))[0]
def put(v):
 cpu.reg_write(UC_ARM_REG_D0,struct.unpack('<Q',struct.pack('<d',v))[0])
labels=[]
calls=Counter()
def host(c,pc,size,data):
 i=(pc-0x80000)//4
 calls[i]+=1
 if i<4:
  x=f64(UC_ARM_REG_D0)
  put(math.pow(x,f64(UC_ARM_REG_D1)) if i==2 else (math.sin,math.cos,None,math.log)[i](x))
 elif i==7:
  labels.append(bytes(c.mem_read(c.reg_read(UC_ARM_REG_R2),24)).split(bytes(1))[0].decode())
cpu.hook_add(UC_HOOK_CODE,host,begin=0x80000,end=0x8001c)
def call(fn,*args):
 cpu.reg_write(UC_ARM_REG_SP,0x200000)
 cpu.reg_write(UC_ARM_REG_LR,0x90000)
 for i,x in enumerate(args):cpu.reg_write(UC_ARM_REG_R0+i,x&0xffffffff)
 cpu.emu_start(symbols[fn],0x90000,count=3000000)
 assert cpu.reg_read(UC_ARM_REG_PC)==0x90000
 return cpu.reg_read(UC_ARM_REG_R0)
assert call('configure',48000)
for i,f in enumerate([70,160,320,2400,5000]):
 call('touch',48+96*i,176)
 assert call('selected')==i and call('frequency',i)==f
 call('touch',210,242)
 call('touch',350,242)
 call('move_touch',465,242)
 call('release_touch')
 assert call('gain',i)==1 and call('quality',i)==100
call('render')
assert all(v in labels for v in ['TX EQ','70 Hz','160 Hz','320 Hz','2400 Hz','5000 Hz','10.0'])
assert calls[4]>400 and calls[5]>5 and calls[6]>5
print('ARM display labels',labels)
call('bypass',1)
put(.25);call('tx_sample');assert f64(UC_ARM_REG_D0)==.25
print('ARM controls and bypass passed')


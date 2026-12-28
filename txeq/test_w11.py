"""Verify W1.1 stock SSB TX tone-control packet fields with synthetic RAM."""
from pathlib import Path
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_ARM
from unicorn.arm_const import *
import struct
root=Path(__file__).resolve().parents[1]
cpu=Uc(UC_ARCH_ARM,UC_MODE_ARM)
cpu.mem_map(0x20000000,0x600000)
base=0x20005000
cpu.mem_write(base,(root/'build/experimental-W1.1/verified/main.application.bin').read_bytes())
reg=cpu.reg_write
write=cpu.mem_write
def run(pc,end):
 cpu.emu_start(base+pc,base+end,count=30)
 assert cpu.reg_read(UC_ARM_REG_PC)==base+end
def packet(bass,treble):
 write(0x203eaa49,bytes([bass]))
 write(0x203eaa4e,bytes([treble]))
 reg(UC_ARM_REG_R0,0)
 reg(UC_ARM_REG_R4,0x203e1e54)
 reg(UC_ARM_REG_R5,0x203eaa49)
 run(0xcef70,0xcef84)
 reg(UC_ARM_REG_SP,0x20500000)
 reg(UC_ARM_REG_R6,0x203e1e54)
 reg(UC_ARM_REG_R4,0x204987c0)
 run(0x1155bc,0x1155c4)
 run(0x115628,0x115648)
 run(0x115694,0x11569c)
 return struct.unpack('<I',cpu.mem_read(0x204987ec,4))[0]
for b in range(11):
 for t in range(11):
  assert packet(b,t)==0x400001ef|(3*t<<15)|(3*b<<10)
print('All 121 W1.1 bass and treble pairs verified, RX fields retained')

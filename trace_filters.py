"""Run original E141 ARM filter packing instructions in isolated RAM. pip install unicorn"""
from pathlib import Path
from hashlib import sha256
from struct import pack, unpack
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM
from unicorn.arm_const import (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2,
    UC_ARM_REG_R3, UC_ARM_REG_R4, UC_ARM_REG_R5, UC_ARM_REG_R6, UC_ARM_REG_R9,
    UC_ARM_REG_SP, UC_ARM_REG_PC)

image = Path(__file__).parent / 'build/decoded/main.application.bin'
code = image.read_bytes()
if sha256(code).hexdigest() != 'c6dcce4721b373bce1554abdc6a00d74726b4214f7d20e2e146577504b2692a9':
    raise ValueError('Requires the decoded E141 application')
base, stack, output = 0x20005000, 0x20580000, 0x204987c0
cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
cpu.mem_map(0x20000000, 0x600000)
cpu.mem_write(base, code)
reg = cpu.reg_write
write = cpu.mem_write
reg(UC_ARM_REG_SP, stack)
reg(UC_ARM_REG_R4, output)

def run(start, end):
    cpu.emu_start(base+start, base+end, count=1000)
    if cpu.reg_read(UC_ARM_REG_PC) != base+end:
        raise RuntimeError('Incomplete emulation')

def word(offset):
    return unpack('<I',cpu.mem_read(output+offset,4))[0]

def tx(preset, low, high):
    # Synthesize normal voice state. Run the preset copy, then the packet builder.
    settings = 0x203eaa49
    reg(UC_ARM_REG_R5,settings)
    reg(UC_ARM_REG_R4,0x203e1e54)
    write(settings+0x6d9,b'\0')
    write(settings+0x6f0,bytes([preset]))
    write(settings+0x2a+2*preset,bytes([low,high]))
    run(0xceed8,0xceefc)
    reg(UC_ARM_REG_R4,output)
    reg(UC_ARM_REG_R6,0x203e1e54)
    run(0x114e14,0x114e1c)
    run(0x114e60,0x114e84)
    return word(0x18)

def rx(left,right):
    # Synthetic signed edge inputs. Execute both original Thumb division calls.
    reg(UC_ARM_REG_R4, output)
    reg(UC_ARM_REG_R5, 0x203e1ea6)
    write(0x203e215e,pack('<hh',left,right))
    reg(UC_ARM_REG_R0,0x203e213c)
    reg(UC_ARM_REG_R4,0x203e1ea6)
    run(0xcf978,0xcf988)
    reg(UC_ARM_REG_R4,output)
    reg(UC_ARM_REG_R9,code[0x307271])
    reg(UC_ARM_REG_R1,0)
    reg(UC_ARM_REG_R2,0)
    reg(UC_ARM_REG_R3,0x21)
    write(stack+0x24,bytes(4))
    run(0x115364,0x1154a0)
    return word(0x14)

if __name__ == '__main__':
    for p in range(3):
        for lo in range(4):
            for hi in range(6):
                assert tx(p,lo,hi) == 0x22000000 | lo << 2 | (hi & 3)
    for hi in range(6):
        print('TX index',hi,hex(tx(0,0,hi)))
    for width in (3000,3600,4000,5000):
        for left in (0,-width):
            right = left+width
            result = rx(left,right)
            print('RX',left,right,hex(result))
            assert result == 0x20000000 | ((left+8000)//25)<<9 | (right//25)

"""Earlier EW1.38 bit-15 experiment. See test_ew138_tune_arm.py for CW."""
from pathlib import Path
import struct
import subprocess

from unicorn import Uc, UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_ARM
from unicorn.arm_const import (UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0,
                               UC_ARM_REG_R1, UC_ARM_REG_R5, UC_ARM_REG_SL, UC_ARM_REG_SP)


def firmware(application=None):
    image = Path(__file__).with_name("build") / "ew138-trace" / "main.application.bin"
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.mem_map(0x20000000, 0x800000)
    # Zero-filled peripheral registers for the idle input checks.
    cpu.mem_map(0xfcfe0000, 0x20000)
    cpu.mem_write(0x20005000, image.read_bytes() if application is None else application)
    return_address = 0x20400000

    def run(entry, stop=return_address):
        cpu.reg_write(UC_ARM_REG_SP, 0x207f0000)
        cpu.reg_write(UC_ARM_REG_LR, return_address)
        cpu.emu_start(entry, stop, count=20000)
        assert cpu.reg_read(UC_ARM_REG_PC) == stop

    # Synthetic state for a permitted USB key input on the first VFO.
    cpu.mem_write(0x20380bd6, b"\x02")
    cpu.mem_write(0x203e1d99, b"\x01")
    return cpu, run


def test_key_word():
    cpu, run = firmware()
    for mode in range(8):
        cpu.mem_write(0x20498ec8, bytes([mode]))
        words = []
        for key in (0, 1, 0):
            cpu.mem_write(0x203e1ba2, bytes([key]))
            run(0x2011b824)
            # Stop immediately after the first control word is stored.
            run(0x20119d08, 0x2011a060)
            words.append(struct.unpack("<I", cpu.mem_read(0x204987c0, 4))[0])
        assert words[0] == words[2], (mode, words)
        assert words[0] & 0x8000 == 0, (mode, words)
        assert words[0] ^ words[1] == (0x8000 if mode in (4, 5) else 0), (mode, words)
        print(mode, *(f"{word:08x}" for word in words))


def test_sweep_without_ptt():
    cpu, run = firmware()
    for address in (0x203ebc33, 0x203ebc57):
        cpu.mem_write(address, b"\x11")
    # Action 0xf5 toggles a frequency sweep. Leave TX status and CW input
    # entirely under firmware control, including the normal request checks.
    for active in (False, True, False):
        if active or cpu.mem_read(0x20401f6a, 1)[0] & 1:
            run(0x201027f4)
        assert bool(cpu.mem_read(0x20401f6a, 1)[0] & 1) == active
        for entry in (0x20109638, 0x2010a944, 0x20109f98, 0x200d43b0, 0x2011d908):
            cpu.reg_write(UC_ARM_REG_R0, 0)
            run(entry)
        assert cpu.mem_read(0x203809b0, 4) == bytes(4)
        assert cpu.mem_read(0x203806f4, 1)[0] & 0x80 == 0
        assert cpu.mem_read(0x20498ec8, 1)[0] == 1
        run(0x2011b824)
        run(0x20119d08, 0x2011a060)
        word = struct.unpack("<I", cpu.mem_read(0x204987c0, 4))[0]
        assert word & 0x8000 == 0
        print("Sweep", active, "USB", f"{word:08x}")


def test_sweep_mode_override():
    cpu, run = firmware()
    # Both VFOs start in USB with filter 1. Keep the original bytes intact.
    for address in (0x203ebc33, 0x203ebc57):
        cpu.mem_write(address, b"\x11")
    for held in (False, True, False):
        # Model the transmit status and sampled key input independently.
        cpu.mem_write(0x203806f4, bytes([0x80 if held else 0]))
        cpu.mem_write(0x203e1ba2, bytes([held]))
        run(0x20102354 if held else 0x20102074)
        assert cpu.mem_read(0x20401f6a, 1)[0] & 1 == held
        for entry in (0x200d43b0, 0x2011d908):
            cpu.reg_write(UC_ARM_REG_R0, 0)
            run(entry)
        assert cpu.mem_read(0x20498ec8, 1)[0] == (4 if held else 1)
        for address in (0x203ebc33, 0x203ebc57):
            assert cpu.mem_read(address, 1) == b"\x11"
        run(0x2011b824)
        run(0x20119d08, 0x2011a060)
        word = struct.unpack("<I", cpu.mem_read(0x204987c0, 4))[0]
        assert bool(word & 0x8000) == held
        print("Mode 4" if held else "USB", f"{word:08x}")


def test_simulated_button_to_bit15():
    driver = Path(__file__).with_name("build") / "Release" / "test_tune_button.exe"
    scans = [(0, 8, 1), (10, 24, 1), (759, 24, 1), (760, 24, 1),
             (800, 24, 1), (801, 8, 1), (900, 24, 1), (950, 8, 1),
             (1000, 24, 1), (1750, 24, 1), (1751, 24, 0), (2600, 24, 1), (2601, 8, 1)]
    trace = subprocess.run([driver, "--trace"], check=True, text=True, capture_output=True,
                           input="".join(f"{t} {raw} {ok}\n" for t, raw, ok in scans))
    requests = list(map(int, trace.stdout.split()))
    assert requests == [0, 0, 0, 1, 1, 0, 0, 0, 0, 1, 0, 0, 0]
    cpu, run = firmware()
    # Simulate connected USB control lines assigned to SEND and CW keying.
    cpu.mem_write(0x203eaacf, b"\x01")
    cpu.mem_write(0x203eaad1, b"\x02")
    cpu.mem_write(0x20402c20, b"\x01")
    cpu.mem_write(0x20403424, struct.pack("<I", 1))
    for address in (0x203ebc33, 0x203ebc57):
        cpu.mem_write(address, b"\x11")

    def sample_lines(uc, pc, size, data):
        uc.mem_write(uc.reg_read(UC_ARM_REG_R1), bytes([3 * request, 0]))
        uc.reg_write(UC_ARM_REG_R0, 0)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def select_mode(uc, pc, size, data):
        # Prototype only. Apply the temporary mode to the active VFO after TX.
        if request and uc.reg_read(UC_ARM_REG_R5) == 0 and uc.mem_read(0x203806f4, 1)[0] & 0x80:
            uc.reg_write(UC_ARM_REG_SL, 4)

    cpu.hook_add(UC_HOOK_CODE, sample_lines, begin=0x20244ccc, end=0x20244ccc)
    cpu.hook_add(UC_HOOK_CODE, select_mode, begin=0x200d44f0, end=0x200d44f0)
    for (time, _, _), request in zip(scans, requests):
        for entry in (0x20109638, 0x2010a944, 0x20109f98, 0x200d39dc,
                      0x200d43b0, 0x2011d908, 0x2011b824):
            cpu.reg_write(UC_ARM_REG_R0, 0)
            run(entry)
        run(0x20119d08, 0x2011a060)
        word = struct.unpack("<I", cpu.mem_read(0x204987c0, 4))[0]
        assert bool(cpu.mem_read(0x203806f4, 1)[0] & 0x80) == request
        assert cpu.mem_read(0x20498ec8, 1)[0] == (4 if request else 1)
        assert bool(word & 0x8000) == request
        for address in (0x203ebc33, 0x203ebc57):
            assert cpu.mem_read(address, 1) == b"\x11"
        print(time, "Mode 4" if request else "USB", f"{word:08x}")


if __name__ == "__main__":
    test_key_word()
    test_sweep_without_ptt()
    test_sweep_mode_override()
    test_simulated_button_to_bit15()

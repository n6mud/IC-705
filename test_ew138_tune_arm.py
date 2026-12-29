"""Run an EW1.38 AUTO TUNE prototype entirely inside Unicorn."""
from pathlib import Path
import struct
from functools import lru_cache
from unicorn.arm_const import UC_ARM_REG_R0
from test_ew138_cw import firmware
from ew138_tune_lab import apply, STATE


@lru_cache(maxsize=1)
def application():
    return apply((Path(__file__).parent / "build/ew138-trace/main.application.bin").read_bytes())


def radio(start_mode):
    cpu, run = firmware(application())
    # Idle touch panel, no connected USB device.
    cpu.mem_write(0x203e1f23, b"\x01")
    cpu.mem_write(0x203e1d99, b"\x00")
    cpu.mem_write(0x203e2128, bytes([start_mode << 4]))
    cpu.mem_write(0x203e212f, bytes([start_mode << 4]))
    saved = bytes([(start_mode << 4) | 1])
    for address in (0x203ebc33, 0x203ebc57):
        cpu.mem_write(address, saved)
    return cpu, run, saved


def test_hold(start_mode=1):
    cpu, run, saved = radio(start_mode)
    # Advance the scanner through all seven rows on each input change.
    for pressed, ticks, expected in [(0, 0, 0), (1, 0, 0), (1, 199, 0),
                                     (1, 200, 1), (1, 201, 1), (1, 65535, 1),
                                     (1, 0, 1), (0, 1, 0), (1, 0, 0),
                                     (1, 200, 1), (0, 201, 0)]:
        cpu.mem_write(0x203e1f1d, bytes([pressed << 4]))
        cpu.mem_write(0x203808ec, struct.pack("<H", ticks))
        for _ in range(7 if pressed else 1):
            run(0x2007f094)
        assert cpu.mem_read(STATE, 1)[0] == expected
        for entry in (0x20109638, 0x2010a944, 0x20109f98, 0x200d39dc,
                      0x200d43b0, 0x2011d908, 0x2011b824):
            cpu.reg_write(UC_ARM_REG_R0, 0)
            run(entry)
        run(0x20119d08, 0x2011a060)
        word = struct.unpack("<I", cpu.mem_read(0x204987c0, 4))[0]
        tx = cpu.mem_read(0x203806f4, 1)[0] >> 7
        mode = cpu.mem_read(0x20498ec8, 1)[0]
        assert tx == expected and mode == (2 if expected else start_mode), (start_mode, ticks)
        assert bool(word & 0x10000) == expected
        assert word & 0x8000 == 0
        assert cpu.mem_read(0x20402c20, 1) == b"\0"
        for address in (0x203ebc33, 0x203ebc57):
            assert cpu.mem_read(address, 1) == saved
    print(f"Mode {start_mode}: two holds, rollover and release passed")


def test_tap():
    cpu, run, _ = radio(2)
    # In CW, the original AUTO TUNE action sets the first VFO's tune flag.
    cpu.mem_write(0x203e1f1d, b"\x10")
    for _ in range(7):
        run(0x2007f094)
    assert cpu.mem_read(0x20387144, 1) == b"\0"
    cpu.mem_write(0x203808ec, struct.pack("<H", 199))
    cpu.mem_write(0x203e1f1d, b"\0")
    run(0x2007f094)
    assert cpu.mem_read(0x20387144, 1) == b"\x01"
    assert cpu.mem_read(STATE, 1) == b"\0"
    print("CW short tap reached the original AUTO TUNE action")


if __name__ == "__main__":
    test_tap()
    for mode in range(8):
        test_hold(mode)

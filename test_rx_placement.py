"""Exercise the RX selector against the DSP's shared physical SRAM."""
import struct

import build_ew137 as failed
import build_ew138 as fixed
from w13_lab import flip, root


def program_memory(dsp):
    data = dsp.translate(flip)
    ram = {}
    for kind, address, count, offset in fixed.blocks(data):
        if kind == 5:
            address = 0x124000 + 3*(address - 0x8c000)
            count *= 3
        elif kind != 3:
            continue
        payload = struct.unpack_from(f'<{count}H', data, offset+12)
        ram.update(enumerate(payload, address))
    return ram


def test_rx_placement():
    base = (root/'build/ew124-trace/dsp.image.bin').read_bytes()
    bad = failed.patch(base)
    good = fixed.patch(base)
    assert failed.bank() == fixed.bank()
    fixed.audit(base.translate(flip))
    try:
        fixed.audit(bad.translate(flip))
    except ValueError as error:
        assert '0x90747 at 0x1315d5' in str(error)
    else:
        raise AssertionError('EW137 overlap escaped detection')
    baseline = program_memory(base)
    broken = program_memory(bad)
    corrected = program_memory(good)
    protected = range(0x1315d5, 0x1315ea)
    assert any(baseline[i] != broken[i] for i in protected)
    for pc, value in baseline.items():
        if not fixed.HOOK <= pc < fixed.HOOK + 3:
            assert corrected[pc] == value, hex(pc)
    for pc, code in fixed.selector():
        assert all(pc+i not in baseline for i in range(len(code)//2))
    fixed.validate(good)


if __name__ == '__main__':
    test_rx_placement()

"""EW1.36: refresh SSB voice TBW at packet construction, offline only."""
import struct
import subprocess
import sys
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from elftools.elf.elffile import ELFFile
from scipy.signal import sosfreqz
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R4, UC_ARM_REG_R6, UC_ARM_REG_SP

import w14_lab as lab
from function_tile import jump
from mixer_ew124 import if_stage, verify
from w13_lab import arm, check, decode_file, flip, parse, repack, root, words

HOOK = 0x114e5c
STUB = 0x31bf00
SETTINGS = 0x203eaa49
CACHE = 0x203e1e54
LAB = root / 'build/w14-eq-lab'


def patch(image, tmp):
    obj = tmp / 'voice_tbw.o'
    subprocess.run([sys.executable, '-m', 'ziglang', 'cc', '-target',
                    'arm-freestanding-eabihf', '-mcpu=cortex_a9', '-c',
                    str(root / 'txeq/voice_tbw.S'), '-o', str(obj)], check=True)
    with obj.open('rb') as stream:
        elf = ELFFile(stream)
        check(not elf.get_section_by_name('.rel.text'), 'unresolved assembly')
        code = elf.get_section_by_name('.text').data()
    for marker, target in [(0xeeee0001, 0x31ba10), (0xeeee0002, HOOK + 4)]:
        check(code.count(words(marker)) == 1, 'branch marker')
        offset = code.index(words(marker))
        code = code.replace(words(marker), words(jump(STUB + offset, target)))
    check(len(code) <= 256 and image[STUB:STUB+256] == bytes(256), 'stub space')
    check(image[HOOK:HOOK+8] == words(0xe5cd0025, jump(HOOK+4, 0x31ba00)), 'hook')
    check(image.count(b'EW1.35:  ') == 1, 'version')
    app = bytearray(image.replace(b'EW1.35:  ', b'EW1.36:  '))
    app[STUB:STUB+len(code)] = code
    app[HOOK:HOOK+4] = words(jump(HOOK, STUB))
    return bytes(app)


def test_switch(old, new, dsp):
    cpu = arm.cpu
    def load(app):
        arm.write(arm.base, app)
        cpu.ctl_flush_tb()
        arm.reg(UC_ARM_REG_SP, arm.stack)
        arm.reg(UC_ARM_REG_R4, arm.output)
        arm.reg(UC_ARM_REG_R6, CACHE)

    def packet(mode, flags):
        arm.write(CACHE+0x36, bytes([flags]))
        arm.write(arm.stack+0x24, words(0x220080ff | mode << 16))
        arm.reg(UC_ARM_REG_R0, 1)
        arm.run(HOOK, 0x114e84)
        return arm.word(0x18)

    def select(preset):
        arm.reg(UC_ARM_REG_R0, preset)
        arm.run(0x7b6c8, 0x7b6f4)

    load(old)
    arm.write(SETTINGS+0x2a, bytes([0, 7, 2, 3, 5, 1]))
    arm.write(SETTINGS+0x6d9, bytes([0]))
    arm.write(CACHE+0x34, bytes([0, 7]))
    select(2)
    check(packet(0, 0) == 0x220081c0, 'EW135 stale cache reproduction')
    load(new)
    check(packet(0, 0) == 0x22000145, 'EW136 immediate NAR')
    image = dsp.translate(flip)
    for mode in (0, 1):
        for vfo in (0, 1):
            arm.write(0x203e84c0, bytes([2*vfo]))
            field = 0x203e2120 + 7*vfo + 15
            arm.write(field, bytes([mode << 4, 0]))
            for source in (0, 1, 2):
                arm.write(SETTINGS+0x6d9, bytes([source]))
                for preset in (0, 2, 1, 0, 2, 0):
                    select(preset)
                    lo, hi = [(0, 7), (2, 3), (5, 1)][preset]
                    for flags in range(4):
                        cmd = packet(mode, flags)
                        expected = 0x22000100 | mode << 16 | flags << 4
                        expected |= lo | (hi & 3) << 6 | (hi >> 2) << 15
                        check(cmd == expected, 'live preset packet')
                    high = ((cmd >> 6) & 3) | ((cmd >> 13) & 4)
                    sos = if_stage(image, high, mode, cmd & 15)
                    freq = 12000 + (1-2*mode)*np.array([1000, 5000])
                    db = 20*np.log10(abs(sosfreqz(sos, worN=freq, fs=48000)[1]))
                    check(db[0] > -.52 and (db[1] > -.52 if preset == 0 else db[1] < -80), 'IF')
                    if source == vfo == 0:
                        print('mode', mode, 'preset', preset, hex(cmd), '1/5 kHz dB', db.round(1))
            arm.write(field+1, bytes([1]))
            check(packet(mode, 0) == (0x220081c0 | mode << 16), 'DATA fallback')
            arm.write(field+1, bytes([0]))
    for mode in range(2, 256):
        check(packet(mode, 0) == (0x220081c0 | mode << 16), 'mode fallback')
    arm.write(SETTINGS+0x6d9, bytes([0]))
    arm.write(0x203e84c0, bytes([0]))


def build(tmp):
    source = LAB / 'EW135-unverified/705EW135.dat'
    raw = source.read_bytes()
    check(sha256(raw).hexdigest() == '395977c2a3abd6d07dbf9fa081f82c305ba90d96a8ac8c7d703a6cc0f3631119', 'EW135')
    before, after = tmp / 'before', tmp / 'after'
    decode_file(source, before, independent=True)
    original = (before / 'main.application.bin').read_bytes()
    app = patch(original, tmp)
    test_switch(original, app, (before / 'dsp.image.bin').read_bytes())
    trial = repack(raw, app)
    check(all(parse(trial)['checks'].values()), 'container')
    path = tmp / '705EW136.dat'
    path.write_bytes(trial)
    decode_file(path, after, independent=True)
    for file in before.glob('*.bin'):
        if file.name in ('main.lzss.bin', 'main_body.clear.bin'):
            continue
        expected = app if file.name == 'main.application.bin' else file.read_bytes()
        check((after / file.name).read_bytes() == expected, file.name)
    dsp = (after / 'dsp.image.bin').read_bytes()
    verify(dsp)
    lab.test(app, dsp)
    dest = LAB / 'EW136-unverified' / path.name
    dest.parent.mkdir(exist_ok=True)
    if dest.exists() and dest.read_bytes() != trial:
        raise FileExistsError(dest)
    dest.write_bytes(trial)
    print(dest, sha256(dest.read_bytes()).hexdigest())


if __name__ == '__main__':
    with TemporaryDirectory() as tmp:
        build(Path(tmp))

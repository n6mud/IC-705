"""EW1.39 offline candidate: narrow SSB audio guard after EQ and limiting."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import struct

import numpy as np
from scipy.signal import ellip

import build_ew138 as rx
from build_ew136 import LAB, CACHE, SETTINGS, HOOK as PACKET
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R4, UC_ARM_REG_R6, UC_ARM_REG_SP
from build_ew124 import selection
from mixer_ew124 import address, blocks, disasm, flip, swap, verify, RAW
from w13_lab import arm, check, decode_file, parse, words
from sharc_lab import Core, program

w = rx.w
HOOK = 0x12eb96
PM = 0x132000
DM = 0xc3700
STAGES = 5
STATE = DM + 4 + 4*STAGES
AUDIO = 0xb8ca2
DEST = 0xb8cbe
FILTER = 0x131620


def descriptor():
    sos = ellip(2*STAGES, .1, 85, 3000, fs=48000, output='sos')
    gain = np.prod(sos[:, 0])
    sos[:, :3] /= sos[:, :1]
    rows = np.column_stack((-sos[:, 5], -sos[:, 4], sos[:, 2], sos[:, 1]))
    header = struct.pack('<IfII', STAGES, gain, DM+4, STATE)
    return header + rows.astype('<f4').tobytes() + bytes(8*STAGES)


def assemble():
    # TX mode 0/1 and high index 0/1 only. Use the native command for
    # the mode and bit 7, and the original wire copy for extension bit 15.
    code = bytearray()
    bypass = []
    def pc():
        return PM + len(code)//2
    for source, field in [(0xb2c0c, 0x0810d122), (0xb2c0c, 0x104722),
                          (RAW, 0x104f22), (0xb2c02, 0x104322), (0xb2c25, 0x104422)]:
        code += w.imm(0x1002, source) + w.imm(0x023e, field)
        code += w.branch(pc(), pc()+6, 0x0710)
        bypass.append(pc())
        code += bytes(6)
    code += w.imm(0xf04, DM)
    # Use the existing four-sample in-place routine and its native stack ABI.
    call = pc()
    code += w.imm(0x1804, FILTER) + bytes.fromhex('9ff2') + w.imm(0x9fc0, call+6)
    resume = pc()
    code += bytes(6)
    for site in bypass:
        offset = (site-PM)*2
        code[offset:offset+6] = w.branch(site, pc())
    for i in range(STAGES*2):
        code += w.imm(0x1125, STATE+i)
    offset = (resume-PM)*2
    code[offset:offset+6] = w.branch(resume, pc())
    code += w.imm(0xf08, DEST) + w.imm(0xf04, AUDIO) + w.branch(pc()+6, HOOK+3)
    return bytes(code)


def patch(dsp):
    src = dsp.translate(flip)
    buf = bytearray(src)
    offset = address(src, HOOK)
    check(swap(src[offset:offset+6]) == w.imm(0xf04, AUDIO), 'post EQ hook')
    buf[offset:offset+6] = swap(w.branch(HOOK, PM))
    data, code = descriptor(), assemble()
    kind, addr, n, pos = list(blocks(src))[-1]
    check((kind, addr) == (3, rx.CONT), 'EW138 tail')
    tail = pos+12+2*(n+n%2)
    end = tail+0x60c
    extra = words(4, len(data)//4, DM)+data+words(3, len(code)//2, PM)
    extra += swap(code)+bytes(-len(code)%4)
    check(src[tail:tail+8] == bytes(8) and
          src[end:end+len(extra)] == b'\xff'*len(extra), 'loader trailer')
    buf[tail:end+len(extra)] = extra+src[tail:end]
    rx.audit(buf)
    result = buf.translate(flip)
    check(result[0x40000:0x40008] == b'32001170', 'DSP marker')
    check(result[:0x40000] == dsp[:0x40000] and result[0x80000:] == dsp[0x80000:], 'sectors')
    result[0x40000:0x40008] = b'32101180'
    return bytes(result)


def preset_commands(app):
    arm.write(arm.base, app)
    arm.cpu.ctl_flush_tb()
    arm.reg(UC_ARM_REG_SP, arm.stack)
    arm.reg(UC_ARM_REG_R4, arm.output)
    arm.reg(UC_ARM_REG_R6, CACHE)
    arm.write(SETTINGS+0x2a, bytes([0, 7, 5, 3, 0, 1]))
    arm.write(SETTINGS+0x6d9, bytes([0]))
    arm.write(CACHE+0x34, bytes([0, 7, 0]))
    arm.write(0x203e84c0, bytes([0]))
    for mode, preset in [(0,0), (0,2), (0,0), (1,2), (1,0)]:
        arm.write(0x203e212f, bytes([mode << 4, 0]))
        arm.reg(UC_ARM_REG_R0, preset)
        arm.run(0x7b6c8, 0x7b6f4)
        arm.write(arm.stack+0x24, words(0x22000000 | mode << 16))
        arm.reg(UC_ARM_REG_R0, mode)
        arm.run(PACKET, 0x114e84)
        cmd = arm.word(0x18)
        expected = 0x22000000 | mode << 16 | mode << 8 | (0x40 if preset else 0x80c0)
        check(cmd == expected, 'TBW command after switch')
        yield cmd


def test_audio(app, dsp):
    src = dsp.translate(flip)
    records = {addr: (n, pos+12) for kind,addr,n,pos in blocks(src)}
    n, start = records[DM]
    data = src[start:start+4*n]
    check(data == descriptor(), 'guard coefficients')
    ops = program.copy()
    for pc, length in [(HOOK, 3), (PM, records[PM][0]), (FILTER, 27),
                       (0x12e046, 32), (0x128877, 69)]:
        i = address(src, pc)
        ops.update({p:(size,op.strip()) for p,(size,op) in
                    disasm(pc, swap(src[i:i+2*length])).items()})
    core = Core(bytes(260), ops)
    core.mem.update(enumerate(struct.unpack('<4I',data[:16]),DM))
    core.mem[DM+1] = struct.unpack_from('<f',data,4)[0]
    core.mem.update(enumerate(np.frombuffer(data[16:],'<f4'),DM+4))
    def run(x, command, override=0):
        core.mem[RAW] = command
        core.mem[0xb2c0c] = command & 0xffff7fff
        core.mem[0xb2c02] = (override & 1)*8
        core.mem[0xb2c25] = (override & 2)*8
        core.mem.update(enumerate(x,AUDIO))
        core.r['R8'] = DEST
        core.execute(HOOK,HOOK+3)
        check(core.r['R8']==DEST and core.r['R4']==AUDIO, 'tone control pointers')
        return [core.mem[AUDIO+j] for j in range(4)]
    probe = np.array([.125, -.25, .375, -.5], dtype='f')
    for mode in range(256):
        for h in range(8):
            command = 0x22000000 | mode<<16 | (h&3)<<6 | (h>>2)<<15
            y = run(probe, command)
            check(np.array_equal(y,probe) == (mode>=2 or h>=2), 'mode guard')
    for override in (1,2,3):
        check(np.array_equal(run(probe,0x22000040,override),probe),'special tone')
    t = np.arange(2400)/48000
    x = (.05*(np.sin(2*np.pi*1000*t)+np.sin(2*np.pi*5000*t))).astype('f')
    for command in preset_commands(app):
        y = np.ravel([run(block, command) for block in x.reshape(-1,4)])
        level = 20*np.log10(abs(np.fft.rfft(y[1200:])[[25,125]])/30)
        print(hex(command), '1 and 5 kHz dB', level.round(2))
        if command & 0x8000:
            check(np.array_equal(y,x), 'wide bypass')
        else:
            check(abs(level[0]) < .2 and level[1] < -75, 'narrow cutoff')


def build(tmp):
    source = LAB / 'EW138-unverified/705EW138.dat'
    raw = source.read_bytes()
    check(sha256(raw).hexdigest() == 'e15e55809d9ad8c99881ae4889d9d43976ab5e27aad88ccbe544a2598f60caa5', 'EW138')
    before, after = tmp / 'before', tmp / 'after'
    decode_file(source, before, independent=True)
    original = (before / 'main.application.bin').read_bytes()
    check(original[0x74cc4:0x74cc8] == raw[32:36] == b'3.20', 'old tag')
    check(original.count(b'EW1.38:  ') == 1, 'CPU version')
    app = original.replace(b'EW1.38:  ', b'EW1.39:  ')
    app = app[:0x74cc4] + b'3.21' + app[0x74cc8:]
    dsp = patch((before / 'dsp.image.bin').read_bytes())
    old_tag = w.TAG
    try:
        w.TAG = b'3.21'
        trial = w.rebuild(raw, app, dsp)
    finally:
        w.TAG = old_tag
    check(all(parse(trial)['checks'].values()), 'container')
    path = tmp / '705EW139.dat'
    path.write_bytes(trial)
    decode_file(path, after, independent=True)
    for file in before.glob('*.bin'):
        if file.name in ('main.lzss.bin', 'main_body.clear.bin', 'dsp.lzss.bin'):
            continue
        expected = {'main.application.bin': app, 'dsp.image.bin': dsp}.get(file.name)
        if expected is None:
            expected = file.read_bytes()
        check((after / file.name).read_bytes() == expected, file.name)
    stock = (w.root / 'build/decoded/main.application.bin').read_bytes()
    selection(stock, b'3.06', trial)
    selection(original, b'3.20', trial)
    selection(app, b'3.21', trial)
    rx.validate(dsp)
    test_audio(app, dsp)
    rx.verify_rx(app)
    verify(dsp)
    rx.lab.test(app, dsp)
    dest = LAB / 'EW139-unverified' / path.name
    dest.parent.mkdir(exist_ok=True)
    if dest.exists() and dest.read_bytes() != trial:
        raise FileExistsError(dest)
    dest.write_bytes(trial)
    print(dest, sha256(dest.read_bytes()).hexdigest())


if __name__ == '__main__':
    with TemporaryDirectory() as tmp:
        build(Path(tmp))

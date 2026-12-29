"""EW1.37: dedicated neutral-PBT 6 kHz SSB receive filters."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import struct

import numpy as np
from scipy.signal import ellip, sosfreqz, sosfilt

import w14_lab as lab
from build_ew124 import selection
from build_ew136 import LAB
from mixer_ew124 import address, blocks, disasm, flip, swap, verify
from rx6000 import verify as verify_rx
from w13_lab import check, decode_file, parse, words

w = lab.w
HOOK = 0x127ffa
PM = 0x1315d4
DM = 0xc3600
NATIVE = 0xb2df8
NEUTRAL = 0x20000000 | ((8000+50)//25 << 9) | (6050//25)
RATE = 48000


def selector():
    # The native builder already configured its shape-specific auxiliary
    # filter and reset policy. Only replace R8 (descriptor) at the copy call.
    code = bytearray(w.imm(0xf08, NATIVE))
    code += w.imm(0x1001, 0xb2c0c)
    code += w.imm(0x023e, 0x0c108901)  # RX mode bits 9..14
    mode_exit = len(code)
    code += bytes(6)
    code += w.imm(0x1002, 0xb2c0a)
    code += w.imm(0x023e, 0x04109602)  # flags 22..23
    code += w.imm(0xf01, 0xff3fffff)
    code += bytes.fromhex('cc21')
    code += w.imm(0xf01, NEUTRAL)
    code += bytes.fromhex('c321')
    edge_exit = len(code)
    code += bytes(6)
    code += w.imm(0xf08, DM)
    code += w.imm(0x023e, 0x00000200)  # four words per descriptor
    code += bytes.fromhex('c080')
    resume = PM + len(code)//2
    code[mode_exit:mode_exit+6] = w.branch(PM + mode_exit//2, resume, 0x0730)
    code[edge_exit:edge_exit+6] = w.branch(PM + edge_exit//2, resume, 0x0720)
    code += w.branch(resume, HOOK+3)
    check(PM + len(code)//2 <= 0x131600, 'RX program extent')
    return bytes(code)


def bank():
    # Match the native 8/14-section layouts. Only the 14-section path
    # mirrors its IF coefficients for flag 22. Keep 2 dB of headroom.
    rows = bytearray()
    descriptors = bytearray()
    for flags in range(4):
        count = 14 if flags & 2 else 8
        stop = 96 if count == 14 else 80
        sos = ellip(count, .15, stop, [12050, 18050], 'bandpass',
                    fs=RATE, output='sos')
        if flags == 3:
            sos[:, [1, 4]] *= -1
        gain = np.prod(sos[:, 0]) * 10**(-2/20)
        sos[:, :3] /= sos[:, :1]
        check(np.allclose(sos[:, 2], 1), 'numerator')
        ptr = DM + 16 + len(rows)//4
        descriptors += struct.pack('<IfII', ptr, gain, count, 0)
        rows += np.column_stack((-sos[:, 5], -sos[:, 4], sos[:, 2],
                                 sos[:, 1])).astype('<f4').tobytes()
    return bytes(descriptors + rows)


def patch(dsp):
    src = dsp.translate(flip)
    buf = bytearray(src)
    offset = address(src, HOOK)
    check(swap(src[offset:offset+6]) == w.imm(0xf08, NATIVE), 'descriptor load')
    buf[offset:offset+6] = swap(w.branch(HOOK, PM))
    data, code = bank(), selector()
    for t, v, n, i in blocks(src):
        for start, size in [(DM, len(data)//4), (PM, len(code)//2)]:
            check(v+n <= start or v >= start+size, 'loader collision')
    check((t, v) == (3, 0x1318b0), 'loader tail')
    tail = i+12+2*(n+n%2)
    end = tail+0x60c
    extra = words(4, len(data)//4, DM)+data+words(3, len(code)//2, PM)
    extra += swap(code)+bytes(-len(code)%4)
    check(src[tail:tail+8] == bytes(8) and
          src[end:end+len(extra)] == b'\xff'*len(extra), 'trailer')
    buf[tail:end+len(extra)] = extra+src[tail:end]
    result = buf.translate(flip)
    check(result[0x40000:0x40008] == b'31801150', 'DSP version')
    check(result[:0x40000] == dsp[:0x40000] and result[0x80000:] == dsp[0x80000:], 'bounds')
    result[0x40000:0x40008] = b'31901160'
    return bytes(result)


def validate(dsp):
    src = dsp.translate(flip)
    off = address(src, HOOK)
    check(disasm(HOOK, swap(src[off:off+6]))[HOOK][1] == f'JUMP ({PM:#x})', 'hook')
    records = {v: (t, n, i+12) for t, v, n, i in blocks(src)}
    t, n, i = records[PM]
    ops = disasm(PM, swap(src[i:i+2*n]))
    check([op for _, op in ops.values()] == [
        'MOVE R8 = 0xb2df8', 'MOVE R1 = DM(0xb2c0c)',
        'SHIFT R0 = FEXT R1 BY 0x9:0x6', 'JUMP IF NOT SZ (0x1315f8)',
        'MOVE R2 = DM(0xb2c0a)', 'SHIFT R0 = FEXT R2 BY 0x16:0x2',
        'MOVE R1 = 0xff3fffff', 'SCOMP R2 = R2 AND R1',
        'MOVE R1 = 0x200284f2', 'SCOMP COMP(R2, R1)',
        'JUMP IF NE (0x1315f8)', 'MOVE R8 = 0xc3600',
        'SHIFT R0 = LSHIFT R0 BY 0x2', 'SCOMP R8 = R8 + R0',
        'JUMP (0x127ffd)'
    ], 'decoded RX selector')
    t, n, i = records[DM]
    check(src[i:i+n*4] == bank(), 'stored bank')
    for flags in range(4):
        ptr, gain, count = struct.unpack_from('<IfI', src, i+16*flags)
        coeff = np.frombuffer(src, '<f4', 4*count, i+4*(ptr-DM))
        a,b,c,d = coeff.reshape(-1,4).T
        sos = np.column_stack((np.ones(count), d, c, np.ones(count), -b, -a))
        sos[0,:3] *= gain
        radius = max(max(abs(np.roots(row[3:]))) for row in sos)
        check(radius < 1, 'unstable RX')
        sign = -1 if flags == 3 else 1
        hz = np.arange(-12000, 12001)
        db = 20*np.log10(np.maximum(abs(sosfreqz(sos, worN=12000+sign*hz, fs=RATE)[1]), 1e-12))
        band = db[(hz >= 50) & (hz <= 6050)]
        print(flags, count, radius, band.min(), band.max(), db[17000], db[19000])
        check(band.min() > -2.17 and band.max() < -1.99, 'passband')
        check(db[19000] < -45 and db[11000] < -45, 'stopband')
        tone = np.sin(2*np.pi*(12000+sign*5000)*np.arange(RATE)/RATE).astype('f')
        out = sosfilt(sos.astype('f'), tone)
        spectrum = abs(np.fft.rfft(out[RATE//2:]))
        peak = spectrum[(12000+sign*5000)//2]
        spectrum[(12000+sign*5000)//2] = 0
        check(spectrum.max() < peak*1e-4, 'tone spurs')


def build(tmp):
    source = LAB / 'EW136-unverified/705EW136.dat'
    raw = source.read_bytes()
    check(sha256(raw).hexdigest() == 'a73fab2fbdcce1f08344f55d4d0061e0cb4ee08cce4af9d02f70dee1a5271e41', 'EW136')
    before, after = tmp / 'before', tmp / 'after'
    decode_file(source, before, independent=True)
    original = (before / 'main.application.bin').read_bytes()
    check(original[0x74cc4:0x74cc8] == raw[32:36] == b'3.18', 'old tag')
    check(original.count(b'EW1.36:  ') == 1, 'CPU version')
    app = original.replace(b'EW1.36:  ', b'EW1.37:  ')
    app = app[:0x74cc4] + b'3.19' + app[0x74cc8:]
    dsp = patch((before / 'dsp.image.bin').read_bytes())
    old_tag = w.TAG
    try:
        w.TAG = b'3.19'
        trial = w.rebuild(raw, app, dsp)
    finally:
        w.TAG = old_tag
    check(all(parse(trial)['checks'].values()), 'container')
    path = tmp / '705EW137.dat'
    path.write_bytes(trial)
    decode_file(path, after, independent=True)
    for file in before.glob('*.bin'):
        if file.name in ('main.lzss.bin', 'main_body.clear.bin', 'dsp.lzss.bin'):
            continue
        expected = {'main.application.bin': app, 'dsp.image.bin': dsp}.get(file.name)
        if expected is None:
            expected = file.read_bytes()
        check((after / file.name).read_bytes() == expected, file.name)
    selection(original, b'3.18', trial)
    selection(app, b'3.19', trial)
    validate(dsp)
    verify_rx(app)
    verify(dsp)
    lab.test(app, dsp)
    dest = LAB / 'EW137-unverified' / path.name
    dest.parent.mkdir(exist_ok=True)
    if dest.exists() and dest.read_bytes() != trial:
        raise FileExistsError(dest)
    dest.write_bytes(trial)
    print(dest, sha256(dest.read_bytes()).hexdigest())


if __name__ == '__main__':
    with TemporaryDirectory() as tmp:
        build(Path(tmp))

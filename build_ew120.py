"""Build an EW1.20 display revision from the existing EQ test image."""
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
import w13_lab as w

lab = w.root / 'build/w14-eq-lab'
source = lab / 'eq-navigation-unverified/705E141.dat'
out = lab / 'EW120-unverified'
out.mkdir(exist_ok=True)
dest = out / '705EW120.dat'
raw = source.read_bytes()
w.check(all(w.parse(raw)['checks'].values()), 'source checks')
with TemporaryDirectory(dir=out) as temp:
    before = Path(temp)/'before'
    after = Path(temp)/'after'
    w.decode_file(source, before, independent=True)
    cpu = (before/'main.application.bin').read_bytes()
    old = b'CPU W1.4:\0\0\0'
    new = b'CPU EW1.20:\0'
    w.check(cpu[0x35ffec:0x35fff8] == old and cpu.count(old)==1 and len(old)==len(new), 'version slot')
    cpu = cpu.replace(old,new)
    trial = w.repack(raw,cpu)
    w.check(all(w.parse(trial)['checks'].values()), 'container checks')
    path = Path(temp)/dest.name
    path.write_bytes(trial)
    w.decode_file(path,after,independent=True)
    for file in before.glob('*.bin'):
        if file.name in ('main.lzss.bin','main_body.clear.bin'): continue
        expected = cpu if file.name=='main.application.bin' else file.read_bytes()
        w.check((after/file.name).read_bytes()==expected,file.name)
    w.check((after/'main.application.bin').read_bytes()==cpu,'CPU')
    w.check((after/'dsp.image.bin').read_bytes()==(before/'dsp.image.bin').read_bytes(),'DSP')
    if dest.exists() and dest.read_bytes()!=trial: raise FileExistsError(dest)
    dest.write_bytes(trial)
    w.check(dest.read_bytes()==trial,'readback')
    print(dest,len(trial),sha256(trial).hexdigest())
    (out/'README.txt').write_text('EW1.20 offline test only. Do not flash. CPU version label changed only. Original update identifiers and DSP unchanged. 3 kHz issue unresolved.\nSHA256 '+sha256(trial).hexdigest()+'\n')

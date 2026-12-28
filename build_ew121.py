"""Build EW1.21 and exercise the EW1.20 updater offline."""
from tempfile import TemporaryDirectory
from pathlib import Path
from hashlib import sha256
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM
from unicorn.arm_const import (UC_ARM_REG_PC, UC_ARM_REG_SP, UC_ARM_REG_R5,
    UC_ARM_REG_R8, UC_ARM_REG_R9, UC_ARM_REG_R11)
import w14_lab as lab
from w13_lab import check
w = lab.w

def selection(image, installed, target):
    base, sp, state = 0x20005000, 0x20500000, 0x20400000
    em = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    em.mem_map(0x20000000, 0x600000)
    em.mem_write(base, image)
    em.mem_write(0x203e1b40, installed)
    em.mem_write(sp+0x130, target[32:36])
    for reg, val in [(UC_ARM_REG_SP,sp),(UC_ARM_REG_R8,state),
                     (UC_ARM_REG_R5,1),(UC_ARM_REG_R9,1)]:
        em.reg_write(reg,val)
    def run(start,end):
        em.emu_start(base+start,base+end,count=500)
        check(em.reg_read(UC_ARM_REG_PC)==base+end,'updater path')
    run(0x67a44,0x67a6c)
    mask=em.mem_read(state+28,1)[0]
    check(mask==(2 if installed!=target[32:36] else 0),'selection')
    em.reg_write(UC_ARM_REG_R11,state)
    for addr in range(0,0x200000,0x10000):
        em.reg_write(UC_ARM_REG_R8,addr)
        run(0x65e2c,0x65e40 if mask and 0x40000<=addr<0x80000 else 0x65db0)
    print(installed,target[32:36], 'DSP sectors selected' if mask else 'skipped')

def build(temp):
    root=w.root/'build/w14-eq-lab'
    source=root/'EW120-unverified/705EW120.dat'
    raw=source.read_bytes()
    check(sha256(raw).hexdigest()=='78374845e2866dd0ec450629b9d3ac5bdbfbb7d218800b841fe406b059d560b7','EW120')
    before,after=temp/'before',temp/'after'
    w.decode_file(source,before,independent=True)
    old=(before/'main.application.bin').read_bytes()
    original=(before/'dsp.image.bin').read_bytes()
    check(old[0x74cc4:0x74cc8]==raw[32:36]==b'3.14' and old[0x35ffec:0x35fff8]==b'CPU EW1.20:\0','CPU tags')
    check(original[0x40000:0x40008]==b'31401120','DSP tag')
    cpu=old[:0x74cc4]+b'3.15'+old[0x74cc8:0x35ffec]+b'CPU EW1.21:\0'+old[0x35fff8:]
    dsp=original[:0x40000]+b'3150'+original[0x40004:]
    w.TAG=b'3.15'
    trial=w.rebuild(raw,cpu,dsp)
    check(trial[32:36]==b'3.15' and all(w.parse(trial)['checks'].values()),'container')
    path=temp/'705EW121.dat'
    path.write_bytes(trial)
    w.decode_file(path,after,independent=True)
    for f in before.glob('*.bin'):
        if f.name in ('main_body.clear.bin','main.lzss.bin','dsp.lzss.bin'):continue
        expected={'main.application.bin':cpu,'dsp.image.bin':dsp}.get(f.name,f.read_bytes())
        check((after/f.name).read_bytes()==expected,f.name)
    selection(old,b'3.14',raw)
    selection(old,b'3.14',trial)
    selection(cpu,b'3.15',trial)
    lab.test(cpu,dsp)
    folder=root/'EW121-unverified'
    folder.mkdir(exist_ok=True)
    dest=folder/path.name
    if dest.exists() and dest.read_bytes()!=trial: raise FileExistsError(dest)
    dest.write_bytes(trial)
    check(dest.read_bytes()==trial,'export')
    digest=sha256(trial).hexdigest()
    (folder/'README.txt').write_text('Experimental EW1.21. DSP tag 3.15 to trigger update from 3.14. DSP algorithm unchanged. Offline checks only. Hardware boot, recovery and RF bandwidth unverified.\nSHA256 '+digest+'\n')
    print(dest,len(trial),digest)

if __name__=='__main__':
    with TemporaryDirectory() as tmp:
        build(Path(tmp))

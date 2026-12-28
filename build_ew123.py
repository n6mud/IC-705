"""Build EW1.23 and exercise the EW1.22 updater offline."""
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
    source=root/'EW122-unverified/705EW122.dat'
    raw=source.read_bytes()
    check(sha256(raw).hexdigest()=='60e13e01a60a2af06da88ccf82f855526470e0b4c586bf49bd374c62fe210063','EW122')
    before,after=temp/'before',temp/'after'
    w.decode_file(source,before,independent=True)
    old=(before/'main.application.bin').read_bytes()
    original=(before/'dsp.image.bin').read_bytes()
    check(old[0x74cc4:0x74cc8]==raw[32:36]==b'3.16' and old[0x35ffec:0x35fff8]==b'EW1.22:  \0\0\0','CPU tags')
    check(original[0x40000:0x40008]==b'31601130','DSP tag')
    cpu=old[:0x74cc4]+b'3.17'+old[0x74cc8:0x35ffec]+b'EW1.23:  \0\0\0'+old[0x35fff8:]
    dsp=original[:0x40000]+b'31701140'+original[0x40008:]
    import mixer_ew123 as mixer
    dsp=mixer.patch(dsp)
    w.TAG=b'3.17'
    trial=w.rebuild(raw,cpu,dsp)
    check(trial[32:36]==b'3.17' and all(w.parse(trial)['checks'].values()),'container')
    path=temp/'705EW123.dat'
    path.write_bytes(trial)
    w.decode_file(path,after,independent=True)
    for f in before.glob('*.bin'):
        if f.name in ('main_body.clear.bin','main.lzss.bin','dsp.lzss.bin'):continue
        expected={'main.application.bin':cpu,'dsp.image.bin':dsp}.get(f.name,f.read_bytes())
        check((after/f.name).read_bytes()==expected,f.name)
    check(cpu[0x17bf1c:0x17bf20]==bytes.fromhex('0930a0e3'),'nine character CPU row')
    check(cpu[0x35ffec:0x35fff5]==b'EW1.23:  ','visible build')
    check(dsp[0x40000:0x40008]==b'31701140','internal and public tags')
    selection(old,b'3.16',raw)
    selection(old,b'3.14',trial)
    selection(old,b'3.15',trial)
    selection(old,b'3.16',trial)
    selection(cpu,b'3.17',trial)
    mixer.verify((after/'dsp.image.bin').read_bytes())
    lab.test(cpu,dsp)
    folder=root/'EW123-unverified'
    folder.mkdir(exist_ok=True)
    dest=folder/path.name
    if dest.exists() and dest.read_bytes()!=trial: raise FileExistsError(dest)
    dest.write_bytes(trial)
    check(dest.read_bytes()==trial,'export')
    digest=sha256(trial).hexdigest()
    (folder/'README.txt').write_text('Experimental EW1.23. DSP tag 3.17 to trigger update from 3.16. Public DSP marker expected 1.14. SSB 5k test only. Mixer passband 5.1 kHz for high settings 5k through 6k. No full 6k support. Offline checks only. Hardware boot, recovery and RF bandwidth unverified.\nSHA256 '+digest+'\n')
    print(dest,len(trial),digest)

if __name__=='__main__':
    with TemporaryDirectory() as tmp:
        build(Path(tmp))

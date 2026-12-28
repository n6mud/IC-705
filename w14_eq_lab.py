"""Offline ten-stage DSP package. No dynamic transport or device access."""
from test_eq_loader import *
from w14_lab import sha256,test
dest=root/'build/w14-eq-lab'

def blocks(data):
    i=0x40608
    while True:
        kind,n,v=struct.unpack_from('<III',data,i)
        if not kind:return i
        yield kind,v,n,i
        i+=12+[0,0,0,2,4,6][kind]*(n+(n%2 if kind in (3,5) else 0))

def expand(plain,blob):
    old=list(blocks(plain))
    check(old[-6][:3]==(4,D,35) and old[-5][:3]==(3,S,97),'base')
    for t,v,n,i in old:
        if t in (1,4) and i!=w.TRAILER:check(v+n<=D or v>=D+65,'DM overlap')
        if t==3 and i!=w.TRAILER+152:check(v+n<=S or v>=S+127,'PM overlap')
    end=old[-1][-1]+40+0x60c
    delta=len(blob)-(0x63fcc-w.TRAILER)
    check(plain[end:end+delta]==bytes([255])*delta,'padding')
    image=plain[:w.TRAILER]+blob+plain[0x63fcc:end]+plain[end+delta:]
    new=list(blocks(image))
    check([(t,v,n) for t,v,n,i in new]==[(4,D,65) if i==w.TRAILER else (3,S,127) if i==w.TRAILER+152 else (t,v,n) for t,v,n,i in old],'records')
    return image.translate(flip)

if __name__=='__main__':
    dest.mkdir(exist_ok=True)
    src=out/'verified'
    m=(src/'main.application.bin').read_bytes()
    plain=(src/'dsp.image.bin').read_bytes().translate(flip)
    with TemporaryDirectory(dir=dest) as folder:
        panel=Panel(Path(folder)/'defaults.bin')
        panel.tap(245,20)
        panel.tap(430,20)
        blob=records(panel,plain)
        verify(panel,blob)
        d=expand(plain,blob)
        w.TAG=b'3.14'
        trial=w.rebuild((w.lab/'W1.3.test-container').read_bytes(),m,d)
        path=Path(folder)/'trial.bin'
        path.write_bytes(trial)
        w.decode_file(path,dest/'verified',independent=True)
        for f in src.glob('*.bin'):
            if f.name in ('dsp.lzss.bin','main_body.clear.bin'):continue
            check((dest/'verified'/f.name).read_bytes()==(d if f.name=='dsp.image.bin' else f.read_bytes()),f.name)
        test(m,d)
        (dest/'W1.4-eq.test-container').write_bytes(trial)
        print('Independent decode passed',sha256(trial).hexdigest())

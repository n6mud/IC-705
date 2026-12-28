"""Build bypassed SHARC loader fixtures from actual emulated panel edits."""
import sys
from w14_lab import out,root,w,words,swap,flip,check,struct,np,pypcode
sys.path.insert(0,str(root/'txeq'))
from test_native_panel import Panel,TemporaryDirectory,Path
from scipy.signal import sosfilt
D,S=w.DM,w.SW

def descriptor(panel):
    n=panel.call('band_count')
    check(n in (5,10) and panel.call('enabled')==1,'panel state')
    c=bytes(panel.cpu.mem_read(panel.call('export_cascade'),4+16*n))
    return words(n)+c[:4]+words(D+4,D+44)+c[4:].ljust(160,b'\0')+bytes(84)

def records(panel,plain):
    code=w.program(plain)
    check(len(code)==194,'base code')
    code=w.imm(0x1002,D+64)+code[6:128]
    code+=b''.join(w.imm(0x1125,D+44+i) for i in range(20))
    code+=w.branch(S+124,S+25)
    check(len(code)==254 and S+127<=0x131680,'PM bounds')
    return words(4,65,D)+descriptor(panel)+words(3,127,S)+swap(code)+bytes(2)

def verify(panel,blob):
    n,g,cb,z=struct.unpack_from('<IfII',blob,12)
    check((n,cb,z)==(panel.call('band_count'),D+4,D+44),'descriptor')
    check(blob[12+44*4:12+65*4]==bytes(84),'history and bypass')
    c=np.frombuffer(blob,'<f4',4*n,28).reshape(n,4)
    sos=np.array([[1,d,b,1,-v,-a] for a,v,b,d in c],float)
    check(all(max(abs(np.roots(row[3:])))<1 for row in sos),'unstable')
    cpu=pypcode.Context(pypcode.Arch('sharc',str(root/'build/sharc/data/languages/sharc214xx.ldefs')).languages[0])
    cpu.setVariableDefault('visa',1)
    code=swap(blob[284:-2])
    ops=[i.body for i in cpu.disassemble(code[128:],base_address=(S+64)*2).instructions]
    check(ops==[f'DM({hex(z+i)}) = M5' for i in range(20)]+['(0x131619)'],str(ops))
    for _ in range(480):panel.block([0.]*4)
    x=np.zeros(4800,dtype=np.float32)
    x[0]=.1
    y=np.array([panel.block(v) for v in x.reshape(-1,4)]).ravel()
    error=max(abs(y-sosfilt(sos,g*x)))
    print(n,'bands, peak impulse error',error)
    check(error<.0001,'response')

if __name__=='__main__':
    plain=(out/'verified/dsp.image.bin').read_bytes().translate(flip)
    check(plain[w.TRAILER:0x63fcc]==words(4,35,D)+plain[w.TRAILER+12:w.TRAILER+152]+words(3,97,S)+swap(w.program(plain))+bytes(2),'original records')
    with TemporaryDirectory() as folder:
        panel=Panel(Path(folder)/'profile.bin')
        panel.tap(430,20)
        panel.tap(330,180)
        panel.turn(3)
        for n in (5,10):
            if n==10:panel.tap(245,20)
            blob=records(panel,plain)
            verify(panel,blob)
            (out/f'eq{n}.loader-fixture').write_bytes(blob)

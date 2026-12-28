"""W1.4 bandwidth-only offline integration. No hardware I/O."""
import w13_lab as w
from w13_lab import root,arm,check,words,swap,flip,struct,sha256,json,pypcode
from txeq.bandwidth import LOW,HIGH,BANK,DEFAULTS,ORDER
from unicorn.arm_const import UC_ARM_REG_LR,UC_ARM_REG_R0,UC_ARM_REG_R1
from filter_lab import verify,np
from pathlib import Path
from tempfile import TemporaryDirectory

out=root/'build/w14-isolated-lab'
source=w.lab/'verified'
DM=0xc2500
PM=0x131680
gate=0x12f1dd
RAW=DM+4224
ENTRY=0x126509
SPLIT=PM+16

def cpu_image(m):
    a=bytearray(m)
    def replace(i,old,new):
        check(a[i:i+len(old)]==old and len(old)==len(new),hex(i))
        a[i:i+len(new)]=new
    replace(0x74cc4,b'3.13',b'3.14')
    replace(0x35ffec,b'CPU W1.3:',b'CPU W1.4:')
    for i,options in enumerate((LOW,HIGH)):
        at=0x31b960+80*i
        data=b''.join(f'{f:4}'.encode()+bytes(1) for f in options)
        replace(at,bytes(len(data)),data)
        replace(0x148164+4*i,words(arm.base+[0x313e22,0x31b900][i]),words(arm.base+at))
        for p,name in enumerate(ORDER):
            r=0x2e9f90+120*p+60*i
            replace(r+16,words([3,5][i]),words(len(options)-1))
            a[r+8:r+12]=words(options.index(DEFAULTS[name][i]))
    # lo -> bits 0..3, hi -> bits 6,7,15. Keep the two stock flags.
    def bfi(reg,bit,width):
        return 0xe7c01010|((bit+width-1)<<16)|(bit<<7)|reg
    at=0x31ba00
    code=[0xe59d1024,0xe5d60034,bfi(0,0,4),0xe5d60035,bfi(0,6,2),
          0xe1a00120,bfi(0,15,1),0xe5d62036,bfi(2,4,2),0xe5841018]
    blob=words(*code,w.prev.branch(at+4*len(code),0x114e84))
    replace(at,bytes(len(blob)),blob)
    replace(0x114e60,words(0xe5d60035),words(w.prev.branch(0x114e60,at)))
    return bytes(a)

def dsp_image(d,bank):
    a=bytearray(d.translate(flip))
    a[0x40000:0x40004]=b'3140'.translate(flip)
    pos=0x40608
    while True:
        t,n,v=struct.unpack_from('<III',a,pos)
        if not t:break
        if t in (1,4):check(v+n<=DM or v>=RAW+1,'data overlap')
        if t==3:check(v+n<=PM or v>=SPLIT+13,'code overlap')
        pos+=12+[0,0,0,2,4,6][t]*(n+(n%2 if t in (3,5) else 0))
    check(pos==0x63fcc,'loader')
    # Return to the native low-nibble extract and multiply by 32.
    code=bytes.fromhex('023e00108621 023e00104f01 023e00000200 c020')
    code+=w.branch(PM+10,gate+3)
    for off,old,new in [(0x5e578,bytes.fromhex('023e00104621'),w.branch(gate,PM)),
        (0x5e596,w.imm(0xf14,0xc2400),w.imm(0xf14,DM+4096)),
        (0x5e5a0,w.imm(0xf15,0xc2000),w.imm(0xf15,DM)),
        (0x5e720,bytes.fromhex('00ff004f'),bytes.fromhex('00ff80cf'))]:
        check(swap(a[off:off+len(old)])==old,hex(off))
        a[off:off+len(new)]=swap(new)
    # Save the wire command for the two bandwidth readers. The stock
    # dispatcher and all its mode consumers receive bit 15 cleared.
    split=w.imm(0x1104,RAW)+w.imm(0xf01,0xffff7fff)+bytes.fromhex('cc41')
    split+=w.imm(0x1002,0xb2c0c)+w.branch(SPLIT+10,ENTRY+3)
    for off,reg,new in [(0x4cb32,2,w.branch(ENTRY,SPLIT)),
                        (0x5e572,1,w.imm(0x1001,RAW)),
                        (0x5e718,2,w.imm(0x1002,RAW))]:
        check(swap(a[off:off+6])==w.imm(0x1000+reg,0xb2c0c),'command load')
        a[off:off+6]=swap(new)
    rows=[bank[132*(l*8+h):132*(l*8+h+1)] for h in range(8) for l in range(16)]
    packed=b''.join(r[:128] for r in rows)+b''.join(r[128:] for r in rows)
    check(len(packed)==4224*4,'bank size')
    extra=words(4,4224,DM)+packed+words(3,13,PM)+swap(code)+bytes(2)
    extra+=words(4,1,RAW,0)+words(3,13,SPLIT)+swap(split)+bytes(2)
    end=pos+0x60c
    check(a[end:end+len(extra)]==b'\xff'*len(extra),'padding')
    a[pos:end+len(extra)]=extra+a[pos:end]
    return bytes(a).translate(flip)

def test(m,d):
    arm.cpu.mem_write(arm.base,m)
    a=d.translate(flip)
    base=a.index(words(4,4224,DM),w.TRAILER)+12
    cpu=pypcode.Context(pypcode.Arch('sharc',str(root/'build/sharc/data/languages/sharc214xx.ldefs')).languages[0])
    cpu.setVariableDefault('visa',1)
    start=base+4224*4+12
    ops=[i.body for i in cpu.disassemble(swap(a[start:start+26]),base_address=PM*2).instructions]
    check(ops==['R2 = FEXT R1 BY 0x6:0x2','R0 = FEXT R1 BY 0xf:0x1','R0 = LSHIFT R0 BY 0x2','R2 = R2 + R0','(0x12f1e0)'],str(ops))
    def decode(offset,n,pc):
        return [i.body for i in cpu.disassemble(swap(a[offset:offset+n]),base_address=pc*2).instructions]
    check(decode(0x4cb32,6,ENTRY)==['(0x131690)'],'dispatcher hook')
    at=start+28+16+12
    body=decode(at,26,SPLIT)
    check(body==['DM(0xc3580) = R4','R1 = 0xffff7fff','R4 = R4 AND R1','R2 = DM(0xb2c0c)','(0x12650c)'],str(body))
    check(decode(0x5e572,6,gate-3)==['R1 = DM(0xc3580)'],'filter reader')
    check(decode(0x5e718,6,0x12f2ad)==['R2 = DM(0xc3580)'],'change reader')
    for p in range(3):
        for l,lo in enumerate(LOW):
            for h,hi in enumerate(HIGH):
                cmd=arm.tx(p,l,h)
                idx=(cmd&15)+((cmd>>6&3)+(cmd>>15&1)*4)*16
                check(idx==l+h*16,'selector')
                flags=(l+h+p)%4
                other=0xa55a0000 | ((l*8+h)<<8)
                arm.write(arm.stack+0x24,words(other|0x80ff))
                arm.write(0x203e1e54+0x36,bytes([flags]))
                arm.run(0x114e60,0x114e84)
                check(arm.word(0x18)==(other|flags<<4|l|(h&3)<<6|(h>>2)<<15),'neighbor fields')
                wire=arm.word(0x18)
                check((wire&0xffff7fff)>>8==other>>8,'mode isolation')
                dst=0x20500000
                arm.reg(UC_ARM_REG_R0,dst)
                arm.reg(UC_ARM_REG_R1,arm.base+0x2e9f90+120*p)
                arm.reg(UC_ARM_REG_LR,arm.base+0x5000)
                arm.run(0x147e94,0x5000)
                check(bytes(arm.cpu.mem_read(dst,11)).decode()==f'{lo:4} - {hi:4}','caption')
                if not p:
                    verify(np.frombuffer(a,'<f4',32,base+128*idx).reshape(8,4),struct.unpack_from('<f',a,base+16384+4*idx)[0],lo,hi,False)
    print('384 selectors and captions, 128 filters passed',flush=True)

if __name__=='__main__':
    out.mkdir(exist_ok=True)
    raw=(w.lab/'W1.3.test-container').read_bytes()
    check(sha256(raw).hexdigest()=='f1312fff94564cbf20626217a4ead32dc715331c19404c7243f831b1ba92ef78','baseline')
    m=cpu_image((source/'main.application.bin').read_bytes())
    d=dsp_image((source/'dsp.image.bin').read_bytes(),BANK.read_bytes())
    test(m,d)
    w.TAG=b'3.14'
    trial=w.rebuild(raw,m,d)
    with TemporaryDirectory(dir=out) as tmp:
        path=Path(tmp)/'trial.bin'
        path.write_bytes(trial)
        w.decode_file(path,out/'verified',independent=True)
    for f in source.glob('*.bin'):
        if f.name in ('main.lzss.bin','dsp.lzss.bin','main_body.clear.bin'):
            continue
        expected={'main.application.bin':m,'dsp.image.bin':d}.get(f.name,f.read_bytes())
        check((out/'verified'/f.name).read_bytes()==expected,f.name)
    (out/'W1.4-bandwidth.test-container').write_bytes(trial)
    print('Independent decode passed',sha256(trial).hexdigest())

"""W1.2 offline TX integration experiment. Never writes to a radio."""
from pathlib import Path
import argparse, csv, json, subprocess, struct
import numpy as np
from scipy.signal import freqz_sos
import experimental_w11 as prev
from experimental_w11 import check, flip, swap, words, root, parse, md5, sha256
from ic705_decode import feedback_encode, feedback_decode, decode_file, lzss_decode
from ic_rza1_repack import lzss_compress, repack
import pypcode
import trace_filters as arm
from unicorn.arm_const import UC_ARM_REG_LR,UC_ARM_REG_R0,UC_ARM_REG_R1
from unicorn.arm_const import UC_ARM_REG_R2,UC_ARM_REG_R3

old=prev.lab/'verified'
lab=root/'build'/'w12-tx-verified'
DM=0xc2420
SW=0x131600
HOOK=0x12eb93
TRAILER=0x62dd8+4236
TAG=b'3.12'
RATE=48000
labels=['2500','2700','2800','2900','4000','5000','4kEQ','5kEQ']

def coefficients(profile):
    cfg=json.loads(subprocess.check_output(['node',root/'txeq/coefficients.js',profile,str(RATE)]))
    co=np.array(cfg['packed'],dtype='<f4')
    sos=np.array([[1,d,b,1,-c,-a] for a,c,b,d in co[1:].reshape(5,4)],float)
    sos[0,:3]*=co[0]
    for row in sos:check(max(abs(np.roots(row[3:])))<1,'pole outside unit circle')
    _,h=freqz_sos(sos,worN=131072,fs=RATE)
    peak=20*np.log10(np.max(abs(h)))
    # Positive relative gains use headroom rather than boosting a full-scale input.
    trim=max(0.,float(peak)+0.05) if peak>1e-5 else 0.
    co[0]*=10**(-trim/20)
    cfg['trimDb']=trim
    cfg['packed']=co.tolist()
    return cfg,co.tobytes()

def arm_patch(m):
    a=bytearray(m)
    def change(off,was,now):
        check(a[off:off+len(was)]==was and len(now)==len(was),'ARM signature '+hex(off))
        a[off:off+len(was)]=now
    change(0x74cc4,b'3.11',TAG)
    change(0x35ffec,b'CPU W1.1:',b'CPU W1.2:')
    table=0x31b960
    change(table,bytes(40),b''.join(x.encode()+b'\0' for x in labels))
    change(0x148168,words(arm.base+0x31b900),words(arm.base+table))
    for pos in (0x2e9fcc,0x2ea044,0x2ea0bc):change(pos+16,words(5),words(7))
    return bytes(a)

def branch(pc,target,condition=0x073e):
    delta=target-pc
    check(-0x800000<=delta<0x800000,'branch too far')
    return struct.pack('>HI',condition,delta&0xffffff)

def imm(op,value):return struct.pack('>HI',op,value)

def program(data):
    # After stock TX tone processing, before the next audio stage.
    # SHARC VISA addresses are in 16-bit parcels. Preserve the old continuation.
    code=bytearray()
    def pc():return SW+len(code)//2
    code+=imm(0x1002,0xb2c0c) # TX filter selector in command 22
    code+=bytes.fromhex('023e 0010 4612') # FEXT 6:1
    code+=branch(pc(),SW+0x40,0x0710) # if zero, bypass
    code+=bytes.fromhex('023e 0010 4112') # FEXT 1:1
    code+=branch(pc(),SW+0x40,0x0710)
    code+=imm(0x0f04,DM)
    code+=imm(0x1804,SW+0x20)+bytes.fromhex('9ff2')+imm(0x9fc0,SW+0x18)
    check(pc()==SW+0x19,'return address')
    code+=imm(0x0f08,0xb8cbe) # displaced instruction
    code+=branch(pc(),HOOK+3)
    code+=bytes(2)
    check(pc()==SW+0x20,'function entry')
    # Copy the native tone stage prologue, including preserved registers.
    code+=swap(data[0x5c1e0:0x5c204])
    code+=imm(0x0f13,0xb8ca2)+imm(0x0f15,0xb8ca2)
    code+=branch(pc(),0x12e046) # native four-sample cascade + epilogue
    check(pc()==SW+0x3b,'loop entry')
    code+=bytes(10)
    # Clear delay state during bypass. Use the native zero modifier.
    for i in range(10):code+=imm(0x1125,DM+24+i)
    code+=branch(pc(),SW+0x19)
    return bytes(code)

def dsp_patch(orig,coeff):
    data=bytearray(orig.translate(flip))
    check(orig[0x40000:0x40008]==b'31101120','old DSP prefix')
    data[0x40000:0x40004]=b'3120'.translate(flip)
    check(swap(data[0x5d8e4:0x5d8ea])==imm(0x0f08,0xb8cbe),'TX hook')
    data[0x5d8e4:0x5d8ea]=swap(branch(HOOK,SW))
    code=program(data)
    # Descriptor = count, overall gain, coefficient base, delay base.
    desc=words(5)+coeff[:4]+words(DM+4,DM+24)+coeff[4:]+bytes(40)
    check(len(desc)==34*4,'descriptor')
    extra=words(4,34,DM)+desc+words(3,len(code)//2,SW)+swap(code)+bytes(-len(code)%4)
    end=TRAILER+0x60c
    check(data[TRAILER:TRAILER+8]==bytes(8) and data[end:end+len(extra)]==b'\xff'*len(extra),'loader padding')
    data[TRAILER:end+len(extra)]=extra+data[TRAILER:end]
    check(len(data)==len(orig),'image size')
    return bytes(data).translate(flip)

def rebuild(raw,m,d):
    raw=repack(raw,m)
    p=next(x for x in parse(raw)['parts'] if x['name']=='dsp')
    start=p['offset']
    stream=lzss_compress(d)
    check(stream[0]==255,'DSP seed')
    raw=raw[:32]+TAG+raw[36:]
    enc,_=feedback_encode(stream,100,sum(raw[28:44])%256)
    trial=bytearray(raw[:start]+enc+md5(enc).digest()+raw[p['md5_offset']+16:])
    struct.pack_into('<I',trial,0x54,len(enc))
    check(all(parse(trial)['checks'].values()),'container')
    decoded,_=feedback_decode(enc,100,sum(trial[28:44])%256)
    check(lzss_decode(decoded,len(d))==(d,len(stream)),'header decode')
    return bytes(trial)

def test_controls(m,d):
    arm.cpu.mem_write(arm.base,m)
    dest=0x20500000
    for p in range(3):
        table=0x2e9f90+120*p
        check(struct.unpack_from('<I',m,table+60+16)[0]==7,'UI upper limit')
        for lo in range(4):
            for hi in range(8):
                cmd=arm.tx(p,lo,hi)
                check((cmd&0xcf)==(lo*4+(hi&3)+((hi&4)<<4)),'bit packing')
                check(bool((cmd&64) and (cmd&2))==(hi in (6,7)),'gate')
                arm.reg(UC_ARM_REG_R0,dest)
                arm.reg(UC_ARM_REG_R1,arm.base+table)
                arm.reg(UC_ARM_REG_LR,arm.base+0x5000)
                arm.run(0x147e94,0x5000)
                label=bytes(arm.cpu.mem_read(dest,11)).decode()
                check(label==f'{prev.low[lo]:4} - {labels[hi]}','menu '+label)
                if hi>=6:
                    a=0x62de4
                    slot=(cmd&15)+16
                    for base,stride in [(a,128),(a+4096,4)]:
                        k=base+slot*stride
                        check(d[k:k+stride]==d[k-2*stride:k-stride],'bandwidth pair')
    print('96 menu/selector cases passed',flush=True)

def test_loader(d,cfg):
    plain=d.translate(flip)
    cpu=pypcode.Context(pypcode.Arch('sharc',str(root/'build/sharc/data/languages/sharc214xx.ldefs')).languages[0])
    cpu.setVariableDefault('visa',1)
    idx=0x40608
    blocks=[]
    while idx<0x70000:
        kind,n,v=struct.unpack_from('<III',plain,idx)
        if kind==0:break
        width={1:0,2:0,3:2,4:4,5:6}[kind]
        blocks.append((kind,v,n,idx+12))
        idx+=12+width*(n+(n%2 if kind in [3,5] else 0))
    check(len(blocks)==233 and blocks[-2][1:3]==(DM,34) and blocks[-1][1:3]==(SW,97),'loader')
    before=(old/'dsp.image.bin').read_bytes()
    check(d[idx:idx+0x60c]==before[TRAILER:TRAILER+0x60c],'trailer')
    for kind,v,n,_ in blocks[:-2]:
        if kind in (1,4):check(v+n<=DM or v>=DM+34,'DM conflict')
        if kind==3:check(v+n<=SW or v>=SW+97,'PM conflict')
    check(d[:0x40000]==before[:0x40000] and d[0x40008:0x5d8e4]==before[0x40008:0x5d8e4]
          and d[0x5d8ea:TRAILER]==before[0x5d8ea:TRAILER] and d[0x80000:]==before[0x80000:],'other DSP data')
    def instructions(pc,n):
        for tag,v,num,o in blocks:
            if tag==3 and v<=pc and pc+n<=v+num:
                pos=o+(pc-v)*2
                ins=cpu.disassemble(swap(plain[pos:pos+2*n]),base_address=pc*2).instructions
                check(sum(x.length for x in ins)==n*2,'incomplete disassembly')
                return {x.addr.offset//2:x.mnem+' '+x.body for x in ins}
        raise ValueError('missing code')
    code={}
    for pc,n in [(HOOK,3),(SW,31),(SW+32,27),(SW+64,33),(0x12e046,32),(0x128886,42)]:
        code.update(instructions(pc,n))
    for pc,body in {HOOK:'JUMP (0x131600)',SW:'MOVE R2 = DM(0xb2c0c)',
          SW+3:'SHIFT R1 = FEXT R2 BY 0x6:0x1',SW+6:'JUMP IF SZ (0x131640)',
          SW+9:'SHIFT R1 = FEXT R2 BY 0x1:0x1',SW+12:'JUMP IF SZ (0x131640)',
          SW+15:'MOVE R4 = 0xc2420',SW+18:'CJUMP (0x131620) (DB)',
          SW+25:'MOVE R8 = 0xb8cbe',SW+28:'JUMP (0x12eb96)',
          SW+50:'MOVE I3 = 0xb8ca2',SW+53:'MOVE I5 = 0xb8ca2',SW+56:'JUMP (0x12e046)',
          SW+94:'JUMP (0x131619)',0x12e04b:'CJUMP (0x128877) (DB)'}.items():
        check(code[pc]==body,code[pc])
    (lab/'sharc.txt').write_text(''.join(f'{pc:06x}  {op}\n' for pc,op in code.items()))
    offset=blocks[-2][3]
    count,gain,cb,states=struct.unpack_from('<IfII',plain,offset)
    check((count,cb,states)==(5,DM+4,DM+24),'cascade pointer')
    check(plain[offset+96:offset+136]==bytes(40),'state')
    coeff=np.frombuffer(plain,'<f4',20,offset+16).reshape(5,4)
    check([gain]+coeff.flatten().tolist()==cfg['packed'],'readback coefficients')
    # Evaluate the recovered layout with two state words per section, in 4-frame blocks.
    delays=np.zeros((5,2),np.float32)
    ir=np.zeros(RATE,np.float32)
    ir[0]=1
    for b in ir.reshape(-1,4):
        for n in range(4):
            y=np.float32(b[n]*gain)
            for j,section in enumerate(coeff):
                # 128895..1288a8. Each parallel load takes effect AFTER the arithmetic.
                f0=y
                f1=section[0]
                f3=delays[j,0]
                f12,f1=f3*f1,section[1]
                f12,f0=f12+f0,delays[j,1]
                f8,f4=f0*f1,section[2]
                f8,f12,f4=f3*f4,f8+f12,section[3]
                f0,f1,delays[j,0]=f0*f4,f8+f12,f0
                y,delays[j,1]=f0+f1,f12
            b[n]=y
    check(np.all(np.isfinite(ir)) and max(abs(ir[-100:]))<1e-6,'unstable model')
    db=20*np.log10(abs(np.fft.rfft(ir))+1e-20)
    delta=db[cfg['profile']['hz']]+cfg['trimDb']-np.array(cfg['expected'])
    check(max(abs(delta))<.15,'center error '+str(delta))
    cfg['modelDb']=[float(db[x]) for x in cfg['profile']['hz']]
    cfg['maxCenterErrorDb']=float(max(abs(delta)))
    cfg['maxResponseDb']=float(max(db))
    print('233 records, TX route and float32 impulse model checked',cfg['modelDb'],flush=True)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--profile',type=Path,default=root/'txeq/voice.json')
    args=parser.parse_args()
    global lab
    if args.profile.resolve()!=(root/'txeq/voice.json').resolve():
        lab=lab.parent/('w12-curve-'+sha256(args.profile.read_bytes()).hexdigest()[:12])
    lab.mkdir(exist_ok=True)
    raw=Path(r'C:\Ham Radio\Icom 705\705E141\705E141.dat').read_bytes()
    check(sha256(raw).hexdigest()=='707d40103806f15d757767c0859315200a58322b6f0e32a3e7c87d8467db74c6','base DAT')
    cfg,packed=coefficients(args.profile)
    m=arm_patch((old/'main.application.bin').read_bytes())
    d=dsp_patch((old/'dsp.image.bin').read_bytes(),packed)
    test_controls(m,d)
    test_loader(d,cfg)
    trial=rebuild(raw,m,d)
    path=lab/'W1.2.test-container'
    verified=lab/'verified'
    import tempfile
    with tempfile.TemporaryDirectory(dir=lab) as tmp:
        pending=Path(tmp)/'pending.bin'
        pending.write_bytes(trial)
        decode_file(pending,verified,independent=True)
    for name in ['main.application','dsp.image','aux1.application','aux2.application','wlan.image','bootstrap','loader']:
        expected=m if name=='main.application' else d if name=='dsp.image' else (old/(name+'.bin')).read_bytes()
        check((verified/(name+'.bin')).read_bytes()==expected,name)
    test_controls((verified/'main.application.bin').read_bytes(),d)
    test_loader((verified/'dsp.image.bin').read_bytes(),cfg)
    path.write_bytes(trial)
    cfg['sha256']=sha256(trial).hexdigest()
    (lab/'results.json').write_text(json.dumps(cfg,indent=2))
    print('Independent readback passed',cfg['sha256'])
if __name__=='__main__':main()


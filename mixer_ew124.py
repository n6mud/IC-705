"""EW124 full-rate USB contribution to the 4-frame TX block."""
import struct
import numpy as np
from mixer_ew123 import address,blocks,check,flip,swap,words,w,RAW,cpu
from mixer_ew123 import verify as verify_prior
from scipy.signal import sosfreqz
from test_mixer24 import if_stage
from trace_tx_mixer import filters,root
A,B,G=0x1316a0,0x1318b0,0xc24aa
IN,OUT=0xb2965,0xb2928
GAIN,RETURN=0x128c30,0x128fd2

def programs():
    # Keep both level controls. Match the EW123 USB route at 1 kHz.
    # EW123 private filters are normalized against the stock gain there.
    reference=1.92157820*.99979723/16384
    scale=struct.unpack('<I',struct.pack('<f',reference))[0]
    a,b=bytearray(),bytearray()
    def alu(op,d,x,y):
        return w.imm(0x013e,(op<<12)|(d<<8)|(x<<4)|y)
    branches=[]
    # Only mode 0/1, h=6 or 7. Tone overrides use the unchanged EW123 mixer.
    for reg,field,cond in [(RAW,0x0810d122,0x0730),(RAW,0x104f22,0x0710),
                           (RAW,0x104722,0x0710),(0xb2c02,0x104322,0x0730),
                           (0xb2c25,0x104422,0x0730)]:
        a+=w.imm(0x1002,reg)+w.imm(0x023e,field)
        branches.append((len(a),cond))
        a+=bytes(6)
    a+=w.imm(0x1002,0xb2c22)+w.imm(0x023e,0x10100002)+bytes.fromhex('ca00')
    a+=w.imm(0x023e,0x10100812)+bytes.fromhex('ca11')
    a+=alu(0x130,0,0,1)+w.imm(0xf01,scale)+alu(0x130,0,0,1)
    a+=w.imm(0x1100,G)+w.imm(0xf04,0)
    # Tail jump to the real gain helper in the original call frame.
    a+=w.branch(A+len(a)//2,GAIN)
    for off,cond in branches:
        a[off:off+6]=w.branch(A+off//2,A+len(a)//2,cond)
    a+=w.imm(0xf02,0)+w.imm(0x1102,G)
    a+=w.branch(A+len(a)//2,GAIN)
    # At this point I5 addresses the mixer output. The raw stream and
    # the 4-sample destination are fixed at the sole call site 1256cf.
    b+=w.imm(0x1002,G)+w.imm(0x023e,0x10101702)
    b+=w.branch(B+6,B+69,0x0710)
    for j in range(4):
        b+=w.imm(0x1000,IN+j)+alu(0x130,0,0,2)
        b+=w.imm(0x1001,OUT+j)+alu(0x81,0,0,1)+w.imm(0x1100,OUT+j)
    b+=w.imm(0xf13,0xb2999)+w.branch(B+72,RETURN)
    check(A+len(a)//2<=0x131700 and B+len(b)//2<=0x131900,'program extent')
    return a,b

def patch(dsp):
    src=dsp.translate(flip)
    buf=bytearray(src)
    a,b=programs()
    for pc,old,new in [(0x128f8e,w.imm(0x1804,GAIN),w.imm(0x1804,A)),
                       (0x128fcf,w.imm(0xf13,0xb2999),w.branch(0x128fcf,B))]:
        i=address(src,pc)
        check(swap(src[i:i+6])==old,'hook origin')
        buf[i:i+6]=swap(new)
    extra=words(4,1,G,0)
    for p,code in [(A,a),(B,b)]:
        extra+=words(3,len(code)//2,p)+swap(code)+bytes(-len(code)%4)
    for t,v,n,i in blocks(src):
        for start,size in [(G,1),(A,len(a)//2),(B,len(b)//2)]:
            check(v+n<=start or v>=start+size,'loader overlap')
    check(t==3 and v==0x131f20,'EW123 tail')
    tail=i+12+2*(n+n%2)
    end=tail+0x60c
    check(src[tail:tail+8]==bytes(8) and src[end:end+len(extra)]==bytes([255])*len(extra),'trailer')
    buf[tail:end+len(extra)]=extra+src[tail:end]
    check(buf[0x80000:]==src[0x80000:] and buf[:0x40000]==src[:0x40000],'DSP boundaries')
    return bytes(buf).translate(flip)

def disasm(pc,code):
    return {x.addr.offset//2:(x.length//2,x.mnem+' '+x.body) for x in cpu.disassemble(bytes(code),base_address=pc*2).instructions}

def verify(dsp):
    import re

    verify_prior(dsp)
    src=dsp.translate(flip)
    ops={}
    for t,v,n,i in blocks(src):
        if v in (A,B) and t==3:
            ops.update(disasm(v,swap(src[i+12:i+12+2*n])))
    for site,tag in [(0x128f8e,f'CJUMP ({A:#x}) (DB)'),(0x128fcf,f'JUMP ({B:#x})'),
                     (0x1256cf,'MOVE R4 = 0xb2928'),(0x128f80,'MOVE R4 = 0xb2965')]:
        i=address(src,site)
        check(disasm(site,swap(src[i:i+6]))[site]==(3,tag),'hook')
    # Interpret only the two injected straight-line VISA programs, with
    # 32-bit register storage and independent floating point conversion.
    def bits(x):return struct.unpack('<I',struct.pack('<f',x))[0]
    def real(x):return struct.unpack('<f',struct.pack('<I',x))[0]
    def run(pc,end,r,dm):
        for step in range(50):
            if pc==end:return
            size,op=ops[pc]
            pc+=size
            typ,s=op.split(' ',1)
            if typ=='JUMP':
                if s.startswith('IF NOT SZ') and sz:continue
                if s.startswith('IF SZ') and not sz:continue
                pc=int(re.search('0x[0-9a-f]+',s)[0],16)
                continue
            dst,expr=s.split(' = ')
            if typ=='MOVE':
                if expr.startswith('DM'):v=dm[int(expr[3:-1],0)]
                elif expr.startswith('R'):v=r[expr]
                else:v=int(expr,0)
            elif typ=='SHIFT':
                _,reg,_,field=expr.split()
                lo,width=[int(x,0) for x in field.split(':')]
                v=(r[reg]>>lo)&((1<<width)-1)
                sz=v==0
            elif expr.startswith('FLOAT '):v=bits(r[expr.split()[1]])
            else:
                x,sign,y=expr.replace('F','R').split()
                check(sign in ('*','+'),'unexpected ALU')
                a,b=real(r[x]),real(r[y])
                v=bits(a*b if sign=='*' else a+b)
            if dst.startswith('DM'):dm[int(dst[3:-1],0)]=v
            else:r[dst.replace('F','R')]=v
        raise ValueError('control flow')
    x=np.array([.08,-.19,.25,-.02],dtype='f')
    other=np.array([.05,.07,-.1,.03],dtype='f')
    mem={G:bits(11.)}
    def exercise(mode,h,first,second,override):
        cmd=0x22000000|(mode<<16)|((h>>2)<<15)|((h&3)<<6)|63
        mem.update({RAW:cmd,0xb2c02:8*(override&1),0xb2c25:8*(override&2),
                    0xb2c22:0x58000000|(second<<8)|first})
        mem.update(enumerate(map(bits,x),IN))
        mem.update(enumerate(map(bits,other),OUT))
        r={'R4':bits(.35)}
        run(A,GAIN,r,mem)
        active=mode in (0,1) and h>=6 and not override
        check(r['R4']==(0 if active else bits(.35)),'USB scalar routing')
        r={}
        run(B,RETURN,r,mem)
        check(r['I3']==0xb2999,'monitor pointer')
        gain=1.9215782*.99979723*first*second/16384 if active else 0
        y=np.array([real(mem[OUT+i]) for i in range(4)])
        check(max(abs(y-(other+x*gain)))<5e-7,'USB contribution')
        return real(mem[G])
    for mode in range(256):
        for h in range(8):
            exercise(mode,h,128,100,0)
    for mode in [0,1]:
        for h in (6,7):
            for a in (0,1,64,128,200,255):
                for b in (0,1,64,128,200,255):
                    for override in range(4):exercise(mode,h,a,b,override)
            gain=exercise(mode,h,128,128,0)
            edge=2500+500*h
            sign=1 if mode==0 else -1
            freqs=np.array([1000,5000,5500,6000,8000])
            for low in range(16):
                sos=if_stage(src,h,mode,low)
                mag=20*np.log10(abs(sosfreqz(sos,worN=12000+sign*freqs,fs=48000)[1]))
                check(mag[freqs<=edge].min()>-.52 and mag[-1]<-94,'sideband edges')
            print('USB mode',mode,'edge',edge,'IF dB',mag.round(2),'gain',gain)
    print('2624 routing/level tests passed, including both special-tone flags')


"""EW123 diagnostic: select private SHARC mixer filters for wide voice SSB."""
import numpy as np
from scipy.signal import sosfreqz
from trace_tx_mixer import (address, filters, experiment, INPUTS, OUTPUT, blocks,
                            flip, swap, words, check, w, tone)
from sharc_lab import cpu
import struct

HOOKS = [(0x128d0c,0xb3ecf),(0x128e4c,0xb3ef0),(0x128d6b,0xb3eda),
         (0x128dac,0xb3ee5),(0x128edd,0xb3efb)]
PM,DATA,STATE=0x131f20,0xc24b0,0xc3581
RAW=0xc3580
def assemble(pc,site,old,new):
    # R4 is overwritten by the original instruction. Leave all other registers
    # intact, especially R1 (interpolator input) and I4 (stack buffer).
    b=bytearray()
    for field,cond in [(0x0810d144,0x0730),(0x00104f44,0x0710),(0x00108644,0x0710)]:
        b+=w.imm(0x1004,RAW)+w.imm(0x023e,field)
        b+=w.branch(pc+len(b)//2,pc+33,cond)
    for obj in (new,old):
        b+=w.imm(0xf04,obj)
        b+=w.branch(pc+len(b)//2,site+3)
    check(len(b)==78,'stub size')
    return b

def patch(dsp):
    src=dsp.translate(flip)
    tmp=experiment(src,filters(src))
    t,v,n,i=list(blocks(tmp))[-1]
    check((t,v,n)==(4,DATA,51),'prototype layout')
    data=bytearray(tmp[i+12:i+12+36*4])
    program=bytearray()
    image=bytearray(src)
    state=STATE
    for j,(site,old) in enumerate(HOOKS):
        ptr,gain,count=struct.unpack_from('<III',tmp,i+12+144+j*12)
        obj=DATA+len(data)//4
        data+=words(count,gain,ptr,state)
        state+=count*2
        start=PM+len(program)//2
        program+=assemble(start,site,old,obj)
        off=address(src,site)
        check(swap(src[off:off+6])==w.imm(0xf04,old),'source load')
        image[off:off+6]=swap(w.branch(site,start))
    check(PM+len(program)//2<=0x132000 and DATA+len(data)//4<=0xc2500,'extent')
    for t,v,n,i in blocks(src):
        for start,end in [(DATA,DATA+len(data)//4),(STATE,state),(PM,PM+len(program)//2)]:
            check(v+n<=start or v>=end,'loader overlap')
    blob=words(4,len(data)//4,DATA)+data+words(4,state-STATE,STATE)+bytes(4*(state-STATE))
    blob+=words(3,len(program)//2,PM)+swap(program)+bytes(-len(program)%4)
    t,v,n,i=list(blocks(tmp))[-1]
    end=i+0x60c
    check(src[i:i+8]==bytes(8) and src[end:end+len(blob)]==bytes([255])*len(blob),'trailer')
    image[i:end+len(blob)]=blob+src[i:end]
    return bytes(image).translate(flip)

def verify(dsp):
    image=dsp.translate(flip)
    dm={}
    for t,v,n,i in blocks(image):
        if t==4:dm.update(enumerate(struct.unpack_from('<%dI'%n,image,i+12),v))
    bank={}
    for j,(site,old) in enumerate(HOOKS):
        def decode(pc,n):
            i=address(image,pc)
            return [x.body for x in cpu.disassemble(swap(image[i:i+2*n]),base_address=pc*2).instructions]
        pc=PM+39*j
        check(decode(site,3)==[f'({pc:#x})'],'hook')
        ops=decode(pc,39)
        obj=DATA+36+4*j
        expected=[]
        for spec,cond in [('0x11:0x7','NOT SZ'),('0xf:0x1','SZ'),('0x6:0x2','SZ')]:
            expected+=['R4 = DM(0xc3580)','R4 = FEXT R4 BY '+spec,f'IF {cond} ({pc+33:#x})']
        for p in [obj,old]:
            expected += [f'R4 = {p:#x}',f'({site+3:#x})']
        check(ops==expected,str(ops))
        for mode in range(256):
            for h in range(8):
                cmd=0x22000000|(mode<<16)|((h>>2)<<15)|((h&3)<<6)|63
                val=0
                for k in range(0,9,3):
                    lo,bits=[int(z,0) for z in ops[k+1].split()[-1].split(':')]
                    val=(cmd>>lo)&((1<<bits)-1)
                    if (val!=0)==('NOT SZ' in ops[k+2]):break
                else:
                    val=obj
                check((val==obj)==(mode<=1 and h>=5),'mode gate')
        n,g,coeff,state=[dm[obj+k] for k in range(4)]
        check(n==(5 if j<4 else 4) and state==STATE+10*j,'state layout')
        check(all(dm[state+k]==0 for k in range(2*n)),'state init')
        def f(x):return struct.unpack('<f',words(x))[0]
        rows=[]
        for k in range(n):
            a,b,c,d=[f(dm[coeff+4*k+r]) for r in range(4)]
            rows.append([1,d,c,1,-b,-a])
        sos=np.array(rows)
        sos[0,:3]*=f(g)
        check(all(max(abs(np.roots(r[3:])))<1 for r in rows),'pole')
        bank[list(INPUTS|OUTPUT)[j]]=sos
    for pc in INPUTS:
        ref=tone(bank,pc,1000)[500]
        response=tone(bank,pc,5000)-ref
        alias=tone(bank,pc,7000)[2500]-ref
        check(abs(response[2500])<1 and response[3500]<-70 and alias<-70,'5k diagnostic')
        print(hex(pc),'5k, image, alias dB',np.round([response[2500],response[3500],alias],2))
    print('5 guards disassembled, 10240 mode/width cases passed')
if __name__=='__main__':
    from w14_eq_lab import root
    verify(patch((root/'build/ew122-trace/dsp.image.bin').read_bytes()))

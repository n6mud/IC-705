"""Offline SHARC VISA limiter. Build an independent loader image."""
import sharc_lab as lab
from sharc_lab import D,S,w,plain,loader,blocks,words,swap,flip,dest,struct,np
P=0x131700
G=D+65
A=0xb8ca2
def assemble():
    code=bytearray()
    labels={}
    jumps=[]
    def pc():return P+len(code)//2
    def emit(op,arg):code.extend(w.imm(op,arg))
    def load(r,addr):emit(0x1000+r,addr)
    def store(r,addr):emit(0x1100+r,addr)
    def alu(op,d,x,y=0):emit(0x013e,(op<<12)|(d<<8)|(x<<4)|y)
    def branch(cond,target):
        jumps.append((pc(),cond,target))
        emit(0,0)
    # G = gain, G+1 = hold in samples, then unity, release, ceiling,
    # hold threshold, hold duration, two and zero.
    load(1,G)
    load(2,G+1)
    for j in range(4):
        load(0,A+j)
        load(4,G+8)
        alu(0x8a,0,2,4)
        branch(0x0704,('release',j))
        load(4,G+2)
        alu(0x82,2,2,4)
        branch(0x073e,('limit',j))
        labels['release',j]=pc()
        load(4,G+2)
        alu(0x82,8,4,1)
        load(4,G+3)
        alu(0x130,8,8,4)
        alu(0x81,1,1,8)
        labels['limit',j]=pc()
        alu(0xb0,8,0)
        alu(0x130,12,8,1)
        load(4,G+5)
        alu(0x8a,0,12,4)
        branch(0x0702,('apply',j))
        load(2,G+6)
        load(4,G+4)
        alu(0x8a,0,12,4)
        branch(0x0704,('apply',j))
        # Reciprocal seed and two Newton iterations, only for overload.
        alu(0xc4,1,8)
        load(4,G+7)
        for _ in range(2):
            alu(0x130,12,8,1)
            alu(0x82,12,4,12)
            alu(0x130,1,1,12)
        load(4,G+4)
        alu(0x130,1,1,4)
        labels['apply',j]=pc()
        alu(0x130,0,0,1)
        store(0,A+j)
    store(1,G)
    store(2,G+1)
    branch(0x073e,'return')
    labels['reset']=pc()
    load(2,G+2)
    store(2,G)
    load(2,G+8)
    store(2,G+1)
    labels['return']=pc()
    emit(0xf08,0xb8cbe)
    code.extend(w.branch(pc(),w.HOOK+3))
    for at,cond,key in jumps:
        i=(at-P)*2
        code[i:i+6]=w.branch(at,labels[key],cond)
    return bytes(code),labels['reset']

BOX=D+80
HANDLER=P+0x200
def receiver():
    # Single producer writes a validated frame, then sets ready last.
    # Only R1/R2 are used, both overwritten by the original gate.
    b=bytearray(w.imm(0x1002,BOX)+bytes.fromhex('023e00104012'))
    b+=w.branch(HANDLER+6,S,0x0710)
    def copy(src,dst):
        b.extend(w.imm(0x1002,src)+w.imm(0x1102,dst))
    copy(BOX+3,D)
    copy(BOX+4,D+1)
    for i in range(40):copy(BOX+5+i,D+4+i)
    for i in range(20):b+=w.imm(0x1125,D+44+i)
    copy(BOX+2,D+64)
    copy(BOX+1,BOX+45)
    b+=w.imm(0x1125,BOX)
    b+=w.branch(HANDLER+len(b)//2,S)
    return bytes(b)

# Experimental virtual command. R4 contains FE:index:little-endian halfword.
COMMAND=HANDLER+0x200
RETURN=0x125c3b
NEXT,LOW,CRC=BOX+46,BOX+47,BOX+48
def command_code():
    code=bytearray()
    labels={'return':RETURN}
    jumps=[]
    def pc():return COMMAND+len(code)//2
    def emit(op,arg):code.extend(w.imm(op,arg))
    def load(r,a):emit(0x1000+r,a)
    def store(r,a):emit(0x1100+r,a)
    def imm(r,v):emit(0xf00+r,v)
    def label(k):labels[k]=pc()
    def jump(k,cond=0x073e):
        jumps.append((pc(),k,cond))
        emit(0,0)
    def compare(value):
        imm(1,value)
        code.extend(bytes.fromhex('c321'))
    eq,ne,sz=0x700,0x720,0x710
    load(2,BOX)
    compare(0)
    jump('return',ne)
    emit(0x023e,0x10101024)
    compare(0)
    jump('continue',ne)
    imm(1,0xffffffff)
    store(1,CRC)
    jump('accept')
    label('continue')
    load(1,NEXT)
    code.extend(bytes.fromhex('c321'))
    jump('abort',ne)
    label('accept')
    emit(0x013e,0x29120) # R1 = R2 + 1
    store(1,NEXT)
    emit(0x023e,0x20100004)
    load(2,CRC)
    emit(0x013e,0x42220)
    imm(0,0xedb88320)
    for i in range(16):
        emit(0x023e,0x00104012)
        jump(('zero',i),sz)
        emit(0x023e,0xff22)
        emit(0x013e,0x42220)
        jump(('done',i))
        label(('zero',i))
        emit(0x023e,0xff22)
        label(('done',i))
    store(2,CRC)
    load(2,NEXT)
    compare(90)
    jump('finish',eq)
    emit(0x023e,0x20100004)
    emit(0x023e,0x00104012)
    jump('high',sz)
    store(0,LOW)
    jump('return')
    label('high')
    emit(0x023e,0x1000)
    load(1,LOW)
    emit(0x013e,0x41001)
    for i in range(44):
        compare(2*i+2)
        jump(('skip',i),ne)
        store(0,BOX+1+i)
        jump('return')
        label(('skip',i))
    jump('abort')
    label('finish')
    load(2,CRC)
    compare(0xdebb20e3) # reflected CRC32 residue including little-endian trailer
    jump('abort',ne)
    load(2,BOX+2)
    compare(0)
    jump('count',eq)
    compare(1)
    jump('abort',ne)
    label('count')
    load(2,BOX+3)
    compare(5)
    jump('publish',eq)
    compare(10)
    jump('abort',ne)
    label('publish')
    # Compare revisions modulo 2^32 after the first acknowledged frame.
    load(2,BOX+49)
    compare(0)
    jump('fresh',eq)
    load(2,BOX+1)
    load(1,BOX+45)
    emit(0x013e,0x02221)
    compare(0)
    jump('abort',eq)
    emit(0x023e,0x00105f12)
    jump('fresh',sz)
    jump('abort')
    label('fresh')
    imm(1,1)
    store(1,BOX+49)
    imm(1,1)
    store(1,BOX)
    label('abort')
    imm(1,0)
    store(1,NEXT)
    jump('return')
    for at,k,cond in jumps:
        off=(at-COMMAND)*2
        code[off:off+6]=w.branch(at,labels[k],cond)
    return bytes(code)

def image():
    code,reset=assemble()
    a=bytearray(plain)
    pos,=[i+12 for t,v,n,i in loader if v==S and t==3]
    for offset,old,target in [(25,w.imm(0xf08,0xb8cbe),P),(124,w.branch(S+124,S+25),reset)]:
        i=pos+2*offset
        assert swap(a[i:i+6])==old
        a[i:i+6]=swap(w.branch(S+offset,target))
    state=struct.pack('<9f',1,0,1,1/4800,.89,.889,1200,2,0)
    extra=words(4,9,G)+state+words(3,len(code)//2,P)+swap(code)+bytes(-len(code)%4)
    handler=receiver()
    assert swap(a[0x5d8e4:0x5d8ea])==w.branch(w.HOOK,S)
    a[0x5d8e4:0x5d8ea]=swap(w.branch(w.HOOK,HANDLER))
    table,=[i+12 for t,v,n,i in loader if t==4 and v==0xb2af8 and n==258]
    vector=table+4*(2+0xfe)
    assert a[vector:vector+4]==words(RETURN)
    a[vector:vector+4]=words(COMMAND)
    gap=(COMMAND-HANDLER)*2-len(handler)
    assert gap>=0
    handler+=bytes.fromhex('0001')*(gap//2)+command_code()
    extra+=words(4,50,BOX)+bytes(200)+words(3,len(handler)//2,HANDLER)+swap(handler)+bytes(-len(handler)%4)
    tail=loader[-1][3]+40
    end=tail+0x60c
    assert a[tail:tail+8]==bytes(8) and a[end:end+len(extra)]==b'\xff'*len(extra)
    a[tail:end+len(extra)]=extra+a[tail:end]
    assert len(a)==len(plain)
    return bytes(a)
if __name__=='__main__':
    data=image()
    lab.plain=data
    lab.loader=list(blocks(data))
    ins=lab.decode(P,len(assemble()[0])//2)
    (dest/'limiter.txt').write_text(''.join(f'{p:x} {s}\n' for p,n,s in ins))
    print(ins[:12],ins[-3:])

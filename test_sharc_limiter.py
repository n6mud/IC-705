from sharc_limiter import *
from w14_virtual import Panel,boot,TemporaryDirectory,Path
from test_eq_loader import descriptor
def core_for(data):
    old=lab.plain,lab.loader
    try:
        lab.plain=data
        lab.loader=list(blocks(data))
        # Later EW images append mixer blocks after the four limiter blocks.
        assert lab.loader[:len(loader)]==loader
        limiter=lab.loader[len(loader):len(loader)+4]
        assert [(t,v) for t,v,n,i in limiter]==[(4,G),(3,P),(4,BOX),(3,HANDLER)]
        program=lab.program.copy()
        count=limiter[1][2]
        for at,n in [(RETURN,26),(lab.w.HOOK,3),(HANDLER,limiter[3][2]),(S+25,3),(S+124,3),(P,count)]:
            ops=lab.decode(at,n)
            assert sum(k for _,k,_ in ops)==n
            program.update({p:(k,s.strip()) for p,k,s in ops})
        offset,=[i+12 for t,v,n,i in lab.loader if v==D and t==4]
        c=lab.Core(data[offset:offset+260],program)
        c.mem.update(enumerate([0]*50,BOX))
        c.float_words=range(BOX+4,BOX+45)
        table,=[i+20 for t,v,n,i in lab.loader if t==4 and v==0xb2af8]
        c.vectors=struct.unpack_from('<256I',data,table)
        c.mem.update(enumerate(c.vectors,0xb2afa))
        c.r['M13']=0
        off=limiter[0][3]+12
        c.mem.update(enumerate(np.frombuffer(data,'<f4',9,off),G))
        return c
    finally:lab.plain,lab.loader=old

def apply(core,blob):
    count,gain,cb,states=struct.unpack_from('<IfII',blob)
    assert count in (5,10) and (cb,states)==(D+4,D+44)
    core.mem[D]=count
    core.mem[D+1]=np.float32(gain)
    core.mem.update(enumerate(np.frombuffer(blob,'<f4',60,16),D+4))
    core.mem[D+64]=struct.unpack_from('<I',blob,256)[0]

if __name__=='__main__':
    data=image()
    c=core_for(data)
    with TemporaryDirectory() as tmp:
        panel=Panel(Path(tmp)/'state',boot)
        panel.tap(430,20)
        for count in (5,10):
            if count==10:panel.tap(245,20)
            for i in range(count):
                panel.call('set_frequency',i,2400)
                panel.call('edit',i,12 if count==10 else 5,10)
            assert panel.call('publish_eq')
            for _ in range(480):panel.block([0]*4)
            apply(c,descriptor(panel)[:-4]+lab.words(1))
            x=np.float32(.5*np.sin(np.arange(1600)*np.pi/10))
            arm=np.array([panel.block(b) for b in x.reshape(-1,4)]).ravel()
            y=np.array([c.block(b) for b in x.reshape(-1,4)]).ravel()
            print(count,'peak',max(abs(y)),'ARM difference',max(abs(y-arm)))
            assert .889<max(abs(y))<.89001 and max(abs(y-arm))<.001
            assert c.mem[G]<1 and c.mem[G+1]>0
            c.mem[G+1]=np.float32(0)
            for j in range(20):c.mem[D+44+j]=0
            prev=c.mem[G]
            c.block([0]*4)
            assert c.mem[G]>prev
            c.mem[D+64]=0
            assert c.block([1,-1,.5,-.5])==[1,-1,.5,-.5]
            assert c.mem[G]==1 and c.mem[G+1]==0
    (dest/'limited.dsp-lab').write_bytes(data.translate(flip))


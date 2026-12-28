"""Offline two-phase TX path. Does not emit a firmware image."""
import numpy as np
from scipy.signal import ellip,sosfilt,sosfreqz
from trace_tx_mixer import FS, INPUTS, OUTPUT, filters, blocks, root, flip, check

def wide(command):
    mode=(command>>16)&255
    high=((command>>6)&3)|((command>>13)&4)
    return command>>24==0x22 and mode in (0,1) and high>=2

def stages(stock):
    banks={}
    for pc,s in stock.items():
        # Same stage count, independent phase samples per 4-frame block.
        t=ellip(2*len(s),.08,90,6200,fs=FS,output='sos')
        def level(a):
            return abs(sosfreqz(a,worN=[1000],fs=FS)[1][0])
        t[0,:3]*=level(s)/level(t)
        banks[pc]=t.astype('<f4')
    return banks

def render(x,pc,command,stock,revised,delay_ticks=0):
    # Control and delay counters still advance once per four input samples.
    bank,stride=(revised,2) if wide(command) else (stock,4)
    samples=sosfilt(bank[pc],x).reshape(-1,4)[:,::stride]
    if delay_ticks:
        samples=np.pad(samples,((delay_ticks,0),(0,0)))[:len(samples)]
    u=np.zeros_like(x)
    u.reshape(-1,4)[:,::stride]=stride*samples
    return sosfilt(bank[next(iter(OUTPUT))],u)

def if_stage(image,high,mode,low=0):
    start=next(i+12 for t,v,n,i in blocks(image) if t==4 and v==0xc2500 and n==4224)
    idx=high*16+low
    a,b,c,d=np.frombuffer(image,'<f4',32,start+128*idx).reshape(8,4).T
    sign=1 if mode==0 else -1
    s=np.column_stack((np.ones(8),sign*d,c,np.ones(8),-sign*b,-a))
    s[0,:3]*=np.frombuffer(image,'<f4',1,start+16384+4*idx)[0]
    return s

def test():
    image=(root/'build/ew122-trace/dsp.image.bin').read_bytes().translate(flip)
    stock=filters(image)
    revised=stages(stock)
    for mode in range(256):
        for h in range(8):
            cmd=0x22000000|(mode<<16)|((h&3)<<6)|((h>>2)<<15)
            check(wide(cmd)==(mode<2 and h>=2),'mode selection')
    points=np.array([1000,3000,5000,5500,5900,6000])
    x=np.arange(FS)/FS
    signal=np.cos(2*np.pi*x[:,None]*points).sum(axis=1).astype('f')*.01
    def measure(y):
        return 20*np.log10(np.maximum(abs(np.fft.rfft(y[FS//2:]))/(FS*.0025),1e-12))
    cmd=0x220080c0
    for pc in INPUTS:
        y=render(signal,pc,cmd,stock,revised)
        db=measure(y)
        response=db[points//2]-db[500]
        check(max(abs(response))<.3,'wide mixer droop')
        check(max(db[(24000-points)//2]-db[500])<-80,'images')
        alias=measure(render(np.cos(2*np.pi*18000*x).astype('f')*.01,pc,cmd,stock,revised))
        check(alias[3000]-db[500]<-80,'18k alias')
        delayed=render(signal,pc,cmd,stock,revised,2400)
        check(np.array_equal(y[:-9600],delayed[9600:]),'delay')
        for narrow in [0x22000000,0x22000040,0x220a80c0]:
            a=sosfilt(stock[pc],signal)
            u=np.zeros_like(signal)
            u[::4]=4*a[::4]
            expected=sosfilt(stock[0x128efb],u)
            check(np.array_equal(render(signal,pc,narrow,stock,revised),expected),'stock mismatch')
        print(hex(pc),'mixer relative dB',response.round(3),'18k alias',round(alias[3000]-db[500],1))
        for mode in [0,1]:
            for h in range(2,8):
                band=np.arange(250,2501+h*500)
                def db_at(s,f):
                    return 20*np.log10(abs(sosfreqz(s,worN=f,fs=FS)[1]))
                combined=db_at(if_stage(image,h,mode),12000+band*(1-2*mode))
                for stage in (revised[pc],revised[0x128efb]):
                    combined+=db_at(stage,band)-db_at(stage,[1000])[0]
                check(max(abs(combined))<.8,'IF and mixer')
                if h==7 and pc==next(iter(INPUTS)):
                    print('mode',mode,'mixer + IF dB at',points,combined[points-250].round(3))
    print('All checks passed. Linear simulation only, no SHARC execution.')
if __name__=='__main__':
    test()

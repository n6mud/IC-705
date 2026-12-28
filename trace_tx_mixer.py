"""EW122 offline TX mixer experiment. No device or update file output.
All four mixer inputs are affected, so this is NOT mode-isolated.
"""
import struct

import numpy as np
from scipy.signal import ellip, sosfilt, sosfreqz
from w14_eq_lab import blocks, flip, root, swap, words, check, w

FS = 48000
# 128f0b mixes the returned scalar samples, 128eac inserts three zeroes.
# Descriptor references inside the four input initializers and interpolator.
INPUTS = {0x128d28:0xb3f1a, 0x128e68:0xb3f20,
          0x128d87:0xb3e6d, 0x128dc8:0xb3f1d}
OUTPUT = {0x128efb:0xb3e4c}
BASE = 0xc24b0

def address(image,pc):
    for t,v,n,i in blocks(image):
        if t==3 and v<=pc and pc+3<=v+n:
            return i+12+(pc-v)*2
    raise ValueError(hex(pc))

def filters(image):
    dm={}
    for t,v,n,i in blocks(image):
        if t==4:
            dm.update(enumerate(struct.unpack_from('<%dI'%n,image,i+12),v))
    def f(i):
        return struct.unpack('<f',words(dm[i]))[0]
    result={}
    for pc in INPUTS | OUTPUT:
        i=address(image,pc)
        op,ptr=struct.unpack('>HI',swap(image[i:i+6]))
        check(op==0xf08,'expected R8 descriptor load')
        sos=[]
        for j in range(dm[ptr],dm[ptr]+4*dm[ptr+2],4):
            a,b,c,d=map(f,range(j,j+4))
            sos.append([1,d,c,1,-b,-a])
        sos=np.array(sos)
        sos[0,:3]*=f(ptr+1)
        check(all(max(abs(np.roots(row[3:])))<1 for row in sos),'unstable')
        result[pc]=sos
    return result

def design(n,rs):
    sos=ellip(n,.25,rs,5100,fs=FS,output='sos')
    # Store gain separately. Use the stock high-Q-first section order.
    data=[]
    for b0,b1,b2,a0,a1,a2 in sos[::-1]:
        data.extend([-a2,-a1,b2/b0,b1/b0])
    return np.array(data,dtype='<f4').tobytes(), np.prod(sos[:,0])

def experiment(image,stock):
    out=bytearray(image)
    front,gain=design(10,85)
    back,postgain=design(8,75)
    blob=front+back
    for pc,old in (INPUTS | OUTPUT).items():
        i=address(image,pc)
        check(swap(image[i:i+6])==struct.pack('>HI',0xf08,old),'unexpected initializer')
        ptr=BASE+len(blob)//4
        out[i:i+6]=swap(struct.pack('>HI',0xf08,ptr))
        # Preserve per-source gain at 1 kHz.
        coef,g,n=(BASE,gain,5) if pc in INPUTS else (BASE+20,postgain,4)
        ref=abs(sosfreqz(stock[pc],worN=[1000],fs=FS)[1][0])
        new=ellip(2*n,.25,85 if n==5 else 75,5100,fs=FS,output='sos')
        blob+=struct.pack('<IfI',coef,g*ref/abs(sosfreqz(new,worN=[1000],fs=FS)[1][0]),n)
    count=len(blob)//4
    for t,v,n,i in blocks(image):
        if t in (1,4):check(v+n<=BASE or v>=BASE+count,'loader overlap')
    t,v,n,i=list(blocks(image))[-1]
    check(t==3,'last block')
    tail=i+12+2*(n+n%2)
    extra=words(4,count,BASE)+blob
    end=tail+0x60c
    check(image[tail:tail+8]==bytes(8) and image[end:end+len(extra)]==b'\xff'*len(extra),'padding')
    out[tail:end+len(extra)]=extra+image[tail:end]
    check(len(out)==len(image) and out[0x80000:]==image[0x80000:],'program region')
    return bytes(out)

def tone(bank,pc,hz):
    # Linear model, one enabled source, unity scalar mixer, flat EQ.
    x=np.cos(2*np.pi*hz*np.arange(FS)/FS).astype('f')
    y=sosfilt(bank[pc].astype('f'),x)
    u=np.zeros_like(y)
    u[::4]=4*y[::4]
    z=sosfilt(bank[0x128efb].astype('f'),u)
    return 20*np.log10(np.abs(np.fft.rfft(z[FS//2:]))*4/FS+1e-15)

if __name__=='__main__':
    folder=root/'build/ew122-trace'
    if not (folder/'dsp.image.bin').exists():
        src=root/'build/w14-eq-lab/EW122-unverified/705EW122.dat'
        w.decode_file(src,folder,independent=True)
    image=(folder/'dsp.image.bin').read_bytes().translate(flip)
    stock=filters(image)
    candidate=experiment(image,stock)
    revised=filters(candidate)
    print('input PC | stock edge Hz | stock 5k | new 5k | 7k -> 5k | 5k -> 7k (dB rel 1k)')
    for pc in INPUTS:
        freq=np.arange(10000)
        mag=20*np.log10(abs(sosfreqz(stock[pc],worN=freq,fs=FS)[1]))
        edge=freq[mag>=mag.max()-3][-1]
        old=tone(stock,pc,5000)[2500]-tone(stock,pc,1000)[500]
        ref=tone(revised,pc,1000)[500]
        audio=tone(revised,pc,5000)-ref
        alias=tone(revised,pc,7000)[2500]-ref
        print(hex(pc),edge,*np.round([old,audio[2500],alias,audio[3500]],2))
        check(old<-50 and abs(audio[2500])<1 and alias<-70 and audio[3500]<-70,'tone response')
    (folder/'mixer-only.dsp-lab').write_bytes(candidate.translate(flip))

    # Validate the mixer call graph against the actual loader, before and after.
    for program in (image,candidate):
        for pc,callee in [(0x1256d2,0x128f0b),(0x1256df,0x12eb51),
                          (0x128f25,0x128cf7),(0x128f53,0x128e37),
                          (0x128f85,0x128d56),(0x128fa3,0x128d97),
                          (0x128fc8,0x128eac),(0x128ee2,0x12880b)]:
            i=address(program,pc)
            check(swap(program[i+2:i+6])==callee.to_bytes(4,'big'),'call '+hex(pc))
    # Independently sweep the whole 12-24 kHz alias region as well as 6-12 kHz.
    freq=np.arange(0,24001)
    def db(sos):
        mag=np.abs(sosfreqz(sos,worN=freq,fs=FS)[1])
        return 20*np.log10(np.maximum(mag,1e-15)/mag[1000])
    post=db(revised[0x128efb])
    for pc in INPUTS:
        pre=db(revised[pc])
        total=pre+post
        check(abs(total[50:5101]).max()<1,'passband ripple')
        check(pre[6000:].max()<-80 and post[6900:].max()<-70,'alias or image')
    print('Model dB relative to 1 kHz at 3, 4, 5, 5.1, 5.5, 6 kHz:',total[[3000,4000,5000,5100,5500,6000]].round(2))

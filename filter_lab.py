"""E141 offline coefficient experiments. The test container has no UI changes. Do not install."""
from pathlib import Path
from hashlib import sha256, md5
import struct, sys, csv
import numpy as np
from scipy.signal import ellip, freqz_sos
from scipy.optimize import linear_sum_assignment

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root/'build/codec'))
from ic705_decode import decode_file, feedback_encode
from ic_rza1_repack import lzss_compress
from extract_streams import parse

flip = bytes(int(f'{v:08b}'[::-1],2) for v in range(256))
bank, gains = 0x47914, 0x48114
fs, center = 48000, 12000
low = (100,200,300,500)
high = (2500,2700,2800,2900)

def check(ok, msg):
    if not ok:
        raise ValueError(msg)

def read(data,i):
    return np.frombuffer(data,'<f4',32,bank+i*128).reshape(8,4).astype(float), struct.unpack_from('<f',data,gains+i*4)[0]

def design(lo,hi,template):
    s = ellip(8,.5,100,[center+lo,center+hi],fs=fs,btype='bandpass',output='sos')
    g = s[0,0]
    poles = -s[:,[5,4]]
    zeros = s[:,1]/s[:,0]
    # Match pole order and zero order separately to the reference cascade.
    order = linear_sum_assignment(np.linalg.norm(template[:,None,:2]-poles,axis=2))[1]
    zorder = linear_sum_assignment(abs(template[:,None,3]-zeros))[1]
    return np.column_stack((poles[order],np.ones(8),zeros[zorder])).astype('<f4'),np.float32(g)

def verify(coeff,g,lo,hi,stock):
    a,b,c,d = coeff.astype(float).T
    check(np.all(c==1),'numerator')
    radius=max(abs(p) for x,y in zip(a,b) for p in np.roots([1,-y,-x]))
    check(radius<1,'unstable')
    s=np.column_stack((c,d,c,c,-b,-a))
    s[0,:3]*=g
    w,h=freqz_sos(s,worN=48000,fs=fs)
    f=w-center
    db=20*np.log10(abs(h)+1e-15)
    band=f[db>-.502]
    edge=(band.min(),band.max())
    tol=21 if stock else 1
    check(abs(edge[0]-lo)<tol and abs(edge[1]-hi)<tol,'edges')
    inside=db[(f>=lo)&(f<=hi)]
    check(inside.min()>-.51 and db.max()<.01,'gain')
    stop=db[(f<lo-2000)|(f>hi+2000)].max()
    check(stop<-95,'far rejection')
    return [lo,hi,round(edge[0],2),round(edge[1],2),round(radius,7),round(inside.min(),4),round(float(db.max()),4),round(stop,2)]

def main():
    out=root/'build/filter-lab'
    out.mkdir(exist_ok=True)
    raw=Path(r'C:\Ham Radio\Icom 705\705E141\705E141.dat').read_bytes()
    check(sha256(raw).hexdigest()=='707d40103806f15d757767c0859315200a58322b6f0e32a3e7c87d8467db74c6','source')
    orig=(root/'build/decoded/dsp.image.bin').read_bytes()
    check(sha256(orig).hexdigest()=='0bf7c9921e3c603dda92a7cac2f688a100f39084fd4fe115efcf82d454fdadf4','DSP')
    data=bytearray(orig.translate(flip))
    results=[]
    for i in range(16):
        results.append(['stock',i,*verify(*read(data,i),low[i//4],high[i%4],True)])
    candidates={}
    for k,lo in enumerate(low):
        for hi in (4000,5000):
            x,g=design(lo,hi,read(data,k*4+3)[0])
            candidates[lo,hi]=(x,g)
            results.append(['design','',*verify(x,g,lo,hi,False)])
            (out/f'{lo}-{hi}.f32').write_bytes(x.tobytes()+g.tobytes())
    # Reuse two slots only in the laboratory fixture. Stock defaults stay intact.
    for i,hi in [(12,4000),(13,5000)]:
        x,g=candidates[100,hi]
        data[bank+128*i:bank+128*(i+1)]=x.tobytes()
        struct.pack_into('<f',data,gains+4*i,g)
    new=bytes(data).translate(flip)
    part=next(p for p in parse(raw)['parts'] if p['name']=='dsp')
    pos=part['offset']
    stream=lzss_compress(new)
    check(stream[0]==255,'feedback seed')
    enc,_=feedback_encode(stream,100,((raw[pos]^255)-75)&255)
    trial=bytearray(raw[:pos]+enc+md5(enc).digest()+raw[part['md5_offset']+16:])
    struct.pack_into('<I',trial,0x54,len(enc))
    print(parse(trial)['checks'],flush=True)
    path=out/'DO-NOT-FLASH.container-test'
    path.write_bytes(trial)
    decode_file(path,out/'checked',independent=True)
    recovered=(out/'checked/dsp.image.bin').read_bytes()
    check(recovered==new,'DSP mismatch')
    for name in ('main.application','aux1.application','aux2.application','wlan.image','bootstrap'):
        check((out/'checked'/f'{name}.bin').read_bytes()==(root/'build/decoded'/f'{name}.bin').read_bytes(),name)
    for i,hi in [(12,4000),(13,5000)]:
        results.append(['readback',i,*verify(*read(recovered.translate(flip),i),100,hi,False)])
    with (root/'responses.csv').open('w',newline='') as f:
        writer=csv.writer(f)
        writer.writerow('source slot low_Hz high_Hz edge_low_Hz edge_high_Hz max_pole_radius min_pass_dB peak_dB far_stop_dB'.split())
        writer.writerows(results)
    print('Verified',len(results),'responses and independent decode',sha256(trial).hexdigest())
if __name__=='__main__':
    main()

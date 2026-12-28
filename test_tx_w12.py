"""W1.2 offline signal test using both sections from the decoded candidate.
Models an IF at fs/4. Does not model the radio compressor, RF or main oscillator.
"""
from w12_lab import lab, old, check, RATE, flip, TRAILER, np, struct, csv, json
from scipy.signal import sosfilt

def sos(words,gain):
    stages=np.array([[1,z1,z2,1,-p1,-p2] for p2,p1,z2,z1 in words],float)
    stages[0,:3]*=gain
    return stages

def test():
    raw=(lab/'verified/dsp.image.bin').read_bytes().translate(flip)
    baseline=(old/'dsp.image.bin').read_bytes().translate(flip)
    cfg=json.loads((lab/'results.json').read_text())
    check(raw[0x62de4:TRAILER]==baseline[0x62de4:TRAILER],'TBW bank changed')
    off=TRAILER+12
    eq=sos(np.frombuffer(raw,'<f4',20,off+16).reshape(5,4),struct.unpack_from('<f',raw,off+4)[0])
    f=np.array(cfg['profile']['hz'])
    t=np.arange(RATE*2)/RATE
    wave=.025*np.sum(np.sin(2*np.pi*f[:,None]*t),axis=0)
    processed=sosfilt(eq,wave)
    check(np.max(abs(processed))<1,'input overload')
    carrier=np.array([1.,0.,-1.,0.])[np.arange(len(t))%4]
    rows=[]
    for index,hz in [(16,4000),(17,5000)]:
        # TX tone and TBW banks both store p2,p1,z2,z1.
        tbw=sos(np.frombuffer(raw,'<f4',32,0x62de4+128*index).reshape(8,4),
           struct.unpack_from('<f',raw,0x62de4+4096+index*4)[0])
        def measure(x):
            samples=sosfilt(tbw,x*carrier*2)
            return 20*np.log10(abs(np.fft.rfft(samples[-RATE:])[RATE//4+f])*2/RATE)
        a,b=measure(wave),measure(processed)
        for k,center in enumerate(f):
            # Test in-band comparisons only. The 4k filter rejects the 5k tone.
            if center<=hz:
                check(abs(a[k]-20*np.log10(.025))<.55,'plain TBW response')
                check(abs((b-a)[k]-cfg['modelDb'][k])<.02,'tone mismatch')
            rows.append([hz,int(center),round(float(a[k]),3),round(float(b[k]),3),round(float(b[k]-a[k]),3)])
    with (lab/'tones.csv').open('w',newline='') as out:
        writer=csv.writer(out)
        writer.writerow('upper_Hz tone_Hz plain_dBFS EQ_dBFS difference_dB'.split())
        writer.writerows(rows)
    print('TX multitone prefilter and passband checks passed')
if __name__=='__main__':test()

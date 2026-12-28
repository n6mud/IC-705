"""Offline response and overload measurements. No RF or real-time DSP."""
from w14_virtual import *
from txeq.bandwidth import LOW,HIGH,ORDER,BANK
from scipy.signal import freqz_sos
from w14_lab import DM
import csv
def sections(raw):
    a,b,c,d=raw.reshape(-1,4).T
    s=np.column_stack((np.ones(len(a)),d,c,np.ones(len(a)),-b,-a))
    assert all(max(abs(np.roots(r[3:])))<1 for r in s)
    return s
with zipfile.ZipFile(bundle) as z:
    dsp=z.read('dsp.bin').translate(flip)
offset,=[i+12 for t,v,n,i in blocks(dsp) if (t,v,n)==(4,DM,4224)]
bank=BANK.read_bytes()
f=np.arange(40,8001,2)
def cascade(p):
    b=descriptor(p)
    count,g=struct.unpack_from('<If',b)
    s=sections(np.frombuffer(b,'<f4',4*count,16))
    s[0,:3]*=g
    return s
with TemporaryDirectory() as folder, (lab/'audio.csv').open('w',newline='') as file:
    writer=csv.writer(file)
    writer.writerow(['bands','preset','low','high','peak_db','peak_hz'])
    p=Panel(Path(folder)/'eq',boot)
    p.tap(430,20)
    total=0
    for count in (5,10):
        if count==10:p.tap(245,20)
        s=cascade(p)
        h=abs(freqz_sos(s,worN=f,fs=48000)[1])
        print(count,'EQ peak dB',20*np.log10(max(h)),f[h.argmax()],'Hz')
        for l,lo in enumerate(LOW):
            for k,hi in enumerate(HIGH):
                j=l+16*k
                a=offset+128*j
                b=offset+16384+4*j
                record=dsp[a:a+128]+dsp[b:b+4]
                assert record==bank[132*(8*l+k):132*(8*l+k+1)]
                v=np.frombuffer(record,'<f4')
                filt=sections(v[:32])
                filt[0,:3]*=v[-1]
                resp=h*abs(freqz_sos(filt,worN=12000+f,fs=48000)[1])
                assert np.isfinite(resp).all() and max(resp)>.5
                for preset in ORDER:
                    writer.writerow([count,preset,lo,hi,20*np.log10(max(resp)),f[resp.argmax()]])
                    total+=1
    assert total==768
    print(total,'model rows, 256 distinct cascades')
    # Deliberately align all ten sections at 2400 Hz and +6 dB.
    for i in range(10):
        p.call('set_frequency',i,2400)
        p.call('edit',i,12,10)
    assert p.call('publish_eq')
    s=cascade(p)
    for _ in range(480):p.block([0]*4)
    for amplitude in (.0001,.01):
        x=amplitude*np.sin(np.arange(4800)*np.pi/10)
        y=np.array([p.block(v) for v in x.reshape(-1,4)]).ravel()[-2400:]
        bins=abs(np.fft.rfft(y))
        thd=np.linalg.norm(bins[240::120])/bins[120]
        clips=np.count_nonzero(abs(y)>=1)
        assert np.isfinite(y).all() and max(abs(y))<=1
        print('Input',amplitude,'peak',max(abs(y)),'THD %',thd*100,'clipped',clips)
        if amplitude<.001:assert clips==0 and thd<.001
        else:assert clips==0 and .87<max(abs(y))<.891 and thd<.001
    # Release under silence, then check unity below threshold.
    for _ in range(12000):p.block([0]*4)
    x=.0001*np.sin(np.arange(2400)*np.pi/10)
    y=np.array([p.block(v) for v in x.reshape(-1,4)]).ravel()
    assert .099<max(abs(y[-1200:]))<.101
    for count in (10,5):
        if count==5:p.tap(245,20)
        for i in range(count):
            p.call('set_frequency',i,6000)
            p.call('edit',i,12 if count==10 else 5,0)
        assert p.call('publish_eq')
        for _ in range(240):p.block([0]*4)
        x=.8*np.sin(np.arange(2400)*np.pi/4)
        y=np.array([p.block(v) for v in x.reshape(-1,4)]).ravel()
        print(count,'peak',max(abs(y)),y[:10])
        assert np.isfinite(y).all() and max(abs(y))<.891
        p.tap(430,20)
        for _ in range(240):p.block([.5,-.5,.25,-.25])
        assert p.block([1,-1,.5,-.5])==(1,-1,.5,-.5)
        p.tap(430,20)
        for _ in range(240):p.block([0]*4)
        print(count,'bands, broad boosts, overload and bypass passed')


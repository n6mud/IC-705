from test_native_panel import Panel,TemporaryDirectory,Path
import math
with TemporaryDirectory() as folder:
    p=Panel(Path(folder)/'live.bin')
    p.tap(430,20)
    p.tap(330,180)
    p.turn(5)
    seq=p.call('radio_revision')
    def tone(start,n):
        out=[]
        for i in range(start,start+n,4):
            out.extend(p.block([.025*math.sin(math.pi*j/10) for j in range(i,i+4)]))
        return out
    a=tone(0,480)
    assert p.call('applied_eq')!=seq
    p.turn(-2)
    a+=tone(480,480)
    assert p.call('applied_eq')==seq
    a+=tone(960,2880)
    assert p.call('applied_eq')==p.call('radio_revision')
    db=20*math.log10(math.sqrt(sum(x*x for x in a[-960:])/480)/.025)
    assert abs(db-3)<.02,db
    assert max(abs(x-y) for x,y in zip(a,a[1:]))<.016
    p.tap(430,20)
    tone(3840,960)
    assert p.block([.25,-.5,.125,0])==(.25,-.5,.125,0)
    before=p.values()
    assert p.back()[-1]==(1,362)
    p.turn(2)
    p.open()
    assert p.values()==before
    print('2400 Hz measured',round(db,4),'dB. Queued edits, crossfade, bypass and menu return passed.')


    p.tap(245,20)
    expected=[(46,0,38),(50,8,60),(105,3,60),(160,-26,20),(320,-6,20),(520,-4,20),(1600,12,10),(3200,8,20),(4500,10,20),(6000,10,10)]
    for i,(f,g,q) in enumerate(expected):
        assert p.call('frequency',i)==f and p.call('gain',i)==g&0xffffffff and p.call('quality',i)==q
    p.tap(430,20)
    p.call('panel_draw')
    p.frame.save(Path(__file__).resolve().parents[1]/'build/native-txeq-lab/zeus.png')
    p.tap(120,180)
    p.turn(1)
    assert p.call('gain',2)==4
    p.tap(320,20)
    p=Panel(p.path)
    assert p.call('gain',2)==3 and p.call('frequency',9)==6000
    p.tap(245,20)
    assert p.call('frequency',0)==70
    print('Zeus defaults, half steps, reset and restore passed')

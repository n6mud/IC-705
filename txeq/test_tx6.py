from bandwidth import *
from test_native_panel import Panel, TemporaryDirectory, BASE, SIM_ROWS, invoke, UC_ARM_REG_R0
import numpy as np
with TemporaryDirectory() as tmp:
    path=Path(tmp)/'tbw.json'
    model=Bandwidth(path)
    panel=Panel(Path(tmp)/'eq.bin')
    model.attach(panel)
    for p,name in enumerate(ORDER):
        model.active=name
        for l,lo in enumerate(LOW):
            for h,hi in enumerate(HIGH):
                model.set(name,lo,hi)
                assert model.caption(name)==f'{lo:4} - {hi:4}'
                assert model.index()==8*l+h
        model.set(name,*DEFAULTS[name])
    model.save()
    assert Bandwidth(path).edges==DEFAULTS
    t=np.arange(48000)/48000
    signal=np.cos(2*np.pi*17800*t)
    for name in ORDER:
        model.active=name
        y=model.filter_if(signal)
        level=20*np.log10(np.std(y[24000:])*2**.5)
        print(name,round(level,2),'dB at 5800 Hz')
        assert level>-.51 if name=='Wide' else level< -80
    print('384 native display combinations passed')

    panel.tap(430,20)
    panel.tap(450,180)
    panel.tap(180,20)
    panel.turn(1000)
    panel.tap(450,180)
    panel.turn(3)
    panel=Panel(panel.path)
    assert panel.call('frequency',4)==6000
    x=.025*np.sin(np.arange(9600)*np.pi/4)
    carrier=2*np.cos(np.arange(len(x))*np.pi/2)
    for count in (5,10):
        if count==10:
            panel.tap(245,20)
            for j in range(9):
                panel.tap(24+48*j,180)
                panel.tap(120,240)
        y=np.array([panel.block(v) for v in x.reshape(-1,4)]).ravel()
        for name in ORDER:
            model.active=name
            model.set(name,50,6000)
            def amplitude(z):
                return np.std(model.filter_if(z*carrier)[-4800:])
            gain=20*np.log10(amplitude(y)/amplitude(x))
            assert abs(gain-(3 if count==5 else 5))<.02,gain
        print(count,'bands, all presets, 6000 Hz EQ gain',round(gain,3),'dB')

from live_panel import *
from unicorn import UC_HOOK_MEM_WRITE
from test_sharc_limiter import core_for,BOX

def exercise(app,dsp_image,ab=False,final_frame=False,modal=False,traffic=False,exit_main=False):
    c=machine(app)
    s,_=load(elf)
    c.reg_write(UC_ARM_REG_C1_C0_2,0xf00000)
    c.reg_write(UC_ARM_REG_FPEXC,0x40000000)
    for addr in (0xe8201000,0xe800e000):c.mem_map(addr,4096)
    c.mem_write(s['eq_sd_enabled'],words(0))
    assert c.mem_read(s['eq_transport_enabled'],4)==words(1)
    def call(name,*args):return invoke(c,s[name]-BASE,*args)
    def run(a,b):
        c.reg_write(UC_ARM_REG_SP,0x20580000)
        c.emu_start(BASE+a,BASE+b,count=5000000)
        assert c.reg_read(UC_ARM_REG_PC)==BASE+b
    def scan(x=9999,y=9999):
        c.mem_write(0x203e1f23,struct.pack('>BHH',0,x,y))
        run(0x10372c,0x10373c)
    def tap(x,y):
        scan(x,y)
        scan()
    def screen():return int.from_bytes(c.mem_read(SCREEN_CONTEXT+10,2),'little')
    def launch():
        c.mem_write(SCREEN_CONTEXT+0x41,b'\1')
        c.mem_write(0x2038042c,b'\3')
        assert invoke(c,0x782f0,39)==4
        assert screen()==362
        for reg,value in [(UC_ARM_REG_R4,0x204bcb5c),(UC_ARM_REG_R8,0x204bab5c),(UC_ARM_REG_R6,0),(UC_ARM_REG_R10,1)]:
            c.reg_write(reg,value)
        run(0x90ef8,0x91454)
        assert call('panel_touch_map')==52
    def turn():
        c.mem_write(0x203801a1,b'\1')
        c.mem_write(0x203801a7,b'\x80')
        before=call('radio_revision')
        invoke(c,0x3fd58,0)
        assert call('radio_revision')==before+1
    c.reg_write(UC_ARM_REG_R4,0x20403740)
    if not ab:run(0x63cd8,0x63cec)
    launch()
    if ab:tap(245,20)
    tap(430,20)
    tap(145,180)
    before=call('selected')
    assert before>0
    turn()
    invoke(c,0xeba5c) # stock screen stack unwind to the main view
    assert screen()==0
    scan()
    assert call('panel_touch_map')==52 and call('selected')==before
    turn()
    tap(370,180)
    assert call('selected')!=before
    turn()
    wire=[]
    dsp=core_for(dsp_image.translate(flip))
    c.hook_add(UC_HOOK_MEM_WRITE,lambda cpu,t,a,n,v,u:wire.append(v),begin=0xe800e000,end=0xe800e004)
    draws=[]
    def fill(cpu,pc,size,data):
        draws.append(pc)
        cpu.reg_write(UC_ARM_REG_PC,cpu.reg_read(UC_ARM_REG_LR))
    c.hook_add(UC_HOOK_CODE,fill,begin=0x20147794,end=0x20147794)
    images={}
    if final_frame:
        c.mem_map(0x208ae000,0x80000)
        def present(cpu,pc,size,data):
            cpu.reg_write(UC_ARM_REG_PC,cpu.reg_read(UC_ARM_REG_LR))
        c.hook_add(UC_HOOK_CODE,present,begin=BASE+0x25e4a8,end=BASE+0x25e4a8)
    refresh_count=0
    def refresh():
        nonlocal refresh_count
        refresh_count+=1
        if not final_frame:
            run(0x1385ec,0x25e4a8)
            return
        for idx in ([(refresh_count-1)%2] if traffic else range(2)):
            addr=0x208ae000+idx*0x3fc00
            c.mem_write(0x20380cc0,bytes([idx]))
            c.mem_write(addr,b'\x1f\xf8'*(480*272))
            run(0x1385ec,0x1385f0)
            pixels=bytes(c.mem_read(addr,0x3fc00))
            assert 0xf81f not in memoryview(pixels).cast('H')
            assert len(set(memoryview(pixels[480*272:]).cast('H')))>4
            if idx and not traffic:assert images[0]==pixels
            images[idx]=pixels
    def deliver():
        for first in range(0,90,9):
            if traffic:c.mem_write(0xe8201114,words(0x100))
            refresh()
            for i in range(first,first+9):
                assert int.from_bytes(c.mem_read(0xe8201114,4),'little') & 4
                c.mem_write(0xe8201114,words(0))
                queued=int.from_bytes(c.mem_read(0x20380b38,4),'little')
                wire.clear()
                invoke(c,0x113e40,queued)
                assert wire[:3]==[232,254,i]
                dsp.r['R4']=int.from_bytes(bytes(wire[1:]),'big')
                dsp.execute(0x125c41,0x125c55)
                invoke(c,0x119ee8)
        assert (images or draws) and dsp.mem[BOX]==1
        dsp.block([0]*4)
        assert dsp.mem[BOX+45]==call('radio_revision')
    deliver()
    if ab:
        # Simulate an EW134 saved profile with its retired option enabled.
        from binascii import crc_hqx
        buf=0x20570000
        assert call('save_profiles',buf,100)==100
        profile=bytearray(c.mem_read(buf,100))
        profile[3],profile[7]=6,1
        profile[98:]=crc_hqx(profile[:98],65535).to_bytes(2,'little')
        c.mem_write(buf,bytes(profile))
        tap(245,20)
        assert call('band_count')==5
        assert call('radio_restore',buf,100)==1 and call('band_count')==10
        assert call('save_profiles',buf,100)==100
        saved=bytes(c.mem_read(buf,100))
        assert saved[3]==5 and saved[7]==0 and saved[8:98]==profile[8:98]
        deliver()
    if ab:
        import math
        def power():
            energy=0
            for i in range(0,960,4):
                y=dsp.block([.01*math.cos(2*math.pi*1600*(i+j)/48000) for j in range(4)])
                if i>=480:energy+=sum(float(v)**2 for v in y)
            return energy
        enabled=power()
        tap(430,20)
        deliver()
        difference=10*math.log10(enabled/power())
        assert difference>3,difference
        print('Ten-band enabled vs bypass at 1600 Hz:',round(difference,2),'dB')
    if exit_main:
        scan(15,15)
        assert screen()==0 and call('panel_touch_map')!=52
        scan()
        launch()
    else:
        scan(15,15);scan(90,60);scan()
    assert call('panel_touch_map')==52
    tap(20,20)
    assert call('panel_touch_map')!=52 and screen()==0
    launch()
    tap(20,20)
    assert call('panel_touch_map')!=52 and screen()==0
    launch()
    c.mem_write(SCREEN_CONTEXT+10,struct.pack('<H',22))
    scan()
    if modal:
        for route in [6,17,0,362,22]:
            c.mem_write(SCREEN_CONTEXT+10,struct.pack('<H',route))
            scan()
            assert call('panel_touch_map')==52
            refresh()
        tap(20,20)
        assert screen()==(0 if exit_main else 22)
        if exit_main:
            launch()
            assert invoke(c,0x782f0,0x44)==4 and screen()==0
            assert call('panel_touch_map')!=52
    c.mem_write(SCREEN_CONTEXT+10,bytes(2))
    assert call('panel_touch_map')!=52
    print('Live EQ: stock unwind, touch, dial, draw, 90 words to simulated DSP, X/cancel and other menu passed')
if __name__=='__main__':
    a=update(patch((ROOT/'build/ew124-trace/main.application.bin').read_bytes()))
    exercise(a,(ROOT/'build/ew124-trace/dsp.image.bin').read_bytes())



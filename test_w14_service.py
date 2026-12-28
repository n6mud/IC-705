"""Run firmware restore, refresh, edit and storage callbacks without host publication."""
from w14_virtual import *
from settings_device import SettingsDevice
from test_sharc_limiter import core_for,BOX
from unicorn import UC_HOOK_MEM_WRITE
from types import SimpleNamespace
candidate=lab/'TX-EQ-limited.emulator.zip'
with zipfile.ZipFile(candidate) as z:
    binary=z.read('dsp.bin').translate(flip)

def start(memory=None,allocated=True,sd=None):
    global c,s,nv,dsp,wire
    c,s,_=boot(candidate,initialize=False)
    nv=SettingsDevice(SimpleNamespace(cpu=c,buf=0x2037f000))
    if memory is not None:nv.memory[:]=memory
    assert bytes(c.mem_read(s['eq_slot_layout'],8))==b'\xff'*8
    if allocated:c.mem_write(s['eq_slot_layout'],words(*nv.offsets))
    if sd is None:c.mem_write(s['eq_sd_enabled'],words(0))
    else:sd.attach(c)
    dsp=core_for(binary)
    c.mem_map(0xe8201000,4096)
    c.mem_map(0xe800e000,4096)
    wire=[]
    c.hook_add(UC_HOOK_MEM_WRITE,lambda cpu,t,a,n,v,u:wire.append(v),begin=0xe800e000,end=0xe800e004)
    c.reg_write(UC_ARM_REG_R4,0x20403740)
    c.mem_write(0x20403740+0x392c0,b'copy')
    run(0x63cd8,0x63cec)
    assert c.mem_read(0x203eaa49,4)==b'copy'
    assert not nv.calls

def run(a,b):
    c.reg_write(UC_ARM_REG_SP,0x20580000)
    c.emu_start(BASE+a,BASE+b,count=5000000)
    assert c.reg_read(UC_ARM_REG_PC)==BASE+b

def refresh():
    run(0x1385ec,0x25e4a8)

def drain(first):
    for i in range(first,first+9):
        assert c.mem_read(0xe8201114,4)==words(4)
        c.mem_write(0xe8201114,words(0))
        queued=int.from_bytes(c.mem_read(0x20380b38,4),'little')
        wire.clear()
        invoke(c,0x113e40,queued)
        assert wire[:3]==[232,254,i]
        dsp.r['R4']=int.from_bytes(bytes(wire[1:]),'big')
        dsp.execute(0x125c41,0x125c55)
        invoke(c,0x119ee8)
    assert c.mem_read(0x20380b5c,1)==b'\0'

def send(active):
    for i in range(0,90,9):
        refresh()
        drain(i)
    assert dsp.mem[BOX]==1
    dsp.block([0]*4)
    assert dsp.mem[D+64]==active and dsp.mem[BOX+45]==invoke(c,s['radio_revision']-BASE)
    refresh()
    assert c.mem_read(0xe8201114,4)==words(0)

start(allocated=False)
send(0)
assert not nv.calls
start()
refresh()
refresh() # pending traffic must block a second burst
drain(0)
dispatch_panel(c)
for x,y in [(430,20),(9999,9999)]:
    c.mem_write(0x203e1f23,struct.pack('>BHH',0,x,y))
    run(0x10372c,0x10373c)
c.mem_write(SCREEN_CONTEXT+10,b'\0\0')
send(1) # restart interrupted revision
for _ in range(32):refresh()
assert any(w for w,_,_ in nv.calls)
start(nv.memory)
send(1)
assert not any(w for w,_,_ in nv.calls)
print('Restore hook, idle sender, mid-frame restart, unbound protection, deferred commit and cold DSP restore passed')

# Exercise the packaged callback against a persistent file API model.
class Card:
    def __init__(self):
        self.names={f'C:\\IC-705\\TXEQ{k}.BIN'.encode():bytearray([255])*108 for k in 'AB'}
        self.files={}
        self.budget=None
    def attach(self,c):
        def file_api(c,pc,size,user):
            a,b,n,out=[c.reg_read(UC_ARM_REG_R0+i) for i in range(4)]
            result=0
            if pc==0x202401e0:
                name=bytes(c.mem_read(a,32)).split(bytes(1))[0]
                assert name in self.names and b in (0,1,0x201)
                if name not in self.files:
                    if b!=0x201:
                        c.reg_write(UC_ARM_REG_R0,7)
                        c.reg_write(UC_ARM_REG_PC,c.reg_read(UC_ARM_REG_LR))
                        return
                    self.files[name]=bytearray()
                self.file=self.files[name]
                c.mem_write(n,words(10))
            elif pc==0x2024027c:
                assert a==10 and n in (0,2)
                if n==2:b+=len(self.file)
                self.pos=b
                c.mem_write(out,words(b))
            elif pc in (0x20240218,0x20240230):
                assert a==10 and self.pos+n<=108
                if pc==0x20240218:c.mem_write(b,bytes(self.file[self.pos:self.pos+n]))
                else:
                    if self.budget is not None:
                        n=min(self.budget,n)
                        self.budget-=n
                    self.file[self.pos:self.pos+n]=c.mem_read(b,n)
                c.mem_write(out,words(n))
            c.reg_write(UC_ARM_REG_R0,result)
            c.reg_write(UC_ARM_REG_PC,c.reg_read(UC_ARM_REG_LR))
        for pc in (0x202401e0,0x2024027c,0x20240218,0x20240230,0x202401fc):
            c.hook_add(UC_HOOK_CODE,file_api,begin=pc,end=pc)
card=Card()
start(allocated=False,sd=card)
refresh()
dispatch_panel(c)
def tap(x,y):
    for xx,yy in [(x,y),(9999,9999)]:
        c.mem_write(0x203e1f23,struct.pack('>BHH',0,xx,yy))
        run(0x10372c,0x10373c)
tap(430,20)
invoke(c,s['panel_close']-BASE)
assert invoke(c,s['eq_storage_active']-BASE)==1
dispatch_panel(c)
tap(245,20)
card.budget=30
invoke(c,s['panel_close']-BASE)
start(allocated=False,sd=card)
refresh()
assert invoke(c,s['enabled']-BASE)==1 and invoke(c,s['band_count']-BASE)==5
card.budget=None
dispatch_panel(c)
tap(245,20)
invoke(c,s['panel_close']-BASE)
start(allocated=False,sd=card)
refresh()
assert invoke(c,s['band_count']-BASE)==10 and invoke(c,s['enabled']-BASE)==1
assert not nv.calls
print('Packaged EQ callbacks restored five and ten bands and recovered the older SD record after a short write')

kept=list(card.files)[1]
original=bytes(card.files[kept])
del card.files[list(card.files)[0]]
start(allocated=False,sd=card)
refresh()
assert len(card.files)==2 and bytes(card.files[kept])==original and invoke(c,s["band_count"]-BASE)==10

"""Exercise the panel with stock ARM routines and a simulated graphics device."""
from native_settings_lab import *
from PIL import Image,ImageDraw
from tempfile import TemporaryDirectory

image,extended=load_application()
out=ROOT/'build/native-txeq-lab'
out.mkdir(exist_ok=True)

class Panel:
    def __init__(self,path,boot=None,slots=False):
        if boot:
            c,self.symbols,root=boot()
            self.cpu=c
        else:
            c=self.cpu=machine(image)
            self.symbols,root=install_overlay(c,image)
        self.path=path
        self.buf=0x2037f000
        self.good=None
        self.slots=slots
        self.active_slot=0
        self.sequence=0
        if slots:
            from settings_device import SettingsDevice
            self.storage=SettingsDevice(self)
            self.slot_paths=[path.with_name(path.name+suffix) for suffix in ('.a','.b')]
            self.snapshots=[file.read_bytes() if file.exists() else None for file in self.slot_paths]
            for j,data in enumerate(self.snapshots):
                if data and len(data)==108:self.storage.seed(j,data)
            self.writable=self.call('eq_storage_start',*self.storage.offsets)
            self.active_slot=self.call('eq_storage_active')
            if self.active_slot:
                self.sequence=int.from_bytes(self.snapshots[self.active_slot-1][:4],'little')
        for source in (() if self.active_slot else (path,path.with_suffix('.backup'))):
            if not source.exists():continue
            data=source.read_bytes()
            if len(data) in (40,70,100):
                c.mem_write(self.buf,data)
                if self.call('radio_restore',self.buf,len(data)):
                    self.good=data
                    break
        assert build_menu(c,0)==root
        self.open()
        self.frame=Image.new('RGB',(480,272))
        self.draw=ImageDraw.Draw(self.frame)
        for pc in (0x20262faa,0x2026350a,0x20263946):
            c.hook_add(UC_HOOK_CODE,self.graphics,begin=pc,end=pc)
    def graphics(self,c,pc,size,data):
        x,y,w,h=[c.reg_read(UC_ARM_REG_R0+i) for i in range(4)]
        if pc==0x20262faa:c.reg_write(UC_ARM_REG_R0,1)
        elif pc==0x2026350a:
            assert x==0x1121 and y==4
            self.color=tuple(round(v*255) for v in struct.unpack('<4f',c.mem_read(w,16)))
        else:
            assert x+w<=480 and y+h<=272 and self.color[3]==255
            self.draw.rectangle((x,272-y-h,x+w-1,271-y),fill=self.color[:3])
        c.reg_write(UC_ARM_REG_PC,c.reg_read(UC_ARM_REG_LR))
    def call(self,name,*args):
        return invoke(self.cpu,self.symbols[name]-BASE,*(a&0xffffffff for a in args))
    def open(self):
        dispatch_panel(self.cpu)
    def save(self):
        if self.slots:
            import os
            import tempfile
            if not self.writable:raise IOError('Unrecognized EQ storage. Writes disabled.')
            if self.snapshots!=[f.read_bytes() if f.exists() else None for f in self.slot_paths]:
                raise IOError('EQ settings changed in another session')
            if not self.call('eq_storage_flush'):raise IOError('ARM EQ commit failed')
            active=self.call('eq_storage_active')
            if not active:return
            target=active-1
            record=self.storage.read(self.storage.offsets[target],108)
            if self.snapshots[target]==record:return
            path=self.slot_paths[target]
            with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
                tmp=Path(f.name)
                try:
                    f.write(record)
                    f.flush()
                    os.fsync(f.fileno())
                    f.close()
                    if tmp.read_bytes()!=record:raise IOError('EQ slot verification failed')
                    tmp.replace(path)
                finally:
                    f.close()
                    tmp.unlink(missing_ok=True)
            self.snapshots[target]=record
            self.sequence=int.from_bytes(record[:4],'little')
            self.active_slot=active
            return
        assert self.call('save_profiles',self.buf,100)==100
        tmp=self.path.with_suffix('.pending')
        import os
        data=bytes(self.cpu.mem_read(self.buf,100))
        def store(record,target):
            with tmp.open('wb') as f:
                f.write(record)
                f.flush()
                os.fsync(f.fileno())
            tmp.replace(target)
        if self.good is not None:store(self.good,self.path.with_suffix('.backup'))
        store(data,self.path)
        self.good=data
    def back(self):
        self.call('panel_close')
        return build_menu(self.cpu,0)
    def block(self,samples):
        ptr=self.buf+128
        self.cpu.mem_write(ptr,struct.pack('<4f',*samples))
        self.call('process_ssb4',ptr)
        return struct.unpack('<4f',self.cpu.mem_read(ptr,16))
    def input(self,phase,x=0,y=0):
        before=self.call('radio_revision')
        result=self.call('panel_input',phase,x,y)
        if self.call('radio_revision')!=before:self.save()
        return result
    def tap(self,x,y):
        assert self.input(0,x,y)
        self.input(2)
    def turn(self,n):
        if not 0<abs(n)<=6000:return
        before=self.call('radio_revision')
        while n:
            steps=min(abs(n),255)
            self.cpu.mem_write(0x203801a1,bytes([steps]))
            self.cpu.mem_write(0x203801a7,bytes([128 if n>0 else 0]))
            if not self.call('panel_dial'):break
            n+=-steps if n>0 else steps
        if self.call('radio_revision')!=before:self.save()
    def values(self):
        return struct.unpack('<16H',self.cpu.mem_read(self.symbols['radio_values'],32))

if __name__=='__main__':
    with TemporaryDirectory() as folder:
        path=Path(folder)/'eq.bin'
        p=Panel(path)
        defaults=p.values()
        assert not p.input(0,480,100)
        p.tap(430,20)
        for i in range(5):
            p.tap(48+i*96,180)
            p.turn([2,-2,-3,3,1][i])
            p.tap(180,20)
            p.turn(i+1)
            p.tap(350,240)
            p.turn([ -2,4,1,6,11][i])
        expected=(1,71,7,8,162,3,14,323,2,11,2404,8,16,5005,6,21)
        assert p.values()==expected,p.values()
        p.call('panel_draw')
        assert p.frame.getpixel((0,100))==(7,16,29)
        assert sum(px==(97,227,255) for px in p.frame.crop((32,45,466,151)).get_flattened_data())>300
        p.frame.save(out/'panel.png')
        p.call('panel_close')
        p.turn(1)
        assert not p.input(0,430,20)
        p=Panel(path)
        assert p.values()==expected
        p.call('panel_draw')
        p.input(0,180,20)
        p.input(1,190,20)
        p.input(2)
        assert p.values()[1]==171
        previous=p.values()
        p.tap(320,20)
        assert Panel(path).values()==(1,)+defaults[1:]
        path.write_bytes(path.read_bytes()[:20])
        assert Panel(path).values()==previous
        path.with_suffix('.backup').write_bytes(b'bad')
        assert Panel(path).values()==defaults
        print('ARM hit testing, dial, native fill, restart, reset and truncated record passed')


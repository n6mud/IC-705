"""Desktop SSB TX selection and 48 kHz IF model."""
from pathlib import Path
import json,struct

LOW=tuple(range(50,201,10))
HIGH=tuple(range(2500,6001,500))
BANK=Path(__file__).resolve().parents[1]/'build/native-txeq-lab/tx6.f32'
DEFAULTS={'Narrow':(200,2500),'Mid':(100,3000),'Wide':(50,6000)}
ORDER=('Wide','Mid','Narrow')

class Bandwidth:
    def __init__(self,path):
        self.path=path
        self.active='Wide'
        self.edges=DEFAULTS.copy()
        self.bank=BANK.read_bytes()
        if len(self.bank)!=132*len(LOW)*len(HIGH):
            raise ValueError('Rebuild the TX bank with python build_tx6.py')
        if path.exists():
            obj=json.loads(path.read_text())
            for name in ORDER:
                self.set(name,*obj[name])
            self.active=obj['active']
            if self.active not in ORDER:raise ValueError('Invalid TX preset')

    def attach(self,panel):
        from native_settings_lab import BASE,SIM_ROWS
        self.cpu=panel.cpu
        cpu=panel.cpu
        addr=0x2037f800
        for i,choices in enumerate([LOW,HIGH]):
            cpu.mem_write(addr+i*128,b''.join(f'{v:4}'.encode()+bytes(1) for v in choices))
            cpu.mem_write(BASE+0x148164+i*4,struct.pack('<I',addr+i*128))
        for p,name in enumerate(ORDER):
            row=SIM_ROWS+(24+2*p)*60
            for i,n in enumerate([15,7]):
                cpu.mem_write(row+60*i+16,struct.pack('<I',n))
            self.set(name,*self.edges[name])

    def caption(self,name):
        from native_settings_lab import SIM_ROWS,invoke
        addr=0x2037f900
        invoke(self.cpu,0x147e94,addr,SIM_ROWS+(24+2*ORDER.index(name))*60)
        return bytes(self.cpu.mem_read(addr,11)).decode()

    def set(self,name,lo,hi):
        if name not in ORDER or lo not in LOW or hi not in HIGH:
            raise ValueError('Invalid SSB transmit cutoffs')
        self.edges[name]=(lo,hi)
        if hasattr(self,'cpu'):
            self.cpu.mem_write(0x203eaa73+2*ORDER.index(name),bytes([LOW.index(lo),HIGH.index(hi)]))

    def save(self):
        tmp=self.path.with_suffix('.pending')
        tmp.write_text(json.dumps(dict(self.edges,active=self.active)))
        tmp.replace(self.path)

    def index(self):
        lo,hi=self.edges[self.active]
        return LOW.index(lo)*len(HIGH)+HIGH.index(hi)

    def filter_if(self,signal):
        import numpy as np
        from scipy.signal import sosfilt
        values=struct.unpack_from('<33f',self.bank,132*self.index())
        a,b,c,d=np.array(values[:-1]).reshape(8,4).T
        sos=np.column_stack((np.ones(8),d,c,np.ones(8),-b,-a))
        sos[0,:3]*=values[-1]
        return sosfilt(sos,signal)

"""Native IC-705 settings routines over an isolated Unicorn storage device."""
from native_settings_lab import (BASE,invoke,UC_HOOK_CODE,UC_ARM_REG_R0,
    UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_PC,UC_ARM_REG_LR)

class SettingsDevice:
    # Synthetic offsets in a private test device. Never radio allocations.
    offsets=(0x1000,0x1080)
    def __init__(self,panel):
        self.c=panel.cpu
        self.buf=panel.buf+0x400
        self.memory=bytearray([255])*0x40000
        self.calls=[]
        self.budget=None
        for off in (0x56b18,0x56bc4):
            self.c.hook_add(UC_HOOK_CODE,self.transfer,begin=BASE+off,end=BASE+off)
    def transfer(self,c,pc,size,data):
        addr,ptr,n=[c.reg_read(reg) for reg in (UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2)]
        if not (0<n<=64-addr%64 and addr+n<=len(self.memory)):
            raise ValueError('Invalid storage transaction')
        write=pc==BASE+0x56b18
        self.calls.append((write,addr,n))
        if write:
            if self.budget is not None:
                n=min(n,self.budget)
                self.budget-=n
            self.memory[addr:addr+n]=c.mem_read(ptr,n)
        else:
            c.mem_write(ptr,bytes(self.memory[addr:addr+n]))
        c.reg_write(UC_ARM_REG_R0,0)
        c.reg_write(UC_ARM_REG_PC,c.reg_read(UC_ARM_REG_LR))
    def read(self,offset,n):
        if not (0<n<=512 and 0<=offset<=len(self.memory)-n):raise ValueError('Invalid read')
        invoke(self.c,0x59698,offset,self.buf,n)
        return bytes(self.c.mem_read(self.buf,n))
    def write(self,offset,data):
        if not (0<len(data)<=512 and 0<=offset<=len(self.memory)-len(data)):raise ValueError('Invalid write')
        self.c.mem_write(self.buf,data)
        invoke(self.c,0x59464,offset,self.buf,len(data))
        if self.read(offset,len(data))!=data:raise IOError('Storage readback failed')
    def seed(self,index,data):
        # Restore a prior host snapshot in physical byte order.
        start=self.offsets[index]
        for i,v in enumerate(data):
            k=start+i
            self.memory[(k&63)+((k>>7)<<6)+((k&64)<<11)]=v
    def commit(self,index,record):
        if len(record)!=108:raise ValueError('Wrong EQ record length')
        start=self.offsets[index]
        self.write(start+107,b'\0')
        self.write(start,record[:107])
        self.write(start+107,record[107:])
        if self.read(start,108)!=record:raise IOError('Incomplete EQ commit')

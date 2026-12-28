"""Read-only native Settings menu proof. Never produces an update image."""
from pathlib import Path
import json, struct
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm_const import *
from elftools.elf.elffile import ELFFile
import math, hashlib, binascii
ROOT=Path(__file__).resolve().parents[1]
BASE=0x20005000
TREE=0x2fd054
SCREENS=0x2e66d0
ROWS=0x2e99f0
FIRST_SCREEN=0x16
MENU_CONTEXT=0x203807ec
SCREEN_CONTEXT=0x203e84bf
LIST_CONTEXT=0x203804c8
VISIBLE=0x203dad1c

def menu(image,index):
    count,ptr,flags=struct.unpack_from('<III',image,TREE+12*index)
    assert count<=150
    entries=[struct.unpack_from('<BH',image,ptr-BASE+3*i) for i in range(count)]
    return entries,flags

def caption(image,index):
    ptr=struct.unpack_from('<I',image,SCREENS+index*24+8)[0]
    return image[ptr-BASE:].split(b'\0',1)[0].decode('ascii')

def machine(image):
    cpu=Uc(UC_ARCH_ARM,UC_MODE_ARM)
    cpu.mem_map(0x20000000,0x600000)
    cpu.mem_write(BASE,image)
    return cpu

def invoke(cpu,offset,*args):
    cpu.reg_write(UC_ARM_REG_SP,0x20580000)
    cpu.reg_write(UC_ARM_REG_LR,0x205f0000)
    for i,arg in enumerate(args):cpu.reg_write(UC_ARM_REG_R0+i,arg)
    cpu.emu_start(BASE+offset,0x205f0000,count=5000000)
    assert cpu.reg_read(UC_ARM_REG_PC)==0x205f0000,hex(cpu.reg_read(UC_ARM_REG_PC))
    return cpu.reg_read(UC_ARM_REG_R0)

def build_menu(cpu,index):
    cpu.mem_write(MENU_CONTEXT+4,struct.pack('<H',index))
    cpu.mem_write(SCREEN_CONTEXT+10,struct.pack('<H',index+FIRST_SCREEN))
    invoke(cpu,0x9c758,0)
    count=struct.unpack('<H',cpu.mem_read(LIST_CONTEXT+0x16,2))[0]
    assert count<=150
    return [struct.unpack('<BH',cpu.mem_read(VISIBLE+3*i,3)) for i in range(count)]

# Every address below belongs to an extra emulator mapping. None is claimed
# to be free radio RAM. The original image is not written back to disk.
SIM_TREE=0x2036a200
SIM_SCREENS=0x2036b300
SIM_ROWS=0x2036d400
SIM_DATA=0x20379600
STOCK_SCREENS=339
NO_SCREEN=0x169
NEW_SCREEN=NO_SCREEN+1-FIRST_SCREEN
ROUTES=0x2ff978
SIM_ROUTES=0x20376c00
NEW_ROW=606

def install_overlay(cpu,image,initialize=True):
    assert BASE+len(image)<=SIM_TREE

    cpu.reg_write(UC_ARM_REG_C1_C0_2,0xf00000)
    cpu.reg_write(UC_ARM_REG_FPEXC,0x40000000)
    with (ROOT/'txeq/native-settings.test.elf').open('rb') as file:
        elf=ELFFile(file)
        for seg in elf.iter_segments():
            if seg.header.p_type=='PT_LOAD' and seg.header.p_vaddr>=0x20379e00:cpu.mem_write(seg.header.p_vaddr,seg.data())
        symbols={v.name:v.entry.st_value for v in elf.get_section_by_name('.symtab').iter_symbols()}
    # Emulator-only extension of the primary touch map. The next table
    # starts 52 entries later. Keep every original map byte intact.
    def branch(src,dst,link=False):
        delta=dst-src-8
        assert delta%4==0 and -(1<<25)<=delta<(1<<25)
        return struct.pack('<I',(0xeb000000 if link else 0xea000000)|((delta>>2)&0xffffff))
    # The stock transition substitutes screen zero for all IDs above 360.
    # Accept the eleven appended routes while preserving sentinel 361.
    guard=BASE+0xeb344
    resume=BASE+0xeb350
    stub=0x20379530
    assert image[0xeb344:0xeb350]==bytes.fromhex('5a0f55e30000009a0050a0e3')
    cpu.mem_write(guard,branch(guard,stub))
    keep=struct.unpack('<I',branch(stub+4,resume))[0]&0xffffff
    cpu.mem_write(stub,struct.pack('<6I',0xe3550f5a,0x9a000000|keep,
        0xe2450f5a,0xe2400002,0xe350000a,0x83a05000)+branch(stub+24,resume))
    maps=0x20379300
    assert image[0x103404:0x103408]==struct.pack('<I',BASE+0x30510c)
    assert image[0x102e9c:0x102ea0]==bytes.fromhex('c4fdffeb')
    cpu.mem_write(maps,image[0x30510c:0x3052ac]+struct.pack('<II',symbols['panel_areas'],1))
    cpu.mem_write(BASE+0x103404,struct.pack('<I',maps))
    cpu.mem_write(BASE+0x102e9c,branch(BASE+0x102e9c,symbols['panel_touch_map'],True))
    # Pair the original push with the pop at 0x3fcac. The panel never
    # uses the stock screen 0x11e branch that requires r5 and r6.
    assert image[0x3fb44:0x3fb48]==bytes.fromhex('f8402de9')
    cpu.mem_write(0x20379500,image[0x3fb44:0x3fb48]+branch(0x20379504,BASE+0x3fbc8))
    # The dial trampoline replays the displaced register save.
    cpu.mem_write(0x20379510,image[0x3fd58:0x3fd60]+branch(0x20379518,BASE+0x3fd60))
    cpu.mem_write(0x20379520,struct.pack('<II',0xe51ff004,BASE+0x25e4a9))
    for off,expected,name,link in [
        (0x63ce8,'5e8109fa','eq_restore_copy',True),
        (0x103738,'cdffffeb','panel_read_touch',True),
        (0x3fd58,'10402de9','panel_dispatch_dial',False),
        (0x1385ec,'ad9704fa','panel_present',True)]:
        if image[off:off+4]!=bytes.fromhex(expected):raise ValueError(name)
        cpu.mem_write(BASE+off,branch(BASE+off,symbols[name],link))
    # Preserve every original byte in the referenced table ranges.
    cpu.mem_write(SIM_TREE,image[TREE:TREE+STOCK_SCREENS*12])
    cpu.mem_write(SIM_SCREENS,image[SCREENS:SCREENS+STOCK_SCREENS*24])
    cpu.mem_write(SIM_ROWS,image[ROWS:ROWS+NEW_ROW*60])
    cpu.mem_write(SIM_ROUTES,image[ROUTES:ROUTES+STOCK_SCREENS*28])
    for old,new in [(BASE+ROUTES,SIM_ROUTES),(BASE+TREE,SIM_TREE),(BASE+SCREENS,SIM_SCREENS),(BASE+ROWS,SIM_ROWS)]:
        matches=[i for i in range(0,len(image)-3,4) if struct.unpack_from('<I',image,i)[0]==old]
        assert matches
        for i in matches:cpu.mem_write(BASE+i,struct.pack('<I',new))
    cursor=SIM_DATA
    def allocate(data):
        nonlocal cursor
        ptr=cursor;cpu.mem_write(ptr,data);cursor=(ptr+len(data)+3)&~3;return ptr
    def entries(items):return allocate(b''.join(struct.pack('<BH',*x) for x in items))
    stock,_=menu(image,0)
    root=stock+[(1,NEW_SCREEN+FIRST_SCREEN)]
    cpu.mem_write(SIM_TREE,struct.pack('<III',len(root),entries(root),1))
    names=['TX EQ']+[f'Band {i+1}' for i in range(10)]
    for i,name in enumerate(names):
        idx=NEW_SCREEN+i
        route=bytearray(image[ROUTES+11*28:ROUTES+12*28])
        struct.pack_into('<H',route,6,idx)
        cpu.mem_write(SIM_ROUTES+28*idx,bytes(route))
        label=allocate(name.encode()+b'\0')
        # Same generic list preparation callback and flags as the stock SSB menu.
        fn,flags=struct.unpack_from('<II',image,SCREENS+11*24)
        cpu.mem_write(SIM_SCREENS+idx*24,struct.pack('<6I',fn,flags,label,label,label,label))
        if i==0:cpu.mem_write(SIM_SCREENS+idx*24,struct.pack('<I',symbols['panel_prepare']))
        children=([(2,NEW_ROW)]+[(1,FIRST_SCREEN+NEW_SCREEN+j+1) for j in range(10)] if i==0
                  else [(2,NEW_ROW+1+(i-1)*3+j) for j in range(3)])
        cpu.mem_write(SIM_TREE+idx*12,struct.pack('<III',len(children),entries(children),1))
    defaults=[0,70,5,10,160,5,10,320,5,10,2400,5,10,5000,5,10,100,5,10,500,5,10,800,5,10,1250,5,10,3200,5,10]
    for i,value in enumerate(defaults):
        kind=(i-1)%3
        template=53 if i==0 else 22 if kind==1 else 219
        row=list(struct.unpack_from('<15I',image,ROWS+template*60))
        row[0]=symbols['radio_values']+i*2
        row[2]=value
        row[3],row[4]=((0,1) if i==0 else (40,6000) if kind==0 else (0,10) if kind==1 else (0,100))
        row[5]=symbols['radio_changed']
        label=allocate(('EQ Enabled' if i==0 else ['Frequency (Hz)','Gain (dB)','Q (tenths)'][kind]).encode()+b'\0')
        for k in [9,10,12,13]:row[k]=label
        cpu.mem_write(SIM_ROWS+(NEW_ROW+i)*60,struct.pack('<15I',*row))
        if i and kind==1:
            # Ten-band gain uses unsigned half steps with zero dB at 26.
            # Its row is used for editing only. The panel draws signed dB.
            row[2],row[4]=26,38
            cpu.mem_write(SIM_ROWS+(NEW_ROW+31+(i-2)//3)*60,struct.pack('<15I',*row))
    assert cursor<=0x20379e00
    if initialize:assert invoke(cpu,symbols['radio_init']-BASE)==1
    return symbols,root

def load_application():
    for folder,digest,extended in [
        ('w14-eq-lab','92ee818a4113cc582c983620e41b1a9e1f250c766bbba64dbcb925d5cabd8500',True),
        ('w13-shared-tx-lab','a7483d74a106d303203eacbb6bac6ff7e0ef889008af14a0d293b61b55e57ce4',False)]:
        path=ROOT/'build'/folder/'verified/main.application.bin'
        if path.exists():
            image=path.read_bytes()
            if hashlib.sha256(image).hexdigest()!=digest:raise ValueError(f'Unexpected firmware layout in {path}')
            return image,extended
    raise FileNotFoundError('Build W1.3 or W1.4 lab first')

def main():
    image,extended=load_application()
    cpu=machine(image)
    report={'scope':'Emulator only; no radio allocation, flash persistence, display driver or DSP transfer', 'stockMenus':[]}
    for index in [0,1,10,11]:
        expected,flags=menu(image,index)
        actual=build_menu(cpu,index)
        assert actual==expected,(index,actual,expected)
        report['stockMenus'].append(dict(id=hex(index+FIRST_SCREEN),caption=caption(image,index),entries=actual))
    symbols,root=install_overlay(cpu,image)
    assert build_menu(cpu,0)==root
    assert build_menu(cpu,NEW_SCREEN)==[(2,NEW_ROW)]+[(1,FIRST_SCREEN+NEW_SCREEN+j+1) for j in range(10)]
    invoke(cpu,0xa8150)
    for band in range(5):
        assert build_menu(cpu,NEW_SCREEN+band+1)==[(2,NEW_ROW+1+band*3+j) for j in range(3)]
        invoke(cpu,0xa8150)
    # Original stock submenu survives the extension.
    assert build_menu(cpu,11)==menu(image,11)[0]
    def call(name,*args):return invoke(cpu,symbols[name]-BASE,*args)
    def change(index,value):
        current=struct.unpack('<H',cpu.mem_read(symbols['radio_values']+2*index,2))[0]
        cpu.mem_write(LIST_CONTEXT+12,struct.pack('<H',NEW_ROW+index))
        cpu.mem_write(LIST_CONTEXT+16,bytes(2))
        before=call('radio_revision')
        # Actual native numeric edit -> clamped write -> change callback.
        changed=invoke(cpu,0x9ee90,int(value>current),abs(value-current))
        assert changed==int(value!=current)
        assert call('radio_revision')==before+int(value!=current)
    change(0,1)
    for band in range(5):
        k=1+band*3
        change(k,450+band*800);change(k+1,band+3);change(k+2,band*17+1)
        assert call('frequency',band)==450+band*800
        assert call('gain',band)==(band-2)&0xffffffff
        assert call('quality',band)==band*17+1
        build_menu(cpu,NEW_SCREEN+band+1);invoke(cpu,0xa8150)
        view=0x204bab5c+0x170
        assert struct.unpack('<H',cpu.mem_read(view,2))[0]==450+band*800
        assert cpu.mem_read(view+128,1)[0]==band+3
        assert struct.unpack('<H',cpu.mem_read(view+256,2))[0]==band*17+1
    assert call('enabled')==1
    # Exercise native numeric saturation at each field's limits.
    for index,lo,hi in [(0,0,1),(1,40,6000),(2,0,10),(3,0,100)]:
        cpu.mem_write(LIST_CONTEXT+12,struct.pack('<H',NEW_ROW+index))
        cpu.mem_write(LIST_CONTEXT+16,bytes(2))
        invoke(cpu,0x9ee90,1,6000)
        assert struct.unpack('<H',cpu.mem_read(symbols['radio_values']+2*index,2))[0]==hi
        invoke(cpu,0x9ee90,0,6000)
        assert struct.unpack('<H',cpu.mem_read(symbols['radio_values']+2*index,2))[0]==lo
    change(0,1);change(1,450);change(2,3);change(3,1)
    state_before=bytes(cpu.mem_read(symbols['radio_values'],32))
    def fragment(start,end):
        cpu.emu_start(BASE+start,BASE+end,count=1000)
        assert cpu.reg_read(UC_ARM_REG_PC)==BASE+end
    lows,highs=(16,8) if extended else (4,6)
    for preset in range(3):
        for low in range(lows):
            for high in range(highs):
                settings=0x203eaa49
                cpu.reg_write(UC_ARM_REG_R5,settings)
                cpu.reg_write(UC_ARM_REG_R4,0x203e1e54)
                cpu.mem_write(settings+0x6d9,b'\0')
                cpu.mem_write(settings+0x6f0,bytes([preset]))
                cpu.mem_write(settings+0x2a+2*preset,bytes([low,high]))
                fragment(0xceed8,0xceefc)
                cpu.reg_write(UC_ARM_REG_R4,0x204987c0)
                cpu.reg_write(UC_ARM_REG_R6,0x203e1e54)
                fragment(0x114e14,0x114e1c)
                fragment(0x114e60,0x114e84)
                packet=struct.unpack('<I',cpu.mem_read(0x204987d8,4))[0]
                if extended:assert packet&0x80cf==low|((high&3)<<6)|((high>>2)<<15)
                else:assert packet&0xcf==low*4+(high&3)+((high&4)<<4)
                assert bytes(cpu.mem_read(symbols['radio_values'],32))==state_before
    saved=0x2037f000
    assert call('radio_save',saved)==70
    record=bytes(cpu.mem_read(saved,70))
    assert struct.unpack('<H',record[68:])[0]==binascii.crc_hqx(record[:68],0xffff)
    expected=bytes(cpu.mem_read(symbols['radio_values'],32))
    change(0,0);change(1,70)
    assert call('radio_restore',saved,70)==1
    assert bytes(cpu.mem_read(symbols['radio_values'],32))==expected
    corrupt=bytearray(cpu.mem_read(saved,70));corrupt[8]^=1;cpu.mem_write(saved,bytes(corrupt))
    before=call('radio_revision')
    assert call('radio_restore',saved,70)==0
    assert bytes(cpu.mem_read(symbols['radio_values'],32))==expected and call('radio_revision')==before
    # A valid checksum does not make an out-of-range setting acceptable.
    invalid=bytearray(record);struct.pack_into('<H',invalid,8,6001)
    struct.pack_into('<H',invalid,68,binascii.crc_hqx(invalid[:68],0xffff))
    cpu.mem_write(saved,bytes(invalid))
    assert call('radio_restore',saved,70)==0 and call('radio_restore',saved,39)==0
    assert bytes(cpu.mem_read(symbols['radio_values'],32))==expected
    report['sourceSha256']=hashlib.sha256(image).hexdigest()
    report['checks']=['Native root TX EQ entry','Ten native band submenus','Stock SSB menu preserved',
                      'Native numeric edit, write and callback dispatch to compiled ARM EQ','Native list-view preparation reads frequency/gain/Q','Shared enable/frequency/gain/Q state',
                      'Native numeric limit saturation','72 native bandwidth/preset changes preserve EQ state','70-byte settings serialization and corruption/range rejection']
    report['notVerified']=['Physical touch/knob event delivery','Native rendering and graph screen','Radio memory allocation',
                           'Radio boot restore and power-loss persistence','CPU-to-DSP synchronized transfer','Hardware execution']
    out=ROOT/'build/native-txeq-lab';out.mkdir(exist_ok=True)
    (out/'results.json').write_text(json.dumps(report,indent=2))
    print('Stock Settings and extended TX EQ menus passed in native ARM menu builder.')
    print('Native numeric edits, limits, view data and callbacks passed for all 16 settings.')
    print(f'{3*lows*highs} native bandwidth/preset changes preserve the shared EQ settings.')
    print('Settings serialization, restore and corrupt-record rejection passed.')
    print('Emulator-only overlay. No installable firmware was created.')





def selected_screen(cpu,index):
    count=struct.unpack('<H',cpu.mem_read(LIST_CONTEXT+0x16,2))[0]
    if not 0<=index<count:raise IndexError(index)
    cpu.mem_write(LIST_CONTEXT+16,struct.pack('<H',index))
    return invoke(cpu,0xa0778)

def dispatch_panel(cpu):
    root=build_menu(cpu,0)
    index=root.index((1,FIRST_SCREEN+NEW_SCREEN))
    target=selected_screen(cpu,index)
    assert target!=NO_SCREEN and target==FIRST_SCREEN+NEW_SCREEN,hex(target)
    route=invoke(cpu,0xeb070,target)
    assert route==SIM_ROUTES+NEW_SCREEN*28
    menu_index=struct.unpack('<H',cpu.mem_read(route+6,2))[0]
    assert menu_index==NEW_SCREEN
    cpu.mem_write(MENU_CONTEXT+4,struct.pack('<H',menu_index))
    cpu.mem_write(SCREEN_CONTEXT+10,struct.pack('<H',target))
    callback=struct.unpack('<I',cpu.mem_read(route+8,4))[0]
    assert callback==BASE+0xe7d38
    invoke(cpu,callback-BASE)
    # Execute stock screen-context lookup and indirect preparation call.
    # Include the native view state update through the register restore.
    cpu.reg_write(UC_ARM_REG_R4,0x204bcb5c)
    cpu.reg_write(UC_ARM_REG_SP,0x20580000)
    cpu.reg_write(UC_ARM_REG_R8,0x204bab5c)
    cpu.reg_write(UC_ARM_REG_R6,0)
    cpu.reg_write(UC_ARM_REG_R10,1)
    cpu.emu_start(BASE+0x90ef8,BASE+0x91454,count=500000)
    assert cpu.reg_read(UC_ARM_REG_PC)==BASE+0x91454

if __name__=='__main__':main()

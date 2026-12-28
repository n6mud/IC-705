"""Move the custom screen from the Settings root to FUNCTION 2/2, cell 4."""
from w14_virtual import *
DRAW=0x31ba60
TAP=0x31bb00
TARGET=FIRST_SCREEN+NEW_SCREEN
LABEL=BASE+0x37462c

def jump(pc,to,op=0xea):
    assert abs(to-pc)<0x2000000 and (to-pc)%4==0
    return (op<<24)|(((to-pc-8)//4)&0xffffff)

def patch(image):
    app=bytearray(image)
    def change(off,old,new):
        assert struct.unpack_from('<I',app,off)[0]==old,hex(off)
        struct.pack_into('<I',app,off,new)
    def emit(addr,ops):
        blob=struct.pack('<%dI'%len(ops),*ops)
        assert not any(app[addr:addr+len(blob)])
        app[addr:addr+len(blob)]=blob
    assert app[LABEL-BASE:LABEL-BASE+6]==b'TX EQ\0'
    assert TARGET==362 and app[0x374627:0x37462a]==bytes([1,106,1])
    # Only the first of the seven unused page-two cells gets an enabled
    # frame and a label. Preserve r4-r11 and the renderer's stack layout.
    change(0x13328c,0xe3a03e1b,jump(0x13328c,DRAW))
    ops=[]
    def branch(to,op=0xea):ops.append(jump(DRAW+4*len(ops),to,op))
    ops.extend([0xe3580000,0x13a03e1b]) # cmp r8,0; movne r3,0x1b0
    branch(0x133290,0x1a)
    ops.extend([0xe30001af,0xe58d0000,0xe30021ae,0xe30031ad,0xe1a01009,0xe3a00012])
    branch(0x13f3b8,0xeb)
    # Center 5 characters in the normal 90px-wide tile using stock font.
    ops.extend([0xe3a0002d,0xe1cd03b4,0xe1cd03b6,0xe28d0034,0xe58d000c,
                0xe3a00001,0xe58d0000,0xe58d0010,0xe3a00011,0xe58d0004,
                0xe3a0000f,0xe58d0008,0xe3a00000,0xe58d0014,
                0xe3a03005,0xe1a01009,0xe3a00012,0xe59f2004])
    branch(0x13d7b4,0xeb)
    branch(0x1332a4)
    ops.append(LABEL)
    assert DRAW+4*len(ops)<=TAP
    emit(DRAW,ops)
    # Keep native highlight #4 on page two; slots 5..10 remain blank.
    change(0x8d6f4,0xe2401004,0xe2401005)
    change(0x8d6f8,0xe3510006,0xe3510005)
    # FUNCTION action 0x27 receives a zero-based cell number.
    change(0x83498,0xea000005,jump(0x83498,TAP))
    emit(TAP,[0xe3500003,jump(TAP+4,0x834b4,0x1a),0xe92d4010,
              0xe3000000|TARGET,jump(TAP+16,0xec708,0xeb),0xe3a00004,0xe8bd8010])
    change(SIM_TREE-BASE,14,13)
    return bytes(app)

def test(app):
    c=machine(app)
    assert build_menu(c,0)==menu(app,0)[0] and len(build_menu(c,0))==13
    c.reg_write(UC_ARM_REG_C1_C0_2,0xf00000)
    c.reg_write(UC_ARM_REG_FPEXC,0x40000000)
    def run(start,end):
        c.emu_start(BASE+start,BASE+end,count=500000)
        assert c.reg_read(UC_ARM_REG_PC)==BASE+end
    # Intercept only the low-level paint calls at the native renderer boundary.
    calls=[]
    def paint(c,pc,size,data):
        args=[c.reg_read(UC_ARM_REG_R0+i) for i in range(4)]
        stack=struct.unpack('<6I',c.mem_read(c.reg_read(UC_ARM_REG_SP),24))
        if pc==BASE+0x13d7b4:
            assert bytes(c.mem_read(args[2],args[3]))==b'TX EQ'
            assert struct.unpack('<HH',c.mem_read(stack[3],4))==(45,45)
            assert stack[:3]==(1,17,15)
        calls.append((pc-BASE,args,stack[0]))
        c.reg_write(UC_ARM_REG_PC,c.reg_read(UC_ARM_REG_LR))
    for fn in [0x13e200,0x13f3b8,0x13d7b4,0x13f644]:
        c.hook_add(UC_HOOK_CODE,paint,begin=BASE+fn,end=BASE+fn)
    ctx=0x204bd240
    for pressed in [0,4]:
        calls.clear()
        c.reg_write(UC_ARM_REG_SP,0x20580000)
        c.reg_write(UC_ARM_REG_R4,ctx)
        c.mem_write(ctx+0x36,bytes([pressed]))
        run(0x13326c,0x1332d4)
        frames=[(args[1],args[2],args[3],last) for f,args,last in calls if f==0x13f3b8]
        assert frames==[(0x319,0x1ae,0x1ad,0x1af)]+[(j,0x1b1,0x1b0,0x1b2) for j in range(0x31a,0x320)]
        assert [a[1] for f,a,_ in calls if f==0x13d7b4]==[0x319]
        assert [a[1] for f,a,_ in calls if f==0x13f644]==([0x319] if pressed else [])
    for page in (0,1):
        for num in range(1,14):
            c.reg_write(UC_ARM_REG_R0,num)
            c.reg_write(UC_ARM_REG_R1,page)
            c.reg_write(UC_ARM_REG_R4,ctx)
            run(0x8d6ec,0x8d708)
            assert c.mem_read(ctx+0x36,1)[0]==(0 if page and 5<=num<=10 else num)
    ptr,n=struct.unpack_from('<II',app,0x3053a4)
    assert n==13
    # Native hit test, touch action table, then the function key dispatcher.
    for j in range(10):
        hit=invoke(c,0x10253c,52+j%5*94,75+99*(j//5),ptr,n)
        assert hit==0x1bd+j
        c.mem_write(0x204021b8,struct.pack('<H',hit))
        c.reg_write(UC_ARM_REG_R3,0x18)
        run(0x103a28,0x103a84)
        assert c.reg_read(UC_ARM_REG_R4)==39 and c.reg_read(UC_ARM_REG_R6)==j
    c.mem_write(SCREEN_CONTEXT+0x41,b'\1')
    for j in range(4,10):
        c.mem_write(0x2038042c,bytes([j]))
        assert invoke(c,0x782f0,39)==0
    c.mem_write(SCREEN_CONTEXT+0x41,b'\0')
    c.mem_write(0x2038042c,b'\3')
    run(0x83420,0x7ab18)
    c.mem_write(SCREEN_CONTEXT+0x41,b'\1')
    c.mem_write(SCREEN_CONTEXT+10,bytes(2))
    c.mem_write(0x203807dc+5,b'\6')
    assert invoke(c,0x782f0,39)==4
    assert c.mem_read(SCREEN_CONTEXT+10,2)==struct.pack('<H',TARGET)
    assert c.mem_read(MENU_CONTEXT+4,2)==struct.pack('<H',NEW_SCREEN)
    fn=struct.unpack_from('<I',app,SIM_SCREENS-BASE+24*NEW_SCREEN)[0]
    seen=[]
    c.hook_add(UC_HOOK_CODE,lambda *args:seen.append(1),begin=fn,end=fn)
    for reg,value in [(UC_ARM_REG_R4,0x204bcb5c),(UC_ARM_REG_SP,0x20580000),
                      (UC_ARM_REG_R8,0x204bab5c),(UC_ARM_REG_R6,0),(UC_ARM_REG_R10,1)]:
        c.reg_write(reg,value)
    run(0x90ef8,0x91454)
    assert seen==[1]
    print('FUNCTION page 2 label, highlight, hit tests, dispatch, EQ prepare and Settings root passed')

if __name__=='__main__':
    test(patch((ROOT/'build/ew124-trace/main.application.bin').read_bytes()))

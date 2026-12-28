"""Verify native list selection, screen lookup and preparation on W1.4."""
from test_native_panel import *
c=machine(image)
symbols,root=install_overlay(c,image)
assert build_menu(c,0)==root
assert root[:-1]==menu(image,0)[0]
for i,(kind,target) in enumerate(root):
    assert kind==1 and selected_screen(c,i)==target!=NO_SCREEN
    route=invoke(c,0xeb070,target)
    if i<len(root)-1:
        off=ROUTES+(target-FIRST_SCREEN)*28
        assert bytes(c.mem_read(route,28))==image[off:off+28]
assert root[-1]==(1,362)
for index in (-1,len(root)):
    try:selected_screen(c,index)
    except IndexError:pass
    else:raise AssertionError(index)
seen=[]
def record(cpu,pc,size,data):seen.append(pc)
for addr in [BASE+0xa0778,BASE+0xeb070,BASE+0xe7d38,BASE+0x913cc,symbols['panel_prepare']]:
    c.hook_add(UC_HOOK_CODE,record,begin=addr,end=addr)
c.ctl_flush_tb()
for _ in range(3):
    seen.clear()
    dispatch_panel(c)
    assert seen.index(BASE+0xa0778)<seen.index(BASE+0xe7d38)
    assert BASE+0xeb070 in seen and BASE+0xe7d38 in seen
    assert seen.count(symbols['panel_prepare'])==1
    assert seen[seen.index(BASE+0x913cc)+1]==symbols['panel_prepare']
    assert build_menu(c,NEW_SCREEN+1)[0]==(2,NEW_ROW+1)
    assert invoke(c,0xa0778)==NO_SCREEN
    invoke(c,symbols['panel_close']-BASE)
print('13 original Settings entries, TX EQ, non-screen sentinel, route callback and three reopen cycles passed')


with TemporaryDirectory() as folder:
    p=Panel(Path(folder)/'eq.bin')
    cpu=p.cpu
    edits=[]
    def editor(c,pc,size,data):
        edits.append(struct.unpack('<H',c.mem_read(LIST_CONTEXT+12,2))[0])
    cpu.hook_add(UC_HOOK_CODE,editor,begin=BASE+0x9ee90,end=BASE+0x9ee90)
    cpu.ctl_flush_tb()
    for n in (5,10):
        if n==10:p.tap(245,20)
        for i in range(n):
            for field,func,low,high in [(0,'frequency',40,6000),(1,'gain',-26 if n==10 else -5,12 if n==10 else 5),(2,'quality',0,100)]:
                p.tap((2*i+1)*240//n,180)
                if field==0:p.tap(165,20)
                if field==2:p.tap(350,240)
                row=NEW_ROW+(31+i if n==10 and field==1 else 1+3*i+field)
                original=p.call(func,i)
                if original>=2**31:original-=2**32
                ctx=bytes(cpu.mem_read(LIST_CONTEXT+12,6))
                for ticks,target in [(-6000,low),(6000,high),(original-high,original)]:
                    if ticks==0:continue
                    before=len(edits)
                    p.turn(ticks)
                    assert edits[before:] and set(edits[before:])=={row}
                    assert p.call(func,i)==target&0xffffffff,(n,i,func,target)
                    assert bytes(cpu.mem_read(LIST_CONTEXT+12,6))==ctx
    print('All 45 dial fields passed native editor bounds, restore and list-context checks')
    # Exercise the screen-aware primary hit map and the scaled dial tail.
    calls=[]
    for offset in (0x102e8c,0x10253c,0x3fbc8,0x3fc8c,0x91420,0x91438):
        cpu.hook_add(UC_HOOK_CODE,lambda c,pc,size,data:calls.append(pc-BASE),
                     begin=BASE+offset,end=BASE+offset)
    cpu.ctl_flush_tb()
    p.back()
    p.open()
    assert 0x91420 in calls and 0x91438 in calls
    assert p.call('panel_touch_map')==52
    for x,y in [(0,0),(479,271),(0,271),(479,0)]:
        assert invoke(cpu,0x102e8c,x,y)==1
        assert struct.unpack('<HH',cpu.mem_read(0x204021bc,4))==(x,y)
    calls.clear()
    p.input(0,120,180)
    assert calls==[0x102e8c,0x10253c]
    rev=p.call('radio_revision')
    p.turn(2)
    assert p.call('radio_revision')==rev
    p.input(2)
    p.tap(165,20)
    cpu.mem_write(0x203806f7,bytes(1))
    calls.clear()
    p.turn(300)
    assert calls==[0x3fbc8,0x3fc8c]*2
    assert cpu.mem_read(0x203806f7,1)[0]&64
    rev=p.call('radio_revision')
    for kind,screen in root[:-1]:
        cpu.mem_write(SCREEN_CONTEXT+10,struct.pack('<H',screen))
        assert p.call('panel_touch_map')==invoke(cpu,0x1025b4)!=52
        assert not p.input(0,430,20)
        p.turn(-4)
        assert p.call('radio_revision')==rev
    print('View update, four corners, held dial, split dial events, redraw request and all 13 stock touch maps passed')

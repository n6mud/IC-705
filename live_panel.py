"""Rebuild the EW126 live editor and rebind its existing ARM entry points."""
from function_tile import *
import subprocess,sys
work=ROOT/'build/ew126-panel'
elf=work/'live.elf'
def compile_panel(final_frame=False,modal=False,exit_main=False):
    work.mkdir(exist_ok=True,parents=True)
    def zig(*args):
        subprocess.run([sys.executable,'-m','ziglang',*args],cwd=work,check=True)
    src=ROOT/'txeq'
    objs=[]
    for name in ('panel_runtime','txeq','radio_settings','ssb_live'):
        objs.append(name+'.o')
        zig('cc','-target','arm-freestanding-eabihf','-mcpu=cortex_a9','-Os',
            '-DEQ_LIVE_PANEL',*(['-DEQ_EXIT_MAIN'] if exit_main else []),*(['-DEQ_MODAL_PANEL'] if modal else []),*(['-DEQ_FINAL_FRAME'] if final_frame else []),'-ffunction-sections','-fdata-sections','-c',str(src/(name+'.c')),'-o',objs[-1])
    imports=dict(read_touch=0x20108674,stock_dial=0x20379510,stock_present=0x20379520,
        settings_read=0x2005e698,settings_write=0x2005e464,prepare=0x200ad150,
        stock_touch_map=0x201075b4,route_hit=0x20107e8c,decoded_turn=0x20379500,fill_native=0x20147794)
    keep='panel_touch_map panel_areas panel_prepare panel_read_touch panel_dispatch_dial panel_present eq_restore_copy radio_changed radio_values radio_revision panel_dial panel_close panel_input selected gain frequency quality band_count'.split()
    if exit_main:keep.append('panel_exit_main')
    zig('ld.lld','-T',str(src/'panel_lab.ld'),'-e','radio_init','--gc-sections',
        *['--undefined='+s for s in keep],*['--defsym=%s=%#x'%p for p in imports.items()],*objs,'-o',str(elf))

def load(path):
    with path.open('rb') as f:
        e=ELFFile(f)
        sym={v.name:v.entry.st_value for v in e.get_section_by_name('.symtab').iter_symbols()}
        seg=[(s.header.p_vaddr,s.data(),s.header.p_memsz) for s in e.iter_segments() if s.header.p_type=='PT_LOAD' and s.header.p_vaddr>=0x20379e00]
        return sym,seg

def update(src):
    old,_=load(ROOT/'txeq/native-settings.test.elf')
    sym,segs=load(elf)
    app=bytearray(src)
    start=0x20379e00
    end=0x2037f000
    app[start-BASE:end-BASE]=bytes(end-start)
    for addr,data,n in segs:
        assert start<=addr and addr+n<=end
        app[addr-BASE:addr-BASE+len(data)]=data
    for key in ['eq_transport_enabled','eq_sd_enabled']:
        struct.pack_into('<I',app,sym[key]-BASE,1)
    def put(at,a,b):
        assert struct.unpack_from('<I',app,at)[0]==a,hex(at)
        struct.pack_into('<I',app,at,b)
    for off,name,link in [(0x102e9c,'panel_touch_map',1),(0x63ce8,'eq_restore_copy',1),
                          (0x103738,'panel_read_touch',1),(0x3fd58,'panel_dispatch_dial',0),
                          (0x1385ec,'panel_present',1)]:
        def op(table):return jump(off,table[name]-BASE,0xea+link)
        put(off,op(old),op(sym))
    for at,name in [(0x20379300+52*8,'panel_areas'),(SIM_SCREENS+24*NEW_SCREEN,'panel_prepare')]:
        put(at-BASE,old[name],sym[name])
    for j in range(41):
        off=SIM_ROWS-BASE+(NEW_ROW+j)*60
        idx=j if j<=30 else 2+3*(j-31)
        put(off,old['radio_values']+idx*2,sym['radio_values']+idx*2)
        put(off+20,old['radio_changed'],sym['radio_changed'])
    if 'panel_exit_main' in sym:
        put(0x2ddf14,BASE+0x82278,sym['panel_exit_main'])
    return bytes(app)
if __name__=='__main__':
    compile_panel()
    print([(hex(a),hex(n)) for a,d,n in load(elf)[1]])

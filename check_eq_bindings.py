"""Offline integration check for the exact CPU payload in the virtual package."""
from w14_virtual import *
source=lab/'TX-EQ-limited.emulator.zip'
c,symbols,entries=boot(source,initialize=False)
def revision():return invoke(c,symbols['radio_revision']-BASE)
assert revision()==0
dispatch_panel(c)
assert revision()==1
invoke(c,symbols['panel_close']-BASE)
dispatch_panel(c)
assert revision()==1
with zipfile.ZipFile(source) as z:
    app=z.read('cpu.bin')
a=np.frombuffer(app,'<u4')
pc=BASE+np.arange(len(a))*4
target=pc+8+((a.astype(np.int64)<<40)>>38)
refs={}
for name in ('panel_prepare','panel_draw','panel_input','panel_dial','restore_slots','make_slot','read_eq_frame'):
    addr=symbols[name]
    offsets=np.flatnonzero((a==addr)|(((a&0xe000000)==0xa000000)&(target==addr)))
    refs[name]=[hex(int(x)*4) for x in offsets]
report=dict(cpu_sha256=digest(app),first_open_initializes=True,reopen_preserves_revision=True,
    arm_direct_branch_or_pointer_offsets=refs,scope='Aligned ARM references only. Indirect calls and Thumb instructions are outside this scan.')
(lab/'integration-check.json').write_text(json.dumps(report,indent=2))
print(report)

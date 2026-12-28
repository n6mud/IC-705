"""US 70 cm range-builder experiment. Unicorn memory only, no device I/O."""
from w14_virtual import boot,BASE,invoke,struct,lab
import json
cpu,_,_=boot()
addr=BASE+0x2fc350
out=0x20500000
assert bytes(cpu.mem_read(addr,12))==struct.pack('<III',430000000,450000000,0xffffffff)
def ranges(region,option):
    cpu.mem_write(0x20580000,struct.pack('<III',1,0,option))
    cpu.mem_write(out,bytes(256))
    n=invoke(cpu,0x9374c,region,out,1,0)
    assert 0<n<31,n
    return list(struct.iter_unpack('<II',cpu.mem_read(out,n*8)))
before={(r,o):ranges(r,o) for r in range(4) for o in range(4)}
try:
    cpu.mem_write(addr,struct.pack('<I',420000000))
    after={k:ranges(*k) for k in before}
finally:
    cpu.mem_write(addr,struct.pack('<I',430000000))
for k,rows in before.items():
    print(k,rows[-1],after[k][-1])
    if k[0]!=1:assert rows==after[k]
    else:assert after[k]==[(420000000 if a==430000000 else a,b) for a,b in rows]
assert any(after[k]!=before[k] for k in before)
(lab/'us-70cm.json').write_text(json.dumps([dict(region=k[0],option=k[1],before=before[k],after=after[k]) for k in before],indent=2))

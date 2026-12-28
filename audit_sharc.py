"""ADSP-21478 Table 4. Compare loader extents in 16-bit physical units."""
from sharc_lab import *
import sys
limited='--limited' in sys.argv
if limited:
 from sharc_limiter import image
 loader=list(blocks(image()))
from itertools import combinations
import json
def physical(t,v,n):
 if t in (2,5):
  sw=3*v-(v&0xe0000);length=3*n
 elif t==3 or (t==1 and v>=0x100000):
  sw=v;length=n
 else:sw=v*2;length=n*2
 return sw,sw+length
stock=(root/'build/decoded/dsp.image.bin').read_bytes().translate(flip)
baseline=list(blocks(stock))
assert len(baseline)==230 and loader[:230]==baseline
ranges=[physical(*r[:3]) for r in loader]
for i,j in combinations(range(len(loader)),2):
 if j<230:continue
 a,b=ranges[i];c,d=ranges[j]
 assert b<=c or d<=a,(i,j,hex(a),hex(c))
for a,b in ranges[230:]:
 assert (0x124000<=a<b<=0x134000) or (0x180000<=a<b<=0x188000)
 print(hex(a),hex(b-1),'physical short words')
for low,hi in [(0x124000,0x134000),(0x180000,0x188000)]:
 end=max(b for a,b in ranges if low<=a<hi)
 original=max(b for a,b in ranges[:230] if low<=a<hi)
 print('block',hex(low),'stock end exclusive',hex(original),'remaining contiguous tail',2*(hi-end),'bytes')
# Literal scan is supplementary. Includes constants that need not be pointers.
hits=[]
for t,v,n,i in baseline:
 if t not in (3,4,5):continue
 payload=stock[i+12:i+12+n*{3:2,4:4,5:6}[t]]
 if t==4:values=np.frombuffer(payload,'<u4')
 else:values=np.frombuffer(swap(payload)[:len(payload)//4*4],'>u4')
 for shift in ([0] if t==4 else [0,2]):
  if shift:values=np.frombuffer(swap(payload)[2:2+((len(payload)-2)//4)*4],'>u4')
  for mult in [1,2]:
   for lo,hi in ranges[230:]:
    for k in np.flatnonzero((values>=(lo//mult))&(values<((hi+mult-1)//mult))):
     hits.append([hex(i+12+shift+4*int(k)),hex(int(values[k]))])
print('possible references',len(hits),hits[:12])
(dest/('limited-memory-audit.json' if limited else 'memory-audit.json')).write_text(json.dumps(dict(short_word_intervals=ranges[230:],possible_literals=hits),indent=2))
# Check suspected raw matches against instruction boundaries and table shape.
for pos in (0x58ed4,0x5bcf6,0x61d88):
 t,v,n,i=next(r for r in baseline if r[0]==3 and r[3]+12<=pos<r[3]+12+2*r[2])
 at=v+(pos-i-12)//2
 ins=decode(v,n)
 assert any(p<=at<p+l and p+l==at+1 for p,l,s in ins)
 assert any(p==at+1 for p,l,s in ins)
table=np.array(struct.unpack_from('<80I',stock,0x46cdc-79*4),dtype=float)
print('table end',hex(int(table[-1])),'strictly increasing',bool(np.all(np.diff(table)>0)))
# Account for 48-bit instruction-word pointer encodings too.
for lo,hi in ranges[230:]:
 block=(lo//0x40000)*0x20000
 begin=(lo+block)//3
 end=(hi+block+2)//3
 for t,v,n,i in baseline:
  if t not in (3,4,5):continue
  b=stock[i+12:i+12+n*{3:2,4:4,5:6}[t]]
  if t!=4:b=swap(b)
  for shift in ([0] if t==4 else [0,2]):
   arr=np.frombuffer(b[shift:shift+((len(b)-shift)//4)*4],'<u4' if t==4 else '>u4')
   for k in np.flatnonzero((arr>=begin)&(arr<end)):
    print('possible 48-bit alias',hex(i+12+shift+4*int(k)),hex(int(arr[k])))

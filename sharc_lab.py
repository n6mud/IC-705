from w14_eq_lab import *
plain=(dest/'verified/dsp.image.bin').read_bytes().translate(flip)
loader=list(blocks(plain))
cpu=pypcode.Context(pypcode.Arch('sharc',str(root/'build/sharc/data/languages/sharc214xx.ldefs')).languages[0])
cpu.setVariableDefault('visa',1)
def decode(pc,n):
 for t,v,num,o in loader:
  if t==3 and v<=pc and pc+n<=v+num:
   pos=o+12+(pc-v)*2
   return [(x.addr.offset//2,x.length//2,x.mnem+' '+x.body) for x in cpu.disassemble(swap(plain[pos:pos+2*n]),base_address=pc*2).instructions]
 raise ValueError(pc)

# Restricted VISA interpreter for the decoded four-sample EQ path only.
# Abstract CALL frames, single precision and no cycle model.
import re
from collections import Counter
from scipy.signal import sosfilt
from test_eq_loader import descriptor
program={}
for start,size in [(w.HOOK,3),(S,12),(S+15,16),(S+32,27),(S+64,63),
                   (0x12e046,32),(0x128877,69)]:
 for pc,n,op in decode(start,size):
  program[pc]=(n,op.strip())

class Core:
 def __init__(self,blob,instructions=None):
  self.program=program if instructions is None else instructions
  self.mem=dict(enumerate(struct.unpack('<65I',blob),D))
  self.r={'I3':123,'I5':456,'M5':0,'M6':1,'M7':-1,'M14':1,'I7':0x70000,'I6':0x70010}
  self.r.update({'R'+str(i):0 for i in range(16)})
  self.calls=Counter()
  self.flags=0
 def block(self,x):
  r,m=self.r,self.mem
  for j,v in enumerate(x):m[0xb8ca2+j]=np.float32(v)
  self.execute(w.HOOK,w.HOOK+3)
  return [m[0xb8ca2+j] for j in range(4)]
 def execute(self,pc,end):
  r,m=self.r,self.mem
  delayed=None
  frames=[]
  def val(s):
   if s.startswith('F'):s='R'+s[1:]
   return r[s] if s in r else int(s,0)
  def addr(s):
   a=s[3:-1].split(', ')
   if len(a)==1:return val(a[0])
   i,j=a
   if i.startswith('I'):
    old=r[i];r[i]+=val(j);return old
   return val(i)+val(j)
  for _ in range(1500):
   if pc==end:break
   self.calls[pc]+=1
   size,op=self.program[pc]
   pc+=size
   if op.startswith(('JUMP','CJUMP')):
    take=True
    if 'IF ' in op:
     cond=op.split()[2]
     take={'EQ':self.flags==0,'SZ':self.flags==0,'NE':self.flags!=0,'LT':self.flags<0,'LE':self.flags<=0}[cond]
    if not take:continue
    if op.startswith('CJUMP'):
     frames.append((r['I6'],r['I7']))
     r['R2']=r['I6'];r['I6']=r['I7']
    target=r['I12']+r['M13' if 'M13' in op else 'M14'] if 'I12' in op else int(re.search(r'0x[0-9a-f]+',op)[0],16)
    if '(DB)' in op:delayed=(target,2)
    else:pc=target
    continue
   if op=='RFRAME':
    if frames:r['I6'],r['I7']=frames.pop()
    else:r['I6'],r['I7']=m[r['I6']],r['I6']
   elif op=='NOP':pass
   elif op=='MODIFY MODIFY(I7, 0xfffffffc)':r['I7']-=4
   elif op=='SHIFT R1 = FEXT R2 BY 0x0:0x1':self.flags=r['R1']=r['R2']&1
   elif op.startswith('SHIFT '):
    dst,_,kind,src,_,spec=op.split()[1:]
    if kind=='FEXT':
     lo,width=map(lambda v:int(v,0),spec.split(':'))
     v=(val(src)>>lo)&((1<<width)-1)
    else:
     assert kind=='LSHIFT'
     n=int(spec,0)
     v=val(src)>>-n if n<0 else (val(src)<<n)&0xffffffff
    r[dst]=self.flags=v
   elif op.startswith('COMP COMP('):
    left,right=op[10:-1].split(', ')
    self.flags=val(left)-val(right)
   elif op=='SCOMP COMP(R2, R1)':self.flags=r['R2']-r['R1']
   else:
    assert op.startswith(('MOVE ','COMP ')),op
    writes=[]
    for expr in re.split(r', (?=[A-Z0-9]+ = |DM\()',op.split(' ',1)[1]):
     dst,src=expr.split(' = ')
     if src.startswith('DM('):v=m[addr(src)]
     elif src.startswith('ABS '):v=abs(val(src[4:]))
     elif src.startswith('RECIPS '):
      # Approximate the seed with eight significant bits.
      import math
      f,e=math.frexp(1/float(val(src[7:])))
      v=np.float32(math.ldexp(round(f*256)/256,e))
     elif src.startswith('PASS '):self.flags=v=val(src[5:])
     elif ' ' in src:
      a,sign,b=src.split()
      a,b=val(a),val(b)
      v={'XOR':lambda:a^b,'OR':lambda:a|b,'+':lambda:a+b,'-':lambda:a-b,'*':lambda:a*b}[sign]()
      if dst.startswith('F'):v=np.float32(v)
      elif isinstance(v,int):v&=0xffffffff
      self.flags=v
     else:v=val(src)
     if dst.startswith('DM('):writes.append((m,addr(dst),v))
     else:writes.append((r,dst.replace('F','R'),v))
    for obj,k,v in writes:
     if obj is m and k in getattr(self,'float_words',()) and isinstance(v,int):
      v=np.frombuffer(struct.pack('<I',v),'<f4')[0]
     obj[k]=v
   if delayed:
    target,left=delayed
    delayed=(target,left-1) if left>1 else None
    if not delayed:pc=target
  else:raise RuntimeError('runaway')
  assert not frames and r['I3']==123 and r['I5']==456 and r['I7']==0x70000

def run(blob):
 n=struct.unpack_from('<I',blob)[0]
 core=Core(blob)
 for i,v in enumerate(struct.unpack('<f',blob[4:8])+struct.unpack('<40f',blob[16:176])):
  core.mem[D+1 if not i else D+3+i]=np.float32(v)
 x=np.random.default_rng(705).normal(0,.01,512).astype('f')
 assert np.array_equal(core.block(x[:4]),x[:4])
 core.mem[D+64]=1
 y=np.array([core.block(row) for row in x.reshape(-1,4)]).ravel()
 c=np.frombuffer(blob,'<f4',4*n,16).reshape(n,4)
 sos=np.array([[1,d,b,1,-v,-a] for a,v,b,d in c],float)
 ref=sosfilt(sos,x*core.mem[D+1])
 err=max(abs(ref-y))
 assert err<.0001 and core.calls[0x128895]==len(x)*n,(err,core.calls)
 core.mem[D+64]=0
 assert np.array_equal(core.block(x[:4]),x[:4])
 assert not any(core.mem[D+44+i] for i in range(20))
 print(n,'stages, max error',err,'instructions',sum(core.calls.values()))

if __name__=='__main__':
 offset,=[i+12 for t,v,n,i in loader if v==D and t==4]
 run(plain[offset:offset+260])
 run((out/'eq5.loader-fixture').read_bytes()[12:272])
